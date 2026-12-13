from pathlib import Path
import sys, zipfile
kind=sys.argv[1]
folder=Path(sys.argv[2])
files=list(folder.glob("*.apk"))
if len(files)!=1: raise SystemExit(f"Expected one APK, found {len(files)}")
apk=files[0]
with zipfile.ZipFile(apk) as z:
    abis={name.split("/")[1] for name in z.namelist() if name.startswith("lib/") and name.endswith(".so") and len(name.split("/"))==3}
if kind=="mobile":
    assert abis=={"arm64-v8a"}, f"Wrong mobile ABI set: {abis}"
else:
    assert {"armeabi-v7a","arm64-v8a"}.issubset(abis), f"TV lacks ARM ABI coverage: {abis}"
print(f"Verified one {kind} APK; bundled ABIs: {sorted(abis)}")
