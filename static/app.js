const $ = (q) => document.querySelector(q),
  form = $("form"),
  box = $("#results"),
  msg = $("#msg"),
  text = $("#text"),
  ai = $("#ai"),
  rules = $("#rules");
let version = 0,
  compiled = null,
  reading = false;
function el(tag, t, p = box) {
  const n = document.createElement(tag);
  n.textContent = t;
  p.append(n);
  return n;
}
function reset(all = false) {
  version++;
  update();
  box.hidden = true;
  box.replaceChildren();
  msg.textContent = "";
  if (all) {
    compiled = null;
    rules.hidden = true;
    rules.open = false;
    rules.querySelector("div").replaceChildren();
  }
}
async function post(endpoint, body, json = false) {
  const r = await fetch(endpoint, {
    method: "POST",
    headers: {
      "X-Local": "1",
      ...(json ? { "Content-Type": "application/json" } : {}),
    },
    body: json ? JSON.stringify(body) : body,
  });
  if (r.status === 413) throw Error("文件总量超过限制");
  const result = await r.json();
  if (!r.ok) throw Error(result.error || "请求失败");
  return result;
}
const provider = $("#provider"),
  providerName = () => provider.selectedOptions[0].textContent;
const requested = new URLSearchParams(location.search).get("provider");
if (["shanghai", "yuanjing", "ecnu"].includes(requested)) {
  provider.value = requested;
  provider.selectedOptions[0].defaultSelected = true;
  $("#extras").open = true;
}
async function compile(id) {
  if (!text.value.trim()) throw Error("请先填入要求");
  if (compiled) return compiled;
  notice(
    ai.checked
      ? "正在用 " + providerName() + " 提取要求…"
      : "正在提取本地规则…",
  );
  const data = await post(
    "/compile",
    { text: text.value, ai: ai.checked, provider: provider.value },
    true,
  );
  if (id !== version) throw Error("内容已更改");
  compiled = data;
  rules.hidden = false;
  rules.querySelector("summary").textContent =
    (ai.checked ? providerName() + " 已响应 · " : "") +
    "查看 " +
    data.rules.length +
    " 条检查规则及来源";
  const list = rules.querySelector("div");
  list.replaceChildren();
  for (const x of data.rules) {
    const item = el("div", x.rule, list);
    el("small", x.origin + " · " + x.loc + "　" + x.source, item);
  }
  return data;
}
function pick(data) {
  const parts = data?.pages || [],
    pages = $("#pages");
  pages.replaceChildren();
  $("#picker").hidden = parts.length < 2;
  if (parts.length < 2) return;
  let selected = new Set(data.chosen);
  function refresh() {
    ai.checked = false;
    reset(true);
    const chosen = parts.filter((p) => selected.has(p.num));
    text.value = chosen.map((p) => p.text).join("\n");
    for (const b of pages.children)
      b.setAttribute(
        "aria-pressed",
        b.dataset.num
          ? selected.has(+b.dataset.num)
          : b.textContent === "全部"
            ? selected.size === parts.length
            : chosen.length === data.chosen.length &&
              data.chosen.every((n) => selected.has(n)),
      );
    $("#hint").textContent =
      "当前选择第 " +
      chosen.map((p) => p.num).join("、") +
      " 页。请核对上方文字。";
  }
  function change(fn) {
    if (
      text.value !==
        parts
          .filter((p) => selected.has(p.num))
          .map((p) => p.text)
          .join("\n") &&
      !confirm("切换页码会替换已编辑的文字，继续吗？")
    )
      return;
    fn();
    refresh();
  }
  for (const label of ["推荐", "全部"]) {
    const b = el("button", label, pages);
    b.type = "button";
    b.onclick = () =>
      change(() => {
        selected = new Set(
          label === "推荐" ? data.chosen : parts.map((p) => p.num),
        );
      });
  }
  for (const part of parts) {
    const b = el("button", part.num, pages);
    b.type = "button";
    b.dataset.num = part.num;
    b.title =
      (part.reasons.join("、") || "未检测到明确要求") +
      " · " +
      part.text.slice(0, 110);
    b.onclick = () =>
      change(() => {
        if (selected.has(part.num)) {
          if (selected.size > 1) selected.delete(part.num);
        } else selected.add(part.num);
      });
  }
  refresh();
}

