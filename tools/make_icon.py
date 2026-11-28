"""Creates ui/logo.ico from ui/logo.svg (run by build_exe.bat)."""
from pathlib import Path
from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtSvg import QSvgRenderer

app = QGuiApplication([])
ui = Path(__file__).resolve().parent.parent / "ui"
img = QImage(256, 256, QImage.Format.Format_ARGB32)
img.fill(Qt.GlobalColor.transparent)
p = QPainter(img)
QSvgRenderer(str(ui / "logo.svg")).render(p, QRectF(0, 0, 256, 256))
p.end()
print("ico written" if img.save(str(ui / "logo.ico")) else "could not write ico")
