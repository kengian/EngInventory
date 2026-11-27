# -*- mode: python ; coding: utf-8 -*-
# PyInstaller recipe for EngInventory (PDF section 7.4).
# FOLDER mode (not --onefile): starts faster and triggers fewer antivirus warnings.
#
# Build it from the project folder with:
#   pyinstaller --noconfirm --workpath build\work --distpath dist build\EngInventory.spec

import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

a = Analysis(
    [os.path.join(ROOT, "src", "main.py")],
    pathex=[ROOT],                       # so "from src.xxx import ..." works
    binaries=[],
    datas=[
        # the database blueprint MUST travel with the app
        (os.path.join(ROOT, "src", "db", "schema.sql"), os.path.join("src", "db")),
        (os.path.join(ROOT, "assets"), "assets"),
    ],
    hiddenimports=[],
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="EngInventory",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,                       # a window app: no black console window
    icon=os.path.join(ROOT, "assets", "icons", "app.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="EngInventory",
)