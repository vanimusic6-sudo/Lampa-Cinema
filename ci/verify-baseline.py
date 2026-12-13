from pathlib import Path
import sys, zipfile
folder=Path(sys.argv[1])
apks=list(folder.glob("*.apk"))
assert len(apks)==1, "Expected one universal APK"
with zipfile.ZipFile(apks[0]) as z:
    for name in ("assets/dexopt/baseline.prof","assets/dexopt/baseline.profm"):
        info=z.getinfo(name)
        assert info.file_size>0, f"Empty {name}"
        print(f"Packaged {name}: {info.file_size} bytes")
