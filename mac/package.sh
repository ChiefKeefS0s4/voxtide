#!/bin/sh
# Builds dist/Voxtide.app and the disk image for this kind of Mac. Needs macOS, Apple's command line tools, Python 3.11 or
# newer with Tk 8.6 and: pip install -r mac/requirements.txt
set -e
cd "$(dirname "$0")/.."
case "$(uname -m)" in
  arm64) chip=Apple-chip ;;
  *) chip=Intel ;;
esac
export MACOSX_DEPLOYMENT_TARGET=11.0

python tools/check.py
sh mac/build.sh
python -m PyInstaller --noconfirm --clean --log-level WARN mac/voxtide-mac.spec
rm -rf dist/Voxtide
codesign --verify --deep --strict dist/Voxtide.app

# The finished app opens its pages and menus once.
answer="$(mktemp -d)/answer.txt"
dist/Voxtide.app/Contents/MacOS/Voxtide --self-test "$answer" &
program=$!
waited=0
while [ ! -s "$answer" ] && [ $waited -lt 90 ] && kill -0 $program 2>/dev/null; do
  sleep 1
  waited=$((waited + 1))
done
sleep 2
kill $program 2>/dev/null || true
if [ "$(cat "$answer")" != "ok $(python tools/check.py version)" ]; then
  echo "The app did not pass its own test:"
  cat "$answer"
  exit 1
fi

image="dist/Voxtide-Mac-$chip.dmg"
rm -f "$image"
python -m dmgbuild -s mac/disk.py -D here="$PWD/mac" -D app="$PWD/dist/Voxtide.app" Voxtide "$image"
# Everything inside belongs to this kind of Mac, runs on macOS 11 as well and carries its licenses.
python mac/check_dmg.py "$image"
echo "Done: $image"
