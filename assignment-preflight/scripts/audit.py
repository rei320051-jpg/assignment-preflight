"""Local assignment CLI. Never execute submitted code."""

import argparse
import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine
import selection


def brief(new, old=None):
    """Return only fixed labels and validated statistics for model-facing use."""
    import re
    from compiler_core import OPS

    def counts(rows):
        return "，".join(
            f"{s} {sum(x['status'] == s for x in rows)}"
            for s in [engine.P, engine.F, engine.R, engine.U, "建议", "不适用"]
        )

    rows = new["items"]
    output = [f"静态预检 · {new['sha256'][:12]} · {len(rows)} 项", counts(rows)]
    if old:
        changed = [
            OPS[x["op"]]
            for x, y in zip(old["items"], rows)
            if x["status"] == engine.F and y["status"] == engine.P
        ]
        output.append(
            f"旧版未通过 → 新版通过 {len(changed)} 项"
            + (" · " + "、".join(changed) if changed else "")
        )
    manual = []
    for i, x in enumerate(rows, 1):
        op = x["op"]
        if op == "manual":
            manual.append(str(i) + (f"({x['loc']})" if x.get("grouped") else ""))
            continue
        if op == "advice":
            continue
        evidence = x["evidence"]
        detail = ""
        if op in ("methods", "calls"):
            m = re.match(r"(?:类后同名调用 )?(\d+/\d+)", evidence)
            if m:
                detail = m[1]
        if op == "loop":
            m = re.search(r"循环所在行 (\[[0-9, ]+\])", evidence)
            if m:
                detail = "行 " + m[1]
        if op == "html_pages":
            m = re.match(r"\d+ 个 HTML 文件，要求至少 \d+ 页", evidence)
            if m:
                detail = m[0]
        if op == "words":
            m = re.search(
                r"表(\d+)行(\d+)块\d+ · 正文 \d+ 个非空白字符，其中汉字 (\d+)，要求 (\d+–\d+) 字",
                evidence,
            )
            if m:
                detail = f"表{m[1]}第{m[2]}行 · 汉字 {m[3]}，要求 {m[4]} 字"
        if op in ("html_tags", "web_stack") and evidence.startswith("静态痕迹 · "):
            detail = evidence.split(" · ", 1)[1]
        output.append(
            f"第{i}项 · {OPS[op]} · {x['status']}" + (" · " + detail if detail else "")
        )
    if manual:
        output.append("人工核对条款序号 " + "、".join(manual))
    output.append("未运行作业。详细原文与证据请在本机查看。")
    return "\n".join(output)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--provider",choices=("shanghai","yuanjing","ecnu"), default="ecnu")
    p.add_argument("--requirements", required=True, type=Path)
    p.add_argument("--pages", default="auto", help="auto / all / 4,5,6")
    p.add_argument("--template", type=Path)
    p.add_argument(
        "--ai",
        action="store_true",
        help="Only use with explicitly approved, sanitized TXT requirements",
    )
    p.add_argument("--previous", type=Path, action="append")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--brief", action="store_true")
    mode.add_argument("--json", action="store_true")
    mode.add_argument("--preview", action="store_true")
    p.add_argument("files", type=Path, nargs="*")
    args = p.parse_args()

    def read(f):
        if f.stat().st_size > 30 * 1024**2:
            raise ValueError("单文件上限 30 MiB")
        return f.read_bytes()

    if args.ai and args.requirements.suffix.lower() != ".txt":
        raise ValueError("AI 模式仅接收已核准的纯文本要求")
    message = ""
    if args.requirements.suffix.lower() in [".txt", ".md"]:
        text = engine.plain(read(args.requirements))
    else:
        result = selection.select(
            args.requirements.name, read(args.requirements), args.pages
        )
        message = result["message"]
        text = result["text"]
    if message and not args.json:
        print(message)
    if args.preview:
        print(text)
        return
    if not args.files:
        raise ValueError("请选择作业文件")
    rules = engine.build(text, args.ai, args.provider)
    ref = read(args.template) if args.template else None

    def run(files):
        if sum(f.stat().st_size for f in files) > 61 * 1024**2:
            raise ValueError("文件总量超限")
        return engine.inspect([(f.name, read(f)) for f in files], rules, ref)

    new = run(args.files)
    old = run(args.previous) if args.previous else None
    resolved = (
        [
            x["rule"]
            for x, y in zip(old["items"], new["items"])
            if x["status"] == engine.F and y["status"] == engine.P
        ]
        if old
        else []
    )
    if args.brief:
        print(brief(new, old))
        return
    if args.json:
        print(
            json.dumps(
                dict(new=new, old=old, resolved=resolved, selection=message),
                ensure_ascii=False,
            )
        )
        return
    rows = new["items"]
    print("检查结果 · " + new["sha256"][:12])
    print(
        "，".join(
            f"{s} {sum(x['status'] == s for x in rows)}"
            for s in [engine.P, engine.F, engine.R, engine.U, "建议", "不适用"]
        )
    )
    for x in rows:
        label = x["source"] if x["op"] in ("manual", "advice") else x["rule"]
        print(f"{x['status']} · {x['loc']} {label} · {x['evidence']}")
    if old:
        print("已解决", len(resolved), "项", "、".join(resolved))
    print("静态检查，未运行作业。")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf8")
    try:
        main()
    except Exception as error:
        print(
            str(error)
            if type(error) is ValueError
            else "文件不可读或解析失败，请检查输入与依赖。"
        )
        sys.exit(2)

