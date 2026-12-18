import io
import unittest
import zipfile
from unittest.mock import patch
from app import app
import engine as e
import pymupdf
from docx import Document


def pack(data):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as z:
        for n, b in data.items():
            z.writestr(n, b)
    return stream.getvalue()


def run(text, b=b"", n="test.py", ref=None):
    return e.inspect([(n, b)], e.build(text), ref)["items"]


class Tests(unittest.TestCase):
    def test_allowlist(self):
        with patch.object(
            e,
            "infer",
            return_value=[
                dict(i=0, op="shell"),
                dict(i=0, op="filename", arg="a.py"),
                dict(i=4, op="pages"),
            ],
        ):
            self.assertEqual(e.build("自由发挥", True)[0]["op"], "manual")

    def test_ai_semantic(self):
        with patch.object(
            e, "infer", return_value=[dict(i=0, op="function", arg="solve")]
        ):
            self.assertEqual(
                e.build("请把算法写进名叫 solve 的顶层过程里", True)[0]["op"],
                "function",
            )

    def test_placeholder(self):
        self.assertEqual(run("文件名为 xxx.py")[0]["status"], e.R)

    def test_class(self):
        b = b"class T:\n def f(self): pass"
        self.assertEqual(run("实现 T 类中所有方法", b, ref=b)[0]["status"], e.F)
        self.assertEqual(
            run("实现 T 类中所有方法", b.replace(b"pass", b"return 1"), ref=b)[0][
                "status"
            ],
            e.P,
        )

    def test_scope(self):
        self.assertEqual(
            run("实现函数 solve", b"def x():\n def solve(): return 1")[0]["status"], e.F
        )

    def test_syntax(self):
        self.assertEqual(run("实现函数 solve", b"def solve(")[0]["status"], e.U)

    def test_broken(self):
        with self.assertRaises(Exception):
            run("提交单个 Python 文件", b"not a zip", "test.zip")

    def test_zip(self):
        text = "提交单个 Python 文件。若提交 ZIP 必须带 readme.txt 或 readme.md"
        self.assertEqual(run(text)[1]["status"], "不适用")
        self.assertEqual(run(text, pack({"x.py": ""}), "test.zip")[1]["status"], e.F)
        self.assertEqual(
            run(text, pack({"x.py": "", "README.md": "hi"}), "test.zip")[1]["status"],
            e.P,
        )

    def test_traversal(self):
        with self.assertRaises(ValueError):
            run("提交 PDF", pack({"../x": ""}), "a.zip")

    def test_alts(self):
        self.assertEqual(run("提交 PDF 或 DOCX", n="a.docx")[0]["status"], e.P)

    def test_pdf(self):
        with pymupdf.open() as doc:
            doc.new_page()
            doc.new_page()
            self.assertEqual(
                run("PDF 最多1页，大小不得超过 1 MB", doc.tobytes(), "a.pdf")[0][
                    "status"
                ],
                e.F,
            )

    def test_conflict(self):
        self.assertEqual(run("PDF最多2页。报告最多3页")[0]["status"], e.R)

    def test_optional(self):
        self.assertEqual(run("建议提交 PDF")[0]["status"], "建议")

    def test_word(self):
        f = io.BytesIO()
        d = Document()
        t = d.add_table(rows=1, cols=2)
        t.cell(0, 0).merge(t.cell(0, 1)).text = "概述（2-4字）\n这是正文"
        d.save(f)
        self.assertEqual(len(e.docparts("a.docx", f.getvalue())), 1)
        self.assertEqual(run("概述（2-4字）", f.getvalue(), "a.docx")[0]["status"], e.P)

    def test_html(self):
        self.assertEqual(
            run("至少3个页面", b"<html></html>", "a.html")[0]["status"], e.R
        )

    def test_privacy(self):
        with patch.object(e, "infer", return_value=[dict(i=0, op="manual")]) as mock:
            c = app.test_client()
            h = {"X-Local": "1"}
            rules = c.post(
                "/compile", json={"text": "说明方法", "ai": True}, headers=h
            ).get_json()
            r = c.post(
                "/inspect",
                data={
                    "rules": "[]",
                    "signature": rules["signature"],
                    "new": (io.BytesIO(b"private body"), "a.py"),
                },
                headers=h,
            )
            self.assertEqual(r.status_code, 400)
            mock.assert_called_once_with([["行1", "说明方法"]])

    def test_import_position(self):
        self.assertEqual(
            run("第三方库在开头引入", b"print(1)\nimport third")[0]["status"], e.R
        )

    def test_absent_template(self):
        self.assertEqual(run("实现 T 类中所有方法", b"class T: pass")[0]["status"], e.U)

    def test_brief_redaction(self):
        from audit import brief

        rules = e.build("实现函数 hidden_name。请注明学生身份信息")
        result = e.inspect(
            [("private_file.py", b"def hidden_name(): return 17")], rules
        )
        output = brief(result)
        self.assertIn("通过 1", output)
        for token in ("hidden_name", "private_file", "学生身份", "return 17"):
            self.assertNotIn(token, output)

    def test_brief_comparison(self):
        from audit import brief

        rules = e.build("实现函数 solve")
        old = e.inspect([("a.py", b"def solve(): pass")], rules)
        new = e.inspect([("a.py", b"def solve(): return 3")], rules)
        self.assertIn("新版通过 1 项", brief(new, old))
        self.assertIn(
            "新版通过 0 项", brief(e.inspect([("a.py", b"def solve(")], rules), old)
        )


if __name__ == "__main__":
    unittest.main()
