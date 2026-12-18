"""Loopback-only local web application. Python 3.10+ / portable Windows build."""
import argparse
import getpass
import base64
import hmac
import json
import mimetypes
import os
import secrets
import sys
import threading
import time
import traceback
import webbrowser
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from service import TravelService
from algorithms import huffman_compress
import animation

ROOT = Path(getattr(sys, '_MEIPASS', Path(__file__).parent))
STATIC = ROOT / 'static'


def make_server(service, port=8765):
    sessions = {}
    session_lock = threading.Lock()

    class Handler(BaseHTTPRequestHandler):
        server_version = 'TravelLab/1.0'

        def log_message(self, fmt, *args):
            pass

        def respond(self, data, status=200, mime='application/json; charset=utf-8', headers=None):
            if not isinstance(data, bytes): data = json.dumps(data, ensure_ascii=False, allow_nan=False).encode()
            self.send_response(status)
            self.send_header('Content-Type', mime)
            self.send_header('Content-Length', str(len(data)))
            self.send_header('X-Content-Type-Options', 'nosniff')
            self.send_header('X-Frame-Options', 'DENY')
            self.send_header('Referrer-Policy', 'same-origin')
            self.send_header('Cache-Control', 'no-store')
            for k, v in (headers or {}).items(): self.send_header(k, v)
            self.end_headers()
            try: self.wfile.write(data)
            except (BrokenPipeError, ConnectionResetError): pass

        def session(self):
            cookie = SimpleCookie()
            try: cookie.load(self.headers.get('Cookie', ''))
            except Exception: return None
            token = cookie['travel_session'].value if 'travel_session' in cookie else ''
            with session_lock:
                saved = sessions.get(token)
                if saved and saved['expiry'] > time.time():
                    stored = service.users.get(saved['username'])
                    return service.public_user(stored)
                sessions.pop(token, None)
            return None

        def do_GET(self): self.dispatch(False)
        def do_POST(self): self.dispatch(True)

        def dispatch(self, post):
            try:
                # Loopback Host validation also prevents DNS rebinding against the local app.
                host = self.headers.get('Host', '')
                if host not in (f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}'):
                    return self.respond({'error': 'Host不受信任'}, 403)
                parsed = urlparse(self.path)
                path = parsed.path
                if not post and path in ('/', '/app.js', '/osm.js', '/style.css'):
                    file = STATIC / ('index.html' if path == '/' else path[1:])
                    return self.respond(file.read_bytes(), mime=mimetypes.guess_type(file)[0] + '; charset=utf-8')
                if path == '/favicon.ico': return self.respond(b'', 204, 'image/x-icon')
                if post:
                    origin = self.headers.get('Origin')
                    if origin and origin != 'http://' + host: return self.respond({'error': '请求来源无效'}, 403)
                    if self.headers.get('X-Travel-Request') != '1': return self.respond({'error': '缺少应用请求标识'}, 403)
                    length = int(self.headers.get('Content-Length', 0))
                    if not 0 < length <= 29_000_000: raise ValueError('请求内容为空或超过大小限制')
                    p = json.loads(self.rfile.read(length))
                    if not isinstance(p, dict): raise ValueError('请求必须为JSON对象')
                else:
                    p = {k: v[0] for k, v in parse_qs(parsed.query).items()}
                if post and path in ('/api/login', '/api/register'):
                    with service.lock:
                        user = (service.login if path.endswith('login') else service.register)(str(p.get('username', '')), str(p.get('password', '')))
                    token = secrets.token_urlsafe(32)
                    with session_lock:
                        expired = [t for t, s in sessions.items() if s['expiry'] <= time.time()]
                        for t in expired: sessions.pop(t, None)
                        sessions[token] = {'username': user['username'], 'expiry': time.time() + 86400}
                    return self.respond(user, headers={'Set-Cookie': f'travel_session={token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=86400'})
                if post and path == '/api/logout':
                    cookie = SimpleCookie(self.headers.get('Cookie', ''))
                    with session_lock:
                        if 'travel_session' in cookie: sessions.pop(cookie['travel_session'].value, None)
                    return self.respond({'ok': True}, headers={'Set-Cookie': 'travel_session=; HttpOnly; SameSite=Strict; Path=/; Max-Age=0'})
                user = self.session()
                if not user: return self.respond({'error': '请先登录'}, 401)
                if not post and path.startswith('/media/'):
                    mid = path.removeprefix('/media/')
                    with service.lock:
                        row = service.db.execute('SELECT mime FROM uploads WHERE id=?', (mid,)).fetchone()
                    if not row: return self.respond({'error': '媒体不存在'}, 404)
                    return self.respond((service.directory / 'media' / mid).read_bytes(), mime=row[0])
                if post and path == '/api/animation':
                    photos = []
                    media_ids = p.get('media', [])
                    if not isinstance(media_ids, list) or len(media_ids) > 4: raise ValueError('最多选择4张照片')
                    for mid in media_ids:
                        with service.lock:
                            row = service.db.execute('SELECT * FROM uploads WHERE id=?', (mid,)).fetchone()
                        if not row or row['owner'] != user['id'] or row['mime'] not in ('image/jpeg', 'image/png', 'image/webp'):
                            raise ValueError('请选择自己上传的JPEG/PNG/WebP照片')
                        photos.append(((service.directory / 'media' / mid).read_bytes(), row['mime']))
                    raw, scenes = animation.render(str(p.get('description', ''))[:4000], photos, p.get('provider', 'offline'))
                    mid = secrets.token_hex(16) + '.gif'
                    (service.directory / 'media' / mid).write_bytes(raw)
                    with service.lock, service.db: service.db.execute('INSERT INTO uploads VALUES(?,?,?,?)', (mid, user['id'], 'image/gif', '旅行分镜.gif'))
                    return self.respond({'id': mid, 'url': '/media/' + mid, 'scenes': scenes, 'provider': p.get('provider', 'offline')})
                with service.lock:
                    if not post and path == '/api/me': result = user
                    elif not post and path == '/api/catalog':
                        result = [{'id': d['id'], 'name': d['name'], 'osm':bool(d.get('osm'))} for d in service.destinations.values()]
                    elif not post and path == '/api/stats': result = service.stats()
                    elif not post and path == '/api/ai-config': result = animation.config()
                    elif not post and path == '/api/destinations':
                        sort = p.get('sort', 'heat'); self.sort_check(sort)
                        result = service.recommend(p.get('q', ''), p.get('kind', ''), sort, self.limit(p), user)
                    elif not post and path == '/api/map': result = service.map_data(int(p['dest_id']))
                    elif not post and path == '/api/nodes': result = service.node_search(int(p['dest_id']), p.get('q', ''))
                    elif not post and path == '/api/nearby': result = service.nearby(int(p['dest_id']), int(p['start']), float(p.get('radius', 500)), p.get('category', ''), p.get('q', ''))
                    elif post and path == '/api/route': result = service.route(int(p['dest_id']), int(p['start']), [int(i) for i in p.get('targets', [])], p.get('strategy', 'distance'), p.get('mode', 'walk'), int(p.get('hour', 12)), p.get('method', 'auto'))
                    elif post and path == '/api/traffic': result = service.traffic(int(p['dest_id']), int(p['u']), int(p['v']), float(p['congestion']))
                    elif post and path == '/api/profile': result = service.profile(user, p.get('interests', []))
                    elif post and path == '/api/visit': result = service.visit(int(p['dest_id']))
                    elif not post and path == '/api/diaries':
                        sort = p.get('sort', 'heat'); self.sort_check(sort)
                        result = service.diary_list(p.get('q', ''), p.get('title', ''), int(p.get('dest_id', 0)), sort, self.limit(p), user, p.get('destination', ''), int(p.get('page', 1)))
                    elif not post and path == '/api/diary': result = service.diary_get(int(p['id']), user)
                    elif post and path == '/api/diary': result = service.diary_save(user, p)
                    elif post and path == '/api/diary/delete': result = service.diary_delete(int(p['id']), user)
                    elif post and path == '/api/rate': result = service.rate(int(p['id']), int(p['score']), user)
                    elif not post and path == '/api/compressed':
                        ident = int(p['id'])
                        if ident not in service.diaries: raise ValueError('日记不存在')
                        return self.respond(huffman_compress(service.diaries[ident]['content'].encode()), mime='application/octet-stream', headers={'Content-Disposition': f'attachment; filename="diary-{ident}.huf"'})
                    elif post and path == '/api/upload':
                        result = self.upload(p, user)
                    else: return self.respond({'error': '接口不存在'}, 404)
                self.respond(result)
            except PermissionError as exc: self.respond({'error': str(exc)}, 403)
            except (ValueError, KeyError, TypeError, OverflowError) as exc: self.respond({'error': str(exc)}, 400)
            except Exception:
                traceback.print_exc()
                self.respond({'error': '内部错误，请查看运行日志'}, 500)

        @staticmethod
        def sort_check(sort):
            if sort not in ('heat', 'rating', 'interest'): raise ValueError('排序方式无效')

        @staticmethod
        def limit(p):
            k = int(p.get('limit', 10))
            if not 1 <= k <= 500: raise ValueError('Top-K须在1至500之间')
            return k

        def upload(self, p, user):
            raw = base64.b64decode(p.get('data', ''), validate=True)
            if not raw or len(raw) > 20_000_000: raise ValueError('媒体文件须小于20MB')
            mime = p.get('mime', '')
            signatures = {'image/jpeg': raw.startswith(b'\xff\xd8\xff'), 'image/png': raw.startswith(b'\x89PNG\r\n\x1a\n'), 'image/gif': raw.startswith((b'GIF87a', b'GIF89a')), 'image/webp': raw[:4] == b'RIFF' and raw[8:12] == b'WEBP', 'video/mp4': raw[4:8] == b'ftyp', 'video/webm': raw.startswith(b'\x1a\x45\xdf\xa3')}
            if not signatures.get(mime): raise ValueError('仅支持真实JPEG/PNG/GIF/WebP图片和MP4/WebM视频')
            suffix = {'image/jpeg': '.jpg', 'image/png': '.png', 'image/gif': '.gif', 'image/webp': '.webp', 'video/mp4': '.mp4', 'video/webm': '.webm'}[mime]
            mid = secrets.token_hex(16) + suffix
            (service.directory / 'media' / mid).write_bytes(raw)
            with service.db: service.db.execute('INSERT INTO uploads VALUES(?,?,?,?)', (mid, user['id'], mime, str(p.get('name', '上传文件'))[:200]))
            return {'id': mid, 'mime': mime, 'url': '/media/' + mid}

    return ThreadingHTTPServer(('127.0.0.1', port), Handler)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--port', type=int, default=8765)
    parser.add_argument('--data-dir', default=None)
    parser.add_argument('--no-browser', action='store_true')
    parser.add_argument('--deepseek', action='store_true',help='Prompt for a session-only DeepSeek key')
    args = parser.parse_args()
    if args.deepseek:
        if not sys.stdin.isatty():
            raise SystemExit('请在交互式终端中输入密钥。')
        token = getpass.getpass('DeepSeek API Key (hidden, Enter to skip): ').strip()
        if token: animation.set_session_key(token)
    elif 'DEEPSEEK_API_KEY' in os.environ:
        animation.set_session_key(os.environ.pop('DEEPSEEK_API_KEY'))
    base = Path(sys.executable).parent if getattr(sys, 'frozen', False) else Path(__file__).resolve().parent.parent
    directory = args.data_dir or os.environ.get('TRAVEL_DATA_DIR') or str(base / 'data')
    service = TravelService(directory)
    server = None
    for port in range(args.port, args.port + 20):
        try:
            server = make_server(service, port); break
        except OSError: continue
    if server is None: raise RuntimeError('无法找到可用的本机端口')
    url = f'http://127.0.0.1:{server.server_port}'
    print('TravelLab 启动成功 / Started:', url, flush=True)
    print('演示账号 demo01 至 demo12，密码 Travel123!；关闭本窗口停止服务。', flush=True)
    if not args.no_browser: threading.Timer(.8, lambda: webbrowser.open(url)).start()
    try: server.serve_forever()
    except KeyboardInterrupt: pass
    finally:
        server.server_close(); service.db.close()


if __name__ == '__main__': main()
