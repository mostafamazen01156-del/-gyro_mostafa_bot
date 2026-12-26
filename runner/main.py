"""Small Piston-compatible code runner. Deploy as its OWN service with no bot secrets."""
import hmac
import json
import os
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

TOKEN = os.getenv("CODE_RUNNER_TOKEN", "").strip()
RUNTIMES = {"python": [sys.executable], "javascript": ["node"], "bash": ["bash"]}
MAX_BODY = 100_000
MAX_OUTPUT = 4_000
TIMEOUT = 8


def available():
    return {k: v for k, v in RUNTIMES.items() if shutil.which(v[0])}


def execute(language, source):
    with tempfile.TemporaryDirectory() as folder:
        with open(os.path.join(folder, "main"), "w", encoding="utf-8") as handle:
            handle.write(source)
        # Output goes to files so a chatty script cannot fill the server memory.
        with open(os.path.join(folder, "out"), "w+b") as out, open(os.path.join(folder, "err"), "w+b") as err:
            proc = subprocess.Popen(
                available()[language] + ["main"], cwd=folder, stdin=subprocess.DEVNULL,
                stdout=out, stderr=err, start_new_session=True,
                env={"PATH": os.environ.get("PATH", ""), "HOME": folder, "PYTHONIOENCODING": "utf-8"},
            )
            status = None
            try:
                proc.wait(TIMEOUT)
            except subprocess.TimeoutExpired:
                status = "timeout"
            finally:
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                proc.wait()
            result = {"code": proc.returncode, "status": status}
            for key, handle in (("stdout", out), ("stderr", err)):
                handle.seek(0)
                result[key] = handle.read(MAX_OUTPUT).decode("utf-8", errors="replace")
            return result


class Handler(BaseHTTPRequestHandler):
    def reply(self, code, data):
        body = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def authorized(self):
        given = self.headers.get("Authorization", "").encode()
        if TOKEN and hmac.compare_digest(given, f"Bearer {TOKEN}".encode()):
            return True
        self.reply(401, {"message": "unauthorized"})
        return False

    def do_GET(self):
        if not self.authorized():
            return
        if self.path != "/api/v2/runtimes":
            return self.reply(404, {"message": "not found"})
        self.reply(200, [{"language": name, "version": "local"} for name in available()])

    def do_POST(self):
        if not self.authorized():
            return
        if self.path != "/api/v2/execute":
            return self.reply(404, {"message": "not found"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= MAX_BODY:
                raise ValueError("bad size")
            data = json.loads(self.rfile.read(size))
            language, source = data["language"], data["files"][0]["content"]
            if language not in available() or not isinstance(source, str):
                raise ValueError("unsupported")
        except (ValueError, KeyError, IndexError, TypeError):
            return self.reply(400, {"message": "bad request"})
        self.reply(200, {"run": execute(language, source)})


class Server(ThreadingHTTPServer):
    address_family = socket.AF_INET6  # Railway private networking uses IPv6


if __name__ == "__main__":
    if not TOKEN:
        sys.exit("CODE_RUNNER_TOKEN is required")
    Server(("::", int(os.getenv("PORT", "8000"))), Handler).serve_forever()
