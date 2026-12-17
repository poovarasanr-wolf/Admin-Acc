# -*- mode: python ; coding: utf-8 -*-


a = Analysis(
    ['src\\admin_acc\\__main__.py'],
    pathex=['src'],
    binaries=[],
    datas=[('config\\admin-acc.json', 'config'), ('config\\config.json', 'config'), ('src\\admin_acc\\resources', 'admin_acc\\resources')],
    hiddenimports=['customtkinter'],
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
    name='Admin-Acc',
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
    version='packaging\\version_info.txt',
    uac_admin=True,
    icon=['src\\admin_acc\\resources\\images\\admin-acc.ico'],
)
