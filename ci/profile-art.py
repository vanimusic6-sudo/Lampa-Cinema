from pathlib import Path
import math, struct, zlib, sys
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:90]}")
    p.write_text(s.replace(old,new),encoding="utf-8")
assets=root/("androidApp/src/main/assets/pcore_avatars" if mobile else "app/src/main/assets/pcore_avatars")
assets.mkdir(parents=True,exist_ok=True)
names=["fox","cat","robot","moon","owl","bear"]
colors=["#AE624B","#517C82","#626CA0","#575C87","#81734E","#6D8877"]
def rgb(c): return tuple(bytes.fromhex(c.lstrip("#")))
def ellipse(x,y,cx,cy,rx,ry): return ((x-cx)/rx)**2+((y-cy)/ry)**2<=1
def polygon(x,y,points):
    inside=False
    for (a,b),(c,d) in zip(points,points[1:]+points[:1]):
        if (b>y)!=(d>y) and x<(c-a)*(y-b)/(d-b)+a: inside=not inside
    return inside
def art(name,bg,x,y):
    # Original geometric illustrations, hand-specified palette and shapes.
    light=(246,231,204); ink=(39,43,51)
    t=max(0,min(1,(x+y)/2))
    col=tuple(round(v*(1.12-.25*t)) for v in bg)
    if ellipse(x,y,.5,.5,.41,.41): col=tuple(min(255,v+12) for v in col)
    if name=="moon":
        if ellipse(x,y,.48,.49,.30,.30) and not ellipse(x,y,.61,.40,.25,.25): col=light
        if ellipse(x,y,.33,.51,.023,.023): col=ink
        for a,b in [( .75,.25),(.78,.56),(.65,.72)]:
            if abs(x-a)+abs(y-b)<.035: col=light
        return col
    if name=="robot":
        if ellipse(x,y,.5,.78,.28,.16): col=(100,169,167)
        if .25<x<.75 and .30<y<.69: col=light
        if .30<x<.70 and .38<y<.57: col=ink
        if .49<x<.51 and .21<y<.31: col=light
        if ellipse(x,y,.5,.20,.035,.035): col=(239,165,91)
        if any(ellipse(x,y,a,.475,.038,.045) for a in [.39,.61]): col=(133,230,212)
        if .43<x<.57 and .61<y<.63: col=ink
        return col
    fur={"fox":(219,133,78),"cat":(172,187,190),"owl":(184,147,98),"bear":(179,135,105)}[name]
    if ellipse(x,y,.5,.82,.29,.19): col=fur
    for a in [.29,.71]:
        if name in ["fox","cat","owl"]:
            pts=[(a-.12,.42),(a-.08,.15),(a+.14,.37)] if a<.5 else [(a+.12,.42),(a+.08,.15),(a-.14,.37)]
            if polygon(x,y,pts): col=fur
        else:
            if ellipse(x,y,a,.30,.125,.125): col=fur
            if ellipse(x,y,a,.30,.07,.07): col=(116,88,77)
    if ellipse(x,y,.5,.52,.30,.27): col=fur
    if name=="fox" and polygon(x,y,[(.22,.52),(.49,.62),(.78,.52),(.70,.71),(.50,.81),(.30,.71)]): col=light
    if name=="owl":
        if any(ellipse(x,y,a,.50,.13,.15) for a in [.37,.63]): col=light
        if polygon(x,y,[(.46,.60),(.54,.60),(.50,.69)]): col=(240,170,75)
    else:
        if ellipse(x,y,.5,.65,.115,.07): col=light
        if ellipse(x,y,.5,.61,.038,.026): col=ink
    for a in [.38,.62]:
        if ellipse(x,y,a,.49,.027,.039): col=ink
        if ellipse(x,y,a-.008,.477,.009,.012): col=(255,255,255)
    return col
def chunk(tag,b):
    return struct.pack(">I",len(b))+tag+b+struct.pack(">I",zlib.crc32(tag+b)&0xffffffff)
for name,c in zip(names,colors):
    n=192; data=bytearray()
    for j in range(n):
        data.append(0)
        for i in range(n):
            samples=[art(name,rgb(c),(i+dx)/n,(j+dy)/n) for dx,dy in [(.25,.25),(.75,.25),(.25,.75),(.75,.75)]]
            data.extend(round(sum(s[k] for s in samples)/4) for k in range(3))
    (assets/(name+".png")).write_bytes(b"\x89PNG\r\n\x1a\n"+chunk(b"IHDR",struct.pack(">IIBBBBB",n,n,8,2,0,0,0))+chunk(b"IDAT",zlib.compress(data,9))+chunk(b"IEND",b""))
