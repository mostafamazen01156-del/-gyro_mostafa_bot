"""Remote code execution through E2B; never executes submitted code in the bot process."""
import os

ALLOWED_LANGUAGES = {"python", "javascript", "typescript", "java", "r", "bash"}


async def run_in_sandbox(code: str, language: str = "python") -> str:
    if not os.getenv("E2B_API_KEY", "").strip():
        raise RuntimeError("تشغيل الكود المعزول غير مفعّل. يلزم ضبط E2B_API_KEY في الاستضافة.")
    language = (language or "python").lower().strip()
    if language not in ALLOWED_LANGUAGES:
        raise ValueError("اللغة غير مدعومة. استخدم Python أو JavaScript أو TypeScript أو Java أو R أو Bash.")
    if not code or len(code) > 12000:
        raise ValueError("الكود فارغ أو أطول من الحد المسموح (12000 حرف).")
    from e2b_code_interpreter import AsyncSandbox
    sandbox = await AsyncSandbox.create(timeout=90)
    try:
        execution = await sandbox.run_code(code, language=language, timeout=60, request_timeout=70)
        logs = getattr(execution, "logs", None)
        stdout = "\n".join(getattr(logs, "stdout", []) or [])
        stderr = "\n".join(getattr(logs, "stderr", []) or [])
        text = getattr(execution, "text", "") or ""
        error = getattr(execution, "error", None)
        sections = []
        if stdout.strip():
            sections.append("STDOUT:\n" + stdout.strip())
        if text.strip() and text.strip() not in stdout:
            sections.append("RESULT:\n" + text.strip())
        if stderr.strip():
            sections.append("STDERR:\n" + stderr.strip())
        if error:
            sections.append("ERROR:\n" + str(error)[:4000])
        return "\n\n".join(sections)[:12000] or "اكتمل التنفيذ بدون مخرجات نصية."
    finally:
        try:
            await sandbox.kill()
        except Exception:
            pass
