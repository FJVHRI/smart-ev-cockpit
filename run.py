"""Start the offline demo with Python 3.9+."""
import argparse
import os
import webbrowser
from tempfile import TemporaryDirectory
from pathlib import Path

from server.database import initialize
from server.http import Server


def main():
    parser = argparse.ArgumentParser(description='本地智能座舱演示服务')
    parser.add_argument('--port', type=int, default=8765, help='监听端口，默认 8765')
    parser.add_argument('--open', action='store_true', help='自动打开浏览器')
    parser.add_argument('--demo', action='store_true', help='使用临时数据库和独立的随机端口')
    args = parser.parse_args()
    if not 0 <= args.port <= 65535:
        parser.error('端口范围为 0 到 65535')
    default = Path(__file__).resolve().parent / 'data' / 'cockpit.sqlite3'
    database = Path(os.environ.get('COCKPIT_DB') or default).expanduser().resolve()
    if args.demo:
        with TemporaryDirectory(prefix='cockpit-demo-') as temp:
            return serve(0, Path(temp) / 'demo.sqlite3', args.open)
    serve(args.port, database, args.open)


def serve(port, database, open_browser):
    try:
        httpd = Server(port, database)
    except OSError as exc:
        raise SystemExit(f'端口 {port} 无法使用，请关闭重复服务或用 --port 指定新端口。{exc}') from exc
    with httpd:
        initialize(database)
        url = f'http://127.0.0.1:{httpd.server_port}/'
        print(f'本地地址 {url}\n数据文件 {database}\n按 Ctrl+C 停止服务。', flush=True)
        if open_browser:
            webbrowser.open(url)
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == '__main__':
    main()
