from pathlib import Path
import sys, xml.etree.ElementTree as ET
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
assets=root/("androidApp/src/main/assets/pcore_avatars" if mobile else "app/src/main/assets/pcore_avatars")
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source: {p}: {old[:110]!r}, {s.count(old)} matches")
    p.write_text(s.replace(old,new),encoding="utf-8")
# Account UI only. Keep the existing account pairing flow and activation URL validation.
p=base/"SkazAccountDialog.kt"
s=p.read_text(encoding="utf-8")
a=s.index("    val status = TextView(activity).apply")
b=s.index("    unlink.setOnClickListener",a)
s=s[:a]+'''    val density = activity.resources.displayMetrics.density
    fun dp(value: Int) = (value * density).toInt()
    val light = android.graphics.Color.rgb(244, 241, 238)
    val muted = android.graphics.Color.rgb(178, 176, 184)
    val accent = android.graphics.Color.rgb(239, 216, 178)
    fun rounded(color: Int, radius: Int, stroke: Int? = null) =
        android.graphics.drawable.GradientDrawable().apply {
            setColor(color)
            cornerRadius = dp(radius).toFloat()
            stroke?.let { setStroke(dp(1), it) }
        }
    fun label(value: String, size: Float, color: Int, bold: Boolean = false) =
        TextView(activity).apply {
            text = value
            textSize = size
            setTextColor(color)
            gravity = Gravity.CENTER
            if (bold) typeface = android.graphics.Typeface.create("sans-serif-medium", android.graphics.Typeface.NORMAL)
        }

    val badge = label("CAPSULE  /  ONLINE", 11f, accent, true)
    val title = label("Подключение Skaz", 24f, light, true)
    val status = label("Проверяем подключение…", 15f, muted)
    val code = label("", 24f, light, true).apply {
        typeface = android.graphics.Typeface.MONOSPACE
        letterSpacing = 0.12f
        visibility = View.GONE
        setPadding(dp(16), dp(10), dp(16), dp(10))
        background = rounded(android.graphics.Color.rgb(44, 44, 51), 12)
    }
    val qr = ImageView(activity).apply {
        visibility = View.GONE
        contentDescription = "QR-код для входа в Skaz"
        setPadding(dp(12), dp(12), dp(12), dp(12))
        background = rounded(android.graphics.Color.WHITE, 16)
        scaleType = ImageView.ScaleType.FIT_CENTER
    }
    val content = LinearLayout(activity).apply {
        orientation = LinearLayout.VERTICAL
        gravity = Gravity.CENTER
        setPadding(dp(26), dp(24), dp(26), dp(12))
        fun row(view: View, top: Int) {
            addView(view, LinearLayout.LayoutParams(-1, -2).apply { topMargin = dp(top) })
        }
        row(badge, 0)
        row(title, 8)
        row(status, 12)
        addView(qr, LinearLayout.LayoutParams(dp(160), dp(160)).apply { topMargin = dp(16) })
        row(code, 12)
    }
    val dialog = AlertDialog.Builder(activity, android.R.style.Theme_Material_Dialog_Alert)
        .setView(content)
        .setNegativeButton("Закрыть", null)
        .setPositiveButton("Подключить", null)
        .setNeutralButton("Отключить", null)
        .create()

    dialog.setOnDismissListener {
        scope.cancel()
        qr.setImageDrawable(null)
    }
    dialog.show()
    dialog.window?.apply {
        setBackgroundDrawable(rounded(android.graphics.Color.rgb(26, 26, 31), 24))
        val available = activity.resources.displayMetrics.widthPixels - dp(32)
        setLayout(minOf(available, dp(520)).coerceAtLeast(dp(240)), -2)
        setDimAmount(0.55f)
    }
    val action = dialog.getButton(AlertDialog.BUTTON_POSITIVE)
    val unlink = dialog.getButton(AlertDialog.BUTTON_NEUTRAL)
    val close = dialog.getButton(AlertDialog.BUTTON_NEGATIVE)
    for (button in listOf(action, unlink, close)) {
        button.isAllCaps = false
        button.textSize = 14f
        button.setPadding(dp(12), dp(10), dp(12), dp(10))
        button.setTextColor(android.content.res.ColorStateList(
            arrayOf(intArrayOf(-android.R.attr.state_enabled), intArrayOf(android.R.attr.state_focused), intArrayOf()),
            intArrayOf(muted, android.graphics.Color.rgb(29, 26, 25), accent)
        ))
        button.background = android.graphics.drawable.StateListDrawable().apply {
            addState(intArrayOf(android.R.attr.state_focused), rounded(accent, 12))
            addState(intArrayOf(), rounded(android.graphics.Color.TRANSPARENT, 12))
        }
    }
    action.isEnabled = false
    unlink.visibility = View.GONE

    fun showLinked(linked: Boolean) {
        title.text = if (linked) "Аккаунт подключён" else "Подключение Skaz"
        status.text = if (linked) "Сервис связан с этим устройством. Дата окончания подписки не предоставлена."
            else "Войди через телефон или браузер. Нужен аккаунт Skaz с действующей подпиской."
        status.setTextColor(muted)
        qr.visibility = View.GONE
        qr.setImageDrawable(null)
        code.visibility = View.GONE
        code.text = ""
        action.text = "Подключить"
        action.visibility = if (linked) View.GONE else View.VISIBLE
        action.isEnabled = !linked
        unlink.visibility = if (linked) View.VISIBLE else View.GONE
        if (linked) close.requestFocus() else action.requestFocus()
    }

'''+s[b:]
s=s.replace('''                        qr.visibility = View.GONE
                        status.text = "Запрашиваю код входа…"''','''                        title.text = "Подключение Skaz"
                        qr.visibility = View.GONE
                        code.visibility = View.GONE
                        status.text = "Получаем безопасный код входа…"''',1)
