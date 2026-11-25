"""The login window: Overleaf's own login page in a small browser. The only module that needs PySide6.

Based on overleaf-sync by Moritz Glöckl and contributors (MIT License).
"""

from pathlib import Path

import shiboken6
from PySide6.QtCore import QCoreApplication, QTimer, QUrl
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow

# Where to get the CSRF Token and where to send the login request to
LOGIN_URL = "https://www.overleaf.com/login"
PROJECT_URL = "https://www.overleaf.com/project"  # The dashboard URL

# JS snippet to extract the csrfToken
JAVASCRIPT_CSRF_EXTRACTOR = "document.getElementsByName('ol-csrfToken')[0].content"
# Name of the cookies we want to extract
COOKIE_NAMES = ["overleaf_session2"]


class OlBrowserLoginWindow(QMainWindow):
    """
    Overleaf Browser Login Utility
    Opens a browser window to securely login the user and returns relevant login data.
    """

    def __init__(self, *args, profile_dir: Path | None = None, **kwargs):
        super().__init__(*args, **kwargs)

        self.webview = QWebEngineView()

        self._cookies = {}
        self._csrf = ""
        self._login_success = False
        self._finishing_login = False

        # The profile is owned by the window, not the view, so that dispose()
        # can delete the page before the profile.
        if profile_dir is not None:
            profile_dir = Path(profile_dir)
            profile_dir.mkdir(parents=True, exist_ok=True)
            self.profile = QWebEngineProfile("git-coleaf", self)
            self.profile.setPersistentStoragePath(str(profile_dir))
            self.profile.setCachePath(str(profile_dir / "cache"))
            self.profile.setPersistentCookiesPolicy(QWebEngineProfile.ForcePersistentCookies)
        else:
            self.profile = QWebEngineProfile(self)
            self.profile.setPersistentCookiesPolicy(QWebEngineProfile.NoPersistentCookies)
        self.cookie_store = self.profile.cookieStore()
        self.cookie_store.cookieAdded.connect(self.handle_cookie_added)
        self.cookie_store.cookieRemoved.connect(self.handle_cookie_removed)

        self.profile.settings().setAttribute(QWebEngineSettings.JavascriptEnabled, True)

        webpage = QWebEnginePage(self.profile, self)
        self._page = webpage
        self.webview.setPage(webpage)
        self.webview.load(QUrl.fromUserInput(LOGIN_URL))
        self.webview.loadFinished.connect(self.handle_load_finished)

        self.setCentralWidget(self.webview)
        self.resize(600, 700)

    def handle_load_finished(self):
        if self.webview.url().toString() == PROJECT_URL and not self._finishing_login:
            self._finishing_login = True
            # The old flow navigated through a dashboard project link that is
            # no longer present. The dashboard itself contains the CSRF token.
            self.webview.page().runJavaScript(JAVASCRIPT_CSRF_EXTRACTOR, 0, self._finish_login)

    def _finish_login(self, csrf):
        self._csrf = csrf or ""
        # Ensure cookieAdded has delivered the authenticated session before
        # closing the temporary browser profile.
        self.cookie_store.loadAllCookies()

        def quit_after_cookie_delivery():
            self._login_success = bool(self._csrf and self._cookies.get("overleaf_session2"))
            QCoreApplication.quit()

        QTimer.singleShot(500, quit_after_cookie_delivery)

    def handle_cookie_added(self, cookie):
        cookie_name = cookie.name().data().decode("utf-8")
        if cookie_name in COOKIE_NAMES:
            self._cookies[cookie_name] = cookie.value().data().decode("utf-8")

    def handle_cookie_removed(self, cookie):
        # A persisted profile replays old cookies and may overwrite them; do not
        # keep a value the browser has since dropped or replaced.
        cookie_name = cookie.name().data().decode("utf-8")
        if cookie_name in COOKIE_NAMES and self._cookies.get(cookie_name) == cookie.value().data().decode("utf-8"):
            del self._cookies[cookie_name]

    def dispose(self):
        """Delete view, page and profile in that order.

        Qt flushes a persistent profile's cookies to disk when the profile is
        destroyed, and complains if the page outlives it.
        """
        for obj in (self.webview, self._page, self.profile):
            if shiboken6.isValid(obj):
                shiboken6.delete(obj)

    @property
    def cookies(self):
        return self._cookies

    @property
    def csrf(self):
        return self._csrf

    @property
    def login_success(self):
        return self._login_success


def login(profile_dir: Path | None = None):
    """Open the login window; persist the browser state in profile_dir if set."""
    from PySide6.QtCore import QLoggingCategory

    QLoggingCategory.setFilterRules("qt.webenginecontext.info=false")

    app = QApplication([])
    ol_browser_login_window = OlBrowserLoginWindow(profile_dir=profile_dir)
    ol_browser_login_window.show()
    app.exec()

    success = ol_browser_login_window.login_success
    dat = {"cookie": dict(ol_browser_login_window.cookies), "csrf": ol_browser_login_window.csrf}
    ol_browser_login_window.dispose()
    del ol_browser_login_window, app

    if not success:
        return None

    return dat["cookie"]["overleaf_session2"], dat["csrf"]
