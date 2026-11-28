"""User data lives in %APPDATA%\\PlayBox (database, artwork, browser profile); photos in Pictures\\PlayBox."""
import os
from pathlib import Path

DATA = Path(os.environ.get("APPDATA") or (Path.home() / ".config")) / "PlayBox"
ART = DATA / "artwork"
WEB = DATA / "web"
PHOTOS = Path.home() / "Pictures" / "PlayBox"
DB_PATH = DATA / "playbox.db"


def ensure():
    for p in (ART, WEB, PHOTOS):
        p.mkdir(parents=True, exist_ok=True)
