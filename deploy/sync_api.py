# -*- coding: utf-8 -*-
"""基金三色卡片 · 轻量云同步服务（示例）

零第三方依赖，仅用 Python 标准库。数据保存在同目录 progress.json。

用法：
    python3 sync_api.py
    # 默认监听 127.0.0.1:8899，可用环境变量 PORT / HOST 修改

接口（与前端约定）：
    GET  /api/progress
        → 200 {state, updatedAt} 或 200 {}（尚无数据）
    POST /api/progress
        body: {state, updatedAt}
        → 200 {state, updatedAt} 写入成功
        → 409 {state, updatedAt} 服务端更新，客户端应合并后重试

反向代理（nginx）：
    location /card/api/ {
        proxy_pass http://127.0.0.1:8899/;
        proxy_set_header Host $host;
    }
"""

import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

HOST = os.environ.get("HOST", "127.0.0.1")
PORT = int(os.environ.get("PORT", "8899"))
DATA_FILE = os.environ.get(
    "DATA_FILE", os.path.join(os.path.dirname(os.path.abspath(__file__)), "progress.json")
)

_lock = threading.Lock()


def load():
    try:
        with open(DATA_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, ValueError):
        return {}


def save(data):
    tmp = DATA_FILE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False)
    os.replace(tmp, DATA_FILE)


class Handler(BaseHTTPRequestHandler):
    server_version = "FundCardsSync/1.0"

    def _send(self, code, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.rstrip("/") != "/api/progress":
            self._send(404, {"error": "not found"})
            return
        with _lock:
            data = load()
        self._send(200, data or {})

    def do_POST(self):
        if self.path.rstrip("/") != "/api/progress":
            self._send(404, {"error": "not found"})
            return
        try:
            length = int(self.headers.get("Content-Length", "0"))
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
            state = payload.get("state")
            if not isinstance(state, dict):
                raise ValueError("state must be an object")
        except Exception as exc:  # noqa: BLE001
            self._send(400, {"error": "bad request: %s" % exc})
            return

        incoming_at = int(payload.get("updatedAt") or 0)
        with _lock:
            current = load()
            current_at = int(current.get("updatedAt") or 0)
            if current_at > incoming_at:
                # 服务端更新：让客户端先合并再重试
                self._send(409, current)
                return
            data = {
                "state": state,
                "updatedAt": incoming_at or int(time.time() * 1000),
            }
            save(data)
        self._send(200, data)

    def log_message(self, fmt, *args):  # noqa: A003
        print("[sync] " + fmt % args, flush=True)


def main():
    server = HTTPServer((HOST, PORT), Handler)
    print("FundCards sync listening on http://%s:%d/api/progress" % (HOST, PORT), flush=True)
    print("data file:", DATA_FILE, flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