s=s.replace('''                        status.text = "Отсканируй QR-код на телефоне. Код входа — $'''+'{state.code}"', '''                        title.text = "Подтверди вход"
                        status.text = "Отсканируй QR-код телефоном, затем подтверди подключение на сайте."
                        code.text = state.code
                        code.visibility = View.VISIBLE''',1)
s=s.replace('''                    is SkazPairingState.Failed -> {
                        showLinked(false)''','''                    is SkazPairingState.Failed -> {
                        showLinked(false)
                        title.text = "Не удалось подключиться"''',1)
# Unlink must restore the original click action, not the last expired activation URL.
s=s.replace("    unlink.setOnClickListener {","    lateinit var startLink: () -> Unit\n    unlink.setOnClickListener {",1)
s=s.replace("            if (unlinked) showLinked(false) else status.text = \"Не удалось отключить аккаунт.\"","            if (unlinked) {\n                showLinked(false)\n                action.setOnClickListener { startLink() }\n            } else status.text = \"Не удалось отключить аккаунт.\"")
s=s.replace("    action.setOnClickListener { beginLink() }\n    scope.launch", "    startLink = { beginLink() }\n    action.setOnClickListener { startLink() }\n    scope.launch",1)
assert "onLinked()" in s and "activationLink(state.url)" in s and "return true" in s
p.write_text(s,encoding="utf-8")
# Refine the original vector artwork without replacing existing profile IDs.
# The costume silhouettes are recognizable homages, not copied character artwork or logos.
def P(d,fill,stroke="#332B39",w=2.2):
    return f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{w}" stroke-linejoin="round" stroke-linecap="round"/>'
def E(x,y,rx,ry,c,stroke="none",w=2):
    return f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}" fill="{c}" stroke="{stroke}" stroke-width="{w}"/>'
def bunny(theme):
    fur="#EAD6BC"; ink="#332B39"
    # Soft asymmetric silhouette, consistent line weight and highlights, larger expressive eyes.
    body=P("M21 200 Q23 159 62 146 Q100 133 138 146 Q177 159 179 200Z",theme[1])
    ears=P("M58 84 C31 55 31 12 49 9 C68 7 82 44 85 77Z",fur)+P("M115 77 C119 42 132 7 151 9 C171 11 168 58 142 84Z",fur)
    ears+=P("M54 65 Q40 33 49 24 Q61 22 73 70Z","#D69D99","none")+P("M126 70 Q139 22 151 24 Q159 35 146 65Z","#D69D99","none")
    head=P("M100 58 C132 58 156 82 158 111 C160 140 134 158 101 158 C68 158 42 142 42 111 C43 82 69 58 100 58Z",fur)
    head+=P("M46 118 Q55 148 100 151 Q145 148 154 118 Q153 158 100 158 Q49 158 46 118Z","#C8A68E","none")
    head+=E(68,79,12,5,"#F8EBD6")+E(79,107,9,13,ink)+E(122,107,9,13,ink)
    head+=E(76,103,3,4,"#FFF9F2")+E(119,103,3,4,"#FFF9F2")
    head+=E(63,125,9,4,"#DDA09B")+E(138,125,9,4,"#DDA09B")
    head+=P("M95 119 Q100 115 106 119 Q101 127 95 119Z","#68515A",ink,1.3)
    head+=P("M90 130 Q100 138 110 130","none",ink,2.1)
    return body+ears+head
