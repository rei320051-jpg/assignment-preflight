import ast
import io
import hashlib
import tokenize
import sys
import re
from pathlib import PurePosixPath as Path
from html.parser import HTMLParser
from check import P, F, R, U
from compiler_core import (
    docparts,
    archive,
    plain,
    preview as preview,
    OPS,
    lines,
    local,
    infer,
)

MB = 1024**2


def build(text, ai=False, provider="ecnu"):
    src = lines(text)
    suggestions = {}
    if ai:
        preds = infer(src) if provider=="ecnu" else infer(src,provider)
        if not isinstance(preds, list):
            raise ValueError("模型格式不正确")
        for p in preds[:180]:
            if not isinstance(p, dict):
                continue
            try:
                i = int(p["i"])
            except (ValueError, KeyError, TypeError):
                continue
            op = str(p.get("op"))
            arg = str(p.get("arg") or "").strip()[:100]
            if not 0 <= i < len(src) or op not in OPS:
                continue
            t = src[i][1]
            if op in (
                "class",
                "function",
                "section",
                "filename",
                "methods",
                "loop",
                "words",
            ) and (not arg or arg not in t):
                continue
            if op == "extension":
                arg = ",".join(a.strip().lower().lstrip(".") for a in arg.split(","))
                if any(
                    not re.fullmatch("[a-z0-9]{1,8}", a)
                    or not re.search(r"\b" + a + r"\b", t.lower(), re.ASCII)
                    for a in arg.split(",")
                ):
                    continue
            if op not in (
                "manual",
                "advice",
                "extension",
                "section",
                "function",
                "filename",
                "class",
                "methods",
                "loop",
                "words",
            ) and op not in {k for k, _ in local(t)}:
                continue
            if op == "filename" and (
                "xxx." in arg
                or "_start." in arg
                or " 或 " in t
                or not re.search("文件名|命名|必须包含|必须提交", t)
            ):
                continue
            if op == "extension" and (
                "readme" in t.lower() or "邮件" in t or ("或" in t and "," not in arg)
            ):
                continue
            if op == "methods" and "方法" not in t:
                continue
            if op == "loop" and not re.search("循环|反复", t):
                continue
            if op == "advice" and not re.search("建议|可以|可对|加分|可选", t):
                op = "manual"
            if op not in (
                "class",
                "function",
                "section",
                "filename",
                "methods",
                "loop",
                "words",
                "extension",
            ):
                arg = ""
            if (
                op in ("function", "class", "methods", "loop")
                and not arg.isidentifier()
            ):
                continue
            suggestions.setdefault(i, []).append((op, arg))
    rules = []
    for i, (loc, t) in enumerate(src):
        if re.match(r"^(def |pass$|class |[.]{3})", t):
            continue
        aiops = suggestions.get(i, [])
        ops = local(t)
        if not ops:
            if not aiops and (
                t.startswith(("Step ", "在前述成果"))
                or t in ("作业要求明细", "作业提交方法")
            ):
                continue
            ops = aiops or [("manual", "")]
        elif ops[0][0] in ("manual", "advice"):
            pass
        elif aiops and ops[0][0] == "words" and aiops[0][0] == "words":
            ops = aiops[:1]
        if re.search("建议|加分|可选", t):
            ops = [("advice", "")]
        if re.search("禁止|不允许|不需要|不得使用|无须|免交", t):
            ops = [("manual", "")]
        if re.search("如果|若|任选|或者|如需|二选一", t) and ops[0][0] not in (
            "zip_readme",
            "advice",
            "extension",
        ):
            ops = [("manual", "")]
        for op, arg in dict.fromkeys(ops):
            if op not in (
                "class",
                "function",
                "section",
                "filename",
                "methods",
                "loop",
                "words",
                "extension",
            ):
                arg = ""
            if op == "words" and not re.search(r"\d+\s*[-~至—]\s*\d+\s*字", t):
                op, arg = "manual", ""
            origin = "AI + 校验" if (op, arg) in aiops else "本地"
            if op in (
                "loop",
                "class",
                "syntax",
                "imports",
                "single_py",
                "filename",
                "methods",
                "calls",
                "function",
                "html_tags",
                "web_stack",
            ) and any(q["op"] == op and q["arg"] == arg for q in rules):
                continue
            rules.append(
                dict(
                    op=op,
                    arg=arg,
                    source=t,
                    loc=loc,
                    origin=origin,
                    rule=OPS[op] + (" · " + arg if arg else ""),
                )
            )
    if not rules or len(rules) > 120:
        raise ValueError("请选取具体要求段落，限 120 条")
    for op, pattern in [("pages", r"(\d+)\s*页"), ("size", r"(\d+(?:\.\d+)?)\s*MB")]:
        group = [r for r in rules if r["op"] == op]
        bounds = {m[1] for r in group for m in re.finditer(pattern, r["source"], re.I)}
        if len(bounds) > 1:
            for r in group:
                r.update(op="manual", rule="不同上限 · 请确认适用范围")
    summary = []
    groups = {}
    for row in rules:
        if row["op"] != "manual" or not re.fullmatch(r"幻灯片[0-9]+", row["loc"]):
            summary.append(row)
            continue
        key = row["loc"]
        if key not in groups:
            groups[key] = dict(row, rule=key + " · 待核对内容", grouped=True)
            summary.append(groups[key])
        else:
            groups[key]["source"] += "。" + row["source"]
            if row["origin"] != groups[key]["origin"]:
                groups[key]["origin"] = "合并核对"
    return summary


