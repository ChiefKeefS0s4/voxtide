#!/bin/sh
# Builds mac/libvoxtide.dylib, the native part of the Mac version. Needs Apple's command line tools (xcode-select --install).
set -e
cd "$(dirname "$0")"
clang -dynamiclib -fobjc-arc -fvisibility=hidden -O2 -Wall -ferror-limit=0 -Wno-unguarded-availability-new \
  -mmacosx-version-min=11.0 -install_name @rpath/libvoxtide.dylib \
  -framework Cocoa -framework Carbon -framework CoreText -framework CoreVideo -framework QuartzCore \
  native.m -o libvoxtide.dylib
echo "built mac/libvoxtide.dylib"
