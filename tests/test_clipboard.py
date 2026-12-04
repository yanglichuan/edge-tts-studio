"""macOS 文件剪贴板复制模块单元测试。"""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

from server.clipboard import copy_file_to_clipboard


class TestClipboardCopy(unittest.IsolatedAsyncioTestCase):
    """验证文件存在校验与 osascript 调用逻辑。"""

    async def test_missing_file_returns_false(self) -> None:
        result = await copy_file_to_clipboard(Path("/nonexistent/audio.mp3"))
        self.assertFalse(result)

    async def test_existing_file_invokes_osascript_on_darwin(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            audio_file = Path(tmp_dir) / "sample.mp3"
            audio_file.write_bytes(b"fake-mp3")

            fake_proc = MagicMock()
            fake_proc.returncode = 0
            fake_proc.communicate = AsyncMock(return_value=(b"", b""))

            with (
                patch("server.clipboard.sys.platform", "darwin"),
                patch(
                    "server.clipboard.asyncio.create_subprocess_exec",
                    AsyncMock(return_value=fake_proc),
                ) as mock_exec,
            ):
                is_copied = await copy_file_to_clipboard(audio_file)

            self.assertTrue(is_copied)
            mock_exec.assert_awaited_once()


if __name__ == "__main__":
    unittest.main()
