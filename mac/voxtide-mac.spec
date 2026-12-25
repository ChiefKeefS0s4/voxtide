# -*- mode: python ; coding: utf-8 -*-
# Builds dist/Voxtide.app. Use mac/package.sh, which also makes the native part before and the disk image after.

import sys
from pathlib import Path

root = Path(SPECPATH).parent
source = root / 'src'
design = source / 'design'
sys.path[:0] = [str(source), str(design / 'vendor')]  # design/vendor is optional. Without it the packages from pip are used.

import customtkinter
import version

OWN = 'io.github.' + version.REPO.split('/')[0].lower() + '.' + version.NAME.lower()

a = Analysis(
    [str(source / 'mc_server_launcher.py')],
    pathex=[str(source), str(design / 'vendor')],
    binaries=[(str(root / 'mac' / 'libvoxtide.dylib'), '.')],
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
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name=version.NAME, debug=False, strip=False, upx=False, console=False, argv_emulation=False)
files = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name=version.NAME)

# macOS shows these sentences the first time the app opens a file in one of these places.
places = 'Voxtide reads worlds, mods and modpacks that you choose, and keeps servers where you want them.'

app = BUNDLE(
    files,
    name=version.NAME + '.app',
    icon=str(root / 'mac' / 'voxtide.icns'),
    bundle_identifier=OWN,
    version=version.VERSION,
    info_plist={
        'CFBundleDisplayName': version.NAME,
        'CFBundleVersion': version.VERSION,
        'CFBundleDevelopmentRegion': 'en',
        'CFBundleLocalizations': ['en', 'de', 'es', 'fr', 'pt', 'ru', 'zh-Hans'],
        'LSMinimumSystemVersion': '11.0',
        'LSApplicationCategoryType': 'public.app-category.utilities',
        'LSAppNapIsDisabled': True,  # A server has to answer while its window is hidden.
        'NSHighResolutionCapable': True,
        'NSHumanReadableCopyright': 'MIT License, ' + version.PAGE,
        'NSDownloadsFolderUsageDescription': places,
        'NSDocumentsFolderUsageDescription': places,
        'NSDesktopFolderUsageDescription': places,
        'NSRemovableVolumesUsageDescription': places,
        'NSNetworkVolumesUsageDescription': places,
        'NSLocalNetworkUsageDescription': 'Friends in your home network join your Minecraft server.',
        # The file "Open Console.voxtide" in every server folder opens the console of that server.
        'UTExportedTypeDeclarations': [{
            'UTTypeIdentifier': OWN + '.server',
            'UTTypeDescription': 'Voxtide server',
            'UTTypeConformsTo': ['public.data'],
            'UTTypeTagSpecification': {'public.filename-extension': ['voxtide']},
        }],
        'CFBundleDocumentTypes': [{
            'CFBundleTypeName': 'Voxtide server',
            'CFBundleTypeRole': 'Viewer',
            'CFBundleTypeIconFile': 'voxtide.icns',
            'LSHandlerRank': 'Owner',
            'LSItemContentTypes': [OWN + '.server'],
        }],
    },
)
