# main.py
# Примітивний вебзастосунок без фреймворків + UDP Socket-сервер + MongoDB
# Один файл запускає два процеси: HTTP-сервер (порт 3000) і Socket UDP-сервер (порт 5000).

from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs
from multiprocessing import Process
from pathlib import Path
from datetime import datetime
import os
import socket
import sys
import json

# База даних
from pymongo import MongoClient

# --- Налаштування ---
HTTP_HOST = "0.0.0.0"
HTTP_PORT = 3000

SOCKET_HOST = "0.0.0.0"  # слухаємо на всіх інтерфейсах у контейнері
SOCKET_PORT = 5000

# Шлях до директорії з шаблонами та статикою (відносно цього файлу)
BASE_DIR = Path(__file__).resolve().parent
TEMPLATES_DIR = BASE_DIR / "templates"
STATIC_DIR = BASE_DIR / "static"

# Файл для дублювання повідомлень (JSON)
STORAGE_DIR = BASE_DIR / "storage"
STORAGE_DIR.mkdir(exist_ok=True)
STORAGE_FILE = STORAGE_DIR / "data.json"

def ensure_storage_file():
    """Гарантує наявність storage/data.json із порожнім масивом."""
    try:
        if not STORAGE_FILE.exists():
            STORAGE_DIR.mkdir(exist_ok=True)
            with STORAGE_FILE.open("w", encoding="utf-8") as f:
                json.dump([], f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[INIT] Cannot init storage file: {e}", file=sys.stderr)


# Підключення до MongoDB (бере з env або дефолт на docker-compose сервіс "mongo")
MONGO_URL = os.getenv("MONGO_URL", "mongodb://mongo:27017")
MONGO_DB = os.getenv("MONGO_DB", "messages_db")
MONGO_COLLECTION = os.getenv("MONGO_COLLECTION", "messages")

def get_mongo_collection():
    client = MongoClient(MONGO_URL)
    db = client[MONGO_DB]
    return db[MONGO_COLLECTION]

def html_escape(text: str) -> str:
    return (text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace('"', "&quot;")
            .replace("'", "&#39;"))

def get_messages(limit: int = 10):
    """Повертає останні N повідомлень. Спочатку з MongoDB, якщо недоступно — з storage/data.json."""
    items = []
    # спроба з MongoDB
    try:
        coll = get_mongo_collection()
        cursor = coll.find({}, {"_id": 0}).sort([("_id", -1)]).limit(int(limit))
        items = list(cursor)
    except Exception as e:
        # fallback на файл
        try:
            if STORAGE_FILE.exists() and STORAGE_FILE.stat().st_size > 0:
                with STORAGE_FILE.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    items = data[-int(limit):][::-1]  # останні N
        except Exception as _:
            items = []
    return items



def append_to_storage(doc: dict):
    """
    Додає документ до storage/data.json у вигляді масиву JSON.
    Якщо файл пустий або пошкоджений — створює новий масив.
    """
    try:
        if STORAGE_FILE.exists() and STORAGE_FILE.stat().st_size > 0:
            try:
                with STORAGE_FILE.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                if not isinstance(data, list):
                    data = []
            except Exception:
                data = []
        else:
            data = []
        data.append(doc)
        with STORAGE_FILE.open("w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"[SOCKET] Failed to write storage file: {e}", file=sys.stderr)


# ---------------------------
# HTTP-сервер
# ---------------------------
class SimpleHandler(BaseHTTPRequestHandler):

    def render_index_page(self, limit: int = 10):
        items = get_messages(limit)
        # Будуємо простий HTML
        head = (
            '<!doctype html><html lang="uk"><head>'
            '<meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width, initial-scale=1">'
            '<title>Головна — Повідомлення</title>'
            '<link rel="icon" type="image/x-icon" href="/static/favicon.ico">'
            '<link rel="icon" href="/static/logo.png">'
            '<link rel="stylesheet" href="/static/style.css">'
            '</head><body>'
        )
        header = (
            '<header class="container">'
            '<img class="logo" src="/static/logo.png" alt="logo">'
            '<h1>Простий вебдодаток (HTTP + UDP + MongoDB)</h1>'
            '</header>'
        )
        intro = (
            '<main class="container">'
            '<p>HTTP: <code>3000</code>, UDP: <code>5000</code>.</p>'
            '<p><a href="/message">Надіслати повідомлення</a></p>'
            '<div class="card"><h2>Останні повідомлення</h2>'
        )
        if not items:
            intro += '<p>Поки що немає повідомлень.</p>'
        else:
            intro += '<ul>'
            for it in items:
                u = html_escape(it.get("username",""))
                m = html_escape(it.get("message",""))
                d = html_escape(it.get("date",""))
                intro += f'<li><strong>{u}</strong> — <em>{d}</em><br>{m}</li>'
            intro += '</ul>'
        intro += '</div></main>'
        footer = '<footer class="container"><small>&copy; 2025 — Навчальний приклад.</small></footer></body></html>'
        html = (head + header + intro + footer).encode("utf-8")
        self._send_response(200, html, "text/html; charset=utf-8")
    def _send_response(self, status_code: int, content: bytes, content_type: str = "text/html; charset=utf-8"):
        self.send_response(status_code)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(content)))
        self.end_headers()
        self.wfile.write(content)

    def serve_file(self, filepath: Path, content_type: str):
        if not filepath.exists() or not filepath.is_file():
            return self.serve_error_404()
        try:
            content = filepath.read_bytes()
        except Exception:
            return self.serve_error_404()
        self._send_response(200, content, content_type)

    def serve_error_404(self):
        error_file = TEMPLATES_DIR / "error.html"
        if error_file.exists():
            content = error_file.read_bytes()
        else:
            content = b"<h1>404 Not Found</h1>"
        self._send_response(404, content, "text/html; charset=utf-8")

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        # Роутинг для статичних ресурсів
        if path.startswith("/static/"):
            rel_path = path.replace("/static/", "", 1)
            file_path = STATIC_DIR / rel_path
            # Визначаємо content-type
            if file_path.suffix == ".css":
                ctype = "text/css; charset=utf-8"
            elif file_path.suffix == ".png":
                ctype = "image/png"
            elif file_path.suffix in (".jpg", ".jpeg"):
                ctype = "image/jpeg"
            elif file_path.suffix == ".ico":
                ctype = "image/x-icon"
            else:
                ctype = "application/octet-stream"
            return self.serve_file(file_path, ctype)

        # Маршрути
        # API: JSON з останніми повідомленнями
        if path == "/api/messages":
            qs = parse_qs(urlparse(self.path).query)
            limit = int(qs.get("limit", ["10"])[0]) if qs.get("limit") else 10
            data = json.dumps(get_messages(limit), ensure_ascii=False).encode("utf-8")
            return self._send_response(200, data, "application/json; charset=utf-8")

        if path in ("/", "/index", "/index.html"):
            qs = parse_qs(urlparse(self.path).query)
            limit = int(qs.get("limit", ["10"])[0]) if qs.get("limit") else 10
            return self.render_index_page(limit)

        if path in ("/message", "/message.html"):
            return self.serve_file(TEMPLATES_DIR / "message.html", "text/html; charset=utf-8")

        # Якщо нічого не підійшло — 404
        return self.serve_error_404()

    def do_POST(self):
        parsed = urlparse(self.path)
        if parsed.path not in ("/message", "/message.html"):
            return self.serve_error_404()

        # Зчитуємо дані форми (application/x-www-form-urlencoded)
        content_length = int(self.headers.get("Content-Length", "0"))
        body = self.rfile.read(content_length) if content_length > 0 else b""

        # Пересилаємо дані на Socket-сервер (UDP)
        try:
            udp_sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            # надсилаємо сирі дані (urlencoded), Socket-сервер їх розбере
            udp_sock.sendto(body, ("127.0.0.1", SOCKET_PORT))
            udp_sock.close()
        except Exception as e:
            # Якщо сталася помилка — повертаємо 500
            msg = f"<h1>500 Internal Server Error</h1><p>{e}</p>".encode("utf-8")
            return self._send_response(500, msg, "text/html; charset=utf-8")

        # Після успішної відправки — редірект на головну
        self.send_response(302)
        self.send_header("Location", "/?sent=1")
        self.end_headers()


