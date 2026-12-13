from pathlib import Path
import sys
import xml.etree.ElementTree as ET
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
assets=root/("androidApp/src/main/assets/pcore_avatars" if mobile else "app/src/main/assets/pcore_avatars")
assets.mkdir(parents=True,exist_ok=True)
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:110]}")
    p.write_text(s.replace(old,new),encoding="utf-8")

# Original vector illustrations. Curved silhouettes, warm linework, highlights and shadows.
# No external images, font assets, brand marks or new dependencies.
def path(d,fill,stroke="#423347",w=3):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{w}" stroke-linecap="round" stroke-linejoin="round"/>'
def ell(x,y,rx,ry,c,stroke="none",w=3):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{c}" stroke="{stroke}" stroke-width="{w}"/>'
def face(x=100,y=100,fur="#FFEDD8",nose="#5B3D4B",blush="#F3A5A2"):
    return "".join([
        ell(x-23,y,7,10,nose),ell(x+23,y,7,10,nose),
        ell(x-25,y-3,2.4,3.4,"#FFFFFF"),ell(x+21,y-3,2.4,3.4,"#FFFFFF"),
        ell(x-32,y+13,11,6,blush),ell(x+32,y+13,11,6,blush),
        path(f"M{x-5} {y+10} Q{x} {y+5} {x+5} {y+10} Q{x} {y+16} {x-5} {y+10}",nose,nose,1.5),
        path(f"M{x-11} {y+18} Q{x-5} {y+24} {x} {y+18} Q{x+5} {y+24} {x+11} {y+18}","none",nose,2.4),
    ])
def rabbit(bg,coat=None,style=None):
    line="#4C3544" if not coat else "#302B40"
    f="#F9E4CD" if not coat else "#F3DECC"
    s=path("M31 200 C32 154 66 138 100 138 C134 138 168 154 169 200 Z",coat or "#8DC6AA",line,3)
    s+=path("M62 88 C31 65 34 8 51 9 C71 10 84 54 86 82 Z",f,line,3)
    s+=path("M114 82 C116 50 130 6 148 9 C167 12 168 62 138 88 Z",f,line,3)
    s+=path("M55 68 C45 49 43 23 51 24 C62 25 72 51 74 75 Z","#EDA9A8","none")
    s+=path("M126 75 C129 50 140 23 149 24 C156 26 155 50 144 68 Z","#EDA9A8","none")
    s+=path("M100 58 C132 58 154 76 157 105 C161 133 138 154 100 156 C62 154 39 134 43 105 C46 76 68 58 100 58 Z",f,line,3.5)
    s+=ell(66,81,13,6,"#FFF9EE")
    s+=face(100,109, f, line, "#F2AAA0")
    if style=="detective":
        s+=path("M35 86 Q100 70 166 86 Q155 96 100 95 Q47 97 35 86 Z","#60514F",line)
        s+=path("M59 83 L67 51 Q83 41 98 50 L109 45 Q127 43 136 53 L143 83 Z","#76645C",line)
        s+=path("M65 72 Q100 78 139 72 L141 82 Q100 88 63 81 Z","#292A3B","none")
        s+=path("M58 157 L84 178 L70 188 L91 200 L39 200 Z","#B39B83",line)
        s+=path("M142 157 L116 178 L130 188 L109 200 L161 200 Z","#B39B83",line)
        s+=path("M91 169 L109 169 L104 184 L108 200 L94 200 L97 184 Z","#8F4648",line,2)
    elif style=="pilot":
        s+=path("M40 107 Q34 60 59 53 Q100 37 141 53 Q166 60 160 107 L149 100 Q146 76 100 75 Q54 76 51 100 Z","#576C91",line)
        s+=path("M50 84 Q100 63 150 84 L146 103 Q100 88 54 103 Z","#78BCC4",line)
        s+=path("M48 154 L73 179 L59 195 L41 200 Z","#B1CAD2",line)
        s+=path("M152 154 L127 179 L141 195 L159 200 Z","#B1CAD2",line)
        s+=path("M94 181 L106 181 L106 200 L94 200 Z","#D2AF76",line,2)
    elif style=="gala":
        s+=path("M55 151 L100 184 L145 151 L132 200 L68 200 Z","#F9EEE2",line)
        s+=path("M46 158 L89 185 L70 190 L78 200 L30 200 Z","#36314B",line)
        s+=path("M154 158 L111 185 L130 190 L122 200 L170 200 Z","#36314B",line)
        s+=path("M100 178 L84 170 L84 187 L100 180 L116 187 L116 170 Z","#C56B79",line,2)
    elif style=="wizard":
        s+=path("M36 81 Q102 66 165 83 Q152 99 100 98 Q48 99 36 81 Z","#66649C",line)
        s+=path("M59 85 Q70 31 130 18 L117 42 L144 85 Z","#7E78B4",line)
        s+=path("M111 49 L114 57 L123 60 L115 64 L113 72 L108 64 L100 61 L108 57 Z","#F6D398","none")
        s+=path("M63 154 L100 177 L137 154 L153 200 L47 200 Z","#837CB9",line)
        s+=ell(100,180,7,7,"#E8C187",line,2)
    else:
        s+=path("M66 158 Q100 179 134 158 L124 178 Q100 190 76 178 Z","#FFF0BA",line,2)
    return s
