"""From a saved login to a `Client`."""

import re
from urllib.parse import quote

from coleaf import logins
from coleaf.client import COOKIE, Client, NotLoggedIn, OverleafError


def open_client(path):
    """Return a client for the login in `path`, which keeps that file up to date."""
    found = logins.load(path)
    if found is None:
        raise NotLoggedIn(f"There is no saved login ({path}).")
    return Client(*found, save=lambda cookie, csrf: logins.save(path, cookie, csrf))


class Connection(Client):
    """A client that notes its first successful request as a use of yours (see `keepalive`)."""

    used = None

    def _request(self, *args, **kwargs):
        response = super()._request(*args, **kwargs)
        if self.used is not None:
            logins.remember(self.used)
            self.used = None
        return response


def connect():
    """Return a client for the login of this repository or the global one."""
    path = logins.path_in_use()
    found = logins.load(path)
    if found is None:
        raise NotLoggedIn("You are not logged in to Overleaf.")
    client = Connection(*found, save=lambda cookie, csrf: logins.save(path, cookie, csrf))
    client.used = path
    return client


def is_valid(path):
    """Use a login once; return whether Overleaf accepts it. Raises if that cannot be found out."""
    try:
        open_client(path).projects()
    except NotLoggedIn:
        return False
    return True


def read_pasted(text):
    """Return the cookie in what somebody pasted: its value, `name=value`, or a whole Cookie line."""
    text = text.strip().strip("\"'")
    found = re.search(rf"(?:^|[\s;:]){COOKIE}\s*[=:\t ]\s*\"?([^;\s\"]+)", text)
    value = found[1] if found else text
    if value.startswith("s:"):  # shown decoded by the browser
        value = quote(value, safe="!'()*-._~")
    if not re.fullmatch(r"s%3A[\w.%~!'()*+/=-]{20,}", value, re.IGNORECASE):
        raise OverleafError(f"That is not the value of the cookie {COOKIE}: it starts with s%3A and is one long word.")
    return value


def log_in(path, pasted):
    """Check a pasted cookie with Overleaf and save it; return the number of projects it gives access to."""
    client = Client(read_pasted(pasted))
    try:
        number = len(client.projects())
    except NotLoggedIn as exc:
        raise OverleafError("Overleaf does not accept that cookie. Log in in the browser and copy it again.") from exc
    logins.save(path, *client.session)
    logins.remember(path)
    return number