def unpack(files):
    result = {}
    packed = False
    budget = 0

    def put(n, b):
        nonlocal budget
        budget += len(b)
        if n in result or len(result) >= 350 or budget > 120 * MB:
            raise ValueError("重名或文件总量超限")
        result[n] = b

    for name, b in files:
        if len(b) > 30 * MB:
            raise ValueError("单文件超过 30 MiB")
        if name.lower().endswith(".zip"):
            packed = True
            with archive(b) as z:
                for info in z.infolist():
                    if not info.is_dir():
                        if info.filename.lower().endswith(".zip"):
                            raise ValueError("请展开嵌套 ZIP 后重试")
                        put(info.filename, z.read(info))
        else:
            put(Path(name).name, b)
    if not result:
        raise ValueError("没有可读文件")
    return result, packed


def parse(b):
    if len(b) > 2 * MB:
        raise ValueError("源码超过 2 MiB")
    return ast.parse(b.decode(tokenize.detect_encoding(io.BytesIO(b).readline)[0]))


def blank(n):
    b = n.body[int(ast.get_docstring(n) is not None) :]
    return all(
        isinstance(x, ast.Pass)
        or isinstance(x, ast.Expr)
        and isinstance(x.value, ast.Constant)
        and x.value.value is Ellipsis
        or isinstance(x, ast.Raise)
        and isinstance(x.exc, ast.Name)
        and x.exc.id == "NotImplementedError"
        for x in b
    )


class Tags(HTMLParser):
    def __init__(self):
        super().__init__()
        self.tags = set()
        self.words = False
        self.skip = False

    def handle_starttag(self, tag, attrs):
        self.tags.add(tag)
        if tag in ("style", "script"):
            self.skip = True

    def handle_endtag(self, tag):
        if tag in ("style", "script"):
            self.skip = False

    def handle_data(self, data):
        if data.strip() and not self.skip:
            self.words = True


def code_lines(data):
    """Split on Python physical newlines only, preserving tabs and form feeds."""
    if len(data) > 2 * MB:
        return []
    try:
        enc = tokenize.detect_encoding(io.BytesIO(data).readline)[0]
        return data.decode(enc).replace("\r\n", "\n").replace("\r", "\n").split("\n")
    except (ValueError, LookupError, SyntaxError, UnicodeError):
        return []


def excerpt(lines, name, line, label, kind):
    if not line or not 1 <= line <= len(lines):
        return None
    start = max(1, line - 2)
    return dict(
        file=name,
        line=line,
        label=label,
        kind=kind,
        start=start,
        code=[
            t if len(t) <= 480 else t[:480] + "…（已截断）"
            for t in lines[start - 1 : line + 4]
        ],
    )


