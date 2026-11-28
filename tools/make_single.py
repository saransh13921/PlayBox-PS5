"""Packs the project into ONE self-extracting Python file: PlayBox.py"""
import base64, io, sys, zipfile, zlib
from pathlib import Path
root = Path(__file__).resolve().parent.parent
buf = io.BytesIO()
with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
    for f in ["main.py", "requirements.txt", "README.md", "run.bat", "build_exe.bat"] + [str(p.relative_to(root)) for d in ("app", "ui", "tools") for p in (root / d).rglob("*") if p.is_file() and "__pycache__" not in p.parts and p.suffix != ".pyc"]:
        z.write(root / f, f)
data = base64.b64encode(zlib.compress(buf.getvalue(), 9)).decode()
lines = "\n".join(data[i:i + 100] for i in range(0, len(data), 100))
loader = '''"""PlayBox - one-file launcher. Run:  python PlayBox.py
First run installs PySide6, psutil and pycaw if missing, unpacks itself to %LOCALAPPDATA%\\\\PlayBox\\\\app and starts."""
import base64, hashlib, io, os, subprocess, sys, zipfile, zlib
from pathlib import Path

DATA = """
__DATA__
"""


def deps():
    try:
        import PySide6, psutil  # noqa
    except ImportError:
        print("Installing PySide6, psutil and pycaw (first run only)...")
        pkgs = ["PySide6", "psutil"] + (["pycaw"] if sys.platform == "win32" else [])
        subprocess.check_call([sys.executable, "-m", "pip", "install", *pkgs])


def unpack():
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local") / "PlayBox" / "app"
    target = base / hashlib.md5(DATA.encode()).hexdigest()[:10]
    if not target.exists():
        raw = zlib.decompress(base64.b64decode("".join(DATA.split())))
        zipfile.ZipFile(io.BytesIO(raw)).extractall(target)
    return target


if __name__ == "__main__":
    t = unpack()
    if os.environ.get("PLAYBOX_EXTRACT_ONLY"):
        print(t)
        sys.exit(0)
    deps()
    sys.path.insert(0, str(t))
    os.chdir(t)
    import main
    main.main()
'''.replace("__DATA__", lines)
out = Path(sys.argv[1] if len(sys.argv) > 1 else root / "PlayBox.py")
out.write_text(loader, encoding="utf-8")
print("wrote", out, out.stat().st_size, "bytes")
