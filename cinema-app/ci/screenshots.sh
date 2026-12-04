#!/usr/bin/env bash
set -euo pipefail
sdk="${ANDROID_SDK_ROOT:-$ANDROID_HOME}"
avd="$sdk/cmdline-tools/latest/bin/avdmanager"
if [[ ! -x "$avd" ]]; then avd="$(find "$sdk/cmdline-tools" -type f -path '*/bin/avdmanager' -print -quit)"; fi
adb="$sdk/platform-tools/adb"
mkdir -p cinema-app/screenshots
# Force both Java avdmanager and native emulator to use identical directories.
export ANDROID_USER_HOME="$RUNNER_TEMP/cinema-android"
export ANDROID_EMULATOR_HOME="$ANDROID_USER_HOME"
export ANDROID_AVD_HOME="$ANDROID_USER_HOME/avd"
unset ANDROID_SDK_HOME
mkdir -p "$ANDROID_AVD_HOME"
avd_path="$ANDROID_AVD_HOME/cinema-ci.avd"
printf 'no\n' | "$avd" create avd --force --name cinema-ci --path "$avd_path" --package 'system-images;android-35;google_apis;x86_64' --device pixel_6
test -s "$avd_path/config.ini"
# The default Pixel 6 profile requests a 7+ GiB userdata image. CI fixtures need
# only a small app and screenshots. Override the profile before first boot.
sed -i '/^disk.dataPartition.size=/d' "$avd_path/config.ini"
printf 'disk.dataPartition.size=2147483648\n' >> "$avd_path/config.ini"
df -h "$ANDROID_AVD_HOME" | tee cinema-app/screenshots/disk.log
free_kib="$(df -Pk "$ANDROID_AVD_HOME" | awk 'NR==2 {print $4}')"
test "$free_kib" -ge 4194304 || { echo "Not enough disk for a 2 GiB emulator partition"; exit 1; }
# Some command-line tools write their .ini to a different home when --path is set.
# The absolute path is verified above; the emulator descriptor must point to it.
printf 'avd.ini.encoding=UTF-8\npath=%s\ntarget=android-35\n' "$avd_path" > "$ANDROID_AVD_HOME/cinema-ci.ini"
"$sdk/emulator/emulator" -list-avds | tee cinema-app/screenshots/avds.log
grep -Fxq cinema-ci cinema-app/screenshots/avds.log
test -e /dev/kvm
sudo chmod a+rw /dev/kvm
"$adb" start-server
"$sdk/emulator/emulator" -avd cinema-ci -no-window -no-audio -no-snapshot -no-boot-anim -partition-size 2048 -gpu swiftshader_indirect > cinema-app/screenshots/emulator.log 2>&1 &
epid=$!
trap 'status=$?; if ((status != 0)); then tail -100 cinema-app/screenshots/emulator.log || true; fi; "$adb" emu kill >/dev/null 2>&1 || true; kill "$epid" 2>/dev/null || true' EXIT
booted=0
for i in $(seq 1 150); do
  kill -0 "$epid" 2>/dev/null || { echo "Emulator exited before boot"; exit 1; }
  if [[ "$(timeout 8 "$adb" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)" == '1' ]]; then booted=1; break; fi
  sleep 2
done
test "$booted" = '1'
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
