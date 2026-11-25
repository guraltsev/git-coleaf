"""From a saved login to a `Client`."""

from coleaf import logins
from coleaf.client import Client, NotLoggedIn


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
