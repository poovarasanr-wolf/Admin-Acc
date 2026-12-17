# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_all

customtkinter_data, customtkinter_binaries, customtkinter_hidden = collect_all("customtkinter")

datas = customtkinter_data
datas += [
    ("config\\admin-acc.json", "config"),
    ("src\\admin_acc\\resources", "admin_acc\\resources"),
]
binaries = customtkinter_binaries
hiddenimports = customtkinter_hidden + ["admin_acc", "admin_acc.app"]

a = Analysis(
    ["..\\src\\admin_acc\\__main__.py"],
    pathex=["..\\src"],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="Admin-Acc",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    uac_admin=True,
    icon=["..\\src\\admin_acc\\resources\\images\\admin-acc.ico"],
    version="version_info.txt",
)
