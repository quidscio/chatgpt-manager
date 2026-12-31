"""Local inventory UI. Start with Python 3.11 or later."""
import json
import os
import socket
import tempfile
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote

from exports import inspect_export, read_export
from inspection import UUID, inspect_session
from inventory import Store, scan_all
from scan import clean
from settings import ROOT, startup


def chatgpt_launcher():
    """Use only the Windows desktop execution alias, never PATH or an imported path."""
    base = os.environ.get("LOCALAPPDATA")
    if os.name != "nt" or not base or not Path(base).is_absolute():
        return None
    alias = Path(base) / "Microsoft" / "WindowsApps" / "chatgpt-desktop.exe"
    try:
        # IO_REPARSE_TAG_APPEXECLINK. Reject ordinary files and symlinks.
        if alias.lstat().st_reparse_tag == 0x8000001B:
            return alias
    except OSError:
        pass
    return None


def open_chatgpt(inventory, key):
    row = next((r for r in inventory["items"] if r["key"] == key), None)
    if (not row or row["kind"] != "Session" or row["family"] != "ChatGPT" or
            not UUID.fullmatch(row["uid"])):
        raise ValueError()
    app = chatgpt_launcher()
    if not app:
        return {"error": "ChatGPT desktop launcher unavailable. Try ChatGPT Web."}
    url = "https://chatgpt.com/c/" + row["uid"]
    try:
        # Matches the chatgpt.com AppUriHandler declared by OpenAI.Codex on Windows.
        os.startfile(str(app), arguments="--app-uri-handler --single-argument " + url)
    except OSError:
        return {"error": "Windows could not start ChatGPT. Check the desktop app or use ChatGPT Web."}
    return {"requested": True}


class Manager(ThreadingHTTPServer):
    def server_bind(self):
        # Windows SO_REUSEADDR can send requests to either of two instances.
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.allow_reuse_address = False
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def __init__(self, settings, store):
        super().__init__(("127.0.0.1", settings.port), Handler)
        self.host = f"127.0.0.1:{self.server_port}"
        self.url = "http://" + self.host
        self.store = store
        self.settings = settings
        self.lock = threading.Lock()
        self.reader_lock = threading.Lock()
        self.scans = None

    def inventory(self, refresh=False):
        if self.scans is None or refresh:
            self.scans = scan_all(self.settings)
        return dict(self.store.build(self.scans), chatgptLauncher=bool(chatgpt_launcher()), webChecks=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, code, body, mime="application/json"):
        if not isinstance(body, bytes):
            body = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime if mime == "image/png" else mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; base-uri 'none'; "
                         "object-src 'none'; frame-ancestors 'none'; form-action 'none'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.headers.get("Host") != self.server.host:
            return self.reply(403, {})
        files = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
                 "/chatgpt.png": ("chatgpt.png", "image/png"),
                 "/compare.js": ("compare.js", "text/javascript"),
                 "/organization.js": ("organization.js", "text/javascript"),
                 "/reader.js": ("reader.js", "text/javascript"),
                 "/compare.css": ("compare.css", "text/css"),
                 "/style.css": ("style.css", "text/css")}
        if self.path in files:
            file, mime = files[self.path]
            return self.reply(200, (ROOT / "ui" / file).read_bytes(), mime)
        if self.path == "/favicon.ico":
            return self.reply(204, b"")
        self.reply(404, {})

    def do_POST(self):
        if (self.headers.get("Host") != self.server.host or
                self.headers.get("Origin") != self.server.url or self.headers.get("X-Inventory") != "1"):
            return self.reply(403, {})
        try:
            if self.path == "/inspect":
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 65536:
                    raise ValueError()
                data = json.loads(self.rfile.read(size))
                with self.server.reader_lock:
                    result = inspect_session(self.server.scans, self.server.settings, data["key"],
                                             data["source"], data.get("historyOnly", False))
            else:
                with self.server.lock:
                    result = self.action()
        except Exception:
            return self.reply(400, {"error": "Operation failed. Check the input and local file access."})
        try:
            self.reply(200, result)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass  # The reader may have closed while the snapshot was being taken.

    def action(self):
        store = self.server.store
        size = int(self.headers.get("Content-Length", 0))
        selected = ""
        if self.path in ("/import", "/inspect-export"):
            name = unquote(self.headers["X-File"])
            inspecting = self.path == "/inspect-export"
            scope = unquote(self.headers.get("X-Scope", "")).strip()
            if not 0 < size <= 2 * 1024**3:
                return {"error": "Choose a nonempty file up to 2 GiB."}
            if inspecting:
                key = unquote(self.headers["X-Session"])
                if not any(r["kind"] == "Session" and r["key"] == key
                           for r in self.server.inventory()["items"]):
                    raise ValueError()
            elif not scope:
                return {"error": "Choose a file up to 2 GiB and enter an account label."}
            with tempfile.SpooledTemporaryFile(max_size=8 * 1024**2, dir=self.server.settings.data_dir) as stream:
                while size:
                    chunk = self.rfile.read(min(size, 1024**2))
                    if not chunk:
                        raise ValueError()
                    stream.write(chunk)
                    size -= len(chunk)
                stream.seek(0)
                try:
                    if inspecting:
                        return inspect_export(stream, name, key)
                    result = read_export(stream, name, scope)
                except Exception:
                    if inspecting:
                        return {"error": "Cannot read that export. Check its format and active conversation branch."}
                    return {"error": "No usable export or malformed file. Previous import preserved."}
            store.put("export", scope, result)
        elif self.path in ("/review", "/manual", "/confirm", "/open-app") and 0 < size <= 65536:
            data = json.loads(self.rfile.read(size))
            if self.path == "/open-app":
                return open_chatgpt(self.server.inventory(), data["key"])
            if self.path == "/confirm":
                store.confirm(self.server.inventory(), data)
            elif self.path == "/review":
                store.review(data)
            else:
                selected = store.manual(*[clean(data[k]) for k in ("name", "folder", "scope")])
        elif self.path not in ("/refresh", "/inventory"):
            raise ValueError()
        return dict(self.server.inventory(self.path == "/refresh"), selected=selected)


if __name__ == "__main__":
    settings = startup()
    db = Store(settings.data_dir / "manager.sqlite")
    with Manager(settings, db) as server:
        print("Inventory at", server.url, "- press Ctrl+C to stop.", flush=True)
        if settings.open_browser:
            webbrowser.open(server.url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            db.db.close()
