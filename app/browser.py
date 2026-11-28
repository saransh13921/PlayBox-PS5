"""Full in-app browser (Chromium engine): tabs, address/search bar, bookmarks, history, find, zoom,
downloads, fullscreen video, persistent logins. Also hosts YouTube/Instagram/etc. and web/HTML games."""
import re
import webbrowser
from pathlib import Path

from PySide6.QtCore import Qt, QUrl, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineProfile
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QHBoxLayout, QLineEdit, QMenu, QMessageBox, QTabWidget, QToolButton, QVBoxLayout, QWidget

from . import db, paths

ENGINES = {"google": "https://www.google.com/search?q=", "bing": "https://www.bing.com/search?q=",
           "duckduckgo": "https://duckduckgo.com/?q="}
STYLE = ("QWidget{background:#0b0f1a;color:#e8ecff;font-size:14px}"
         "QLineEdit{background:#151b2e;border:1px solid #2a3350;border-radius:15px;padding:6px 14px}"
         "QToolButton{background:#151b2e;border:0;border-radius:14px;padding:6px 12px}QToolButton:hover{background:#26305a}"
         "QTabBar::tab{background:#121829;padding:8px 16px;border-top-left-radius:10px;border-top-right-radius:10px;margin-right:2px;max-width:230px}"
         "QTabBar::tab:selected{background:#26305a}QTabWidget::pane{border:0}"
         "QMenu{background:#121829;border:1px solid #2a3350}QMenu::item{padding:6px 18px}QMenu::item:selected{background:#26305a}")


def make_profile(parent):
    p = QWebEngineProfile("PlayBoxBrowser", parent)
    p.setPersistentStoragePath(str(paths.WEB))
    p.setCachePath(str(paths.DATA / "webcache"))
    p.setPersistentCookiesPolicy(QWebEngineProfile.PersistentCookiesPolicy.ForcePersistentCookies)
    # look like a normal Chrome (some sites refuse the 'QtWebEngine' token)
    p.setHttpUserAgent(re.sub(r"QtWebEngine/\S+\s?", "", p.httpUserAgent()))
    return p


class WebPage(QWebEnginePage):
    def __init__(self, profile, owner):
        super().__init__(profile, owner)
        self.owner = owner
        self.fullScreenRequested.connect(self._fs)
        if hasattr(self, "permissionRequested"):
            self.permissionRequested.connect(self._perm_new)
        else:
            self.featurePermissionRequested.connect(self._perm_old)

    def createWindow(self, _type):
        return self.owner.add_tab().page()

    def _fs(self, req):
        req.accept()
        self.owner.set_fullscreen(req.toggleOn())

    def _ask(self, what, host):
        return QMessageBox.question(self.owner, "Permission", f"Allow {host} to use: {what}?") == QMessageBox.StandardButton.Yes

    def _perm_new(self, perm):
        n = getattr(perm.permissionType(), "name", str(perm.permissionType()))
        if "Notification" in n:
            return perm.deny()
        perm.grant() if self._ask(n, perm.origin().host()) else perm.deny()

    def _perm_old(self, origin, feature):
        P = QWebEnginePage.PermissionPolicy
        ok = self._ask("camera / microphone / location", origin.host())
        self.setFeaturePermission(origin, feature, P.PermissionGrantedByUser if ok else P.PermissionDeniedByUser)


