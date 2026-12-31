# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_submodules

hiddenimports = []
hiddenimports += collect_submodules('src')
hiddenimports += ['scipy.ndimage', 'scipy.spatial']


a = Analysis(
    ['run_app.py'],
    pathex=[],
    binaries=[],
    datas=[('assets', 'assets'), ('library', 'library'), ('scripts', 'scripts')],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['torch', 'torchvision', 'torchaudio', 'sklearn', 'matplotlib', 'pandas', 'tensorflow', 'keras', 'dask', 'cupy', 'numba', 'transformers', 'onnxruntime', 'pytest', 'IPython', 'jupyter', 'notebook', 'tkinter', 'PyQt5', 'PyQt6', 'wx'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='2DAnimationStudio',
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
    icon=['assets\\logo.ico'],
    contents_directory='.',
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='2DAnimationStudio',
)
