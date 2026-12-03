"""EdgeTtsService 单元测试（使用 Mock 隔离网络依赖）。"""

from pathlib import Path
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

from server.models import SynthesisRequest
from server.tts_service import EdgeTtsService, select_preview_text


class FakeCommunicate:
    """模拟 edge_tts.Communicate 流式输出。"""

    def __init__(self, *args, **kwargs) -> None:
        self._args = args
        self._kwargs = kwargs

    async def stream(self):
        yield {"type": "audio", "data": b"ID3-fake-mp3-chunk-1"}
        yield {
            "type": "SentenceBoundary",
            "offset": 1000000,
            "duration": 5000000,
            "text": "测试句子",
        }
        yield {"type": "audio", "data": b"-chunk-2"}


class TestEdgeTtsService(unittest.IsolatedAsyncioTestCase):
    """验证合成落盘、历史记录管理与试听逻辑。"""

    async def test_synthesize_save_and_delete_history(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_dir = Path(tmp_dir) / "outputs"
            history_file = output_dir / "history.json"
            service = EdgeTtsService(output_dir=output_dir, history_file=history_file)
            req = SynthesisRequest(text="测试句子", voice="zh-CN-XiaoxiaoNeural")

            with patch("server.tts_service.edge_tts.Communicate", FakeCommunicate):
                record, srt_text = await service.synthesize_and_save(req)

            self.assertTrue(service.get_audio_path(record.record_id).exists())
            self.assertTrue(service.get_subtitle_path(record.record_id).exists())
            self.assertIn("测试句子", srt_text)

            records = await service.list_history()
            self.assertEqual(len(records), 1)
            self.assertEqual(records[0]["record_id"], record.record_id)

            was_deleted = await service.delete_history(record.record_id)
            self.assertTrue(was_deleted)
            self.assertFalse(service.get_audio_path(record.record_id).exists())

    async def test_voice_list_cache(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            service = EdgeTtsService(Path(tmp_dir), Path(tmp_dir) / "history.json")
            mock_voices = [
                {
                    "ShortName": "en-US-AvaNeural",
                    "FriendlyName": "Ava",
                    "Locale": "en-US",
                    "Gender": "Female",
                    "VoiceTag": {},
                }
            ]
            mock_fn = AsyncMock(return_value=mock_voices)
            with patch("server.tts_service.edge_tts.list_voices", mock_fn):
                first = await service.list_voices()
                second = await service.list_voices()

            self.assertEqual(len(first), 1)
            self.assertEqual(first, second)
            mock_fn.assert_awaited_once()

    def test_select_preview_text_matches_locale(self) -> None:
        self.assertIn("你好", select_preview_text("zh-CN-XiaoxiaoNeural"))
        self.assertIn("British", select_preview_text("en-GB-SoniaNeural"))
        self.assertIn("English", select_preview_text("en-US-AvaNeural"))


if __name__ == "__main__":
    unittest.main()
