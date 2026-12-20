import os
import unittest
from unittest.mock import patch, Mock
from app import app
from compiler_core import infer


SETTINGS = {
    "PREFLIGHT_AI_URL": "https://example.invalid/v1/chat/completions",
    "PREFLIGHT_AI_MODEL": "test-model",
    "PREFLIGHT_AI_KEY": "dummy",
}


class AIExtractionTests(unittest.TestCase):
    @patch.dict(os.environ, SETTINGS, clear=True)
    @patch("requests.post")
    def test_configured_service(self, post):
        post.return_value = Mock(status_code=200)
        post.return_value.json.return_value = {
            "choices": [{"message": {"content": '{"rules":[]}'}}]
        }
        self.assertEqual(infer([("行1", "实现函数 solve")]), [])
        self.assertEqual(
            post.call_args.args[0],
            "https://example.invalid/v1/chat/completions",
        )
        self.assertEqual(post.call_args.kwargs["json"]["model"], "test-model")
        self.assertFalse(post.call_args.kwargs["allow_redirects"])

    @patch.dict(os.environ, {}, clear=True)
    @patch("requests.post")
    def test_missing(self, post):
        with self.assertRaises(ValueError):
            infer([])
        post.assert_not_called()

    @patch("requests.post")
    def test_offline_and_stale_client(self, post):
        for ai, status in [(True, 400), (False, 200)]:
            r = app.test_client().post(
                "/compile",
                headers={"X-Local": "1"},
                json=dict(text="实现函数 solve", provider="other", ai=ai),
            )
            self.assertEqual(r.status_code, status)
        post.assert_not_called()

    @patch.dict(os.environ, SETTINGS, clear=True)
    @patch("requests.post")
    def test_failure(self, post):
        post.return_value = Mock(status_code=401, text="dummy")
        with self.assertRaisesRegex(ValueError, "AI 提取服务 HTTP 401") as err:
            infer([])
        self.assertNotIn("dummy", str(err.exception))
