"""Regenerate the app icon files in nucedit/resources from nucedit.icons.paint_app_icon.

    python tools/make_icons.py      (needs PyQt6 and Pillow)
Writes icon.png (1024 px), icon.icns (macOS) and icon.ico (Windows).
"""
import os
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from PyQt6.QtWidgets import QApplication  # noqa: E402

app = QApplication(sys.argv)
from PIL import Image  # noqa: E402

from nucedit.icons import app_icon_pixmap  # noqa: E402

out = os.path.join(os.path.dirname(__file__), "..", "nucedit", "resources")
tmp = {}
for size in (16, 32, 48, 64, 128, 256, 512, 1024):
    path = os.path.join(out, f"_icon_{size}.png")
    app_icon_pixmap(size).save(path)
    tmp[size] = path

big = Image.open(tmp[1024]).convert("RGBA")
big.save(os.path.join(out, "icon.png"))
big.save(os.path.join(out, "icon.icns"), sizes=[(16, 16), (32, 32), (64, 64), (128, 128), (256, 256), (512, 512), (1024, 1024)])
Image.open(tmp[256]).convert("RGBA").save(os.path.join(out, "icon.ico"),
                                          sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
for p in tmp.values():
    os.remove(p)
print("wrote icon.png, icon.icns, icon.ico to", os.path.abspath(out))
