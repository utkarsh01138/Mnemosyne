# -*- mode: python ; coding: utf-8 -*-
import os
import sys

block_cipher = None

datas = [
    ("static", "static"),
    ("defaults", "defaults"),
    ("plugins", "plugins"),
]

hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    "webview",
    "pandas",
    "seaborn",
    "matplotlib.backends.backend_agg",
    "multipart",
    "python_multipart",
    "urllib.request",
    "shutil",
    "plugins",
    "plugins.base",
    "plugins.manager",
]
if sys.platform.startswith("linux"):
    hiddenimports.append("gi")

win_icon = "static/icon.ico" if os.path.exists("static/icon.ico") else None
mac_icon = "static/icon.icns" if os.path.exists("static/icon.icns") else None

a = Analysis(
    ["desktop.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Mnemosyne",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=win_icon if sys.platform.startswith("win") else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="Mnemosyne",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="Mnemosyne.app",
        icon=mac_icon,
        bundle_identifier="com.mnemosyne.nemo",
    )
