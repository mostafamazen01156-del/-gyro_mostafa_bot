"""Non-networked, bounded Python source validation (never executes user code)."""
import ast
from pathlib import Path

def inspect_python_source(source, filename="uploaded.py"):
    if len(source)>200000:
        raise ValueError("الكود أكبر من 200 ألف حرف.")
    try:
        tree=ast.parse(source, filename=filename)
        compile(tree, filename, "exec")
    except SyntaxError as exc:
        return {"ok":False,"message":f"SyntaxError في السطر {exc.lineno}: {exc.msg}"}
    imports=sorted({n.names[0].name for n in ast.walk(tree) if isinstance(n,ast.Import) and n.names} |
                   {n.module.split(".")[0] for n in ast.walk(tree) if isinstance(n,ast.ImportFrom) and n.module})
    funcs=sum(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) for n in ast.walk(tree))
    classes=sum(isinstance(n,ast.ClassDef) for n in ast.walk(tree))
    return {"ok":True,"message":"التركيب النحوي سليم؛ لم يتم تشغيل الكود.",
            "imports":imports[:80],"functions":funcs,"classes":classes}
