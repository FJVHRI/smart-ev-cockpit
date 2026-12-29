"""临时启动完整服务，禁止测试落入用户的演示库。"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from http.client import HTTPConnection
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class Sandbox:
    def __init__(self, folder):
        self.database = Path(folder) / "test.sqlite3"
        self.process = None

    @property
    def base_url(self):
        return f"http://127.0.0.1:{self.port}/api"

    def start(self):
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            self.port = sock.getsockname()[1]
        self.process = subprocess.Popen(
            [sys.executable, "-X", "utf8", "run.py", "--port", str(self.port)],
            cwd=ROOT,
            env={**os.environ, "COCKPIT_DB": str(self.database)},
            stdout=subprocess.DEVNULL,
        )
        deadline = time.monotonic() + 15
        while self.process.poll() is None and time.monotonic() < deadline:
            if self.database.exists():
                try:
                    if self.call("/health") == (200, {"status": "ok"}):
                        return
                except OSError:
                    pass
            time.sleep(0.05)
        raise RuntimeError(f"服务未就绪。请检查端口 {self.port} 和 COCKPIT_DB 设置")

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()
            self.process.wait(timeout=10)

    def call(self, path, body=None):
        payload = None if body is None else json.dumps(body, ensure_ascii=False).encode()
        return self.call_raw("GET" if body is None else "POST", path, payload)

    def call_raw(self, method, path, payload=None):
        """保留请求原文，以便验证 JSON 解析前的错误分支。"""
        connection = HTTPConnection("127.0.0.1", self.port, timeout=10)
        try:
            connection.request(method, "/api" + path, payload, {"Content-Type": "application/json"})
            response = connection.getresponse()
            if response.headers.get_content_type() != "application/json":
                raise AssertionError(f"{path} 未返回 JSON，状态码 {response.status}")
            return response.status, json.loads(response.read())
        finally:
            connection.close()


@contextmanager
def temporary_api():
    with tempfile.TemporaryDirectory(prefix="cockpit-test-") as folder:
        server = Sandbox(folder)
        try:
            server.start()
            yield server
        finally:
            server.stop()
