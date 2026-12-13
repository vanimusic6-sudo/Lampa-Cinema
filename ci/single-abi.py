from pathlib import Path
import sys
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
p=root/("androidApp/build.gradle.kts" if mobile else "app/build.gradle.kts")
s=p.read_text(encoding="utf-8")
def edit(old,new):
    global s
    if s.count(old)!=1: raise RuntimeError(f"Unexpected ABI declaration: {old}")
    s=s.replace(old,new,1)
if mobile:
    edit('include("armeabi-v7a", "arm64-v8a", "x86", "x86_64")','include("arm64-v8a")')
    p2=root/"iosApp/Configuration/Version.xcconfig"
    v=p2.read_text(encoding="utf-8")
    assert v.count("CURRENT_PROJECT_VERSION=180")==1 and v.count("MARKETING_VERSION=1.0.21")==1
    p2.write_text(v.replace("CURRENT_PROJECT_VERSION=180","CURRENT_PROJECT_VERSION=181").replace("MARKETING_VERSION=1.0.21","MARKETING_VERSION=1.0.22"),encoding="utf-8")
else:
    # Disable separate ABI APKs entirely; the unsplit application includes all bundled ABIs.
    edit("isEnable = !buildingAppBundle","isEnable = false")
p.write_text(s,encoding="utf-8")
