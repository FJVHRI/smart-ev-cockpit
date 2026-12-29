"""Local-only JSON API and compiled Vue application on the same port."""
import json
import math
import mimetypes
import re
import sqlite3
import traceback
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qsl, unquote, urlsplit

from .api import dispatch
from .common import ApiError, require
from .database import transaction

DIST = Path(__file__).resolve().parents[1] / 'dist'
MAX_BODY = 2 * 1024 * 1024
LOCAL_HOST = r'(?:localhost|127\.0\.0\.1|\[::1\])(?::[0-9]+)?'
TYPES = {'.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml',
         '.html': 'text/html; charset=utf-8', '.webp': 'image/webp', '.woff2': 'font/woff2'}


def strict_object(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), 'JSON 字段不能重复')
    return obj


def finite_float(raw):
    value = float(raw)
    require(math.isfinite(value), 'JSON 数值须为有限数字')
    return value


class Server(ThreadingHTTPServer):
    request_queue_size = 32

    def __init__(self, port, database):
        self.database = database
        super().__init__(('127.0.0.1', port), Handler)


class Handler(BaseHTTPRequestHandler):
    timeout = 12

    def respond(self, status, content, content_type):
        self.send_response(status)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(content)))
        self.send_header('Cache-Control', 'no-store' if content_type.startswith('application/json') else 'no-cache')
        self.send_header('X-Content-Type-Options', 'nosniff')
        origin = self.headers.get('Origin', '')
        if re.fullmatch(r'https?://' + LOCAL_HOST, origin):
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Vary', 'Origin')
            self.send_header('Access-Control-Allow-Headers', 'Content-Type')
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.end_headers()
        if self.command != 'HEAD':
            self.wfile.write(content)

    def send_json(self, status, value):
        payload = json.dumps(value, ensure_ascii=False, allow_nan=False).encode()
        self.respond(status, payload, 'application/json; charset=utf-8')

    def read_json(self):
        require('Transfer-Encoding' not in self.headers, '请按请求体长度发送 JSON')
        require(len(self.headers.get_all('Content-Length', [])) <= 1, '请求体长度重复')
        size = int(self.headers.get('Content-Length', '0'))
        require(size >= 0, '请求体长度无效')
        require(size <= MAX_BODY, '请求内容过大', 413)
        if size == 0:
            return {}
        require(self.headers.get_content_type() == 'application/json', '请使用 JSON 格式的数据', 415)
        data = json.loads(self.rfile.read(size).decode('utf-8'), object_pairs_hook=strict_object,
                          parse_constant=finite_float, parse_float=finite_float)
        require(isinstance(data, dict), '请求体应为 JSON 对象')
        return data

    def static(self, path):
        require(self.command in ('GET', 'HEAD'), '请求方法不正确', 405)
        require(':' not in path and '\\' not in path and '\0' not in path, '文件路径无效', 400)
        target = (DIST / path.lstrip('/')).resolve()
        require(DIST in target.parents or target == DIST, '文件路径无效', 400)
        if not target.is_file() and not target.suffix:
            target = DIST / 'index.html'
        require(target.is_file(), '找不到页面，请确认已构建前端 dist 目录', 404)
        kind = TYPES.get(target.suffix) or mimetypes.guess_type(target.name)[0] or 'application/octet-stream'
        self.respond(200, target.read_bytes(), kind)

    def handle_request(self):
        try:
            require(re.fullmatch(LOCAL_HOST, self.headers.get('Host', '')), '仅允许本机访问', 403)
            origin = self.headers.get('Origin')
            if origin:
                require(re.fullmatch(r'https?://' + LOCAL_HOST, origin), '仅允许本机来源', 403)
            if self.command == 'OPTIONS':
                return self.respond(204, b'', 'text/plain')
            require(self.command in ('GET', 'HEAD', 'POST'), '请求方法不正确', 405)
            url = urlsplit(self.path)
            path = unquote(url.path)
            if not path.startswith('/api/') and path != '/api':
                return self.static(path)
            method = 'GET' if self.command == 'HEAD' else self.command
            data = self.read_json() if method == 'POST' else {}
            params = dict(parse_qsl(url.query, keep_blank_values=True, max_num_fields=30))
            with transaction(self.server.database) as db:
                result = dispatch(db, method, path[4:].rstrip('/'), params, data)
            self.send_json(200, result)
        except ApiError as exc:
            self.send_json(exc.status, {'message': str(exc)})
        except (ValueError, RecursionError):
            self.send_json(400, {'message': '请求内容或参数格式不正确'})
        except (ConnectionError, TimeoutError):
            return
        except sqlite3.OperationalError:
            traceback.print_exc()
            self.send_json(503, {'message': '数据库暂不可用，请检查本地文件并重试'})
        except Exception:
            traceback.print_exc()
            self.send_json(500, {'message': '本地服务处理失败，请查看终端日志'})

    do_GET = do_HEAD = do_POST = do_OPTIONS = handle_request
    do_PUT = do_PATCH = do_DELETE = handle_request

    def log_request(self, code='-', size='-'):
        if isinstance(code, int) and code >= 500:
            super().log_request(code, size)
