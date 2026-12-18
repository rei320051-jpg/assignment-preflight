from pathlib import Path
import json
import secrets
import hmac
import sys
import webbrowser
from flask import Flask, request, send_file, jsonify, abort

root = Path(__file__).resolve().parent
sys.path.insert(0, str(root / "assignment-preflight/scripts"))
from check import inspect_zip, compare  # noqa: E402
import engine  # noqa: E402
import selection  # noqa: E402

app = Flask(__name__)
app.config.update(
    MAX_CONTENT_LENGTH=61 * 1024**2, TRUSTED_HOSTS=["127.0.0.1", "localhost"]
)


@app.get("/")
def home():
    return send_file(root / "index.html")


@app.post("/check")
def check():
    if request.headers.get("X-Local") != "1":
        abort(403)
    try:
        if request.args.get("sample") == "1":
            old, new = [
                inspect_zip((root / "samples" / name).read_bytes(),with_code=name=="after.zip")
                for name in ("before.zip", "after.zip")
            ]
            return jsonify(old=old, new=new, resolved=compare(old, new))
        new = inspect_zip(request.files["new"].read(),with_code=True)
        old = (
            inspect_zip(request.files["old"].read()) if "old" in request.files else None
        )
        return jsonify(old=old, new=new, resolved=compare(old, new) if old else [])
    except Exception as e:
        return jsonify(
            error=str(e) if type(e) is ValueError else "无法读取 ZIP，请检查格式。"
        ), 400


secret = secrets.token_bytes(32)


def sign(rules):
    return hmac.digest(
        secret, json.dumps(rules, sort_keys=True).encode(), "sha256"
    ).hex()


@app.before_request
def guard():
    if request.method == "POST" and request.headers.get("X-Local") != "1":
        abort(403)


@app.after_request
def private(response):
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Frame-Options"] = "DENY"
    return response


@app.post("/preview")
def preview():
    try:
        f = request.files["source"]
        if not f.filename or f.content_length > 30 * 1024**2:
            raise ValueError("要求文件过大")
        b = f.read()
        if len(b) > 30 * 1024**2:
            raise ValueError("要求文件超过 30 MiB")
        return jsonify(selection.select(f.filename,b))
    except Exception as e:
        return problem(e)


def problem(e):
    return jsonify(
        error=str(e)
        if type(e) is ValueError
        else "材料解析失败，请核对格式，或改为粘贴文字。"
    ), 400


@app.post("/compile")
def compile_api():
    try:
        payload = request.get_json()
        if payload.get("ai") is True and payload.get("provider","ecnu") != "ecnu":
            raise ValueError("当前仅支持 ECNU，请刷新页面后重新确认。")
        rules = engine.build(payload["text"], payload.get("ai") is True)
        return jsonify(rules=rules, signature=sign(rules))
    except Exception as e:
        return problem(e)


@app.post("/inspect")
def inspect_api():
    try:
        rules = json.loads(request.form["rules"])
        if not hmac.compare_digest(sign(rules), request.form["signature"]):
            raise ValueError("规则版本已失效，请重新编译")
        template = request.files.get("template")
        ref = template.read() if template else None

        def run(field):
            return engine.inspect(
                [
                    (x.filename, x.read())
                    for x in request.files.getlist(field)
                    if x.filename
                ],
                rules,
                ref,
                with_code=field=="new",
            )

        new = run("new")
        old = run("old") if request.files.get("old") else None
        return jsonify(new=new, old=old, resolved=compare(old, new) if old else [])
    except Exception as e:
        return problem(e)


if __name__ == "__main__":
    from werkzeug.serving import make_server

    server = make_server("127.0.0.1", 0, app, threaded=True)
    url = f"http://127.0.0.1:{server.server_port}"
    print(url, flush=True)
    if "--no-browser" not in sys.argv:
        webbrowser.open(url)
    server.serve_forever()
