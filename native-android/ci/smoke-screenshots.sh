#!/usr/bin/env bash
set -euo pipefail
sdk="${ANDROID_SDK_ROOT:-$ANDROID_HOME}"
avd="$sdk/cmdline-tools/latest/bin/avdmanager"
if [[ ! -x "$avd" ]]; then avd="$(find "$sdk/cmdline-tools" -type f -path '*/bin/avdmanager' -print -quit)"; fi
adb="$sdk/platform-tools/adb"
mkdir -p native-android/screenshots
# Force both Java avdmanager and native emulator to use identical directories.
export ANDROID_USER_HOME="$RUNNER_TEMP/cinema-android"
export ANDROID_EMULATOR_HOME="$ANDROID_USER_HOME"
export ANDROID_AVD_HOME="$ANDROID_USER_HOME/avd"
unset ANDROID_SDK_HOME
mkdir -p "$ANDROID_AVD_HOME"
avd_path="$ANDROID_AVD_HOME/cinema-ci.avd"
printf 'no\n' | "$avd" create avd --force --name cinema-ci --path "$avd_path" --package 'system-images;android-34;google_apis;x86_64' --device pixel_6
test -s "$avd_path/config.ini"
# The default Pixel 6 profile requests a 7+ GiB userdata image. CI fixtures need
# only a small app and screenshots. Override the profile before first boot.
sed -i '/^disk.dataPartition.size=/d' "$avd_path/config.ini"
printf 'disk.dataPartition.size=2147483648\n' >> "$avd_path/config.ini"
df -h "$ANDROID_AVD_HOME" | tee native-android/screenshots/disk.log
free_kib="$(df -Pk "$ANDROID_AVD_HOME" | awk 'NR==2 {print $4}')"
test "$free_kib" -ge 4194304 || { echo "Not enough disk for a 2 GiB emulator partition"; exit 1; }
# Some command-line tools write their .ini to a different home when --path is set.
# The absolute path is verified above; the emulator descriptor must point to it.
printf 'avd.ini.encoding=UTF-8\npath=%s\ntarget=android-34\n' "$avd_path" > "$ANDROID_AVD_HOME/cinema-ci.ini"
"$sdk/emulator/emulator" -list-avds | tee native-android/screenshots/avds.log
grep -Fxq cinema-ci native-android/screenshots/avds.log
test -e /dev/kvm
sudo chmod a+rw /dev/kvm
"$adb" start-server
"$sdk/emulator/emulator" -avd cinema-ci -no-window -no-audio -no-snapshot -no-boot-anim -partition-size 2048 -gpu swiftshader -feature -Vulkan -cores 2 -memory 2048 > native-android/screenshots/emulator.log 2>&1 &
epid=$!
trap 'status=$?; if ((status != 0)); then tail -100 native-android/screenshots/emulator.log || true; fi; "$adb" emu kill >/dev/null 2>&1 || true; kill "$epid" 2>/dev/null || true' EXIT
booted=0
for i in $(seq 1 150); do
  kill -0 "$epid" 2>/dev/null || { echo "Emulator exited before boot"; exit 1; }
  if [[ "$(timeout 8 "$adb" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r' || true)" == '1' ]]; then booted=1; break; fi
  sleep 2
done
test "$booted" = '1'
sleep 8
kill -0 "$epid"
"$adb" get-state | grep -Fx device
"$adb" shell input keyevent 82
"$adb" shell settings put system screen_off_timeout 2147483647
"$adb" shell settings put global window_animation_scale 0
"$adb" shell settings put global transition_animation_scale 0
"$adb" shell settings put global animator_duration_scale 0
device="${1:?phone or tv}"
case "$device" in phone) size=390x844;; tv) size=1280x720;; *) exit 2;; esac
"$adb" shell wm size "$size"
"$adb" shell wm density 160
sleep 2
apk="$(find test-apk -name '*-DEV.apk' -type f -print -quit)"
test -s "$apk"
"$adb" install -r "$apk"
package=com.vanimusic.lampa.offline.player
component="$package/com.vanimusic.lampa.offline.CinemaActivity"
"$adb" logcat -c
"$adb" shell am start -W -n "$component"
# No preview content: capture the real app, whether the provider is reachable or not.
capture(){
 local name="$1"
 for attempt in 1 2 3; do
  if timeout 20 "$adb" exec-out screencap -p > "native-android/screenshots/$device-$name.png" && python3 -c 'import sys; p=open(sys.argv[1],"rb").read(); assert p[:8]==bytes.fromhex("89504e470d0a1a0a") and len(p)>1000' "native-android/screenshots/$device-$name.png"; then return 0; fi
  sleep 2
 done
 return 1
}
capture launch
# A screenshot of the startup logo is NOT proof that the app is usable.
# Wait for a real native screen, and save an accessibility tree alongside the PNG.
ready=0
language_chosen=0
for i in $(seq 1 24); do
 if timeout 18 "$adb" shell uiautomator dump /sdcard/cinema-ui.xml >/dev/null 2>&1 &&
    timeout 12 "$adb" pull /sdcard/cinema-ui.xml "native-android/screenshots/$device-ui.xml" >/dev/null 2>&1; then
  if python3 - "native-android/screenshots/$device-ui.xml" <<'PY'
import sys,xml.etree.ElementTree as ET
r=ET.parse(sys.argv[1]).getroot()
for n in r.iter('node'):
    d=n.get('content-desc','')
    if any(('Cinema screen: '+x) in d for x in ('home','catalog','settings','menu','detail','search')):
        raise SystemExit(0)
