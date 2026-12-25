# -*- mode: python ; coding: utf-8 -*-
# Build with: python -m PyInstaller --noconfirm --clean voxtide.spec
# The result is dist\Voxtide.exe. The same file named Voxtide-Setup.exe is the installer.
# store\build.ps1 sets VOXTIDE_STORE and gets a folder instead of one file, because a package may not unpack programs elsewhere.

import os
import sys
from pathlib import Path

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo)

root = Path(SPECPATH)
source = root / 'src'
design = source / 'design'
sys.path[:0] = [str(source), str(design / 'vendor')]  # design/vendor is optional. Without it the packages from pip are used.

import customtkinter
import version

# Windows shows these details under Properties and in its own questions about the program.
numbers = version.number(version.VERSION) + (0,)
details = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numbers, prodvers=numbers, mask=0x3F, flags=0, OS=0x40004, fileType=1, subtype=0, date=(0, 0)),
    kids=[
        StringFileInfo([StringTable('040904B0', [
            StringStruct('CompanyName', version.REPO.split('/')[0]),
            StringStruct('FileDescription', 'Voxtide'),
            StringStruct('FileVersion', version.VERSION),
            StringStruct('InternalName', version.NAME),
            StringStruct('LegalCopyright', version.PAGE),
            StringStruct('OriginalFilename', version.NAME + '.exe'),
            StringStruct('ProductName', version.NAME),
            StringStruct('ProductVersion', version.VERSION),
        ])]),
        VarFileInfo([VarStruct('Translation', [0x0409, 1200])]),
    ],
)

a = Analysis(
    [str(source / 'mc_server_launcher.py')],
    pathex=[str(source), str(design / 'vendor')],
    binaries=[],
    datas=[
        (str(source / 'Read me.txt'), '.'),
        (str(root / 'CHANGELOG.md'), '.'),
        (str(design / 'licenses'), 'design/licenses'),
        (str(design / 'fonts'), 'design/fonts'),
        (str(design / 'rendered'), 'design/rendered'),
        (str(design / 'server'), 'design/server'),
        (str(Path(customtkinter.__file__).parent / 'assets'), 'customtkinter/assets'),
    ],
    hiddenimports=['customtkinter', 'darkdetect', 'packaging'],
    hookspath=[],
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)

# The program is not signed. Smart App Control in Windows 11 only lets unknown programs run when they
# are signed with a certificate from a trusted authority. With such a certificate, sign the unsigned
# .pyd and .dll files of Pillow first, build, and then sign the finished program:
#   signtool sign /fd SHA256 /tr <timestamp address of the authority> /td SHA256 /a "dist\Voxtide.exe"
folder = bool(os.environ.get('VOXTIDE_STORE'))
exe = EXE(
    pyz,
    a.scripts,
    *([] if folder else [a.binaries, a.datas]),
    [],
    exclude_binaries=folder,
    name=version.NAME,
    icon=str(root / 'assets' / 'voxtide.ico'),
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,  # Packed programs are reported as harmful more often.
    version=details,
    console=False,
)
if folder:
    COLLECT(exe, a.binaries, a.datas, name='store', strip=False, upx=False)
