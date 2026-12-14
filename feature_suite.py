"""Additional MOSTAFA AI utilities: translation, defensive source audit and DB health."""
import ast
import os
import sqlite3
from pathlib import Path

DANGEROUS_CALLS = {
    "eval": "تنفيذ نص ديناميكي عبر eval",
    "exec": "تنفيذ نص ديناميكي عبر exec",
    "pickle.loads": "فك تسلسل pickle غير موثوق قد ينفذ كودًا",
    "os.system": "استدعاء shell مباشرة",
    "subprocess.Popen": "تشغيل عملية فرعية؛ راجع المدخلات والتحقق",
}
SECRET_MARKERS = ("api_key", "secret", "password", "token", "private_key")


def audit_python_source(source: str):
    """Static, non-executing checks for common Python security footguns."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"ok": False, "syntax_error": f"{exc.msg} (line {exc.lineno})", "findings": []}

    findings = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = _call_name(node.func)
            if name in DANGEROUS_CALLS:
                findings.append({"line": getattr(node, "lineno", 0), "severity": "review", "issue": DANGEROUS_CALLS[name]})
        if isinstance(node, ast.Assign):
            for target in node.targets:
                for item in ast.walk(target):
                    if isinstance(item, ast.Name) and any(marker in item.id.lower() for marker in SECRET_MARKERS):
                        if isinstance(node.value, (ast.Constant,)) and isinstance(node.value.value, str) and len(node.value.value) > 8:
                            findings.append({"line": getattr(node, "lineno", 0), "severity": "high", "issue": f"احتمال سر ثابت داخل الكود في المتغير {item.id}"})
    return {"ok": True, "syntax_error": None, "findings": findings}


def _call_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        parent = _call_name(node.value)
        return f"{parent}.{node.attr}" if parent else node.attr
    return ""


def database_health(database_path: str):
    """Read-only SQLite diagnostics; never executes user-provided SQL."""
    path = Path(database_path)
    if not path.exists():
        return {"exists": False, "path": str(path), "integrity": "not_checked", "tables": []}
    uri = path.resolve().as_uri() + "?mode=ro"
    conn = sqlite3.connect(uri, uri=True, timeout=5)
    try:
        integrity = conn.execute("PRAGMA quick_check").fetchone()[0]
        tables = [row[0] for row in conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name"
        )]
        return {"exists": True, "path": str(path), "integrity": integrity, "tables": tables}
    finally:
        conn.close()