def inspect(files, rules, template=None, *, with_code=False):
    parts, packed = unpack(files)
    names = list(parts)

    def ext(*suffix):
        return [n for n in names if Path(n).suffix.lower() in suffix]

    py = ext(".py")
    docs = ext(".docx", ".pdf", ".md", ".txt", ".pptx")
    cache = {}

    def parsed(k, fn):
        if k not in cache:
            cache[k] = fn()
        return cache[k]

    budget = 180

    def point(line, label, kind="相关代码", *, ref=False):
        nonlocal budget
        if not with_code or not line:
            return
        if budget <= 0 or len(context.get("snippets", [])) >= 40:
            context["truncated"] = True
            return
        name = "起始模板" if ref else py[0]
        lines = parsed(
            ("source", ref), lambda: code_lines(template if ref else parts[name])
        )
        clip = excerpt(lines, name, line, label[:100], kind)
        if clip:
            context.setdefault("snippets", []).append(clip)
            budget -= 1

    def definition(f):
        body = f.body[int(ast.get_docstring(f) is not None) :]
        if blank(f):
            point(
                (body[0] if body else f.body[0]).lineno,
                f.name,
                "占位语句" if body else "仅有说明",
            )
        else:
            point(f.lineno, f.name, "定义位置")

    def test(rule):
        op, arg, t = rule["op"], rule["arg"], rule["source"]
        if op == "manual" and rule["rule"].startswith("不同上限"):
            return R, rule["rule"]
        if op == "manual":
            return R, "请手动验证运行效果" if "运行" in t else "请对照原文确认"
        if op == "advice":
            return "建议", "可选，不计入必交项"
        if op == "single_py":
            if packed and any(r["op"] == "zip_readme" for r in rules):
                return (P if py else F), f"ZIP 分支 · {len(py)} 份 Python 源文件"
            return (
                P if len(py) == len(names) == 1 and not packed else F
            ), f"{'ZIP 内' if packed else '已选'} {len(names)} 份文件，{len(py)} 份 .py"
        if op == "zip_readme":
            if not packed:
                return "不适用", "未提交 ZIP，说明文件条件不触发"
            hits = [
                x for x in names if Path(x).name.lower() in ("readme.md", "readme.txt")
            ]
            return (
                (P, hits[0]) if hits else (F, "ZIP 目录未找到 readme.txt 或 readme.md")
            )
        if op == "extension":
            found = ext(*["." + s for s in arg.split(",")])
            return (P, found[0]) if found else (F, "未找到对应类型")
        if op == "filename":
            return (P, arg) if arg in names else (F, "未在根目录找到 " + arg)
        if op == "size":
            context["target"] = max(files, key=lambda x: len(x[1]))[0]
            cap = float(re.search(r"(\d+(?:\.\d+)?)\s*MB", t, re.I)[1])
            return (
                P if max(map(lambda x: len(x[1]), files)) <= cap * 1000000 else F
            ), f"最大文件 {max(len(x[1]) for x in files)} 字节，上限 {cap:g} MB"
        if op == "pages":
            pdf = ext(".pdf")
            if not pdf:
                return U, "未提供 PDF，无法核对页数"
            cap = int(re.search(r"(\d+)\s*页", t)[1])
            pages = [(n, len(parsed(n, lambda: docparts(n, parts[n])))) for n in pdf]
            context["over"] = [f"{n} 多 {c - cap} 页" for n, c in pages if c > cap]
            return (P if all(c <= cap for _, c in pages) else F), "，".join(
                f"{n} {c} 页" for n, c in pages
            )
        if op in ("words", "section"):
            for n in docs:
                blocks = parsed(n, lambda: docparts(n, parts[n]))
                for j, (loc, v) in enumerate(blocks):
                    if not v.startswith(arg):
                        continue
                    context["target"] = f"{n} · {loc}"
                    if op == "section":
                        return P, f"{n} · {loc} 找到标题文字 {arg}"
                    lo, hi = map(
                        int, re.search(r"(\d+)\s*[-~至—]\s*(\d+)\s*字", t).groups()
                    )
                    body = re.sub(
                        r"^\s*\([^)]{0,120}\d+\s*字[^)]*\)", "", v[len(arg) :]
                    ).strip()
                    if not body or not loc.startswith("表"):
                        return R, loc + " 章节结束位置不明确"
                    count = len(re.sub(r"\s", "", body))
                    han = len(re.findall("[一-鿿]", body))
                    return (
                        (P if lo <= han <= count <= hi else R),
                        (
                            "可能超过上限 · "
                            if han > hi
                            else "可能低于下限 · "
                            if count < lo
                            else ""
                        )
                        + f"{loc} · 正文 {count} 个非空白字符，其中汉字 {han}，要求 {lo}–{hi} 字。按表格单元格估算，请核对口径",
                    )
            return R, "未定位标题，无法排除图片或特殊版式"
        if op.startswith("html_") or op == "web_stack":
            pages = ext(".html", ".htm")
            if not pages:
                return U, "未提供 HTML 源文件"
            if op == "html_pages":
                cap = int(re.search(r"(\d+)\s*个?页面", t)[1])
                return (
                    P if len(pages) >= cap else R
                ), f"{len(pages)} 个 HTML 文件，要求至少 {cap} 页，未计动态路由"
            tags = {}
            words = False
            for n in pages:
                if len(parts[n]) > 3 * MB:
                    raise ValueError()
                parser = Tags()
                parser.feed(plain(parts[n]))
                for x in parser.tags:
                    tags.setdefault(x, n)
                words |= parser.words
            if op == "web_stack":
                flags = {
                    "HTML": pages,
                    "CSS": ext(".css") or "style" in tags,
                    "JS": ext(".js") or "script" in tags,
                }
            else:
                flags = {
                    "图": "img" in tags,
                    "表格": "table" in tags,
                    "文字": words,
                    "链接": "a" in tags,
                }
            context["missing"] = [k for k, v in flags.items() if not v]
            return (P if all(flags.values()) else R), "静态痕迹 · " + " / ".join(
                k + (" 已见" if v else " 未见") for k, v in flags.items()
            )
        if op == "calls" and not any(x["op"] == "methods" for x in rules):
            return R, "需要带类方法清单的模板"
        if len(py) != 1:
            return U, "需要唯一的 .py 主文件"
        n = py[0]
        context["target"] = n
        tree = parsed(n, lambda: parse(parts[n]))
        if op == "syntax":
            compile(tree, n, "exec")
            return P, n + " · 编译成功，未执行代码"
        if op == "imports":
            first = next(
                (
                    x.lineno
                    for x in tree.body[int(ast.get_docstring(tree) is not None) :]
                    if not isinstance(x, (ast.Import, ast.ImportFrom))
                ),
                float("inf"),
            )
            imports = [
                (x.lineno, a.name.split(".")[0])
                for x in ast.walk(tree)
                if isinstance(x, (ast.Import, ast.ImportFrom))
                for a in (
                    x.names
                    if isinstance(x, ast.Import)
                    else [ast.alias(name=x.module or "")]
                )
            ]
            third = [
                (line_num, v)
                for line_num, v in imports
                if v not in sys.stdlib_module_names
            ]
            for line_num, v in sorted(third, key=lambda entry: entry[0] < first):
                point(line_num, v, "核对导入位置" if line_num >= first else "导入位置")
            return (R if any(line_num >= first for line_num, v in third) else P), (
                "非标准库候选 " + ", ".join(f"{v} L{line_num}" for line_num, v in third)
                if third
                else "未见非标准库静态导入"
            ) + "，未检查动态导入"
        if op == "function":
            defs = [
                x for x in tree.body if isinstance(x, ast.FunctionDef) and x.name == arg
            ]
            context["lines"] = [x.lineno for x in defs]
            for f in defs:
                definition(f)
            if len(defs) != 1:
                return (F if not defs else R), "同名顶层函数 " + str(len(defs))
            empty = blank(defs[0])
            detail = "只有占位或说明" if empty else "含非占位语句，未验证运行结果"
            return (F if empty else P), f"{n}:{defs[0].lineno} · {detail}"
        if op == "calls":
            arg = next((r["arg"] for r in rules if r["op"] == "methods"), "")
        classes = [
            x for x in tree.body if isinstance(x, ast.ClassDef) and x.name == arg
        ]
        context["lines"] = [x.lineno for x in classes]
        if not arg:
            return R, "请指定测试对象"
        if len(classes) != 1:
            return (
                F if not classes and op not in ("calls", "loop") else R
            ), f"{arg} 顶层定义数 {len(classes)}"
        c = classes[0]
        if op == "class":
            point(c.lineno, arg, "类定义")
            return P, f"{n}:{c.lineno}"
        if op == "loop":
            loops = [
                x.lineno for x in ast.walk(c) if isinstance(x, (ast.While, ast.For))
            ]
            for line in sorted(loops):
                point(line, arg, "循环入口")
            return (P if loops else R), f"{n} · 循环所在行 {loops}，退出行为需实测"
        if not template:
            return U, "请补充老师的 Python 起始模板，才能确定待实现方法"
        try:
            ref = parsed(("template",), lambda: parse(template))
        except SyntaxError as e:
            point(e.lineno, "语法错误", "解析器报错位置", ref=True)
            context.update(target="起始模板", lines=[e.lineno] if e.lineno else [])
            return U, f"起始模板语法错误 L{e.lineno}"
        except Exception:
            context.update(target="起始模板", lines=[])
            return U, "无法解析起始模板，请核对编码和大小"
        required = [
            f.name
            for x in ref.body
            if isinstance(x, ast.ClassDef) and x.name == arg
            for f in x.body
            if isinstance(f, ast.FunctionDef) and blank(f)
        ]
        if not required:
            return U, "模板中未找到同名类的占位方法"
        if op == "methods":
            duplicates = [
                x.name
                for x in c.body
                if isinstance(x, ast.FunctionDef) and x.name in required
            ]
            if len(set(duplicates)) != len(duplicates):
                for f in c.body:
                    if isinstance(f, ast.FunctionDef) and duplicates.count(f.name) > 1:
                        point(f.lineno, f.name, "同名定义")
                return R, "存在重复方法，请核对实际生效的定义"
            defs = {x.name: x for x in c.body if isinstance(x, ast.FunctionDef)}
            bad = [k for k in required if k not in defs or blank(defs[k])]
            if with_code:
                original = {
                    f.name: f
                    for cls in ref.body
                    if isinstance(cls, ast.ClassDef) and cls.name == arg
                    for f in cls.body
                    if isinstance(f, ast.FunctionDef) and blank(f)
                }
                for k in bad or required:
                    if k in defs:
                        definition(defs[k])
                    else:
                        point(
                            original[k].lineno, k, "作业缺失，仅展示模板定义", ref=True
                        )
            context["problems"] = [
                dict(name=k, line=defs[k].lineno if k in defs else None) for k in bad
            ]
            return (
                F if bad else P
            ), f"{len(required) - len(bad)}/{len(required)} 个非占位 · " + "，".join(
                k
                + (
                    " 缺失"
                    if k not in defs
                    else f" L{defs[k].lineno}" + (" 占位" if k in bad else "")
                )
                for k in required
            )
        if op == "calls":
            found = {}
            for x in tree.body:
                if x.lineno <= c.end_lineno or isinstance(
                    x, (ast.ClassDef, ast.FunctionDef)
                ):
                    continue
                for y in ast.walk(x):
                    if (
                        isinstance(y, ast.Call)
                        and isinstance(y.func, ast.Attribute)
                        and y.func.attr in required
                    ):
                        found.setdefault(y.func.attr, y.lineno)
            for method, line in found.items():
                point(line, method, "同名调用")
            context.update(
                missing=[k for k in required if k not in found], after=c.end_lineno
            )
            return (
                P if len(found) == len(required) else R
            ), f"类后同名调用 {len(found)}/{len(required)} · " + ", ".join(
                f"{k} L{v}" for k, v in found.items()
            ) + "。未验证断言或运行结果"
        return U, "不支持的条件"

    items = []
    for rule in rules:
        context = {}
        try:
            state, ev = test(rule)
        except SyntaxError as e:
            if len(py) == 1 and context.get("target") == py[0]:
                point(e.lineno, "语法错误", "解析器报错位置")
            context["lines"] = [e.lineno] if e.lineno else []
            state, ev = U, f"语法错误 L{e.lineno} · {e.msg}"
        except Exception:
            state, ev = U, "无法解析目标文件或条件，需人工检查"
        items.append(dict(rule, status=state, evidence=ev, **context))
    return {
        "items": items,
        "sha256": hashlib.sha256(files[0][1]).hexdigest()
        if len(files) == 1
        else hashlib.sha256(
            b"".join(n.encode() + hashlib.sha256(b).digest() for n, b in files)
        ).hexdigest(),
        "files": len(names),
    }

