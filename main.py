"""PlayBox - game console launcher for Windows (PySide6 + Chromium)."""
import os
import sys
from pathlib import Path

os.environ.setdefault("QTWEBENGINE_CHROMIUM_FLAGS", "--ignore-gpu-blocklist --enable-gpu-rasterization --enable-zero-copy "
                      "--autoplay-policy=no-user-gesture-required")

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QIcon
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QApplication, QMainWindow, QStackedWidget

from app import db, paths
from app.bridge import Bridge
from app.browser import BrowserWidget


def resource(rel):
    return Path(getattr(sys, "_MEIPASS", Path(__file__).parent)) / rel


class UiPage(QWebEnginePage):
    """The PlayBox interface itself: allowed to use the camera (for the Media > Camera preview)."""

    def __init__(self, parent):
        super().__init__(parent)
        if hasattr(self, "permissionRequested"):
            self.permissionRequested.connect(self._new)
        else:
            self.featurePermissionRequested.connect(self._old)

    def _new(self, perm):
        n = getattr(perm.permissionType(), "name", str(perm.permissionType()))
        perm.grant() if "Media" in n else perm.deny()

    def _old(self, origin, feature):
        P, F = QWebEnginePage.PermissionPolicy, QWebEnginePage.Feature
        ok = feature in (F.MediaVideoCapture, F.MediaAudioCapture, F.MediaAudioVideoCapture)
        self.setFeaturePermission(origin, feature, P.PermissionGrantedByUser if ok else P.PermissionDeniedByUser)

    def javaScriptConsoleMessage(self, level, msg, line, src):
        print(f"[ui] {msg} ({src}:{line})")


class Main(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PlayBox")
        self.setWindowIcon(QIcon(str(resource("ui/logo.svg"))))
        self.stack = QStackedWidget()
        self.setCentralWidget(self.stack)
        self.ui = QWebEngineView()
        self.ui.setPage(UiPage(self.ui))
        st = self.ui.settings()
        st.setAttribute(QWebEngineSettings.WebAttribute.PlaybackRequiresUserGesture, False)
        st.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        st.setAttribute(QWebEngineSettings.WebAttribute.ShowScrollBars, False)
        self.ui.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.browser = BrowserWidget(self)
        self.browser.closed.connect(self.show_ui)
        self.stack.addWidget(self.ui)
        self.stack.addWidget(self.browser)
        self.bridge = Bridge(self)
        ch = QWebChannel(self.ui.page())
        ch.registerObject("bridge", self.bridge)
        self.ui.page().setWebChannel(ch)
        self._ch = ch
        self.ui.load(QUrl.fromLocalFile(str(resource("ui/index.html"))))
        self._was_full = True

    def show_browser(self, url, kiosk=False):
        self.browser.open(url, kiosk)
        self.stack.setCurrentWidget(self.browser)
        self.bridge.music.duck() if db.get_setting("duck_music", "1") == "1" else None

    def show_ui(self):
        self.stack.setCurrentWidget(self.ui)
        self.ui.setFocus()
        self.bridge.music.restore()
        self.bridge.embedClosed.emit()

    def restore_screen(self):
        self.showFullScreen() if self._was_full else self.showNormal()

    def changeEvent(self, e):
        if not self.isMinimized():
            self._was_full = self.isFullScreen()
        super().changeEvent(e)


def main():
    paths.ensure()
    db.init()
    app = QApplication(sys.argv)
    app.setApplicationName("PlayBox")
    app.setWindowIcon(QIcon(str(resource("ui/logo.svg"))))
    w = Main()
    w.resize(1280, 720)
    w.showFullScreen() if db.get_setting("fullscreen", "1") == "1" else w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
