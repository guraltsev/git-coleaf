"""A small Overleaf over HTTP: what coleaf uses of the real one, with the failures worth testing."""

import hashlib
import io
import json
import re
import threading
import zipfile
from email.parser import BytesParser
from email.policy import HTTP
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

PROJECT = "0123456789abcdef01234567"


def hash_of(key, content):
    if key == "docs":
        return {}
    return {"hash": hashlib.sha1(b"blob %d\0" % len(content) + content).hexdigest()}


class FakeOverleaf:
    def __init__(self):
        self.files = {}  # path -> bytes
        self.folders = set()
        self.projects = [{"id": PROJECT, "name": "Paper", "lastUpdated": "2026-11-01T10:00:00Z"}]
        self.csrf = "token"
        self.logged_in = True
        self.fail_next = []  # status codes answered before anything else
        self.drop_from_zip = set()
        self.refuse = set()
        self.on_request = None  # called with (method, path) before each request
        self.log = []
        self.no_history = False
        self.lost = set()  # changes that the history does not count
        self.history = []  # (snapshot of the files) per version
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def answer(self, status, body=b"", kind="application/json", **headers):
                if isinstance(body, (dict, list)):
                    body = json.dumps(body).encode()
                elif isinstance(body, str):
                    body = body.encode()
                self.send_response(status)
                self.send_header("Content-Type", kind)
                self.send_header("Content-Length", str(len(body)))
                for key, value in headers.items():
                    self.send_header(key, value)
                self.end_headers()
                self.wfile.write(body)

            def handle_any(self):
                url = urlparse(self.path)
                self.body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
                fake.log.append((self.command, url.path))
                if fake.on_request:
                    fake.on_request(self.command, url.path)
                if fake.fail_next:
                    return self.answer(fake.fail_next.pop(0), **{"Retry-After": "0"})
                if url.path == "/login":
                    return self.answer(200, "log in")
                if not fake.logged_in:
                    return self.answer(302, Location="/login")
                if url.path.startswith("/socket.io/1/"):
                    return self.socket(url)
                if url.path.endswith("/updates"):
                    if fake.no_history:
                        return self.answer(404)
                    return self.answer(200, {"updates": fake.updates()})
                found = re.fullmatch(r"/Project/[0-9a-f]+/(doc|file)/(.+?)(/download)?", url.path)
                if found and self.command == "GET":
                    content = fake.files.get(found[2].removeprefix("id:"))
                    return self.answer(404) if content is None else self.answer(200, content, "text/plain")
                if url.path == "/project":
                    blob = json.dumps({"projects": fake.projects}).replace('"', "&quot;")
                    return self.answer(
                        200,
                        '<meta name="ol-csrfToken" content="%s">'
                        '<meta name="ol-prefetchedProjectsBlob" content="%s">' % (fake.csrf, blob),
                        "text/html",
                    )
                if self.command != "GET" and self.headers.get("X-Csrf-Token") != fake.csrf:
                    return self.answer(403)
                if url.path.endswith("/download/zip"):
                    return self.answer(200, fake.zip(), "application/zip")
                if url.path.endswith("/folder"):
                    data = json.loads(self.body)
                    parent = fake.folder_path(data["parent_folder_id"])
                    if parent + data["name"] in fake.files:
                        return self.answer(400, "duplicate")
                    fake.folders.add(parent + data["name"])
                    return self.answer(200, {"_id": "dir:" + parent + data["name"], "name": data["name"]})
                if url.path.endswith("/upload"):
                    return self.upload(url)
                found = re.fullmatch(r"/project/[0-9a-f]+/(doc|file|folder)/(.+)", url.path)
                if found and self.command == "DELETE":
                    return self.answer(204 if fake.delete(found[2]) else 404)
                return self.answer(404)

            do_GET = do_POST = do_DELETE = handle_any

            def socket(self, url):
                if url.path == "/socket.io/1/":
                    return self.answer(200, "sid:60:60:xhr-polling", "text/plain")
                event = "5:::" + json.dumps(
                    {"name": "joinProjectResponse", "args": [{"project": {"rootFolder": [fake.tree()]}}]}
                )
                return self.answer(200, event, "text/plain")

            def upload(self, url):
                message = BytesParser(policy=HTTP).parsebytes(
                    b"Content-Type: " + self.headers["Content-Type"].encode() + b"\r\n\r\n" + self.body
                )
                parts = {p.get_param("name", header="content-disposition"): p for p in message.iter_parts()}
                name = parts["name"].get_payload(decode=True).decode()
                folder = fake.folder_path(parse_qs(url.query)["folder_id"][0])
                if name in fake.refuse:
                    return self.answer(422, {"success": False, "error": "invalid_filename"})
                content = parts["qqfile"].get_payload(decode=True)
                if name.endswith((".tex", ".bib", ".txt")):
                    content = content.replace(b"\r\n", b"\n")  # as Overleaf stores documents
                fake.files[folder + name] = content
                return self.answer(200, {"success": True})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = "http://127.0.0.1:%d" % self.server.server_port
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    def folder_path(self, folder_id):
        return "" if folder_id == "root" else folder_id.removeprefix("dir:") + "/"

    def delete(self, entity_id):
        if entity_id.startswith("dir:"):
            path = entity_id[4:]
            for known in [f for f in self.files if f.startswith(path + "/")]:
                del self.files[known]
            self.folders = {f for f in self.folders if f != path and not f.startswith(path + "/")}
            return True
        return self.files.pop(entity_id.removeprefix("id:"), None) is not None

    def updates(self):
        """The history, newest first; changes made directly in `files` are noticed here, as a queue that is worked off."""
        last = self.history[-1][1] if self.history else {}
        paths = {p for p in {*last, *self.files} if last.get(p) != self.files.get(p)} - self.lost
        if paths or not self.history:
            self.history.append((paths, dict(self.files)))
        return [
            {"fromV": v, "toV": v + 1, "pathnames": sorted(p), "project_ops": [], "meta": {}}
            for v, (p, _) in reversed(list(enumerate(self.history)))
        ][:10]

    def zip(self):
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w") as archive:
            for path, content in self.files.items():
                if path not in self.drop_from_zip:
                    archive.writestr(path, content)
        return out.getvalue()

    def tree(self):
        root = {"_id": "root", "name": "rootFolder", "folders": [], "docs": [], "fileRefs": []}
        known = {"": root}

        def folder(path):
            if path not in known:
                parent, _, name = path.rpartition("/")
                known[path] = {"_id": "dir:" + path, "name": name, "folders": [], "docs": [], "fileRefs": []}
                folder(parent)["folders"].append(known[path])
            return known[path]

        for path in self.folders:
            folder(path)
        for path in self.files:
            parent, _, name = path.rpartition("/")
            key = "docs" if name.endswith((".tex", ".bib", ".txt")) else "fileRefs"
            folder(parent)[key].append({"_id": "id:" + path, "name": name, **hash_of(key, self.files[path])})
        return root
