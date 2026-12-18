"""Verify the configured provider using only the included synthetic example."""

import argparse
import getpass
import io
import json
import os
import sys

from app import app
from compiler_core import PROVIDERS

HEADERS = {"X-Local": "1"}


def verify(provider):
    client = app.test_client()
    source = "提交单个 Python 源文件\n实现函数 solve\n文件名必须为 main.py"
    result = client.post(
        "/compile",
        headers=HEADERS,
        json={"text": source, "ai": True, "provider": provider},
    )
    data = result.get_json()
    if result.status_code != 200:
        raise ValueError(data["error"])
    report = client.post(
        "/inspect",
        headers=HEADERS,
        data={
            "rules": json.dumps(data["rules"], ensure_ascii=False),
            "signature": data["signature"],
            "old": (io.BytesIO(b"def solve(x):\n    pass\n"), "draft.py"),
            "new": (io.BytesIO(b"def solve(x):\n    return x*x\n"), "main.py"),
        },
    )
    if report.status_code != 200:
        raise ValueError("规则响应成功，但本地复检失败")
    rows = report.get_json()
    count = sum("AI" in r["origin"] for r in data["rules"])
    print(
        f"{PROVIDERS[provider][0]} 返回规则列表，本机采纳或交叉核对 {count} 条 AI 规则"
    )
    print(f"公开样例复检解决 {len(rows['resolved'])} 项")
    if not count or len(rows["resolved"]) != 2:
        raise ValueError("未满足验收条件，请核对模型输出或规则匹配情况")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=PROVIDERS)
    parser.add_argument("--launch", action="store_true")
    args = parser.parse_args()
    provider = args.provider or {"1": "shanghai", "2": "yuanjing"}.get(
        input("1 上海智慧教育平台 / 2 联通元景，请输入编号：").strip()
    )
    if not provider:
        raise ValueError("平台选择无效")
    name, env, default, _ = PROVIDERS[provider]
    if not os.getenv(env):
        if not sys.stdin.isatty():
            raise ValueError("请在本机终端配置 " + env)
        os.environ[env] = getpass.getpass(
            name + " API Key（输入隐藏，仅本次使用）："
        ).strip()
    model_env = env.replace("_API_KEY", "_MODEL")
    if not args.provider:
        os.environ[model_env] = input(
            "授权模型 ID（回车使用 " + os.getenv(model_env, default) + "）："
        ).strip() or os.getenv(model_env, default)
    print("仅向所选平台发送三行示例要求，不发送作业。")
    verify(provider)
    if args.launch:
        import webbrowser
        from werkzeug.serving import make_server

        server = make_server("127.0.0.1", 0, app, threaded=True)
        url = f"http://127.0.0.1:{server.server_port}/?provider={provider}"
        print(url + "  关闭此窗口即可退出")
        webbrowser.open(url)
        server.serve_forever()


if __name__ == "__main__":
    try:
        main()
    except ValueError as exc:
        print(exc)
        sys.exit(1)
