# 交前一刻的模型接入与验证

本地检查默认开启，无需平台密钥。网页在“更多选项”中提供上海智慧教育平台、联通元景与 ECNU 三个选项。选择平台后还需勾选 AI，预览和检查只发送要求文本。编辑文字或切换平台会撤销本次勾选。连接失败不会自动改投其他平台。

## 申请

**上海智慧教育平台**　从[应用门户](https://b-smile.shec.edu.cn/magno/render/SHEdu__Marketplace_0000000000rECOWRuA7t/homepage)进入 AI 中枢的模型广场和 API 文档。[对话接口说明](https://b-smile.shec.edu.cn/myhelp/#/page/share/view?pageId=2094638374757670914&space=ca1ff4a6a300465499b23f078207e5f2)说明后台“模型 APIKEY 管理”生成密钥，按密钥路由模型。公开模型详情未显示个人领用入口，需向平台或赛事方确认申请权限。门户服务电话 021-80357999，工作日 9:00–11:30、13:00–17:00。

**联通元景**　从[元景 MaaS](https://maas.ai-yuanjing.com/)注册或登录，进入工具箱中的 [API Key 管理](https://maas.ai-yuanjing.com/doc/pages/216543039/)，填写应用名称和描述创建密钥。在模型广场核对可用模型和额度。参考[联通开源项目接入说明](https://github.com/UnicomAI/wanwu/blob/main/configs/microservice/bff-service/static/manual/模型导入方式-详细版.md)和[元景模型文档](https://maas.ai-yuanjing.com/doc/pages/216543069/)。普通账号与赛事免费额度可能不同，请向赛事方确认指定平台、模型和领取入口。不要把其他服务的密钥填入元景。

## 配置及实测

在安装依赖后，Windows 双击“测试赛事接口.cmd”，选平台，在本机终端隐藏输入密钥，并填写平台实际授权的模型 ID。脚本只使用本进程临时变量，不写入项目。通过后会启动网页，仍需勾选 AI。也可预先配置下表中的环境变量。请先确认试用额度或计费方式。

|平台参数|密钥变量|可选模型变量|默认模型示例|
|---|---|---|---|
|shanghai|SHEDU_API_KEY|SHEDU_MODEL|deepseek-v4.1-flash|
|yuanjing|YUANJING_API_KEY|YUANJING_MODEL|yuanjing-70b-chat|
|ecnu|ECNU_API_KEY|ECNU_MODEL|ecnu-plus|

在仓库根目录运行 python platform_check.py --provider shanghai 或 python platform_check.py --provider yuanjing。每次仅请求所选平台一次，发送三行虚构要求。验收条件为服务返回结构化结果，至少一条规则经本地核对，且本地复检解决两项。没有真实授权时，测试不算通过。401/403 请核查密钥及模型权限，429 请检查频率和额度。

网页 POST /compile 的 JSON 可传 {"text":"实现函数 solve","ai":true,"provider":"shanghai"}。省略 provider 且开启 AI 时沿用 ECNU。命令行 audit.py 可显式传 --ai --provider shanghai 或 --ai --provider yuanjing，只允许已核准的 TXT 要求。EduWork 默认不使用此参数。模型响应只提供候选规则，程序不执行模型提供的指令或作业代码。

2026 年 12 月 18 日，开发环境未携带密钥的真实请求分别收到上海平台 HTTP 401 和元景 HTTP 403。本地模拟回包覆盖平台切换、规则编译与复检。以上不代表已获得比赛额度或已完成真实模型推理。
