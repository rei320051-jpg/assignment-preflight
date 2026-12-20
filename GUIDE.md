# 交前一刻

## 课程作业提交前的自查工具

学生拿到课件和起始代码后，常常要在几页说明之间来回查找文件名、待实现方法和提交方式。交前一刻把这些要求列成可核对的清单。学生点击问题就能看到老师的原话、证据所在行和修改建议，再用同一组规则检查修改版。

### 用两份示例文件体验

1. 在本机启动网页。左侧选择 samples/teacher.txt，右侧选择 samples/draft.py，点击“开始检查”。
2. 打开“核对函数 solve”。老师要求实现函数，初稿第 2 行只有 pass。另一个问题是文件名与规定的 main.py 不同。
3. 点击“选择修改版复检”，选择 samples/main.py，再次检查。展开“已解决 2 项”，查看前后证据。代码可读性仍由人判断。

### 适用场景

支持从 PDF、PPTX、DOCX、TXT 和 Markdown 提取要求。可检查文件类型、文件名、大小、PDF 页数、部分文档章节、网页元素、Python 源码和单层 ZIP。学生可导出修改清单，教师可提供统一的起始模板。

[GitHub 公开仓库](https://github.com/rei320051-jpg/assignment-preflight)　高校组应用创新类

---

## 如何从课件定位到代码行

### 要求保留出处

本机逐页提取课件文字，按提交条件、数量约束和任务描述推荐页面。用户可改选页码或修改提取文字。若编辑后的要求无法与来源页匹配，界面会标明差异。扫描图片和复杂版式可能漏读，请对照原件。

### AI 提议规则，本机核对证据

默认使用本机规则。用户启用 AI 辅助提取后，系统将确认过的要求文本发给外部 AI 服务。模型提出原文序号、检查类型和参数。程序按白名单核对类型、参数和原文，保留可验证条件，主观要求交给学生判断。

网页服务用 HMAC 签名绑定规则。检查时使用相同进程验证签名，防止复检时规则被意外更换。编辑要求后重新编译。引擎解析 Python 抽象语法树，对照起始模板识别空方法，提取行号和上下文。程序不执行提交的代码。

### 两份课程作业的本地实测

**树节点作业。** 15 页课件中推荐第 13 至 15 页。第 14 页要求实现模板中的方法。起始文件的 7 处占位语句均能定位，首处是第 24 行。完成版 7 个方法均含非占位语句，类后找到 7 个同名调用，方法与文件名两项由未通过转为通过。

**计算器 Bot 作业。** 第 4 页要求反复计算直至用户退出。系统定位到代码第 88 行的循环入口，并提示学生自行验证退出条件。以上结果来自开发者的静态复测，不能推出运行正确率或学习成效。

---

## 安装、使用与复现

### 可选的 AI 辅助提取

离线检查无需配置。启用在线提取时，启动前设置三个环境变量：

- `PREFLIGHT_AI_URL` 填写兼容 Chat Completions 的完整 HTTPS 地址。
- `PREFLIGHT_AI_MODEL` 填写支持 JSON 输出的模型标识。
- `PREFLIGHT_AI_KEY` 从本机环境读取，切勿写入源码。

Windows 也可在 `%LOCALAPPDATA%/assignment-preflight/ai.json` 中配置 `url`、`model` 和 `key_env`。最后一项仅填写密钥所在的环境变量名。设置任一上述环境变量时，须同时设置另外两项。

### 独立应用

安装 Python 3.10 或更高版本并下载仓库。在解压后的仓库根目录执行以下命令。首次运行需联网安装依赖，启动后浏览器会打开 127.0.0.1 上的随机端口。关闭服务终端即可退出。

    python bootstrap.py

脚本创建 .venv，安装 requirements.txt 中的依赖并运行单元测试。也可在已激活的虚拟环境中依次执行以下命令。

    python -m pip install -r requirements.txt
    python -B -m unittest -q
    python -B app.py

### EduWork Skill

把仓库内含 SKILL.md 的 assignment-preflight 子目录复制到 EduWork 工作区的 .dsh/skills/ 下。确保客户端可调用装好依赖的 Python，将 samples 放在工作区根目录，打开新会话并输入以下请求。

> 用交前一刻按 samples/teacher.txt 检查 samples/main.py，旧版是 samples/draft.py。只返回复检摘要。

也可在仓库根目录用命令行复现，预期得到 3 项通过、1 项待确认、2 项已解决。

    python assignment-preflight/scripts/audit.py --brief --requirements samples/teacher.txt --previous samples/draft.py samples/main.py

### 数据与使用边界

本地网页不主动保存作业，导出的清单由用户保管。启用 AI 前请移除个人信息。配置方法见上文。EduWork 工具调用和摘要可能进入所选模型的上下文，私密材料优先使用离线网页。

---

## 本地 API 参考

运行 python -B app.py --no-browser 后，从终端首行取得服务地址。所有 POST 请求须包含请求头 X-Local: 1。服务仅适合本机可信文件，不提供公网身份认证。

### POST /preview

用 multipart/form-data 传入 source 文件。返回 text、pages、chosen 和 message。多页课件可从 pages 中按 num 选取所需页面的 text，按原顺序拼接为要求。

### POST /compile

提交 JSON，例如 {"text":"实现函数 solve","ai":false}。返回 rules 数组和 signature。规则保留 op、arg、source、loc、origin 和 rule。请将数组原样序列化，不要重排或修改条目。

### POST /inspect

用 multipart/form-data 提交 rules 的 JSON 字符串、signature 和 new 文件。多文件重复 new 字段。可选 old 旧版文件和 template 起始模板。返回 new、old 和 resolved。new.items 中的 status 表示判定，evidence 是检测记录，snippets 在有代码位置时提供文件名、起始行、定位行与片段。

### POST /check

不指定老师要求时，可上传一个 new ZIP 和可选 old ZIP，按固定六项规则检查。请求 /check?sample=1 可直接比较内置样例。已解决只计同一规则由未通过转为通过的变化。

### 文件限制与异常处理

单文件最多 30 MiB，表单总量最多 61 MiB。通用 ZIP 最多 350 项、解包后 120 MiB，不支持嵌套包。Python 源码分析要求一份不超过 2 MiB 的主文件。若返回 400，阅读 error 字段并修正材料或重新编译。403 请核对请求头，413 请缩减表单大小。

原创代码采用 MIT 许可证。第三方依赖各自保留原许可证，详见仓库说明。
