"""参数校验与模型单元测试。"""

import unittest

from server.models import SynthesisRequest, VoiceMetadata, parse_bounded_int


class TestSynthesisRequestValidation(unittest.TestCase):
    """覆盖正常参数、边界值和异常输入校验。"""

    def test_valid_payload_formats_edge_tts_params(self) -> None:
        req = SynthesisRequest.from_payload(
            {
                "text": "  Hello World  ",
                "voice": "en-US-AvaNeural",
                "rate": 15,
                "volume": -10,
                "pitch": 0,
                "boundary": "WordBoundary",
            }
        )
        self.assertEqual(req.text, "Hello World")
        self.assertEqual(req.rate_param, "+15%")
        self.assertEqual(req.volume_param, "-10%")
        self.assertEqual(req.pitch_param, "+0Hz")
        self.assertEqual(req.boundary, "WordBoundary")

    def test_empty_text_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            SynthesisRequest.from_payload({"text": "   ", "voice": "zh-CN-XiaoxiaoNeural"})

    def test_invalid_voice_id_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            SynthesisRequest.from_payload({"text": "hello", "voice": "../etc/passwd"})

    def test_out_of_range_rate_raises_value_error(self) -> None:
        with self.assertRaises(ValueError):
            SynthesisRequest.from_payload(
                {"text": "hello", "voice": "zh-CN-XiaoxiaoNeural", "rate": 200}
            )

    def test_boolean_rejected_in_bounded_int(self) -> None:
        with self.assertRaises(ValueError):
            parse_bounded_int(True, "语速", -50, 100)

    def test_voice_metadata_extraction(self) -> None:
        meta = VoiceMetadata.from_raw_voice(
            {
                "ShortName": "zh-CN-XiaoxiaoNeural",
                "FriendlyName": "Microsoft Xiaoxiao",
                "Locale": "zh-CN",
                "Gender": "Female",
                "VoiceTag": {
                    "VoicePersonalities": ["Warm"],
                    "ContentCategories": ["News"],
                },
            }
        )
        self.assertEqual(meta.short_name, "zh-CN-XiaoxiaoNeural")
        self.assertEqual(meta.personalities, ["Warm"])
        self.assertEqual(meta.categories, ["News"])


if __name__ == "__main__":
    unittest.main()
