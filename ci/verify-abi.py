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

# Enforce release policy on the merged artifact, including transitive manifests.
import os, re, subprocess
sdk = Path(os.environ.get("ANDROID_SDK_ROOT") or os.environ["ANDROID_HOME"])
aapt = max((sdk / "build-tools").glob("*/aapt2"), key=lambda p: tuple(map(int, re.findall(r'\d+',p.parent.name)[:3])))
def dump(*args):
    return subprocess.check_output([str(aapt), "dump", *args, str(apk)], text=True)
info = dump("badging")
manifest = dump("xmltree","--file","AndroidManifest.xml")
if f"package: name='com.nuvio.capsule.{kind}'" not in info:
    raise SystemExit("Unexpected application ID")
for prohibited in ("REQUEST_INSTALL_PACKAGES","UPDATE_PACKAGES_WITHOUT_USER_ACTION","UpdateJobService","UpdateInstallResultReceiver"):
    if prohibited in manifest:
        raise SystemExit("Installer still present: " + prohibited)
if not re.search(r'usesCleartextTraffic[^=\n]*=false', manifest) or 'networkSecurityConfig' not in manifest:
    raise SystemExit("Missing HTTPS policy")
with zipfile.ZipFile(apk) as z:
    if any(n.endswith('/libquickjs.so') or n.startswith("assets/updater_dm/") for n in z.namelist()):
        raise SystemExit("Unexpected plugin runtime or updater payload")
print("Verified release ID, transport policy, installer and plugin exclusions")

# A manifest flag alone is insufficient on Android 7+ when XML config is present.
resources = dump("resources")
match = re.search(r'xml/network_security_config\s+\(\) \(file\) (res/\S+\.xml)', resources)
if not match:
    raise SystemExit("No compiled network policy")
config = dump("xmltree","--file",match.group(1))
if "cleartextTrafficPermitted=false" not in config or "cleartextTrafficPermitted=true" in config:
    raise SystemExit("Unsafe compiled network policy")
if re.search(r'(debuggable|allowBackup)[^=\n]*=true',manifest):
    raise SystemExit("Unexpected release configuration")
print("Verified compiled Android network security configuration")