class BrowserWidget(QWidget):
    closed = Signal()

    def __init__(self, win):
        super().__init__(win)
        self.win, self.profile, self.kiosk = win, make_profile(self), False
        self.profile.downloadRequested.connect(self._download)
        self.setStyleSheet(STYLE)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.bar = QWidget()
        bl = QHBoxLayout(self.bar)
        bl.setContentsMargins(8, 6, 8, 6)

        def tb(text, fn, tip=""):
            b = QToolButton()
            b.setText(text)
            b.setToolTip(tip)
            b.clicked.connect(fn)
            bl.addWidget(b)
            return b
        tb("◀ PlayBox", self.closed.emit, "Back to PlayBox (F9)")
        tb("←", lambda: self.cur().back(), "Back")
        tb("→", lambda: self.cur().forward(), "Forward")
        tb("⟳", lambda: self.cur().reload(), "Reload (F5)")
        self.addr = QLineEdit()
        self.addr.setPlaceholderText("Search or type a web address")
        self.addr.returnPressed.connect(self.go)
        bl.addWidget(self.addr, 1)
        self.star = tb("☆", self.toggle_star, "Bookmark (Ctrl+D)")
        tb("＋", lambda: self.add_tab(self.home_url()), "New tab (Ctrl+T)")
        tb("🔍", self.toggle_find, "Find in page (Ctrl+F)")
        tb("−", lambda: self.zoom(-0.1), "Zoom out")
        tb("＋", lambda: self.zoom(0.1), "Zoom in")
        tb("Chrome", self.external, "Open this page in your normal browser")
        self.menu_btn = tb("☰", lambda: None)
        self.menu = QMenu(self)
        self.menu.aboutToShow.connect(self._fill_menu)
        self.menu_btn.setMenu(self.menu)
        self.menu_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.find = QLineEdit()
        self.find.setPlaceholderText("Find in page - Enter for next, Esc to close")
        self.find.hide()
        self.find.returnPressed.connect(lambda: self.cur().findText(self.find.text()))
        self.tabs = QTabWidget()
        self.tabs.setTabsClosable(True)
        self.tabs.setDocumentMode(True)
        self.tabs.tabCloseRequested.connect(self.close_tab)
        self.tabs.currentChanged.connect(self._changed)
        for w in (self.bar, self.find, self.tabs):
            lay.addWidget(w)
        for key, fn in (("Ctrl+T", lambda: self.add_tab(self.home_url())), ("Ctrl+W", lambda: self.close_tab(self.tabs.currentIndex())),
                        ("Ctrl+L", lambda: (self.addr.setFocus(), self.addr.selectAll())), ("Ctrl+F", self.toggle_find),
                        ("Ctrl+D", self.toggle_star), ("F5", lambda: self.cur().reload()), ("F9", self.closed.emit),
                        ("Ctrl+Home", self.closed.emit), ("Ctrl+=", lambda: self.zoom(0.1)), ("Ctrl+-", lambda: self.zoom(-0.1)),
                        ("Alt+Left", lambda: self.cur().back()), ("Alt+Right", lambda: self.cur().forward())):
            QShortcut(QKeySequence(key), self, activated=fn)

    # ---- tabs ----
    def cur(self):
        return self.tabs.currentWidget()

    def add_tab(self, url=None):
        v = QWebEngineView()
        v.setPage(WebPage(self.profile, self))
        v.titleChanged.connect(lambda t, v=v: self._title(v, t))
        v.iconChanged.connect(lambda ic, v=v: self.tabs.setTabIcon(self.tabs.indexOf(v), ic))
        v.urlChanged.connect(lambda u, v=v: self._url(v, u))
        v.loadFinished.connect(lambda ok, v=v: ok and db.add_history(v.url().toString(), v.title()))
        i = self.tabs.addTab(v, "New tab")
        self.tabs.setCurrentIndex(i)
        if url:
            v.load(QUrl(url))
        return v

    def close_tab(self, i):
        w = self.tabs.widget(i)
        self.tabs.removeTab(i)
        if w:
            w.deleteLater()
        if self.tabs.count() == 0:
            self.closed.emit()

    def _title(self, v, t):
        i = self.tabs.indexOf(v)
        if i >= 0:
            self.tabs.setTabText(i, (t or "New tab")[:28])

    def _url(self, v, u):
        if v is self.cur():
            self.addr.setText(u.toString())
            self.star.setText("★" if db.is_bookmarked(u.toString()) else "☆")

    def _changed(self, _i):
        v = self.cur()
        if v:
            self._url(v, v.url())

    # ---- actions ----
    def home_url(self):
        return db.get_setting("homepage") or "https://www.google.com/"

    def open(self, url, kiosk=False):
        self.set_kiosk(kiosk)
        for i in range(self.tabs.count()):  # reuse a tab that already shows this site
            if self.tabs.widget(i).url().host() == QUrl(url).host() and not kiosk:
                self.tabs.setCurrentIndex(i)
                return
        self.add_tab(url)

    def set_kiosk(self, on):
        self.kiosk = on
        for w in self.bar.findChildren(QToolButton):
            if w.text() not in ("◀ PlayBox", "⟳", "Chrome"):
                w.setVisible(not on)
        self.addr.setVisible(not on)
        self.tabs.tabBar().setVisible(not on)

    def go(self):
        t = self.addr.text().strip()
        if not t:
            return
        if re.match(r"^[a-z]+://", t):
            url = t
        elif " " not in t and ("." in t or t.startswith("localhost")):
            url = "https://" + t
        else:
            url = ENGINES.get(db.get_setting("search", "google"), ENGINES["google"]) + QUrl.toPercentEncoding(t).data().decode()
        self.cur().load(QUrl(url))

    def toggle_star(self):
        v = self.cur()
        if v:
            on = db.toggle_bookmark(v.url().toString(), v.title())
            self.star.setText("★" if on else "☆")

    def toggle_find(self):
        self.find.setVisible(not self.find.isVisible())
        if self.find.isVisible():
            self.find.setFocus()
        else:
            self.cur().findText("")

    def zoom(self, d):
        v = self.cur()
        v.setZoomFactor(max(0.3, min(4.0, v.zoomFactor() + d)))

    def external(self):
        webbrowser.open(self.cur().url().toString())

    def set_fullscreen(self, on):
        self.bar.setVisible(not on and not self.kiosk or (not on and self.kiosk))
        self.tabs.tabBar().setVisible(not on and not self.kiosk)
        self.win.showFullScreen() if on else self.win.restore_screen()

    def _fill_menu(self):
        m = self.menu
        m.clear()
        bm = m.addMenu("Bookmarks")
        for b in db.bookmarks()[:30]:
            bm.addAction(b["title"][:50] or b["url"], lambda u=b["url"]: self.add_tab(u))
        if not bm.actions():
            bm.addAction("No bookmarks yet").setEnabled(False)
        hm = m.addMenu("History")
        for h in db.history(20):
            hm.addAction((h["title"] or h["url"])[:50], lambda u=h["url"]: self.add_tab(u))
        hm.addSeparator()
        hm.addAction("Clear history", db.clear_history)
        for k in ENGINES:
            m.addAction(("● " if db.get_setting("search", "google") == k else "   ") + "Search with " + k.title(), lambda k=k: db.set_setting("search", k))
        m.addAction("Set this page as homepage", lambda: db.set_setting("homepage", self.cur().url().toString()))

    def _download(self, d):
        dl = Path.home() / "Downloads"
        dl.mkdir(exist_ok=True)
        d.setDownloadDirectory(str(dl))
        d.accept()
