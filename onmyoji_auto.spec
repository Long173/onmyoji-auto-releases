# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller spec for Onmyoji Tool.

    pip install pyinstaller
    pyinstaller onmyoji_auto.spec --noconfirm

Produces `dist/Onmyoji Tool/` — a folder holding the .exe and `_internal/`,
no console. `tools/publish_release.py` zips it for distribution.

The spec filename keeps its old spelling so existing build scripts and muscle
memory still work; only the produced .exe carries the new name.

What goes in, and why:

* `assets/fonts` — the three typefaces are not on a stock Windows install.
* `screenshots` — the templates the raid loop matches against.
* `wiki/assets` — the Flutter project's dataset and artwork, so the wiki works
  on a machine that has no checkout next to it. Roughly 14 MB of the build.

Logs, caches and `.env` are written beside the .exe, never into the extracted
bundle: see `paths.py`.
"""
import os
from pathlib import Path

ROOT = Path(os.getcwd()).resolve()
SOURCE = ROOT / "src"
WIKI = ROOT.parent / "onmyoji_wiki" / "assets"

# ── what Windows says about the .exe ────────────────────────────────────────
#
# Read out of `theme.py` rather than written here as well: two places holding
# the version is two places to forget, and the one that gets forgotten is the
# one nobody looks at.
#
# This is what Task Manager's Startup tab, the Details tab and the file's
# Properties dialog read. Without it the Publisher column is blank and the app
# is listed by bare filename. Measured on this machine: Task Manager names a
# startup entry after the *executable in the command*, cut at the first unquoted
# space — not after the registry value, and not after a Startup-folder
# shortcut's name — so a build launched through `pythonw.exe` shows "pythonw"
# whatever else is done. The packaged .exe is the only thing that fixes it.
_version_source = (SOURCE / "theme.py").read_text(encoding="utf-8")
APP_VERSION = next(
    line.split("=", 1)[1].strip().strip('"')
    for line in _version_source.splitlines()
    if line.startswith("APP_VERSION")
)
# Windows wants exactly four numbers.
_numbers = tuple(int(part) for part in APP_VERSION.split(".")) + (0, 0, 0, 0)
VERSION_NUMBERS = _numbers[:4]

datas = [
    (str(ROOT / "assets" / "fonts"), "assets/fonts"),
    # The demon-fire orb beside a skill's cost, cut from the game itself.
    (str(ROOT / "assets" / "icons"), "assets/icons"),
    (str(ROOT / "screenshots"), "screenshots"),
]

# The licence travels with the build. PolyForm Noncommercial asks that anyone
# who gets a copy also gets the terms, and a .zip handed around in a chat group
# is exactly the case that rule is for — the copy on the releases page is no use
# to somebody who was handed the file by a friend.
# OpenCV's video writer (the recorder, mp4v) goes through its FFMPEG backend,
# which lives in opencv_videoio_ffmpeg*.dll. PyInstaller's cv2 hook now bundles
# it into `cv2/` by itself, and it loads from there — measured on a probe build
# (2026-11-30): backend "FFMPEG" with the DLL only in cv2/. This spec used to add
# a second copy at the bundle root, 27 MB for nothing; it is now only checked
# for, after Analysis, and added to cv2/ if the hook ever stops doing so.
binaries = []

if (ROOT / "LICENSE").is_file():
    datas.append((str(ROOT / "LICENSE"), "."))
else:
    print("[spec] no LICENSE found — building without it")

# The wiki dataset — 23 MB of the build — ships only while the wiki is switched
# on. It is read out of features.py the same way APP_VERSION is read out of
# theme.py, so the switch stays a single line: turning the wiki back on puts its
# data back in the next build, with nothing to remember here.
def wiki_switch(source: str) -> bool:
    """features.WIKI, read from the file without importing the app."""
    import re
    for line in source.splitlines():
        found = re.match(r"\s*WIKI\s*=\s*(True|False)\b", line)
        if found:
            return found.group(1) == "True"
    raise SystemExit("[spec] features.py has no WIKI = True/False line")


WIKI_ON = wiki_switch((SOURCE / "features.py").read_text(encoding="utf-8"))

# Optional even when on: without it the app still runs and the wiki offers to
# sync from Supabase instead.
if not WIKI_ON:
    print("[spec] wiki switched off (features.WIKI) — not bundling its dataset")
elif (WIKI / "data").is_dir():
    datas.append((str(WIKI / "data"), "wiki/assets/data"))
    if (WIKI / "images").is_dir():
        datas.append((str(WIKI / "images"), "wiki/assets/images"))
else:
    print("[spec] onmyoji_wiki artwork not found — building without it")

# Qt's WebP plugin is what reads the wiki artwork; the others keep the UI and
# the frameless window working.
hiddenimports = [
    "PyQt5.QtCore",
    "PyQt5.QtGui",
    "PyQt5.QtWidgets",
]

# Nothing here is imported, and each drags in tens of megabytes.
excludes = [
    "tkinter",
    "matplotlib",
    "scipy",
    "pandas",
    "PIL",
    "IPython",
    "pytest",
    "setuptools",
    "PyQt5.QtWebEngineWidgets",
    "PyQt5.QtQml",
    "PyQt5.QtQuick",
    "PyQt5.QtMultimedia",
    "PyQt5.QtBluetooth",
    "PyQt5.QtNetworkAuth",
    "PyQt5.QtWebSockets",
    "PyQt5.Qt3DCore",
    "PyQt5.QtCharts",
    "PyQt5.QtDataVisualization",
]

a = Analysis(
    [str(SOURCE / "app.py")],
    pathex=[str(SOURCE)],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
    # Compile at -OO, which drops docstrings from the bundled bytecode.
    #
    # Not an attempt to stop anyone reading the code: a PyInstaller build is
    # trivially unpacked, and the source is public anyway. What it does stop is
    # handing over the *explanations* for free. Measured on the 3.8 build: 52 KB of design notes — every
    # threshold with the measurement behind it, every approach that was tried
    # and failed and why — sat in the shipped .exe, and that is worth more to
    # somebody repackaging this than the bytecode is.
    #
    # Safe at level 2 here, and checked rather than assumed: the app contains no
    # `assert` statements for -O to strip, and nothing reads `__doc__` at
    # runtime. Both would have to stay true for this to remain harmless.
    optimize=2,
)

# `rarity.where` points at wherever this machine keeps the picture library —
# a path off the developer's own drive. The app never needs it in a build: it
# reads the packed `rarity.npz`, and the pointer only exists so the labelling
# tools can find the pictures behind it. Shipping it would put a stranger's
# D: drive in every install.
a.datas = [entry for entry in a.datas
           if not entry[0].replace("\\", "/").endswith("DemonParade/rarity.where")]

# ── trimming what the app never loads ──────────────────────────────────────
#
# The UI is plain QtWidgets: no OpenGL, no QML, no Qt translations (every
# string is our own), and QtNetwork only for the single-instance local socket,
# never SSL. PyQt5's hooks ship all of these anyway — about 45 MB:
#
# * opengl32sw.dll (Mesa software GL), d3dcompiler_47 / libGLESv2 / libEGL
#   (ANGLE): only loaded when something asks Qt for an OpenGL context.
# * the qwebgl platform plugin, the one thing pulling in Qt5Quick, Qt5Qml,
#   Qt5QmlModels and Qt5WebSockets. Windows uses qwindows.
# * Qt's own .qm translations, and Qt's OpenSSL 1.1 (Python's urllib brings
#   its own libssl-3 for the update check).
#
# Matched on the bundled destination, lower-cased, with forward slashes.
UNUSED_QT = (
    "pyqt5/qt5/bin/opengl32sw.dll",
    "pyqt5/qt5/bin/d3dcompiler_47.dll",
    "pyqt5/qt5/bin/libglesv2.dll",
    "pyqt5/qt5/bin/libegl.dll",
    "pyqt5/qt5/plugins/platforms/qwebgl.dll",
    "pyqt5/qt5/bin/qt5quick.dll",
    "pyqt5/qt5/bin/qt5qml.dll",
    "pyqt5/qt5/bin/qt5qmlmodels.dll",
    "pyqt5/qt5/bin/qt5websockets.dll",
    "pyqt5/qt5/bin/libcrypto-1_1-x64.dll",
    "pyqt5/qt5/bin/libssl-1_1-x64.dll",
    "pyqt5/qt5/translations/",
)


def _unused(entry) -> bool:
    destination = entry[0].replace("\\", "/").lower()
    return any(destination == name or (name.endswith("/") and destination.startswith(name))
               for name in UNUSED_QT)


_before = sum(os.path.getsize(e[1]) for e in a.binaries + a.datas if os.path.isfile(e[1]))
a.binaries = [e for e in a.binaries if not _unused(e)]
a.datas = [e for e in a.datas if not _unused(e)]

# The recorder's FFMPEG backend must still be in the build, in cv2/.
_ffmpeg = [e for e in a.binaries
           if os.path.basename(e[0]).lower().startswith("opencv_videoio_ffmpeg")]
if not _ffmpeg:
    _cv2_dir = Path(__import__("cv2").__file__).parent
    for dll in sorted(_cv2_dir.glob("opencv_videoio_ffmpeg*.dll")):
        a.binaries.append(("cv2/" + dll.name, str(dll), "BINARY"))
        _ffmpeg.append(dll)
if not _ffmpeg:
    print("[spec] WARNING: no opencv_videoio_ffmpeg dll found — recording will "
          "not work in this build")

_after = sum(os.path.getsize(e[1]) for e in a.binaries + a.datas if os.path.isfile(e[1]))
print("[spec] trimmed %.1f MB of unused Qt parts" % ((_before - _after) / 1e6))

pyz = PYZ(a.pure)

from PyInstaller.utils.win32.versioninfo import (  # noqa: E402
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VSVersionInfo,
    VarFileInfo, VarStruct,
)

version_resource = VSVersionInfo(
    ffi=FixedFileInfo(filevers=VERSION_NUMBERS, prodvers=VERSION_NUMBERS,
                      mask=0x3F, flags=0x0, OS=0x40004, fileType=0x1,
                      subtype=0x0, date=(0, 0)),
    kids=[
        # 0409 = en-US, 04B0 = Unicode. The strings themselves are Vietnamese
        # where they are read by people and English where they are read by
        # Windows.
        StringFileInfo([StringTable("040904B0", [
            StringStruct("CompanyName", "Onmyoji Tool"),
            StringStruct("FileDescription", "Onmyoji Tool"),
            StringStruct("FileVersion", APP_VERSION),
            StringStruct("InternalName", "Onmyoji Tool"),
            StringStruct("OriginalFilename", "Onmyoji Tool.exe"),
            StringStruct("ProductName", "Onmyoji Tool"),
            StringStruct("ProductVersion", APP_VERSION),
            StringStruct("LegalCopyright",
                         "PolyForm Noncommercial 1.0.0 — phi thương mại"),
        ])]),
        VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
    ],
)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,   # one-dir: the libraries live beside the .exe
    # The archive of compiled code goes in `Onmyoji Tool.pkg` beside the .exe
    # instead of being glued onto its end. Measured on VirusTotal (2026-12-18),
    # two builds of the same commit with the same self-built bootloader: the
    # usual .exe with the archive appended, 1/67 (SecureAge); the 300 KB .exe
    # with the .pkg beside it, 0/67. SecureAge had flagged every release but two
    # since 3.22, and a small program carrying a large compressed blob is the
    # shape of a dropper. The .pkg must ship with the .exe: without it the app
    # does not start. publish_release.SHIPPED lists it.
    append_pkg=False,
    name="Onmyoji Tool",
    version=version_resource,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,          # UPX-packed binaries trip antivirus far more often
    console=False,      # no terminal window; logs go to logs/onmyoji_auto.log
    disable_windowed_traceback=False,
    icon=str(ROOT / "assets" / "icon.ico"),
)

# One directory, not one file. A one-file build has to unpack its whole 240 MB
# into %TEMP%\_MEIxxxxxx on *every* launch and load python312.dll back out of
# there, and that step is where installs actually broke: a user hit
#
#   Failed to load Python DLL '...\_MEI174516\python312.dll'
#
# The trailing digit of that folder name is the bootloader's retry counter — a
# healthy machine lands on the first try, so a 6 means it failed to create the
# directory five times over. Full disk, a %TEMP% littered with abandoned _MEI
# folders (4.3 GB of them measured on the dev machine), or antivirus deleting a
# freshly written DLL all produce it.
#
# One-dir has no unpacking step at all: the DLLs sit on disk, so there is
# nothing to fail, startup is far quicker, and antivirus stops re-scanning a
# brand-new python312.dll every single launch.
#
# The cost: what ships is a folder, distributed as a .zip, and the updater
# replaces two entries inside it rather than one file. Everything the user owns
# — logs\, cache\, .env, a wiki\ override — sits beside those and is left
# alone. See `updater.py`.
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="Onmyoji Tool",
)
