"""Transparent local selection. Never send the entire deck to a provider."""

import re
from pathlib import PurePath
from compiler_core import docparts, preview


def classify(t):
    flat = re.sub(r"\s+", "", t)
    hints = []
    for reason, pattern in [
        (
            "任务说明",
            r"独立完成作业|作业要求|完成下[列面].{0,8}作业|实验要求|任务要求|一、要求|具体要求|编程任务|实现.{1,30}类中|测试数据集|提交内容|任务描述|作业内容|作业说明",
        ),
        (
            "提交条件",
            r"提交方式|提交要求|提交方法|截止时间|提交截止|邮件附件|文件命名|命名规则|打包为|须提交|请提交|提交格式|提交时间|提交材料|上交方式",
        ),
        ("评分标准", r"评分标准|评分细则|考核标准|评分依据|加分项"),
        (
            "约束",
            r"不得超过|不超过\d|至少\d+个?页面|必须包含|请实现|需包含|不得使用|禁止使用|必须实现|[0-9]+[-~至—][0-9]+字",
        ),
        (
            "英文要求",
            r"submissionrequirements|deliverables|gradingrubric|submissiondeadline|assignmentrequirements|yoursubmissionmust",
        ),
    ]:
        if re.search(pattern, flat, re.I):
            hints.append(reason)
    if len(re.findall(r"def\s+\w+\s*\([^)]*\)\s*:\s*(?:pass|\.\.\.)", t)) >= 2:
        hints.append("待实现方法")
    return hints


def select(name, data, mode="auto"):
    ext = PurePath(name).suffix.lower()
    if ext not in (".pdf", ".pptx"):
        if mode not in ("all", "auto"):
            raise ValueError("指定页码只适用于 PDF 与 PPTX")
        return dict(text=preview(name, data), pages=[], chosen=[], message="")
    return choose(docparts(name, data), mode)


def choose(parts, mode="auto"):
    pages = []
    empty = []
    stage = []
    for num, (loc, t) in enumerate(parts, 1):
        t = re.sub(r"[\w.+-]+@[\w.-]+", "[邮箱]", t)
        t = re.sub(r"\d{8,}", "[长号码]", t).strip()
        if not t:
            empty.append(num)
            continue
        hints = classify(t)
        if hints and re.search(r"中期(?:报告|检查|答辩).{0,8}(?:要求|提交)", t[:80]):
            stage.append(num)
        pages.append(dict(num=num, reasons=hints, text=f"【{loc}】\n{t}"))
    if not pages:
        raise ValueError("没有可提取文字，请粘贴要求。扫描件暂不支持 OCR")
    available = [p["num"] for p in pages]
    picked = [p["num"] for p in pages if p["reasons"]]
    warnings = []
    if mode == "auto":
        if not picked:
            picked = available
            warnings.append("未找到强信号，已保留全部文字")
        elif not any(
            "任务说明" in p["reasons"]
            or "提交条件" in p["reasons"]
            or "英文要求" in p["reasons"]
            for p in pages
        ):
            picked = available
            warnings.append("仅识别到零散条件，已保留全部文字")
        else:
            for p in pages:
                if not p["reasons"]:
                    continue
                for q in pages:
                    if (
                        q["num"] == p["num"] + 1
                        and not q["reasons"]
                        and re.search(
                            r"^(?:续|[•●]|[2-9][、.])",
                            q["text"].split("\n", 1)[1].lstrip(),
                        )
                    ):
                        picked.append(q["num"])
                        q["reasons"].append("可能续页")
            picked = sorted(set(picked))
    elif mode == "all":
        picked = available
    else:
        if not re.fullmatch(r"\d+(?:,\d+)*", mode):
            raise ValueError("页码示例 4,5,6")
        picked = sorted(set(int(x) for x in mode.split(",")))
        if not set(picked) <= set(available):
            raise ValueError("所选页不存在或没有可提取文字")

    def nums(xs):
        return "、".join(map(str, xs))

    if empty:
        warnings.append(f"第 {nums(empty)} 页无文字，请核对图片")
    if set(stage) & set(picked):
        warnings.append(
            "第 " + nums(sorted(set(stage) & set(picked))) + " 页含中期要求，请区分阶段"
        )
    message = f"共 {len(parts)} 页，{'推荐' if mode == 'auto' else '选择'}第 {nums(picked)} 页"
    if len(picked) < len(available):
        warnings.append("未选页可能仍有要求")
    return dict(
        pages=pages,
        chosen=picked,
        text="\n".join(p["text"] for p in pages if p["num"] in picked),
        message="。".join([message] + warnings),
    )
