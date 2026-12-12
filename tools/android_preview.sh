#!/bin/zsh
# 4.0: builds the preview app of the Compose interface (native/android/Preview) into
# build/native-preview/outputs/apk/debug/TGNativePreview-debug.apk. Gradle 9.5 from the Gradle
# cache (as briefcase's wrapper downloads it); the first run downloads the Compose libraries.
#   tools/android_preview.sh [gradle task, default assembleDebug]
set -euo pipefail
here=${0:A:h:h}
export ANDROID_HOME=${ANDROID_HOME:-$HOME/Developer/tg-ascii/mobile/android-sdk}
gradle=( $HOME/.gradle/wrapper/dists/gradle-9.5.0-bin/*/gradle-9.5.0/bin/gradle(N) )
if (( ! $#gradle )); then
  print -u2 'Gradle 9.5.0 is not in ~/.gradle/wrapper/dists (build the Android app once with tools/build.sh).'
  exit 1
fi
exec $gradle[1] -p "$here/native/android/Preview" --project-cache-dir "$here/build/native-preview-gradle" \
  --console plain ${1:-assembleDebug}
