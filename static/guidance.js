// Turn static findings into review steps. Never change the engine verdict.
function guide(x, submission) {
  const {
    op,
    arg,
    rule,
    evidence: e,
    source = "",
    lines = [],
    target = "",
  } = x;
  const at = target + (lines.length ? " · 第 " + lines.join("、") + " 行" : "");
  const action = (title, where, why, fix) => ({ title, where, why, fix });
  const review = (where, fix, why = "需要人工核对") =>
    action(source.replace(/^[•·\s]+/, ""), where, why, fix);
  if (op === "manual") {
    if (x.grouped)
      return action(
        rule,
        x.loc,
        "这一页含有多条需要人工判断的要求。",
        "展开依据，逐条对照原文和作业内容，全部核对后再勾选。",
      );
    if (rule.startsWith("不同上限"))
      return action(
        rule,
        "要求原文",
        "同一项有多个限制，无法确定适用范围。",
        "核对各限制对应的文件或阶段，保留本次要求后重新检查。",
      );
    if (/截止|期限/.test(source))
      return review(
        "提交时间",
        "核实日期和时区，预留上传时间，提交后保存回执。",
      );
    if (/邮件标题|邮件主题/.test(source))
      return review(
        "邮件主题",
        "逐字对照标题格式，保留分隔符。若有姓名、学号等占位内容，填写本人信息。",
      );
    if (/邮件正文/.test(source))
      return review(
        "邮件正文",
        "按原文补齐个人信息，发送前核对正文和附件是否属于同一人。",
      );
    if (/邮件|邮箱/.test(source))
      return review(
        "收件人和附件",
        "回到原课件核对收件地址，附上检查过的最终版。不要把脱敏标记当成地址。",
      );
    if (/在此基础|起始模板/.test(source))
      return review(
        "源文件",
        "将作业与老师的起始文件对照，检查类名、方法签名和已有接口是否保留。",
      );
    if (/实际应用|现实含义/.test(source))
      return review(
        "测试数据",
        "检查示例数据是否对应具体场景，必要时用注释说明节点、关系和操作的含义。",
      );
    if (/测试代码|测试.*功能/.test(source))
      return review(
        "文件末尾",
        "逐个核对方法的输入和预期结果，补上遗漏的正常与边界用例。",
        "出现调用不代表结果正确。",
      );
    if (/循环|反复执行/.test(source))
      return review(
        "本机运行",
        "连续输入两组有效数据，检查第二次能否正常处理。重新启动后逐个测试要求中的退出条件。",
        "静态检查无法验证连续输入或退出行为。",
      );
    if (/整合|集成/.test(source))
      return review(
        "程序入口",
        "从主入口启动，走一遍新增功能，再检查原有功能能否继续使用。",
      );
    if (/运行|命令行/.test(source))
      return review(
        "本机运行",
        "在自己的作业目录按老师要求启动程序，核对输出、异常和退出行为。",
        "预检不会执行代码。",
      );
    if (/美观|清晰/.test(source))
      return review(
        "格式与可读性",
        "按原文复查命名、排版和关键步骤说明，去掉无关的调试内容。",
      );
    return review(
      x.loc || "要求原文",
      "对照原文逐项找到对应内容，缺少的部分补齐后再确认。",
      "这项要求无法仅凭文件结构判断。",
    );
  }
  if (!op) {
    const place = e.match(/^(main\.py|README\.md):\d+/)?.[0];
    const file =
      rule.includes("README") || rule.includes("思路")
        ? "README.md"
        : "main.py";
    if (rule.startsWith("根目录"))
      return action(
        "根目录缺少 " + file,
        "ZIP 根目录",
        e,
        "将 " + file + " 放在压缩包第一层，检查大小写，再重新打包。",
      );
    if (x.status === "无法验证")
      return action(
        "先恢复 " + file + " 的可读性",
        file,
        e,
        "检查根目录、编码和大小（最多 1 MiB），修复前面的依赖问题再复检。",
      );
    if (rule.includes("启动命令"))
      return action(
        "核对启动命令",
        place || file,
        e,
        "把启动示例单独写成一行 python main.py，删除过期的启动示例。",
      );
    if (rule.includes("思路"))
      return action(
        "核对解题思路",
        file,
        "程序无法判断说明是否充分。",
        "检查是否写明输入、核心步骤和输出，必要时补一个小例子。",
      );
    if (rule.includes("占位") || rule.includes("pass"))
      return action(
        "补全 solve 函数",
        place || file,
        e,
        "用实际处理逻辑替换占位内容，再用样例核对返回值。",
      );
    return action(
      "核对 solve 定义",
      file,
      e,
      "在文件顶层保留一个同步的 def solve(...) 定义，按题目要求填写参数。",
    );
  }
  if (e.includes("语法错误"))
    return action(
      "先修复语法错误",
      at,
      e,
      "从标记行和上一行开始，检查缩进、括号、引号与冒号。保存后复检受影响的项目。",
    );
  if (x.status === "无法验证") {
    if (/模板/.test(e))
      return action(
        "核对起始模板",
        "更多选项 → 起始模板",
        e,
        "选择老师原始的 .py 文件，确认类名一致且保留待实现方法，再重新检查。",
      );
    return action(
      rule,
      target || "我的作业",
      e,
      e.includes("唯一")
        ? "单独选择本次要检查的 .py 主文件，模板放在「更多选项」。"
        : e.includes("未提供")
          ? "补选对应的源文件后再检查。"
          : "确认文件可打开、格式受支持且未加密，必要时重新导出后再检查。",
    );
  }
  if (e.includes("顶层定义数"))
    return action(
      "核对类 " + arg,
      at,
      e,
      "按模板核对类名、大小写和缩进，确认文件顶层只有一个对应定义。",
    );
  switch (op) {
    case "methods": {
      if (!x.problems?.length)
        return action(
          rule,
          at,
          e,
          "核对同名方法，合并重复实现，避免后面的定义覆盖前面。",
        );
      const first = x.problems[0];
      return action(
        arg + " 有 " + x.problems.length + " 个方法待补全",
        target + " · " + arg,
        x.problems
          .map(
            (p) =>
              p.name +
              (p.line ? "（第 " + p.line + " 行仍是占位）" : "（缺少定义）"),
          )
          .join("、"),
        "先" +
          (first.line ? "到第 " + first.line + " 行补全 " : "按模板添加 ") +
          first.name +
          "，保留方法名和参数。逐项实现后，用实际输入核对返回值和对象状态。",
      );
    }
    case "calls":
      return x.missing?.length
        ? action(
            "核对尚未找到的测试调用",
            target + " · 第 " + x.after + " 行之后",
            "类后未找到直接调用：" + x.missing.join("、"),
            "若测试写在辅助函数里，先确认它会被执行。否则在类后补上相应调用并核对预期结果。",
          )
        : action(
            rule,
            at || "起始模板",
            e,
            "在要求中保留测试对象和方法要求，并添加老师的起始模板。",
          );
    case "filename":
      return action(
        "根目录缺少 " + arg,
        "提交目录",
        e + "。本次选择了 " + submission,
        "核对是否选错版本。若内容正确，将提交副本命名为 " +
          arg +
          "，放在根目录，检查大小写和后缀。",
      );
    case "function":
      return action(
        "核对函数 " + arg,
        at,
        lines.length === 1 ? "函数体仍是占位内容。" : e,
        lines.length === 1
          ? "保留函数签名，补全实际逻辑并用样例验证。"
          : "检查拼写与缩进，确保文件顶层有且只有一个 def " +
              arg +
              "(...) 同步定义。",
      );
    case "imports":
      return action(
        "核对导入位置",
        target,
        e,
        "确认哪些属于第三方库，将可提前的导入放到文件开头，保留必要的条件导入并说明原因。",
      );
    case "loop":
      return action(
        "验证循环行为",
        at,
        e,
        "检查循环是否写在辅助函数或类外。连续输入两组数据，再验证退出条件。",
      );
    case "single_py":
      return action(
        rule,
        "提交文件",
        e,
        e.includes("ZIP 分支")
          ? "将 Python 源文件加入压缩包，再核对说明文件。"
          : "单独选择要求的 .py 文件，移除无关附件，按要求决定是否打包。",
      );
    case "zip_readme":
      return action(
        "补充说明文件",
        "ZIP 内部",
        e,
        "加入 readme.txt 或 readme.md，写明依赖、入口和启动步骤，重新打包。",
      );
    case "extension":
      return action(
        rule,
        "提交文件",
        e,
        "从原软件另存为要求的格式（" +
          arg.split(",").join(" 或 ") +
          "），重新打开检查后再选择。",
      );
    case "size":
      return action(
        "文件超过大小上限",
        target,
        e,
        "压缩图片或移除无关素材，重新导出，检查实际文件大小和可读性。",
      );
    case "pages":
      return action(
        "PDF 页数超限",
        x.over?.join("、") || "PDF",
        e + "。" + source,
        "先删除空白页，合并重复内容，再导出 PDF 核实总页数。",
      );
    case "words":
    case "section":
      return action(
        "核对章节「" + arg + "」",
        target || "文档正文",
        e,
        "在原文中定位标题，确认标题可选中。" +
          (op === "words"
            ? "只选正文按老师的口径统计字数，对照 " + source + " 调整篇幅。"
            : "若标题缺失，补上对应标题和正文。"),
      );
    case "html_pages":
      return action(
        rule,
        "网页目录",
        e,
        "逐页打开导航，核对独立页面和动态路由，补齐缺少的页面及入口。",
      );
    case "html_tags":
    case "web_stack":
      return action(
        rule,
        "网页源码",
        e,
        "打开实际页面检查 " +
          x.missing.join("、") +
          " 是否动态加载。若确实缺少，补齐内容及相关文件。",
      );
    default:
      return action(
        rule,
        at || "提交内容",
        e,
        "核对原文，补齐对应内容后重新检查。",
      );
  }
}
