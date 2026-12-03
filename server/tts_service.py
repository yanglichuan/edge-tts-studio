"""Edge-TTS 语音合成、音色缓存与历史记录持久化服务。"""

import asyncio
from datetime import datetime, timezone
import json
import logging
from pathlib import Path
import time
import uuid

import edge_tts

from server.config import (
    DEFAULT_PREVIEW_SAMPLE,
    MAX_HISTORY_ITEMS,
    PREVIEW_SAMPLES_BY_PREFIX,
    VOICE_CACHE_TTL_SECONDS,
)
from server.models import HistoryRecord, SynthesisRequest, VoiceMetadata

logger = logging.getLogger(__name__)


def select_preview_text(voice_name: str) -> str:
    """根据音色前缀选择合适的默认试听例句。"""
    for prefix, sample_text in PREVIEW_SAMPLES_BY_PREFIX.items():
        if voice_name.startswith(prefix):
            return sample_text
    return DEFAULT_PREVIEW_SAMPLE


class EdgeTtsService:
    """封装 Edge-TTS 音色查询、语音合成、试听与历史记录管理。"""

    def __init__(self, output_dir: Path, history_file: Path) -> None:
        self._output_dir = output_dir
        self._history_file = history_file
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._voice_cache: list[VoiceMetadata] = []
        self._voice_cache_updated_at: float = 0.0
        self._voice_lock = asyncio.Lock()
        self._history_lock = asyncio.Lock()

    async def list_voices(self, force_refresh: bool = False) -> list[dict[str, object]]:
        """获取全部可用音色列表（带 TTL 内存缓存）。"""
        now = time.monotonic()
        is_cache_valid = (
            bool(self._voice_cache)
            and not force_refresh
            and (now - self._voice_cache_updated_at) < VOICE_CACHE_TTL_SECONDS
        )
        if is_cache_valid:
            return [voice.to_dict() for voice in self._voice_cache]

        async with self._voice_lock:
            raw_voices = await edge_tts.list_voices()
            parsed_voices = [VoiceMetadata.from_raw_voice(item) for item in raw_voices]
            parsed_voices.sort(key=lambda item: (item.locale, item.short_name))
            self._voice_cache = parsed_voices
            self._voice_cache_updated_at = time.monotonic()
            logger.info("已加载 %d 个 Edge-TTS 音色", len(parsed_voices))
            return [voice.to_dict() for voice in self._voice_cache]

    async def synthesize_preview_bytes(self, request: SynthesisRequest) -> bytes:
        """合成试听音频并直接返回 MP3 字节流（不落盘、不写历史）。"""
        communicator = edge_tts.Communicate(
            text=request.text,
            voice=request.voice,
            rate=request.rate_param,
            volume=request.volume_param,
            pitch=request.pitch_param,
            boundary=request.boundary,
        )
        audio_chunks: list[bytes] = []
        async for chunk in communicator.stream():
            if chunk["type"] == "audio":
                audio_chunks.append(chunk["data"])
        if not audio_chunks:
            raise RuntimeError("未接收到任何音频数据，请检查文本或音色配置")
        return b"".join(audio_chunks)

    async def synthesize_and_save(
        self, request: SynthesisRequest
    ) -> tuple[HistoryRecord, str]:
        """合成音频与 SRT 字幕并保存到本地历史记录。"""
        record_id = uuid.uuid4().hex[:12]
        audio_path = self.get_audio_path(record_id)
        subtitle_path = self.get_subtitle_path(record_id)

        audio_bytes, srt_content = await self._stream_audio_and_srt(request)
        audio_path.write_bytes(audio_bytes)
        has_subtitles = bool(srt_content.strip())
        if has_subtitles:
            subtitle_path.write_text(srt_content, encoding="utf-8")

        preview_snippet = request.text[:60] + ("..." if len(request.text) > 60 else "")
        record = HistoryRecord(
            record_id=record_id,
            created_at=datetime.now(timezone.utc).isoformat(),
            text=request.text,
            text_preview=preview_snippet,
            voice=request.voice,
            rate_percent=request.rate_percent,
            volume_percent=request.volume_percent,
            pitch_hz=request.pitch_hz,
            boundary=request.boundary,
            audio_size_bytes=len(audio_bytes),
            has_subtitles=has_subtitles,
        )
        await self._append_history(record)
        return record, srt_content

    async def _stream_audio_and_srt(
        self, request: SynthesisRequest
    ) -> tuple[bytes, str]:
        """流式拉取音频帧与字幕时间戳。"""
        communicator = edge_tts.Communicate(
            text=request.text,
            voice=request.voice,
            rate=request.rate_param,
            volume=request.volume_param,
            pitch=request.pitch_param,
            boundary=request.boundary,
        )
        submaker = edge_tts.SubMaker()
        audio_chunks: list[bytes] = []

        async for chunk in communicator.stream():
            chunk_type = chunk["type"]
            if chunk_type == "audio":
                audio_chunks.append(chunk["data"])
            elif chunk_type in ("WordBoundary", "SentenceBoundary"):
                submaker.feed(chunk)

        if not audio_chunks:
            raise RuntimeError("语音合成返回空音频流")
        return b"".join(audio_chunks), submaker.get_srt()

    def get_audio_path(self, record_id: str) -> Path:
        """返回指定历史记录的音频文件路径。"""
        return self._output_dir / f"{record_id}.mp3"

    def get_subtitle_path(self, record_id: str) -> Path:
        """返回指定历史记录的字幕文件路径。"""
        return self._output_dir / f"{record_id}.srt"

    async def list_history(self) -> list[dict[str, object]]:
        """读取所有历史记录（按时间倒序）。"""
        async with self._history_lock:
            return self._load_history_unlocked()

    async def delete_history(self, record_id: str) -> bool:
        """删除指定历史记录及其关联的音频/字幕文件。"""
        async with self._history_lock:
            records = self._load_history_unlocked()
            remaining = [item for item in records if item.get("record_id") != record_id]
            if len(remaining) == len(records):
                return False
            self._save_history_unlocked(remaining)
            self._remove_record_files(record_id)
            return True

    async def _append_history(self, record: HistoryRecord) -> None:
        """向历史记录列表头部追加新记录并裁剪超出上限的旧文件。"""
        async with self._history_lock:
            records = self._load_history_unlocked()
            records.insert(0, record.to_dict())
            expired_records = records[MAX_HISTORY_ITEMS:]
            kept_records = records[:MAX_HISTORY_ITEMS]
            self._save_history_unlocked(kept_records)
            for expired in expired_records:
                expired_id = str(expired.get("record_id", ""))
                if expired_id:
                    self._remove_record_files(expired_id)

    def _load_history_unlocked(self) -> list[dict[str, object]]:
        """从磁盘加载历史记录 JSON。"""
        if not self._history_file.exists():
            return []
        try:
            raw_content = self._history_file.read_text(encoding="utf-8")
            parsed = json.loads(raw_content)
            return parsed if isinstance(parsed, list) else []
        except (OSError, json.JSONDecodeError) as error:
            logger.warning("读取历史记录文件失败，将返回空列表: %s", error)
            return []

    def _save_history_unlocked(self, records: list[dict[str, object]]) -> None:
        """将历史记录 JSON 写回磁盘。"""
        self._output_dir.mkdir(parents=True, exist_ok=True)
        self._history_file.write_text(
            json.dumps(records, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    def _remove_record_files(self, record_id: str) -> None:
        """清理历史记录对应的磁盘音频和字幕文件。"""
        for target_path in (self.get_audio_path(record_id), self.get_subtitle_path(record_id)):
            if target_path.exists():
                target_path.unlink(missing_ok=True)