raise SystemExit(1)
PY
  then ready=1;break;fi
  if [[ "$language_chosen" = 0 ]] && python3 - "native-android/screenshots/$device-ui.xml" > native-android/screenshots/language-target.txt <<'PY'
import re,sys,xml.etree.ElementTree as ET
for n in ET.parse(sys.argv[1]).iter('node'):
    name=(n.get('text','')+' '+n.get('content-desc','')).strip().lower()
    if name in ('русский','russian','русский язык'):
        b=list(map(int,re.findall(r'\d+',n.get('bounds',''))))
        if len(b)==4 and b[2]>b[0] and b[3]>b[1]:
            print((b[0]+b[2])//2,(b[1]+b[3])//2);raise SystemExit(0)
raise SystemExit(1)
PY
  then
    capture language
    read -r x y < native-android/screenshots/language-target.txt
    "$adb" shell input tap "$x" "$y"
    language_chosen=1
  fi
 fi
 sleep 3
done
sleep 1
capture settled
"$adb" shell dumpsys activity activities > native-android/screenshots/activity.txt
grep -Fq "$component" native-android/screenshots/activity.txt
"$adb" logcat -d -s AndroidRuntime:E > native-android/screenshots/android-runtime.log
if grep -q 'FATAL EXCEPTION' native-android/screenshots/android-runtime.log; then exit 1; fi
test "$ready" = 1 || { echo 'App did not reach a native working screen; screenshot is not a visual pass'; exit 1; }
# Test the actual settings action, not a separate mock Activity.
if python3 - "native-android/screenshots/$device-ui.xml" > native-android/screenshots/settings-target.txt <<'PY'
import re,sys,xml.etree.ElementTree as ET
for n in ET.parse(sys.argv[1]).iter('node'):
    if n.get('content-desc')=='Настройки' or n.get('text')=='Настройки':
        b=list(map(int,re.findall(r'\d+',n.get('bounds',''))))
        if len(b)==4 and b[2]>b[0] and b[3]>b[1]:
            print((b[0]+b[2])//2,(b[1]+b[3])//2);raise SystemExit(0)
raise SystemExit(1)
PY
then
 read -r x y < native-android/screenshots/settings-target.txt
 "$adb" shell input tap "$x" "$y"
 sleep 4
 timeout 18 "$adb" shell uiautomator dump /sdcard/cinema-settings.xml >/dev/null
 "$adb" pull /sdcard/cinema-settings.xml "native-android/screenshots/$device-settings.xml" >/dev/null
 grep -q 'Cinema screen: settings' "native-android/screenshots/$device-settings.xml"
 sleep 1
 capture settings
 "$adb" shell input keyevent 4
 sleep 3
 timeout 18 "$adb" shell uiautomator dump /sdcard/cinema-return.xml >/dev/null
 "$adb" pull /sdcard/cinema-return.xml "native-android/screenshots/$device-return.xml" >/dev/null
 grep -Eq 'Cinema screen: (home|catalog)' "native-android/screenshots/$device-return.xml"
 sleep 1
 capture returned
else
 echo 'Settings action missing from accessibility tree';exit 1
fi

# Check native search entry, text input and stable route after submitting.
python3 - "native-android/screenshots/$device-return.xml" > native-android/screenshots/search-target.txt <<'PY'
import re,sys,xml.etree.ElementTree as ET
for n in ET.parse(sys.argv[1]).iter('node'):
    if n.get('text')=='Поиск' or n.get('content-desc')=='Поиск':
        b=list(map(int,re.findall(r'\d+',n.get('bounds',''))))
        if len(b)==4 and b[2]>b[0] and b[3]>b[1]:
            print((b[0]+b[2])//2,(b[1]+b[3])//2);raise SystemExit(0)
raise SystemExit('Search action missing')
PY
read -r x y < native-android/screenshots/search-target.txt
"$adb" shell input tap "$x" "$y"
sleep 3
"$adb" shell uiautomator dump /sdcard/cinema-search.xml >/dev/null
"$adb" pull /sdcard/cinema-search.xml "native-android/screenshots/$device-search.xml" >/dev/null
grep -q 'Cinema screen: search' "native-android/screenshots/$device-search.xml"
python3 - "native-android/screenshots/$device-search.xml" > native-android/screenshots/field-target.txt <<'PY'
import re,sys,xml.etree.ElementTree as ET
for n in ET.parse(sys.argv[1]).iter('node'):
    if n.get('class')=='android.widget.EditText':
        b=list(map(int,re.findall(r'\d+',n.get('bounds',''))))
        if len(b)==4 and b[2]>b[0] and b[3]>b[1]:
            print((b[0]+b[2])//2,(b[1]+b[3])//2);raise SystemExit(0)
raise SystemExit('Search input missing')
PY
read -r x y < native-android/screenshots/field-target.txt
"$adb" shell input tap "$x" "$y"
"$adb" shell input text Matrix
sleep 3
"$adb" shell uiautomator dump /sdcard/cinema-query.xml >/dev/null
"$adb" pull /sdcard/cinema-query.xml "native-android/screenshots/$device-query.xml" >/dev/null
grep -q 'Cinema screen: search' "native-android/screenshots/$device-query.xml"
grep -q 'Matrix' "native-android/screenshots/$device-query.xml"
capture search
"$adb" logcat -d -s AndroidRuntime:E > native-android/screenshots/android-runtime.log
if grep -q 'FATAL EXCEPTION' native-android/screenshots/android-runtime.log; then exit 1; fi