def run_http_server():
    httpd = HTTPServer((HTTP_HOST, HTTP_PORT), SimpleHandler)
    print(f"[HTTP] Server running on http://{HTTP_HOST}:{HTTP_PORT}", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.server_close()


# ---------------------------
# Socket UDP-сервер
# ---------------------------
def run_socket_server():
    # Готуємо сокет
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind((SOCKET_HOST, SOCKET_PORT))
    print(f"[SOCKET] UDP server listening on {SOCKET_HOST}:{SOCKET_PORT}", flush=True)

    collection = get_mongo_collection()

    while True:
        try:
            data, addr = sock.recvfrom(65535)  # отримуємо urlencoded форму
            # Парсимо форму
            try:
                text = data.decode("utf-8", errors="replace")
                qs = parse_qs(text)
                username = qs.get("username", [""])[0].strip()
                message = qs.get("message", [""])[0].strip()
            except Exception as e:
                print(f"[SOCKET] Failed to parse data: {e}", file=sys.stderr)
                continue

            # Формуємо документ
            doc = {
                "date": datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f"),
                "username": username,
                "message": message,
            }

            # Зберігаємо в MongoDB + у файл storage/data.json
            try:
                collection.insert_one(doc)
                print(f"[SOCKET] Saved message in Mongo from '{username}'", flush=True)
            except Exception as e:
                print(f"[SOCKET] Mongo insert failed: {e}", file=sys.stderr)

            # Дублюємо локально завжди — незалежно від Mongo
            try:
                append_to_storage(doc)
            except Exception as e:
                print(f"[SOCKET] Storage append failed: {e}", file=sys.stderr)


        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"[SOCKET] Error: {e}", file=sys.stderr)
            continue

    sock.close()


if __name__ == "__main__":
    
    ensure_storage_file()

    # Запускаємо два процеси
    from multiprocessing import Process
    http_proc = Process(target=run_http_server, daemon=True)
    socket_proc = Process(target=run_socket_server, daemon=True)

    http_proc.start()
    socket_proc.start()

    print("[MAIN] Both servers started. Press Ctrl+C to stop.", flush=True)

    try:
        # Чекаємо поки процеси працюють
        http_proc.join()
        socket_proc.join()
    except KeyboardInterrupt:
        print("[MAIN] Shutting down...", flush=True)
        http_proc.terminate()
        socket_proc.terminate()
        http_proc.join(5)
        socket_proc.join(5)