const icons = {
  play: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M10 8v8l6-4z",
  help: "M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M9 9a3 3 0 1 1 4 3q-1 0-1 2m0 3v.2",
  paste: "M8 5H5v16h14V5h-3M8 3h8v5H8zM9 12h6m-6 4h4",
  arrow: "M3 12h18m-7-7 7 7-7 7",
  down: "M6 9l6 6 6-6",
  tune: "M3 7h4m5 0h9M3 17h9m5 0h4M12 7a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0M17 17a2.5 2.5 0 1 1-5 0 2.5 2.5 0 1 1 5 0",
  shield: "M12 2l9 4v5q0 7-9 11-9-4-9-11V6zM8 12l3 3 5-6",
  reset: "M3 5v6h6M3 11a9 9 0 1 1 2 7",
};
for (const i of document.querySelectorAll("i"))
  i.innerHTML =
    '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="' +
    icons[i.dataset.icon] +
    '"/></svg>';
const input = form.elements.new,
  source = $("#source"),
  editor = $("#editor"),
  files = $("#files");
function button(parent, label, fn, cls = "link") {
  const b = el("button", label, parent);
  b.type = "button";
  b.className = cls;
  b.onclick = fn;
  return b;
}
function zipOnly() {
  return (
    !text.value.trim() &&
    editor.hidden &&
    input.files.length === 1 &&
    /\.zip$/i.test(input.files[0].name)
  );
}
const removeExtra = {};
for (const name of ["old", "template"]) {
  const field = form.elements[name];
  const parent = field.parentElement;
  const wrapper = document.createElement("div");
  parent.replaceWith(wrapper);
  wrapper.append(parent);
  removeExtra[name] = button(
    wrapper,
    name === "old" ? "移除旧版" : "移除模板",
    () => {
      field.value = "";
      reset();
    },
  );
  removeExtra[name].hidden = true;
}
function updateOptions() {
  const active = [];
  for (const name of ["template", "old"]) {
    removeExtra[name].hidden = !form.elements[name].files.length;
    if (!removeExtra[name].hidden)
      active.push(name === "old" ? "对比旧版" : "起始模板");
  }
  if (ai.checked) active.push(providerName());
  $("#extras summary small").textContent = active.length
    ? "已选 " + active.join("、")
    : "起始模板、对比旧版、AI 提取";
}
function update() {
  updateOptions();
  $("#clear").hidden = form.hidden
    ? false
    : editor.hidden &&
      !input.files.length &&
      !ai.checked &&
      !form.elements.old.files.length &&
      !form.elements.template.files.length;
  $("#privacy").textContent = zipOnly()
    ? "将使用内置 Python ZIP 六项规则"
    : ai.checked
      ? "要求文字发给 " + providerName() + "，作业留在本机"
      : "仅在本机检查，文件不上传";
}
function edit(name) {
  originalDocument = null;
  editor.hidden = !name;
  $("#upload").hidden = $("#paste").hidden = !!name;
  const title = $("#sourceName");
  title.replaceChildren();
  if (name) {
    el("b", name, title);
    button(title, "重新选择", () => {
      if (!text.value || confirm("清空当前要求并重新选择？")) {
        edit("");
        reset(true);
      }
    });
  }
  text.value = "";
  ai.checked = false;
  pick(null);
  $("#hint").textContent = "";
  source.value = "";
  $("#picker").open = false;
  update();
}
$("#paste").onclick = () => {
  edit("粘贴文字");
  reset(true);
  text.focus();
};
$("#upload").onclick = () => source.click();
$("#homework").onclick = () => input.click();
function busy(on) {
  reading = on;
  msg.classList.toggle("busy", on);
  for (const b of document.querySelectorAll(
    "form button, form select, form input, form textarea,#demo",
  ))
    b.disabled = on;
}
function notice(t) {
  msg.textContent = t;
  msg.scrollIntoView({ block: "nearest" });
}
async function preview(list) {
  if (list.length !== 1) return notice("请一次选择一份要求文档");
  if (text.value && !confirm("用新文件替换当前要求？")) return;
  const f = list[0],
    body = new FormData();
  body.append("source", f);
  busy(true);
  reset(true);
  const id = version;
  notice("正在本机提取文字…");
  try {
    const d = await post("/preview", body);
    if (id !== version) return;
    edit(f.name);
    rememberDocument(f.name, d);
    text.value = d.text;
    busy(false);
    pick(d);
    $("#hint").textContent =
      (d.message || "请核对文字") + "。图片和扫描件可能漏读。";
    msg.textContent = "";
  } catch (e) {
    if (id === version) notice(e.message);
  } finally {
    if (id === version) busy(false);
  }
}
source.onchange = () => {
  if (source.files.length) preview([...source.files]);
};
function setFiles(list) {
  const dt = new DataTransfer();
  for (const f of list) dt.items.add(f);
  input.files = dt.files;
  showFiles();
}
function showFiles() {
  reset();
  files.replaceChildren();
  files.hidden = !input.files.length;
  $("#homework").hidden = !files.hidden;
  if (files.hidden) return;
  const bar = el("div", "", files);
  bar.className = "line";
  el("b", "已选择 " + input.files.length + " 个文件", bar);
  button(bar, "重新选择", () => input.click());
  Array.from(input.files).forEach((f, i) => {
    const row = el("div", "", files);
    row.className = "line";
    const title = el("span", f.name, row);
    el("small", Math.ceil(f.size / 1024) + " KB", title);
    button(row, "移除", () =>
      setFiles([...input.files].filter((_, n) => n !== i)),
    );
  });
}
input.onchange = showFiles;
for (const id of ["left", "right"]) {
  const zone = $("#" + id);
  zone.ondragover = (e) => {
    e.preventDefault();
    zone.classList.add("over");
  };
  zone.ondragleave = () => zone.classList.remove("over");
  zone.ondrop = (e) => {
    e.preventDefault();
    zone.classList.remove("over");
    if (!reading && e.dataTransfer.files.length)
      (id === "left" ? preview : setFiles)([...e.dataTransfer.files]);
  };
}
window.ondragover = window.ondrop = (e) => e.preventDefault();
text.oninput = () => {
  ai.checked = false;
  reset(true);
};
provider.onchange = () => {
  ai.checked = false;
  reset(true);
};
ai.onchange = () => reset(true);
for (const key of ["old", "template"])
  form.elements[key].onchange = () => reset();
