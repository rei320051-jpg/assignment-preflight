// Keep the local preview separate from the editable requirements.
let originalDocument = null;
function rememberDocument(name, preview) {
  const pages = new Map();
  const text = preview.pages.length
    ? preview.pages.map((p) => p.text).join("\n")
    : preview.text;
  for (const match of text.matchAll(
    /^【([^\n】]+)】\n([\s\S]*?)(?=^【[^\n】]+】\n|(?![\s\S]))/gm,
  )) {
    pages.set(match[1], match[2].trim());
  }
  originalDocument = { name, pages };
}

function requirement(ref, x) {
  if (!x.source) {
    el("small", "内置 ZIP 检查规则 · " + x.rule, ref);
    return;
  }
  const page = originalDocument?.pages.get(x.loc);
  const clean = (s) => s.normalize("NFKC").replace(/\s/g, "");
  const matched = page && clean(page).includes(clean(x.source));
  const title = matched
    ? "课件原文 · " + originalDocument.name + " · " + x.loc
    : originalDocument
      ? "本次检查要求（未匹配原文）"
      : "粘贴的要求 · " + x.loc;
  const section = el("div", "", ref);
  section.className = "requirement";
  el("div", title, section).className = "caption";
  el("blockquote", x.source, section);
  if (page) {
    const more = el("details", "", section);
    el("summary", "查看" + x.loc + "完整提取文字", more);
    more.ontoggle = () => {
      if (more.open && !more.querySelector("small")) el("small", page, more);
    };
    if (!matched) more.open = true;
  }
}

function evidencePanel(article, controls, x, rows, act) {
  // Runtime checks can share a static location only for the same requirement.
  const related =
    x.op === "manual" &&
    rows.find(
      (y) =>
        y.loc === x.loc &&
        y.source === x.source &&
        ["loop", "calls"].includes(y.op) &&
        y.snippets?.length,
    );
  const clips = x.snippets || related?.snippets || [];
  if (!x.source && !act && !clips.length) return;
  const ref = el("details", "", controls);
  ref.className = "proof";
  const summary = el(
    "summary",
    [x.loc, x.origin, clips.length ? "定位代码与要求" : "查看依据"]
      .filter(Boolean)
      .join(" · "),
    ref,
  );
  const body = el("div", "", ref);
  body.className = "proof-body";
  let active = 0,
    rendered = false;
  const choices = [...article.querySelectorAll(".methods button")];
  const options = [];
  function select(index) {
    active = index;
    const clip = clips[index];
    if (!clip) return;
    if (x.problems?.[index]) {
      const item = x.problems[index];
      article.querySelector(".tip div").textContent = item.line
        ? "第 " +
          item.line +
          " 行定义了 " +
          item.name +
          "。补全第 " +
          clip.line +
          " 行的函数体，保留方法名和参数，再验证返回值和对象状态。"
        : "作业中缺少 " +
          item.name +
          "。参照下方模板在 " +
          x.arg +
          " 类中补上同名方法，保留参数并实现逻辑。";
    }
    for (const b of [...choices, ...options])
      b.setAttribute("aria-pressed", String(+b.dataset.idx === active));
    const panel = body.querySelector(".snippet");
    panel.replaceChildren();
    panel.dataset.tone =
      clip.file === "起始模板"
        ? "ref"
        : x.status === "未通过" || clip.kind === "解析器报错位置"
          ? "error"
          : "ref";
    el(
      "div",
      clip.file +
        " · 第 " +
        clip.line +
        " 行 · " +
        clip.label +
        " · " +
        clip.kind,
      panel,
    ).className = "code-caption";
    const pre = el("pre", "", panel);
    pre.tabIndex = 0;
    clip.code.forEach((t, i) => {
      const line = clip.start + i;
      const row = el("span", "", pre);
      row.className = "code-line";
      if (line === clip.line) {
        row.classList.add("hit");
        row.setAttribute("aria-current", "true");
      }
      el("span", line, row).className = "gutter";
      el("code", t, row);
    });
  }
  function render() {
    if (rendered) return;
    rendered = true;
    requirement(body, x);
    if (clips.length) {
      if (related)
        el("small", "以下是同一要求的静态线索，运行结果仍需自行确认。", body);
      if (clips.length > 1 && !choices.length) {
        const nav = el("div", "", body);
        nav.className = "locations";
        clips.forEach((c, i) => {
          const b = button(nav, c.label + " · " + c.line, () => select(i), "");
          b.dataset.idx = i;
          options.push(b);
        });
      }
      el("div", "", body).className = "snippet";
      select(active);
    } else if (
      ["methods", "calls", "function", "class", "loop", "filename"].includes(
        x.op,
      ) &&
      x.status !== "通过"
    ) {
      el(
        "small",
        "未找到可直接标注的作业行，请对照要求核对文件或缺失的定义。",
        body,
      );
    }
    if (x.truncated) el("small", "仅展示部分位置，请结合检测记录核对。", body);
    if (act) el("small", "检测记录　" + x.evidence, body);
  }
  ref.ontoggle = () => {
    if (ref.open) render();
  };
  function open(i) {
    ref.open = true;
    render();
    select(i);
    ref.scrollIntoView({ block: "nearest" });
  }
  choices.forEach((b, i) => {
    b.dataset.idx = i;
    b.onclick = () => open(i);
  });
  article.classList.add("inspectable");
  article.addEventListener("click", (e) => {
    if (
      e.target.closest("button,details,label,input") ||
      window.getSelection()?.toString()
    )
      return;
    if (ref.open) ref.open = false;
    else open(active);
  });
  summary.addEventListener("click", () => {
    if (!ref.open) {
      render();
      requestAnimationFrame(() => ref.scrollIntoView({ block: "nearest" }));
    }
  });
}
