import os
import unittest
from unittest.mock import patch, Mock
from app import app
from compiler_core import PROVIDERS, infer
from platform_check import verify
from contextlib import redirect_stdout
from io import StringIO


def fake_response():
    response = Mock(status_code=200)
    response.json.return_value = {
        "choices": [
            {
                "message": {
                    "content": '\x60\x60\x60json\n{"rules":[{"i":1,"op":"function","arg":"solve"}]}\n\x60\x60\x60'
                }
            }
        ]
    }
    return response


class PlatformTests(unittest.TestCase):
    @patch.dict(
        os.environ,
        {
            "SHEDU_API_KEY": "demo-a",
            "YUANJING_API_KEY": "demo-b",
            "ECNU_API_KEY": "demo-c",
        },
        clear=True,
    )
    @patch("requests.post")
    def test_routing(self, post):
        for p in ("shanghai", "yuanjing", "ecnu"):
            post.reset_mock()
            post.return_value = fake_response()
            with redirect_stdout(StringIO()):
                verify(p)
            self.assertEqual(post.call_count, 1)
            args = post.call_args
            self.assertEqual(args.args[0], PROVIDERS[p][3])
            self.assertFalse(args.kwargs["allow_redirects"])
            self.assertEqual(
                args.kwargs["headers"]["Authorization"],
                "Bearer " + os.environ[PROVIDERS[p][1]],
            )
            body = args.kwargs["json"]
            self.assertEqual(body["model"], PROVIDERS[p][2])
            self.assertNotIn("return x*x", str(body))
            self.assertEqual("thinking" in body, p == "ecnu")

    @patch.dict(os.environ, {"ECNU_API_KEY": "nontransferable"}, clear=True)
    @patch("requests.post")
    def test_missing_key_and_untrusted_provider(self, post):
        for p in ["shanghai", "yuanjing", "https://example.com", []]:
            with self.assertRaises(ValueError):
                infer([], p)
        post.assert_not_called()

    @patch.dict(os.environ, {"SHEDU_API_KEY": "dummy"})
    @patch("requests.post")
    def test_errors_redacted(self, post):
        for code in (401, 403, 429, 502, 302, 200):
            post.return_value = Mock(
                status_code=code,
                text="secret",
                json=Mock(return_value={"error": "secret"}),
            )
            data = app.test_client().post(
                "/compile",
                headers={"X-Local": "1"},
                json=dict(text="实现函数 solve", provider="shanghai", ai=True),
            )
            self.assertEqual(data.status_code, 400)
            self.assertNotIn("dummy", data.get_json()["error"])
            self.assertNotIn("secret", data.get_json()["error"])

    @patch("requests.post")
    def test_offline(self, post):
        result = app.test_client().post(
            "/compile",
            headers={"X-Local": "1"},
            json=dict(text="实现函数 solve", provider="yuanjing", ai=False),
        )
        self.assertEqual(result.get_json()["provider"], "local")
        post.assert_not_called()
