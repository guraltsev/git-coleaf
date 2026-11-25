"""The undocumented interface of Overleaf's web site: everything that breaks when Overleaf changes is here.

Based on overleaf-sync by Moritz Glöckl and contributors (MIT License).
"""

import json
import time
from urllib.parse import urlparse

import requests as reqs
from bs4 import BeautifulSoup

from coleaf import __version__

BASE_URL = "https://www.overleaf.com"
COOKIE = "overleaf_session2"
COOKIE_DOMAIN = ".overleaf.com"
PATH_SEP = "/"
# Seconds to wait for a connection and between two pieces of an answer.
TIMEOUT = (15, 120)
# How often a request is tried when the network or the server fails.
ATTEMPTS = 4


class OverleafError(RuntimeError):
    """Overleaf refused a request or answered something unexpected."""


class NotLoggedIn(OverleafError):
    """There is no valid login."""


class Client:
    """One login. `save(cookie, csrf)` is called when Overleaf replaces the cookie."""

    def __init__(self, cookie, csrf="", save=None):
        self._csrf = csrf
        self._save = save
        self.note = lambda message: None  # told what takes time
        self.state = ""  # what the current request waits for
        self._cookie = cookie
        self._session = reqs.Session()
        self._session.headers.update({"User-Agent": f"Mozilla/5.0 (compatible; git-coleaf/{__version__})"})
        self._session.cookies.set(COOKIE, cookie, domain=COOKIE_DOMAIN, path="/")

    @property
    def session(self):
        """The cookie and the CSRF token as they are now."""
        return self._cookie, self._csrf

    def _save_rotated_cookie(self, response):
        """Keep a new cookie. An error or the login page may carry that of an anonymous session, so these do not count."""
        if response.status_code >= 400 or urlparse(response.url).path.rstrip("/") == "/login":
            return
        current = self._session.cookies.get(COOKIE, domain=COOKIE_DOMAIN)
        if current and current != self._cookie:
            self._cookie = current
            try:
                if self._save:
                    self._save(current, self._csrf)
            except OSError:
                pass  # failing to store it must not fail the request

    def _request(self, method, url, *, accept=(), attempts=ATTEMPTS, **kwargs):
        """Send a request; retry what is temporary and raise on what is not.

        Every request made here may be repeated: reading, setting a file to a
        content, deleting an entity by id. Status codes in `accept` are returned
        to the caller. A POST or DELETE carries the CSRF token, which is fetched
        again once if Overleaf rejects it. `files` is a function, called anew
        for each try.
        """
        refreshed = False
        attempt = 0
        files = kwargs.pop("files", None)
        while True:
            attempt += 1
            if method != "GET":
                if not self._csrf:
                    self.projects()
                kwargs["headers"] = {**kwargs.get("headers", {}), "X-Csrf-Token": self._csrf or ""}
            kwargs.setdefault("timeout", TIMEOUT)
            extra = {"files": files()} if files else {}
            try:
                self.state = "no answer yet"
                response = self._session.request(method, url, stream=True, **kwargs, **extra)
                self._receive(response)
            except (reqs.ConnectionError, reqs.Timeout, reqs.exceptions.ChunkedEncodingError) as exc:
                if attempt >= attempts:
                    raise OverleafError(f"Overleaf cannot be reached: {exc}") from exc
                self._pause(attempt, "Overleaf cannot be reached")
                continue
            self._save_rotated_cookie(response)
            if response.status_code in accept:
                return response
            if urlparse(response.url).path.rstrip("/") == "/login" or response.status_code == 401:
                raise NotLoggedIn("The saved Overleaf login has expired or is no longer valid.")
            if response.status_code == 403 and method != "GET" and not refreshed:
                refreshed = True
                self.projects()  # also reads the current CSRF token
                continue
            if response.status_code in (429, 500, 502, 503, 504) and attempt < attempts:
                self._pause(
                    attempt, f"Overleaf answered HTTP {response.status_code}", response.headers.get("Retry-After")
                )
                continue
            if not response.ok:
                raise OverleafError(
                    f"{method} {urlparse(url).path} failed: HTTP {response.status_code}{self._error_text(response)}"
                )
            return response

    def _receive(self, response):
        """Read the answer, and keep `state` up to date while it arrives."""
        chunks, received = [], 0
        self.state = "answered, no data yet"
        for chunk in response.iter_content(65536):
            chunks.append(chunk)
            received += len(chunk)
            self.state = f"{received / 1e6:.1f} MB received"
        response._content = b"".join(chunks)  # what requests itself does, without telling anybody
        self.state = ""

    def _pause(self, attempt, why, retry_after=None):
        """Wait before the next try: what the server asks for, else longer each time."""
        try:
            seconds = float(retry_after)
        except (TypeError, ValueError):
            seconds = 2**attempt
        seconds = max(0.0, min(seconds, 60.0))
        self.note(f"{why}; trying again in {seconds:.0f} s (try {attempt + 1} of {ATTEMPTS})")
        time.sleep(seconds)

    @staticmethod
    def _error_text(response):
        """Return the error an answer names, for a message."""
        try:
            found = response.json()
        except ValueError:
            return ""
        text = found.get("error") if isinstance(found, dict) else None
        return f" ({text})" if text else ""

    def projects(self):
        """Return the active projects: dicts with `id` and `name`."""
        response = self._request("GET", BASE_URL + "/project")
        page = BeautifulSoup(response.content, "html.parser")
        token = page.find("meta", {"name": "ol-csrfToken"})
        if token is not None and token.get("content"):
            self._csrf = token["content"]
        blob = page.find("meta", {"name": "ol-prefetchedProjectsBlob"})
        try:
            found = json.loads(blob["content"])["projects"]
            return [p for p in found if not p.get("archived") and not p.get("trashed")]
        except (KeyError, TypeError, ValueError) as exc:
            raise OverleafError(
                "Overleaf's list of projects cannot be read; it may have changed, or shows a CAPTCHA."
            ) from exc

    def download_project(self, project_id):
        """Return the project as the bytes of a ZIP file."""
        r = self._request("GET", f"{BASE_URL}/project/{project_id}/download/zip")
        if not r.content.startswith(b"PK"):
            raise OverleafError("Overleaf did not answer with a ZIP file.")
        return r.content

    def updates(self, project_id, number=1):
        """Return the latest entries of the project's history, newest first; None if it cannot be read."""
        url = f"{BASE_URL}/project/{project_id}/updates"
        try:
            found = self._request("GET", url, params={"min_count": number}, attempts=1).json()["updates"]
            if all(isinstance(u["fromV"], int) and isinstance(u["toV"], int) for u in found):
                return found
        except NotLoggedIn:
            raise
        except (OverleafError, KeyError, TypeError, ValueError):
            pass  # e.g. not for this kind of access; then everything is downloaded
        return None

    def version(self, project_id):
        """Return the version of the project in its history; None if it is not known."""
        found = self.updates(project_id)
        return found[0]["toV"] if found else None

    def changed_since(self, project_id, version):
        """Return the current version and the paths changed since `version` (perhaps more); None if not known."""
        found = self.updates(project_id, 10)
        if not found:
            return None
        paths, oldest = set(), found[0]["toV"]
        for entry in found:
            if oldest <= version:
                break
            paths.update(entry.get("pathnames") or [])
            for operation in entry.get("project_ops") or []:
                for what in ("add", "remove", "rename"):
                    for key in ("pathname", "newPathname"):
                        if isinstance(operation.get(what), dict) and key in operation[what]:
                            paths.add(operation[what][key])
            oldest = entry["fromV"]
        return (found[0]["toV"], {path.lstrip("/") for path in paths}) if oldest <= version else None

    def read_doc(self, project_id, doc_id):
        """Return the current text of a document, as bytes."""
        return self._request("GET", f"{BASE_URL}/Project/{project_id}/doc/{doc_id}/download").content

    def read_file(self, project_id, file_id):
        """Return a file that is not a document."""
        return self._request("GET", f"{BASE_URL}/Project/{project_id}/file/{file_id}").content

    def create_folder(self, project_id, parent_folder_id, folder_name):
        """Create a folder and return its entry (with `_id`)."""
        r = self._request(
            "POST",
            f"{BASE_URL}/project/{project_id}/folder",
            json={"parent_folder_id": parent_folder_id, "name": folder_name},
        )
        folder = r.json()
        for kind in ("folders", "docs", "fileRefs"):
            folder.setdefault(kind, [])
        return folder

    def project_tree(self, project_id):
        """
        Return the details of a project, with its file tree (`rootFolder`).
        """

        # Overleaf Cloud still serves Socket.IO 0.9 for the editor.  The
        # third-party Python socketIO-client package has changed protocols
        # across releases, so use the small, documented-by-the-server polling
        # exchange directly. This avoids both stale GCLB affinity cookies and
        # failed WebSocket upgrades behind proxies.
        socket_url = BASE_URL + "/socket.io/1/"
        handshake = self._request("GET", socket_url, params={"t": int(time.time() * 1000), "projectId": project_id})
        session_id = handshake.text.split(":", 1)[0]
        if not session_id:
            raise OverleafError("Overleaf returned an invalid Socket.IO handshake.")

        polling_url = socket_url + "xhr-polling/" + session_id
        deadline = time.monotonic() + 15
        try:
            while time.monotonic() < deadline:
                try:
                    response = self._session.get(
                        polling_url, params={"t": int(time.time() * 1000)}, timeout=max(1, deadline - time.monotonic())
                    )
                    response.raise_for_status()
                except reqs.RequestException as exc:
                    raise OverleafError(f"The file tree could not be read: {exc}") from exc
                for packet in self._socketio_packets(response.content):
                    if not packet.startswith("5:::"):
                        continue
                    event = json.loads(packet[4:])
                    if event.get("name") != "joinProjectResponse":
                        continue
                    args = event.get("args", [])
                    if args and isinstance(args[0], dict):
                        project = args[0].get("project")
                        if isinstance(project, dict):
                            return project
        finally:
            # Tell the server this short-lived polling connection is done.
            try:
                self._session.post(
                    polling_url,
                    params={"t": int(time.time() * 1000)},
                    data="0::",
                    headers={"Content-Type": "text/plain"},
                    timeout=5,
                )
            except reqs.RequestException:
                pass

        raise OverleafError("Timed out while retrieving the Overleaf project file tree.")

    @staticmethod
    def _socketio_packets(payload):
        """Decode Socket.IO 0.9 polling frames into text packets."""
        delimiter = b"\xef\xbf\xbd"
        packets = []
        position = 0
        while position < len(payload):
            if not payload.startswith(delimiter, position):
                packets.append(payload[position:].decode("utf-8"))
                break
            position += len(delimiter)
            length_end = payload.find(delimiter, position)
            if length_end < 0:
                raise OverleafError("Overleaf returned a malformed Socket.IO frame.")
            try:
                length = int(payload[position:length_end])
            except ValueError as exc:
                raise OverleafError("Overleaf returned a malformed Socket.IO frame length.") from exc
            position = length_end + len(delimiter)
            packet = payload[position : position + length]
            if len(packet) != length:
                raise OverleafError("Overleaf returned a truncated Socket.IO frame.")
            packets.append(packet.decode("utf-8"))
            position += length
        return packets

    def upload_file(self, project_id, tree, path, content):
        """Set the file `path` of the project to `content` (bytes).

        Missing folders are created (and added to `tree`). An existing
        file of that name is replaced; Overleaf keeps its history.
        """
        *folders, name = path.split(PATH_SEP)
        folder = tree["rootFolder"][0]
        for part in folders:
            found = next((f for f in folder["folders"] if f["name"] == part), None)
            if found is None:
                found = self.create_folder(project_id, folder["_id"], part)
                folder["folders"].append(found)
            folder = found
        r = self._request(
            "POST",
            f"{BASE_URL}/project/{project_id}/upload",
            params={"folder_id": folder["_id"]},
            data={"relativePath": "null", "name": name},
            files=lambda: {"qqfile": (name, content)},
            accept=(400, 422),
        )
        try:
            success = r.ok and r.json().get("success")
        except ValueError:
            success = False
        if not success:
            raise OverleafError(
                "Overleaf did not accept {}{}".format(path, self._error_text(r) or f" (HTTP {r.status_code})")
            )

    def delete_entity(self, project_id, kind, entity_id):
        """Delete a `doc`, `file` or `folder`; one that is gone already is fine."""
        self._request("DELETE", f"{BASE_URL}/project/{project_id}/{kind}/{entity_id}", accept=(404,))
