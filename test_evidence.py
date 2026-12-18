import unittest
from app import engine
from check import inspect_zip
from test_engine import pack


class EvidenceTests(unittest.TestCase):
    def inspect(self, code, ref=None, op="methods", show=True):
        rule = dict(op=op, arg="Node", rule=op, source="test")
        return engine.inspect([("a.py", code)], [rule], ref, with_code=show)["items"][0]

    def test_missing_is_template_and_placeholder_is_body(self):
        ref = b"class Node:\n def add(self): pass\n def move(self): pass"
        code = b'class Node:\r\n def add(self):\r\n  "doc"\r\n  pass'
        row = self.inspect(code, ref)
        a, b = row["snippets"]
        self.assertEqual((a["line"], a["code"][a["line"] - a["start"]]), (4, "  pass"))
        self.assertEqual((b["file"], b["line"]), ("起始模板", 3))
        self.assertNotIn("snippets", self.inspect(code, ref, show=False))

    def test_syntax(self):
        row = self.inspect(b"def Node():\n    if True\n        pass", op="syntax")
        self.assertEqual(row["snippets"][0]["line"], 2)

    def test_encoding(self):
        code = "# coding: gbk\ndef Node():\n    pass  # 占位".encode("gbk")
        row = self.inspect(code, op="function")
        self.assertIn("占位", row["snippets"][0]["code"][2])

    def test_missing_function_has_no_invented_line(self):
        self.assertNotIn("snippets", self.inspect(b"x=1", op="function"))

    def test_zip(self):
        z = pack({"main.py": b"def solve():\n    ...", "README.md": b"python wrong.py"})
        rows = inspect_zip(z, with_code=True)["items"]
        self.assertEqual(rows[3]["snippets"][0]["line"], 2)
        self.assertEqual(rows[4]["snippets"][0]["file"], "README.md")
        self.assertNotIn("snippets", inspect_zip(z)["items"][3])

    def test_context_limits(self):
        row = self.inspect(b"def Node():\n    pass #" + b"x" * 3000, op="function")
        self.assertLess(len(row["snippets"][0]["code"][1]), 500)

    def test_required_filename(self):
        rule = engine.build("文件名必须为 main.py")[0]
        self.assertEqual((rule["op"], rule["arg"]), ("filename", "main.py"))
