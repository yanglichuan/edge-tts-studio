"""Edge-TTS Studio Web 应用入口。"""

import argparse
import logging
from pathlib import Path

from aiohttp import web

from server.config import (
    DEFAULT_HOST,
    DEFAULT_PORT,
    HISTORY_FILE,
    OUTPUT_DIR,
    STATIC_DIR,
)
from server.http_handlers import TtsHttpHandlers
from server.tts_service import EdgeTtsService

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)


def create_app(
    output_dir: Path = OUTPUT_DIR,
    history_file: Path = HISTORY_FILE,
) -> web.Application:
    """构建并注册所有路由的 aiohttp 应用实例。"""
    service = EdgeTtsService(output_dir=output_dir, history_file=history_file)
    handlers = TtsHttpHandlers(service=service)

    app = web.Application()
    app.router.add_get("/", handlers.handle_index)
    app.router.add_get("/api/health", handlers.handle_health)
    app.router.add_get("/api/voices", handlers.handle_list_voices)
    app.router.add_post("/api/synthesize", handlers.handle_synthesize)
    app.router.add_post("/api/preview", handlers.handle_preview)
    app.router.add_get("/api/history", handlers.handle_list_history)
    app.router.add_delete("/api/history/{record_id}", handlers.handle_delete_history)
    app.router.add_get("/api/audio/{record_id}", handlers.handle_get_audio)
    app.router.add_post("/api/copy-audio/{record_id}", handlers.handle_copy_audio)
    app.router.add_get("/api/subtitles/{record_id}", handlers.handle_get_subtitles)
    app.router.add_static("/static", STATIC_DIR, show_index=False)
    return app


def parse_args() -> argparse.Namespace:
    """解析命令行启动参数。"""
    parser = argparse.ArgumentParser(description="Edge-TTS Studio 本地语音合成服务")
    parser.add_argument("--host", default=DEFAULT_HOST, help="监听主机地址")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help="监听端口")
    return parser.parse_args()


def main() -> None:
    """启动本地 Web 服务。"""
    args = parse_args()
    app = create_app()
    logger.info("Edge-TTS Studio 启动中: http://%s:%d", args.host, args.port)
    web.run_app(app, host=args.host, port=args.port, print=None)


if __name__ == "__main__":
    main()