def bun():
    s=ell(100,179,56,13,"#B67954")
    s+=path("M100 34 C141 34 169 65 169 108 C169 147 140 166 100 166 C60 166 31 147 31 108 C31 66 60 34 100 34 Z","#F8C36E","#995D4D",4)
    s+=path("M47 98 Q50 55 95 48 Q74 54 64 79 Q58 97 47 98 Z","#FFE1A0","none")
    s+=path("M55 139 Q100 166 145 139 Q130 163 100 166 Q70 163 55 139 Z","#E89E53","none")
    s+=face(100,101,nose="#815344",blush="#ECA27B")
    s+=path("M87 35 Q99 18 115 30 Q108 44 87 35 Z","#DB9A56","#995D4D",2)
    return s
def turnip():
    s=ell(100,182,52,10,"#A8B49A")
    s+=path("M99 62 Q71 15 39 27 Q34 58 90 76 Z","#68AD8A","#467A70",3)
    s+=path("M102 64 Q114 15 153 22 Q164 48 110 76 Z","#8CC29A","#467A70",3)
    s+=path("M100 64 Q87 10 112 8 Q136 30 108 70 Z","#79B797","#467A70",3)
    s+=path("M100 59 C60 55 34 80 38 114 C41 143 73 153 91 169 Q99 183 105 170 C123 153 159 143 162 112 C166 80 140 55 100 59 Z","#F4E4C7","#806372",3)
    s+=path("M42 96 Q100 62 158 96 L156 82 Q100 42 45 82 Z","#D99CB9","none")
    s+=ell(70,87,14,7,"#FFF6DC")
    s+=face(100,112,nose="#73546B",blush="#E9A5A4")
    return s
def bear():
    s=path("M35 200 C41 152 67 146 100 146 C133 146 159 152 165 200 Z","#C6A0D4","#70515D",3)
    for x in [50,150]:
        s+=ell(x,61,24,24,"#C9916E","#70515D",3)+ell(x,61,13,13,"#F1C0A2")
    s+=path("M100 42 C138 42 164 72 161 110 C158 146 132 157 100 157 C68 157 42 146 39 110 C36 72 62 42 100 42 Z","#E1B18D","#70515D",3)
    s+=ell(100,128,31,20,"#F5D6B0")
    s+=face(100,106,nose="#674959",blush="#E8A18F")
    s+=path("M70 157 Q100 180 130 157 L123 176 Q100 189 77 176 Z","#F5DE8F","#70515D",2)
    return s
