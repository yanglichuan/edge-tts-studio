"""HTTP 路由与异步请求处理器。"""

import json
import logging
import re

from aiohttp import web
from edge_tts.exceptions import EdgeTTSException

from server.clipboard import copy_file_to_clipboard
from server.config import STATIC_DIR
from server.models import SynthesisRequest
from server.tts_service import EdgeTtsService, select_preview_text

logger = logging.getLogger(__name__)
RECORD_ID_PATTERN = re.compile(r"^[a-f0-9]{12}$")


def validate_record_id(record_id: str) -> str:
    """校验历史记录 ID，防止路径穿越。"""
    if not RECORD_ID_PATTERN.match(record_id):
        raise web.HTTPBadRequest(text="无效的记录 ID")
    return record_id


async def parse_json_body(request: web.Request) -> dict:
    """安全解析 JSON 请求体。"""
    try:
        return await request.json()
    except (json.JSONDecodeError, ValueError) as error:
        raise ValueError("无效的 JSON 请求体") from error


class TtsHttpHandlers:
    """封装 Edge-TTS Studio 全部 HTTP 接口。"""

    def __init__(self, service: EdgeTtsService) -> None:
        self._service = service

    async def handle_index(self, _request: web.Request) -> web.StreamResponse:
        """返回前端首页 HTML。"""
        return web.FileResponse(STATIC_DIR / "index.html")

    async def handle_health(self, _request: web.Request) -> web.Response:
        """健康检查接口。"""
        return web.json_response({"status": "ok"})

    async def handle_list_voices(self, request: web.Request) -> web.Response:
        """返回音色列表。"""
        should_refresh = request.query.get("refresh") == "1"
        try:
            voices = await self._service.list_voices(force_refresh=should_refresh)
            return web.json_response({"voices": voices, "total": len(voices)})
        except (EdgeTTSException, OSError) as error:
            logger.exception("获取音色列表失败")
            return web.json_response({"error": f"获取音色列表失败: {error}"}, status=502)

    async def handle_synthesize(self, request: web.Request) -> web.Response:
        """执行完整语音合成并返回记录详情与字幕文本。"""
        try:
            payload = await parse_json_body(request)
            synthesis_request = SynthesisRequest.from_payload(payload)
            should_auto_copy = bool(payload.get("auto_copy", True))
            record, srt_content = await self._service.synthesize_and_save(synthesis_request)
            audio_path = self._service.get_audio_path(record.record_id)
            is_copied = await copy_file_to_clipboard(audio_path) if should_auto_copy else False
            return web.json_response(
                {
                    "record": record.to_dict(),
                    "audio_url": f"/api/audio/{record.record_id}",
                    "subtitle_url": f"/api/subtitles/{record.record_id}",
                    "srt": srt_content,
                    "copied_to_clipboard": is_copied,
                }
            )
        except ValueError as error:
            return web.json_response({"error": str(error)}, status=400)
        except (EdgeTTSException, RuntimeError, OSError) as error:
            logger.exception("语音合成失败")
            return web.json_response({"error": f"语音合成失败: {error}"}, status=502)

    async def handle_preview(self, request: web.Request) -> web.Response:
        """快速试听指定音色，直接返回 audio/mpeg 二进制流。"""
        try:
            payload = await parse_json_body(request)
            voice_name = str(payload.get("voice") or "").strip()
            if not payload.get("text") and voice_name:
                payload = {**payload, "text": select_preview_text(voice_name)}
            synthesis_request = SynthesisRequest.from_payload(payload)
            audio_bytes = await self._service.synthesize_preview_bytes(synthesis_request)
            return web.Response(
                body=audio_bytes,
                content_type="audio/mpeg",
                headers={"Cache-Control": "no-store"},
            )
        except ValueError as error:
            return web.json_response({"error": str(error)}, status=400)
        except (EdgeTTSException, RuntimeError, OSError) as error:
            logger.exception("试听合成失败")
            return web.json_response({"error": f"试听合成失败: {error}"}, status=502)

    async def handle_list_history(self, _request: web.Request) -> web.Response:
        """返回历史合成记录。"""
        records = await self._service.list_history()
        return web.json_response({"records": records})

    async def handle_delete_history(self, request: web.Request) -> web.Response:
        """删除单条历史记录。"""
        record_id = validate_record_id(request.match_info["record_id"])
        was_deleted = await self._service.delete_history(record_id)
        if not was_deleted:
            return web.json_response({"error": "记录不存在"}, status=404)
        return web.json_response({"deleted": True, "record_id": record_id})

    async def handle_get_audio(self, request: web.Request) -> web.StreamResponse:
        """提供历史音频播放与下载。"""
        record_id = validate_record_id(request.match_info["record_id"])
        audio_path = self._service.get_audio_path(record_id)
        if not audio_path.exists():
            return web.json_response({"error": "音频文件不存在"}, status=404)

        headers = {}
        if request.query.get("download") == "1":
            headers["Content-Disposition"] = f'attachment; filename="edge-tts-{record_id}.mp3"'
        return web.FileResponse(audio_path, headers=headers)

    async def handle_copy_audio(self, request: web.Request) -> web.Response:
        """将指定历史音频文件复制到系统剪贴板。"""
        record_id = validate_record_id(request.match_info["record_id"])
        audio_path = self._service.get_audio_path(record_id)
        if not audio_path.exists():
            return web.json_response({"error": "音频文件不存在"}, status=404)

        is_copied = await copy_file_to_clipboard(audio_path)
        if not is_copied:
            return web.json_response({"error": "复制到系统剪贴板失败"}, status=500)
        return web.json_response({"copied": True, "record_id": record_id})

    async def handle_get_subtitles(self, request: web.Request) -> web.Response:
        """提供历史 SRT 字幕读取与下载。"""
        record_id = validate_record_id(request.match_info["record_id"])
        subtitle_path = self._service.get_subtitle_path(record_id)
        if not subtitle_path.exists():
            return web.json_response({"error": "字幕文件不存在"}, status=404)

        srt_text = subtitle_path.read_text(encoding="utf-8")
        headers = {}
        if request.query.get("download") == "1":
            headers["Content-Disposition"] = f'attachment; filename="edge-tts-{record_id}.srt"'
        return web.Response(
            text=srt_text,
            content_type="text/plain",
            charset="utf-8",
            headers=headers,
        )
