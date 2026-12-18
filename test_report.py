"""Regression tests for structured report locations, independent of private coursework."""

import unittest
from app import engine


class ReportTests(unittest.TestCase):
    def inspect(
        self, code, ref=b"class Node:\n def add(self): pass\n def move(self): pass"
    ):
        rules = [
            dict(op=op, arg="Node", source="", rule=op) for op in ("methods", "calls")
        ]
        return engine.inspect([("file.py", code)], rules, ref)["items"]

    def test_missing_and_placeholder(self):
        methods, calls = self.inspect(
            b"class Node:\n def add(self): pass\nNode().add()"
        )
        self.assertEqual(
            methods["problems"],
            [dict(name="add", line=2), dict(name="move", line=None)],
        )
        self.assertEqual(calls["missing"], ["move"])
        self.assertEqual(calls["after"], 2)
        self.assertEqual(methods["target"], "file.py")

    def test_syntax_location(self):
        row = self.inspect(b"class Node:\n def ()")[0]
        self.assertEqual((row["target"], row["lines"]), ("file.py", [2]))

    def test_template_not_submission(self):
        row = self.inspect(b"class Node: pass", b"def !!")[0]
        self.assertEqual((row["target"], row["lines"]), ("起始模板", [1]))

    def test_context_does_not_leak(self):
        rules = [
            dict(op=op, arg="solve", rule=op, source="")
            for op in ("function", "manual")
        ]
        fn, manual = engine.inspect([("a.py", b"def solve(): pass")], rules)["items"]
        self.assertEqual(fn["lines"], [1])
        self.assertNotIn("target", manual)
        self.assertNotIn("lines", manual)