items=[
("kids-bun","Колобок","pcore-kids","#F3CF9A",bun()),
("kids-turnip","Репка","pcore-kids","#D7E8C6",turnip()),
("kids-rabbit","Зайчик","pcore-kids","#C4E4D7",rabbit("#C4E4D7")),
("kids-bear","Мишка","pcore-kids","#E6D6F0",bear()),
("cinema-noir","Детектив","pcore-cinema","#887A90",rabbit("#887A90","#AD907B","detective")),
("cinema-space","Космонавт","pcore-cinema","#6C91AB",rabbit("#6C91AB","#66809E","pilot")),
("cinema-gala","Премьера","pcore-cinema","#B37483",rabbit("#B37483","#38314A","gala")),
("cinema-fantasy","Волшебник","pcore-cinema","#807CA6",rabbit("#807CA6","#666498","wizard")),
]
for name,label,category,color,body in items:
    doc=f'<svg xmlns="http://www.w3.org/2000/svg" width="240" height="240" viewBox="0 0 200 200"><defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1"><stop stop-color="{color}"/><stop offset="1" stop-color="#54475F" stop-opacity=".35"/></linearGradient></defs><rect width="200" height="200" fill="{color}"/><rect width="200" height="200" fill="url(#bg)"/><circle cx="100" cy="94" r="79" fill="#FFFFFF" opacity=".14"/><circle cx="27" cy="35" r="5" fill="#FFFFFF" opacity=".45"/><circle cx="178" cy="54" r="3" fill="#FFFFFF" opacity=".5"/>{body}</svg>'
    ET.fromstring(doc)
    (assets/(name+".svg")).write_text(doc,encoding="utf-8")

if mobile:
    base=root/"composeApp/src/commonMain/kotlin/com/nuvio/app/features/profiles"
    p=root/"composeApp/src/androidMain/kotlin/com/nuvio/app/features/profiles/PcoreAvatars.android.kt"
    s=p.read_text(encoding="utf-8").replace('category = "Pcore"','category = "pcore-legacy"')
    rows=",\n".join(f'    AvatarCatalogItem(id = "pcore-{name}", displayName = "{label}", category = "{category}", sortOrder = {i}, bgColor = "{color}", localImageUrl = "file:///android_asset/pcore_avatars/{name}.svg")' for i,(name,label,category,color,_) in enumerate(items))
    s=s.replace("listOf(\n","listOf(\n"+rows+",\n",1)
    p.write_text(s,encoding="utf-8")
    p=base/"ProfileEditScreen.kt"
    edit(p,"import androidx.compose.material3.Switch\n","import androidx.compose.material3.Switch\nimport androidx.compose.material3.FilterChip\n")
    edit(p,"    val avatars by AvatarRepository.avatars.collectAsStateWithLifecycle()","""    val avatars by AvatarRepository.avatars.collectAsStateWithLifecycle()
    var kidsArtwork by rememberSaveable { mutableStateOf(currentProfile?.avatarUrl?.contains("/kids-") == true || currentProfile?.avatarId?.startsWith("pcore-kids-") == true) }
    val curatedAvatars = remember(avatars, kidsArtwork) {
        avatars.filter { it.category == if (kidsArtwork) "pcore-kids" else "pcore-cinema" }
    }
    val visibleAvatars = if (kidsArtwork) curatedAvatars else curatedAvatars + avatars.filterNot { it.id.startsWith("pcore-") }""")
    edit(p,"    LaunchedEffect(isNew, avatars, selectedAvatarId, avatarUrl) {","    LaunchedEffect(isNew, visibleAvatars, selectedAvatarId, avatarUrl) {")
    edit(p,"if (isNew && avatarUrl.isBlank() && selectedAvatarId == null && avatars.isNotEmpty())","if (isNew && avatarUrl.isBlank() && selectedAvatarId == null && visibleAvatars.isNotEmpty())")
    edit(p,"selectedAvatarId = avatars.first().id","selectedAvatarId = visibleAvatars.first().id")
    edit(p,"                    AvatarPicker(\n                        avatars = avatars,","""                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        FilterChip(selected = kidsArtwork, onClick = {
                            if (!kidsArtwork) {
                                kidsArtwork = true
                                avatarUrl = ""
                                selectedAvatarId = avatars.firstOrNull { it.category == "pcore-kids" }?.id
                            }
                        }, label = { Text(stringResource(Res.string.pcore_avatar_kids)) })
                        FilterChip(selected = !kidsArtwork, onClick = {
                            if (kidsArtwork) {
                                kidsArtwork = false
                                avatarUrl = ""
                                selectedAvatarId = avatars.firstOrNull { it.category == "pcore-cinema" }?.id
                            }
                        }, label = { Text(stringResource(Res.string.pcore_avatar_cinema)) })
                    }
                    AvatarPicker(
                        avatars = visibleAvatars,""")
    res=root/"composeApp/src/commonMain/composeResources"
