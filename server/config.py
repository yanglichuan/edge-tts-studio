"""应用配置常量与路径定义。"""

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
STATIC_DIR = PROJECT_ROOT / "static"
OUTPUT_DIR = PROJECT_ROOT / "outputs"
HISTORY_FILE = OUTPUT_DIR / "history.json"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8788

MAX_TEXT_LENGTH = 10000
MAX_HISTORY_ITEMS = 50
VOICE_CACHE_TTL_SECONDS = 3600

MIN_RATE_PERCENT = -50
MAX_RATE_PERCENT = 100
MIN_VOLUME_PERCENT = -50
MAX_VOLUME_PERCENT = 50
MIN_PITCH_HZ = -50
MAX_PITCH_HZ = 50

VALID_BOUNDARIES = frozenset({"SentenceBoundary", "WordBoundary"})

PREVIEW_SAMPLES_BY_PREFIX: dict[str, str] = {
    "zh-": "你好，这是一段语音试听样本，欢迎使用 Edge TTS 语音合成工作室。",
    "en-GB": "Hello! This is a British English voice preview in Edge TTS Studio.",
    "en-": "Hello! This is an English voice preview in Edge TTS Studio.",
    "ja-": "こんにちは、Edge TTS スタジオの音声プレビューです。",
    "ko-": "안녕하세요, Edge TTS 스튜디오 음성 미리듣기입니다.",
    "fr-": "Bonjour, ceci est un aperçu vocal dans Edge TTS Studio.",
    "de-": "Hallo, dies ist eine Sprachvorschau in Edge TTS Studio.",
    "es-": "Hola, esta es una vista previa de voz en Edge TTS Studio.",
}
DEFAULT_PREVIEW_SAMPLE = "Hello, this is a voice preview in Edge TTS Studio."
