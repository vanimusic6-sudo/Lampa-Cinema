#!/usr/bin/env bash
set -euo pipefail
sdk="${ANDROID_SDK_ROOT:-$ANDROID_HOME}"
avd="$sdk/cmdline-tools/latest/bin/avdmanager"
if [[ ! -x "$avd" ]]; then avd="$(find "$sdk/cmdline-tools" -type f -path '*/bin/avdmanager' -print -quit)"; fi
adb="$sdk/platform-tools/adb"
mkdir -p cinema-app/screenshots
printf 'no\n' | "$avd" create avd --force --name cinema-ci --package 'system-images;android-35;google_apis;x86_64' --device pixel_6
test -e /dev/kvm
sudo chmod a+rw /dev/kvm
"$sdk/emulator/emulator" -avd cinema-ci -no-window -no-audio -no-snapshot -no-boot-anim -gpu swiftshader_indirect > cinema-app/screenshots/emulator.log 2>&1 &
epid=$!
trap '"$adb" emu kill || true; kill "$epid" 2>/dev/null || true' EXIT
timeout 180 "$adb" wait-for-device
for i in $(seq 1 90); do
  if [[ "$("$adb" shell getprop sys.boot_completed | tr -d '\r')" == '1' ]]; then break; fi
  sleep 2
done
test "$("$adb" shell getprop sys.boot_completed | tr -d '\r')" = '1'
"$adb" shell input keyevent 82
"$adb" shell settings put global window_animation_scale 0
"$adb" shell settings put global transition_animation_scale 0
"$adb" shell settings put global animator_duration_scale 0
"$adb" install -r cinema-app/app/build/outputs/apk/debug/app-debug.apk
package=com.vanimusic.lampa.offline.player
component="$package/com.vanimusic.cinema.CinemaActivity"
capture() {
  local size="$1" density="$2" screen="$3" expected="$4" tv="$5"
  "$adb" shell wm size "$size"
  "$adb" shell wm density "$density"
  "$adb" shell am force-stop "$package"
  "$adb" shell am start -W -n "$component" --ez fixture true --es screen "$screen" --ez tv "$tv"
  sleep 3
  local stem="cinema-app/screenshots/$size-$screen"
  "$adb" exec-out screencap -p > "$stem.png"
  "$adb" shell uiautomator dump /sdcard/cinema-ui.xml >/dev/null
  "$adb" pull /sdcard/cinema-ui.xml "$stem.xml" >/dev/null
  python3 cinema-app/ci/check_layout.py "$stem.xml" "$expected" "$size"
}
capture 360x800 160 home 'cinema.' false
capture 390x844 160 details 'За пределами света' false
capture 390x844 160 settings 'Capsule Online' false
capture 360x800 160 series 'Город после полуночи' false
capture 1280x720 160 home 'cinema.' true
capture 1280x720 160 details 'За пределами света' true
capture 1280x720 160 settings 'Capsule Online' true
"$adb" logcat -d -s AndroidRuntime:E > cinema-app/screenshots/android-runtime.log
if grep -q 'FATAL EXCEPTION' cinema-app/screenshots/android-runtime.log; then exit 1; fi
