"""请求参数模型、校验逻辑与序列化数据结构。"""

from dataclasses import asdict, dataclass
import re
from typing import Any

from server.config import (
    MAX_PITCH_HZ,
    MAX_RATE_PERCENT,
    MAX_TEXT_LENGTH,
    MAX_VOLUME_PERCENT,
    MIN_PITCH_HZ,
    MIN_RATE_PERCENT,
    MIN_VOLUME_PERCENT,
    VALID_BOUNDARIES,
)

VOICE_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{3,80}$")


def parse_bounded_int(
    raw_value: Any,
    field_name: str,
    min_value: int,
    max_value: int,
    default_value: int = 0,
) -> int:
    """将输入值解析为受限范围的整数。"""
    if raw_value is None or raw_value == "":
        return default_value
    if isinstance(raw_value, bool):
        raise ValueError(f"{field_name} 必须是整数")
    try:
        parsed_value = int(raw_value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{field_name} 必须是整数") from error

    if parsed_value < min_value or parsed_value > max_value:
        raise ValueError(f"{field_name} 必须在 {min_value} 到 {max_value} 之间")
    return parsed_value


def format_signed_unit(value: int, unit: str) -> str:
    """将整数格式化为带正负号和单位的 Edge-TTS 参数字符串。"""
    sign = "+" if value >= 0 else ""
    return f"{sign}{value}{unit}"


@dataclass(frozen=True)
class SynthesisRequest:
    """语音合成请求参数。"""

    text: str
    voice: str
    rate_percent: int = 0
    volume_percent: int = 0
    pitch_hz: int = 0
    boundary: str = "SentenceBoundary"

    @property
    def rate_param(self) -> str:
        """返回 Edge-TTS 语速字符串。"""
        return format_signed_unit(self.rate_percent, "%")

    @property
    def volume_param(self) -> str:
        """返回 Edge-TTS 音量字符串。"""
        return format_signed_unit(self.volume_percent, "%")

    @property
    def pitch_param(self) -> str:
        """返回 Edge-TTS 音调字符串。"""
        return format_signed_unit(self.pitch_hz, "Hz")

    @classmethod
    def from_payload(cls, payload: dict[str, Any]) -> "SynthesisRequest":
        """从 HTTP JSON 载荷构建并校验合成请求。"""
        if not isinstance(payload, dict):
            raise ValueError("请求体必须是 JSON 对象")

        raw_text = payload.get("text")
        if not isinstance(raw_text, str) or not raw_text.strip():
            raise ValueError("待合成文本不能为空")
        normalized_text = raw_text.strip()
        if len(normalized_text) > MAX_TEXT_LENGTH:
            raise ValueError(f"文本长度不能超过 {MAX_TEXT_LENGTH} 字符")

        raw_voice = payload.get("voice")
        if not isinstance(raw_voice, str) or not VOICE_ID_PATTERN.match(raw_voice.strip()):
            raise ValueError("音色 ID 格式无效")

        boundary = str(payload.get("boundary") or "SentenceBoundary")
        if boundary not in VALID_BOUNDARIES:
            raise ValueError("字幕粒度仅支持 SentenceBoundary 或 WordBoundary")

        return cls(
            text=normalized_text,
            voice=raw_voice.strip(),
            rate_percent=parse_bounded_int(
                payload.get("rate"), "语速", MIN_RATE_PERCENT, MAX_RATE_PERCENT
            ),
            volume_percent=parse_bounded_int(
                payload.get("volume"), "音量", MIN_VOLUME_PERCENT, MAX_VOLUME_PERCENT
            ),
            pitch_hz=parse_bounded_int(
                payload.get("pitch"), "音调", MIN_PITCH_HZ, MAX_PITCH_HZ
            ),
            boundary=boundary,
        )


@dataclass(frozen=True)
class VoiceMetadata:
    """精简后的音色元数据。"""

    short_name: str
    friendly_name: str
    locale: str
    gender: str
    personalities: list[str]
    categories: list[str]

    @classmethod
    def from_raw_voice(cls, raw_voice: dict[str, Any]) -> "VoiceMetadata":
        """从 edge-tts 原始音色字典构建元数据。"""
        voice_tag = raw_voice.get("VoiceTag") or {}
        return cls(
            short_name=str(raw_voice.get("ShortName", "")),
            friendly_name=str(raw_voice.get("FriendlyName", "")),
            locale=str(raw_voice.get("Locale", "")),
            gender=str(raw_voice.get("Gender", "")),
            personalities=list(voice_tag.get("VoicePersonalities") or []),
            categories=list(voice_tag.get("ContentCategories") or []),
        )

    def to_dict(self) -> dict[str, Any]:
        """转换为可 JSON 序列化的字典。"""
        return asdict(self)


@dataclass(frozen=True)
class HistoryRecord:
    """单次语音合成的历史记录。"""

    record_id: str
    created_at: str
    text: str
    text_preview: str
    voice: str
    rate_percent: int
    volume_percent: int
    pitch_hz: int
    boundary: str
    audio_size_bytes: int
    has_subtitles: bool

    def to_dict(self) -> dict[str, Any]:
        """转换为可 JSON 序列化的字典。"""
        return asdict(self)