$("#help").onclick = () => $("dialog").showModal();
$("#close").onclick = () => $("dialog").close();
$("#clear").onclick = () => {
  if (
    (text.value || input.files.length) &&
    !confirm("清空本次检查的要求和文件？")
  )
    return;
  busy(false);
  form.hidden = false;
  form.reset();
  edit("");
  showFiles();
  reset(true);
  $("#extras").open = false;
  $("#demo").hidden = false;
  window.scrollTo(0, 0);
};

function back() {
  form.hidden = false;
  $("#demo").hidden = false;
  reset();
  window.scrollTo(0, 0);
}
function render(d, demo) {
  form.hidden = true;
  $("#demo").hidden = true;
  box.hidden = false;
  msg.textContent = "";
  update();
  const order = ["未通过", "无法验证", "待确认", "通过", "建议", "不适用"];
  const rows = [...d.new.items].sort(
    (a, b) => order.indexOf(a.status) - order.indexOf(b.status),
  );
  const failures = rows.filter((x) => x.status === "未通过").length;
  const blocked = rows.filter((x) => x.status === "无法验证").length;
  const manual = rows.filter((x) => x.status === "待确认").length;
  const submission = demo
    ? "示例作业"
    : [...input.files].map((f) => f.name).join("、");
  const pending = rows.filter((x) => order.indexOf(x.status) < 3);
  const checked = new Set();
  const actions = new Map(pending.map((x) => [x, guide(x, submission)]));
  const head = el("div", "");
  head.className = "line";
  el(
    "h2",
    (demo ? "示例复检 · " : "") +
      (failures
        ? failures + " 项未通过，先修改"
        : blocked
          ? blocked + " 项无法验证，先排查"
          : manual
            ? "未发现明确错误，还有 " + manual + " 项待确认"
            : "未发现明确错误"),
    head,
  );
  button(head, demo ? "检查我的作业" : "返回修改", back, "soft");
  if (!demo)
    el(
      "small",
      submission +
        (zipOnly()
          ? " · Python ZIP 六项规则"
          : !$("#picker").hidden
            ? " · 要求来自第 " +
              [
                ...document.querySelectorAll(
                  "#pages [data-num][aria-pressed=true]",
                ),
              ]
                .map((b) => b.dataset.num)
                .join("、") +
              " 页（以编辑框为准）"
            : ""),
    );
  if (!demo && !zipOnly() && ai.checked && compiled) {
    const count = compiled.rules.filter((r) => r.origin.includes("AI")).length;
    el(
      "small",
      " · " +
        providerName() +
        " 已响应，" +
        count +
        " 条规则经 AI 与本机交叉核对",
    );
  }
  if (d.old) {
    const solved = el("details", "");
    solved.className = "resolved";
    const changes = d.old.items
      .map((old, i) => [old, d.new.items[i]])
      .filter(([o, n]) => o.status === "未通过" && n.status === "通过");
    el(
      "summary",
      "已解决 " +
        changes.length +
        " 项" +
        (changes.length ? " · 查看前后变化" : ""),
      solved,
    );
    for (const [o, n] of changes) {
      el("div", o.rule, solved);
      el("small", "之前　" + o.evidence, solved);
      el("small", "现在　" + n.evidence, solved);
    }
  }
  const tools = el("div", "");
  tools.className = "report-tools";
  const progress = el("small", "", tools);
  function refresh() {
    if (!failures && !blocked && manual) {
      const left = manual - checked.size;
      head.querySelector("h2").textContent =
        (demo ? "示例复检 · " : "") +
        (left
          ? "未发现明确错误，还有 " + left + " 项待确认"
          : "未发现明确错误，已完成自行核对");
    }
    progress.textContent =
      [
        failures ? "需修改 " + failures + " 项" : "",
        blocked ? "无法验证 " + blocked + " 项" : "",
        manual
          ? "自行确认 " + checked.size + " / " + manual + "（不计入通过）"
          : "",
      ]
        .filter(Boolean)
        .join("　") || "静态检查已完成";
  }
  refresh();
  if (pending.length)
    button(tools, "导出修改清单", () => {
      const lines = [
        "交前一刻 · " + submission,
        "文件摘要 " + d.new.sha256,
        "手动确认不代表检查通过。",
      ];
      for (const [x, a] of actions) {
        lines.push(
          "",
          (checked.has(x) ? "已自行确认" : x.status) + " · " + a.title,
          a.where,
          a.why,
          a.fix,
          x.source ? [x.loc, x.source].join(" · ") : "",
        );
      }
      const link = document.createElement("a");
      link.href = URL.createObjectURL(
        new Blob(["\ufeff" + lines.join("\r\n")], {
          type: "text/plain;charset=utf-8",
        }),
      );
      link.download = "交前一刻-修改清单.txt";
      link.click();
      setTimeout(() => URL.revokeObjectURL(link.href), 10000);
    });
  const tabs = el("div", "");
  tabs.id = "tabs";
  const list = el("div", "");
  function filter(status) {
    for (const b of tabs.children)
      b.setAttribute("aria-pressed", b.dataset.status === status);
    list.replaceChildren();
    for (const x of rows) {
      if (status && x.status !== status) continue;
      const a = el("article", "", list);
      el("b", x.status, a).dataset.state = x.status;
      const left = el("div", "", a);
      const act = actions.get(x);
      if (act) {
        el("h3", act.title, left);
        const manualItem = x.op === "manual";
        if (x.problems?.length) {
          el(
            "div",
            act.where + " · 方法缺失或只有占位语句，点击定义行定位",
            left,
          ).className = "reason";
          const methods = el("div", "", left);
          methods.className = "methods";
          for (const [i, item] of x.problems.entries()) {
            const row = x.snippets?.[i]
              ? button(methods, "", null, "")
              : el("div", "", methods);
            el("span", item.line ? "第 " + item.line + " 行" : "缺失", row);
            el("code", item.name, row);
          }
        } else if (!manualItem || act.why !== "需要人工核对")
          el("div", act.where + " · " + act.why, left).className = "reason";
        const tip = el("div", "", left);
        tip.className = "tip";
        el(
          "span",
          x.status === "未通过"
            ? "怎么改"
            : x.status === "待确认"
              ? "如何确认"
              : "下一步",
          tip,
        );
        el("div", act.fix, tip);
      } else {
        el(
          "div",
          !x.grouped && x.source && x.op === "advice" ? x.source : x.rule,
          left,
        );
        el("small", x.evidence, left);
      }
      const controls = el("div", "", left);
      controls.className = "references";
      evidencePanel(a, controls, x, rows, act);
      if (x.status === "待确认") {
        const label = el("label", "", controls);
        const check = el("input", "", label);
        check.type = "checkbox";
        check.checked = checked.has(x);
        label.append(" 我已核对");
        a.classList.toggle("done", check.checked);
        check.onchange = () => {
          if (check.checked) checked.add(x);
          else checked.delete(x);
          a.classList.toggle("done", check.checked);
          refresh();
        };
      }
    }
  }

  for (const s of ["", ...order]) {
    const n = rows.filter((x) => !s || x.status === s).length;
    if (n)
      button(
        tabs,
        (s || "全部") + " " + n,
        () => filter(s),
        "",
      ).dataset.status = s;
  }
  filter("");
  const foot = el("footer", "");
  el(
    "small",
    "文件摘要 " +
      d.new.sha256.slice(0, 12) +
      " · 仅静态检查，运行结果需自行验证",
    foot,
  );
  if (!demo)
    button(
      foot,
      "选择修改版复检",
      () => {
        const chooser = document.createElement("input");
        chooser.type = "file";
        chooser.multiple = true;
        chooser.onchange = () => {
          if (!chooser.files.length) return;
          form.elements.old.files = input.files;
          back();
          setFiles([...chooser.files]);
          $("#extras").open = true;
          notice("已将上一次作业放入对比栏，请确认后开始检查。");
        };
        chooser.click();
      },
      "soft",
    );
  if (!demo)
    button(
      tools,
      "选择修改版复检",
      () => foot.querySelector("button").click(),
      "soft",
    );
  window.scrollTo(0, 0);
  box.focus({ preventScroll: true });
}
async function run(action) {
  if (reading) return;
  reset();
  const id = version;
  const demo = action === "demo",
    generic = !!text.value.trim();
  busy(true);
  try {
    if (action === "compile") {
      await compile(id);
      if (id !== version) return;
      rules.open = true;
      msg.textContent = "";
      rules.scrollIntoView({ block: "nearest" });
      return;
    }
    if (!demo) {
      if (!generic && !zipOnly())
        throw Error("请先选择要求文档，或点击「粘贴文字」填写老师的要求。");
      if (!input.files.length)
        throw Error("请在「我的作业」中选择要检查的文件。");
      if (
        !generic &&
        (ai.checked ||
          form.elements.template.files.length ||
          form.elements.old.files.length > 1)
      )
        throw Error(
          "请添加老师要求。固定 ZIP 模式仅支持对比一个旧 ZIP，不使用模板或 AI。",
        );
    }
    const body = new FormData();
    if (!demo)
      for (const key of ["new", "old", "template"])
        for (const f of form.elements[key].files) body.append(key, f);
    if (!demo && generic) {
      const c = await compile(id);
      body.set("rules", JSON.stringify(c.rules));
      body.set("signature", c.signature);
    }
    if (id !== version) return;
    notice("正在本机核对文件…");
    const d = await post(
      demo ? "/check?sample=1" : generic ? "/inspect" : "/check",
      demo ? null : body,
    );
    if (id === version) render(d, demo);
  } catch (e) {
    if (id === version) notice(e.message);
  } finally {
    if (id === version) busy(false);
  }
}
form.onsubmit = (e) => {
  e.preventDefault();
  run("check");
};
$("#demo").onclick = () => run("demo");
$("#compile").onclick = () => run("compile");
