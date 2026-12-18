import unittest
import app
import selection
import engine


class PageTests(unittest.TestCase):
    def setUp(self):
        self.parts = [
            ("第1页", "课堂示例"),
            ("第2页", "任务要求\n请实现两个函数"),
            ("第3页", "• 写说明"),
            ("第4页", ""),
        ]

    def test_choose(self):
        out = selection.choose(self.parts)
        self.assertEqual(out["chosen"], [2, 3])
        self.assertIn("第 4 页无文字", out["message"])

    def test_all(self):
        self.assertEqual(selection.choose(self.parts, "all")["chosen"], [1, 2, 3])

    def test_manual(self):
        self.assertEqual(selection.choose(self.parts, "3,1,3")["chosen"], [1, 3])
        for mode in ["4", "0", "1-3", "88"]:
            with self.assertRaises(ValueError):
                selection.choose(self.parts, mode)

    def test_no_signal(self):
        self.assertEqual(
            selection.choose([("第1页", "标题"), ("第2页", "说明")])["chosen"], [1, 2]
        )

    def test_images(self):
        with self.assertRaises(ValueError):
            selection.choose([("第1页", "")])

    def test_stage(self):
        result = selection.choose(
            [("幻灯片1", "中期报告的提交要求"), ("幻灯片2", "评分标准")]
        )
        self.assertIn("区分阶段", result["message"])

    def test_masks(self):
        result = selection.choose([("第1页", "提交方式 test@example.org 123456789")])
        self.assertNotIn("example", str(result))
        self.assertNotIn("123456789", str(result))

    def test_group(self):
        rules = engine.build("【幻灯片6】\n独立设计。注意排版。至少3个页面")
        self.assertEqual(len(rules), 2)
        self.assertIn("注意排版", rules[0]["source"])
        self.assertEqual(rules[1]["op"], "html_pages")

    def test_api(self):
        r = app.app.test_client().post("/preview")
        self.assertEqual(r.status_code, 403)