themes={
"cinema-noir":("#B8A178","#9B7651","adventure"),
"cinema-space":("#526B8A","#D06B42","space"),
"cinema-gala":("#645268","#302E39","gala"),
"cinema-fantasy":("#675E8D","#443D61","magic"),
}
for name,(bg,coat,kind) in themes.items():
    shapes=bunny((bg,coat))
    if kind=="adventure":
        # Fedora, expedition satchel, warm desert tones.
        shapes+=P("M31 83 Q100 68 170 83 Q174 91 162 95 Q97 104 39 95 Q27 91 31 83Z","#71513B")
        shapes+=P("M59 83 L66 47 Q78 41 96 48 L110 42 Q128 41 135 50 L143 83 Q100 91 59 83Z","#956F4B")
        shapes+=P("M61 75 Q100 83 140 75 L143 85 Q100 95 59 85Z","#44352E")
        shapes+=P("M50 156 L88 185 L70 190 L78 200 L35 200Z","#BC9567")+P("M150 156 L112 185 L130 190 L122 200 L165 200Z","#BC9567")
        shapes+=P("M63 150 L78 149 L140 200 L124 200Z","#694A36")
    elif kind=="space":
        # Orange flight suit and white rebel-style helmet, with an amber visor.
        shapes+=P("M42 110 Q26 70 52 49 Q99 24 148 49 Q174 70 158 110 L144 105 Q139 78 100 78 Q61 78 56 105Z","#E8E8DF")
        shapes+=P("M48 82 Q100 66 152 82 L146 105 Q100 91 54 105Z","#DEA55D")
        shapes+=P("M87 39 L94 76 L106 76 L112 39Z","#C25A47","none")
        shapes+=P("M47 154 L66 149 L75 200 L52 200Z","#DADBDD")+P("M153 154 L134 149 L125 200 L148 200Z","#DADBDD")
        shapes+=P("M84 167 H116 V190 H84Z","#535B68")+E(95,178,4,4,"#E7B76B")+E(105,178,4,4,"#9CCBC6")
    elif kind=="gala":
        # Dark dinner jacket, bow tie, red rose: classic crime cinema.
        shapes+=P("M56 152 L100 181 L144 152 L133 200 H67Z","#F3EEE3")
        shapes+=P("M38 160 L84 183 L67 192 L78 200 H26Z","#302E39")
        shapes+=P("M162 160 L116 183 L133 192 L122 200 H174Z","#302E39")
        shapes+=P("M100 180 L84 172 L84 189 L100 182 L116 189 L116 172Z","#241F2C")
        shapes+=P("M134 174 L130 192","none","#73906C",2)
        shapes+=E(135,174,6,6,"#B74B56","#793B49",1)+E(132,172,4,4,"#D3757A")+E(137,170,4,4,"#C45D69")
    else:
        # Rounded glasses and a striped school scarf, rather than a generic pointed hat.
        shapes+=E(79,107,17,17,"none","#342A3C",3)+E(122,107,17,17,"none","#342A3C",3)
        shapes+=P("M96 105 Q100 101 105 105","none","#342A3C",3)
        shapes+=P("M98 68 L104 76 L99 81 L106 89","none","#AA775F",2)
        shapes+=P("M57 151 Q100 169 143 151 L140 168 Q100 183 60 168Z","#A14D57")
        shapes+=P("M76 157 L84 159 L85 175 L77 173Z","#D6AF65","none")
        shapes+=P("M112 159 L122 157 L123 174 L113 176Z","#D6AF65","none")
        shapes+=P("M123 170 L139 167 L148 200 H131Z","#A14D57")
        shapes+=P("M128 183 L144 180 L146 188 L130 191Z","#D6AF65","none")
    doc=f'<svg xmlns="http://www.w3.org/2000/svg" width="240" height="240" viewBox="0 0 200 200"><defs><linearGradient id="bg" x2="0.8" y2="1"><stop stop-color="{bg}"/><stop offset="1" stop-color="#34303F"/></linearGradient></defs><rect width="200" height="200" fill="url(#bg)"/><circle cx="100" cy="93" r="79" fill="#FFF2DE" opacity=".12"/>{shapes}</svg>'
    ET.fromstring(doc)
    (assets/(name+".svg")).write_text(doc,encoding="utf-8")
# More coherent matte palette for the fairy tale collection, retaining recognizable illustrations.
for name in ["kids-bun","kids-turnip","kids-rabbit","kids-bear"]:
    p=assets/(name+".svg")
    s=p.read_text(encoding="utf-8")
    s=s.replace('stop-opacity=".35"','stop-opacity=".18"')
    ET.fromstring(s)
    p.write_text(s,encoding="utf-8")
if mobile:
    p=root/"iosApp/Configuration/Version.xcconfig"
    edit(p,"CURRENT_PROJECT_VERSION=179","CURRENT_PROJECT_VERSION=180")
    edit(p,"MARKETING_VERSION=1.0.20","MARKETING_VERSION=1.0.21")
print("Account panel and four cinematic vector avatar costume designs updated")
