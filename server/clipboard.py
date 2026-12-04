"""macOS 系统剪贴板文件复制工具。"""

import asyncio
import logging
from pathlib import Path
import sys

logger = logging.getLogger(__name__)

APPLESCRIPT_COPY_FILE = (
    "on run argv\n"
    "  set the clipboard to (POSIX file (item 1 of argv))\n"
    "end run"
)


async def copy_file_to_clipboard(file_path: Path) -> bool:
    """将本地文件复制到 macOS 系统剪贴板，便于直接 ⌘V 粘贴。

    Args:
        file_path: 已存在的本地文件绝对路径。

    Returns:
        复制成功返回 True；非 macOS 或执行失败返回 False。
    """
    if sys.platform != "darwin":
        logger.warning("当前系统不支持自动复制文件到剪贴板: %s", sys.platform)
        return False

    resolved_path = file_path.resolve()
    if not resolved_path.is_file():
        logger.warning("待复制文件不存在: %s", resolved_path)
        return False

    process = await asyncio.create_subprocess_exec(
        "osascript",
        "-e",
        APPLESCRIPT_COPY_FILE,
        "--",
        str(resolved_path),
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    _, stderr_bytes = await process.communicate()
    if process.returncode != 0:
        err_msg = stderr_bytes.decode("utf-8", errors="ignore").strip()
        logger.error("复制文件到剪贴板失败: %s", err_msg)
        return False
    return True
