"""Read-only ZIP preflight. No submitted code is executed."""
import argparse, ast, hashlib, io, json, re, sys, tokenize, zipfile
from pathlib import Path

LIMIT = 30 * 1024**2
RULES = ["根目录包含 main.py","根目录包含 README.md","顶层定义同步函数 solve","solve 不仅含 pass 或省略号","README 启动命令指向 main.py","说明解题思路"]
P,F,R,U = "通过","未通过","待确认","无法验证"

def inspect_zip(data, *, with_code=False):
    if len(data)>LIMIT: raise ValueError("压缩包超过 30 MiB")
    rows=[]
    def add(status,note):
        rows.append(dict(rule=RULES[len(rows)],status=status,evidence=note))
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        entries=z.infolist()
        if len(entries)>300 or sum(x.file_size for x in entries)>100*1024**2:
            raise ValueError("包内容超过 300 项或 100 MiB")
        names=set()
        for x in entries:
            name=x.filename
            if (name.casefold() in names or name.startswith('/') or '..' in name.split('/') or
                '\\' in name or ':' in name or x.flag_bits&1 or (x.external_attr>>16)&0o170000==0o120000):
                raise ValueError("存在重名、非常规路径、链接或加密文件，请重新打包")
            names.add(name.casefold())
        def read(name):
            if name not in z.namelist():
                add(F,"ZIP 根目录未找到 "+name)
                return
            add(P,name)
            if z.getinfo(name).file_size>1024**2:return
            return z.read(name)
        code,doc=read("main.py"),read("README.md")
    tree=None
    reason="缺少 main.py 或超过 1 MiB"
    if code is not None:
        try:
            enc=tokenize.detect_encoding(io.BytesIO(code).readline)[0]
            tree=ast.parse(code.decode(enc))
        except (SyntaxError,UnicodeError,LookupError,ValueError,RecursionError) as e:
            reason="语法或编码错误，行 "+str(getattr(e,"lineno",None) or "未知")
    defs=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=="solve"] if tree else []
    if not defs:
        add(F if tree else U, "main.py 未找到顶层同步定义" if tree else reason)
        add(U,"无可分析的定义")
    elif len(defs)>1:
        add(R,"存在多个 solve 定义")
        add(U,"需确认生效的定义")
    else:
        n=defs[0]
        add(P,f"main.py:{n.lineno}")
        body=n.body[int(ast.get_docstring(n) is not None):]
        empty=all(isinstance(x,ast.Pass) or (isinstance(x,ast.Expr) and isinstance(x.value,ast.Constant) and x.value.value is Ellipsis) for x in body)
        add(F if empty else P,f"main.py:{body[0].lineno if body else n.lineno} "+("只有占位或说明" if empty else "有非占位语句，未验证功能"))
    try: md=doc.decode("utf-8-sig") if doc is not None else None
    except UnicodeError: md=None
    if md is None:
        add(U,"说明文件缺失、过大或非 UTF-8")
        add(U,"无法读取说明")
    else:
        commands=[(i,m[1]) for i,line in enumerate(md.splitlines(),1)
                  if (m:=re.fullmatch(r"python(?:3)?\s+(?:\./)?([\w.-]+\.py)",line.strip()))]
        if len(commands)==1:
            line,target=commands[0]
            add(P if target=="main.py" else F,f"README.md:{line} → {target}")
        else:add(R,"未定位到唯一独立的 python 文件启动命令")
        add(R,"请自行核对 README 是否解释了解题思路")
    if with_code:
        from engine import code_lines,excerpt
        def attach(row,lines,name,line,label,kind):
            clip=excerpt(lines,name,line,label,kind)
            if clip:rows[row]["snippets"]=[clip]
        if code is not None:
            lines=code_lines(code)
            for f in defs[:40]:
                clip=excerpt(lines,"main.py",f.lineno,"solve","函数定义")
                if clip: rows[2].setdefault("snippets",[]).append(clip)
            if len(defs)==1:
                attach(3,lines,"main.py",body[0].lineno if body else n.lineno,"solve","仅有占位或说明" if empty else "函数体")
            if not tree and (m:=re.search(r"行 (\d+)",reason)):
                attach(2,lines,"main.py",int(m[1]),"语法错误","解析器报错位置")
        if md is not None and len(commands)==1:
            attach(4,md.splitlines(),"README.md",commands[0][0],"启动命令","命令所在行")
    return dict(sha256=hashlib.sha256(data).hexdigest(),items=rows)

def compare(old,new):
    return [a['rule'] for a,b in zip(old["items"],new["items"]) if a["status"]==F and b["status"]==P]

def read_zip(path):
    with open(path,"rb") as f:return inspect_zip(f.read(LIMIT+1))

def report(result):
    items=result["items"]
    counts="，".join(f"{state} {sum(row['status']==state for row in items)}" for state in [P,F,R,U])
    lines=[f"SHA256 {result['sha256'][:12]} · 共 {len(items)} 项：{counts}"]
    for item in items:
        if item["status"]!=P:
            lines.append(f"{item['status']} · {item['rule']} · {item['evidence']}")
    return "\n".join(lines)

if __name__=="__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap=argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--previous")
    ap.add_argument("--report",action="store_true")
    args=ap.parse_args()
    try:
        result=read_zip(args.file)
        if args.previous:
            old=read_zip(args.previous)
            result["resolved"]=compare(old,result)
        if args.report:
            if args.previous:print("初检",report(old),sep="\n")
            print("复检" if args.previous else "初检",report(result),sep="\n")
            if args.previous:print("已解决",len(result["resolved"]),"项","、".join(result["resolved"]))
            print("静态检查，未运行作业。")
        else:print(json.dumps(result,ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"error":str(e) if type(e)==ValueError else "文件无法读取，请核对路径与 ZIP 格式"},ensure_ascii=False))
        sys.exit(2)