if mobile:
    base=root/"composeApp/src/commonMain/kotlin/com/nuvio/app/features/profiles"
    p=base/"ProfileModels.kt"
    with p.open("a",encoding="utf-8") as f: f.write('''
internal expect fun pcoreBuiltinAvatars(): List<AvatarCatalogItem>
internal fun pcoreBuiltinAvatarUrl(id: String?): String? =
    pcoreBuiltinAvatars().firstOrNull { it.id == id }?.localImageUrl
''')
    for platform in ["android","ios"]:
        p=root/f"composeApp/src/{platform}Main/kotlin/com/nuvio/app/features/profiles/PcoreAvatars.{platform}.kt"
        rows=",\n".join(f'    AvatarCatalogItem(id = "pcore-{name}", displayName = "{name.title()}", category = "Pcore", sortOrder = {i}, bgColor = "{color}", localImageUrl = "file:///android_asset/pcore_avatars/{name}.png")' for i,(name,color) in enumerate(zip(names,colors)))
        p.write_text("package com.nuvio.app.features.profiles\n\ninternal actual fun pcoreBuiltinAvatars(): List<AvatarCatalogItem> = "+("listOf(\n"+rows+"\n)\n" if platform=="android" else "emptyList()\n"),encoding="utf-8")
    edit(base/"ProfileModels.kt",'        (value.startsWith("https://") || value.startsWith("http://"))','        (value.startsWith("https://") || value.startsWith("http://") || pcoreBuiltinAvatars().any { it.localImageUrl == value })')
    p=base/"AvatarRepository.kt"
    edit(p,"private val _avatars = MutableStateFlow<List<AvatarCatalogItem>>(emptyList())","private val _avatars = MutableStateFlow<List<AvatarCatalogItem>>(pcoreBuiltinAvatars())")
    edit(p,"_avatars.value = availableAvatarCatalog(","_avatars.value = pcoreBuiltinAvatars() + availableAvatarCatalog(")
    p=base/"ProfileEditScreen.kt"
    edit(p,"                        val avatarColorHex = visibleAvatarItem?.bgColor ?: fallbackColorHex","                        val avatarColorHex = visibleAvatarItem?.bgColor ?: fallbackColorHex\n                        val localAvatar = pcoreBuiltinAvatarUrl(selectedAvatarId)")
    edit(p,"avatarId = if (customAvatarUrl == null) selectedAvatarId else null,","avatarId = if (customAvatarUrl == null && localAvatar == null) selectedAvatarId else null,",2)
    edit(p,"avatarUrl = customAvatarUrl,","avatarUrl = customAvatarUrl ?: localAvatar,",2)
else:
    base=root/"app/src/main/java/com/nuvio/tv"
    p=base/"data/remote/supabase/AvatarRepository.kt"
    rows=",\n".join(f'    AvatarCatalogItem("pcore-{name}", "{name.title()}", "file:///android_asset/pcore_avatars/{name}.png", "Pcore", {i}, "{color}")' for i,(name,color) in enumerate(zip(names,colors)))
    with p.open("a",encoding="utf-8") as f: f.write("\ninternal val pcoreBuiltinAvatars = listOf(\n"+rows+"\n)\ninternal fun pcoreBuiltinAvatarUrl(id: String?): String? = pcoreBuiltinAvatars.firstOrNull { it.id == id }?.imageUrl\n")
    edit(p,"        val standardCatalog = getStandardAvatarCatalog()","        val standardCatalog = pcoreBuiltinAvatars + try { getStandardAvatarCatalog() } catch (e: CancellationException) { throw e } catch (e: Exception) { emptyList() }")
    edit(p,"        return catalog.find { it.id == avatarId }?.imageUrl","        return pcoreBuiltinAvatarUrl(avatarId) ?: catalog.find { it.id == avatarId }?.imageUrl")
    p=base/"core/profile/ProfileManager.kt"
    edit(p,"            avatarId = avatarId\n","            avatarId = avatarId.takeUnless { com.nuvio.tv.data.remote.supabase.pcoreBuiltinAvatarUrl(it) != null },\n            avatarUrl = com.nuvio.tv.data.remote.supabase.pcoreBuiltinAvatarUrl(avatarId)\n")
    p=base/"ui/screens/profile/ProfileSelectionScreen.kt"
    edit(p,"                                avatarId = selectedAvatarId,\n                                avatarUrl = if (hasChangedAvatarSelection) null else profile.avatarUrl,","                                avatarId = selectedAvatarId.takeUnless { com.nuvio.tv.data.remote.supabase.pcoreBuiltinAvatarUrl(it) != null },\n                                avatarUrl = com.nuvio.tv.data.remote.supabase.pcoreBuiltinAvatarUrl(selectedAvatarId) ?: if (hasChangedAvatarSelection) null else profile.avatarUrl,")
print("Six original offline profile illustrations installed")