else:
    base=root/"app/src/main/java/com/nuvio/tv"
    p=base/"data/remote/supabase/AvatarRepository.kt"
    s=p.read_text(encoding="utf-8")
    a=s.index("internal val pcoreBuiltinAvatars = listOf(")
    rows=",\n".join(f'    AvatarCatalogItem("pcore-{name}", "{label}", "file:///android_asset/pcore_avatars/{name}.svg", "{category}", {i}, "{color}")' for i,(name,label,category,color,_) in enumerate(items))
    s=s[:a]+s[a:].replace('", "Pcore",','", "pcore-legacy",').replace("listOf(\n","listOf(\n"+rows+",\n",1)
    p.write_text(s,encoding="utf-8")
    p=base/"ui/components/AvatarPickerGrid.kt"
    edit(p,'private val PinnedAvatarCategories = listOf("anime", "animation", "tv", "movie", "gaming")','private val PinnedAvatarCategories = listOf("pcore-kids", "pcore-cinema", "anime", "animation", "tv", "movie", "gaming")')
    edit(p,'                .mapNotNull { avatar -> avatar.category.trim().takeIf { it.isNotEmpty() } }','                .mapNotNull { avatar -> avatar.category.trim().takeIf { it.isNotEmpty() && it != "pcore-legacy" } }')
    edit(p,'    var selectedCategory by remember { mutableStateOf("all") }','''    var selectedCategory by remember { mutableStateOf(
        avatars.firstOrNull { it.id == selectedAvatarId }?.category?.takeIf { it in setOf("pcore-kids", "pcore-cinema") }
            ?: "pcore-cinema"
    ) }''')
    edit(p,"    val selectedCategoryRequester = categoryRequesters.getValue(selectedCategory)","    val selectedCategoryRequester = categoryRequesters[selectedCategory] ?: categoryRequesters.getValue(\"all\")")
    edit(p,'            "all" -> avatars','            "all" -> avatars.filterNot { it.category == "pcore-legacy" }')
    edit(p,'        "all" -> stringResource(R.string.profile_avatar_category_all)','''        "pcore-kids" -> stringResource(R.string.pcore_avatar_kids)
        "pcore-cinema" -> stringResource(R.string.pcore_avatar_cinema)
        "all" -> stringResource(R.string.profile_avatar_category_all)''')
    p=base/"ui/screens/profile/ProfileSelectionScreen.kt"
    edit(p,"        mutableStateOf(profile.avatarId)\n    }","        mutableStateOf(profile.avatarId ?: avatarCatalog.firstOrNull { it.imageUrl == profile.avatarUrl }?.id)\n    }")
    res=root/"app/src/main/res"
for folder,labels in [("values",["Fairy tales","Cinema"]),("values-ru",["Сказки","Кино"])]:
    p=res/folder/"strings.xml"
    edit(p,"</resources>",f'\n    <string name="pcore_avatar_kids">{labels[0]}</string>\n    <string name="pcore_avatar_cinema">{labels[1]}</string>\n</resources>')
    ET.parse(p)
print("Eight hand-authored vector avatars and separate avatar collections installed")
