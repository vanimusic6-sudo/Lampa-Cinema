package com.vanimusic.lampa.offline

/** Pure presentation rules; screen components consume these without changing plugin actions. */
internal data class DetailActions(val primary:Action?,val download:Action?,val quick:List<Action>,val more:List<Action>)
internal fun detailActions(s:Screen,reactions:Boolean):DetailActions {
    val card=(s.actions+s.extraActions).distinctBy{it.id}.filter{reactions||it.kind!="reaction"}
    val all=(card+s.headerActions).distinctBy{it.id}.filter{reactions||it.kind!="reaction"}
    val primary=card.firstOrNull{it.kind=="online"}?:card.firstOrNull{it.kind=="play"}
    val download=card.firstOrNull{it.kind=="download"}
    val rest=all.filter{it.id!=primary?.id&&it.id!=download?.id&&it.kind !in setOf("comment","comment_add","comments")}
    val quick=listOf("bookmark","reaction","subscribe","trailer").mapNotNull{k->rest.firstOrNull{it.kind==k&&card.any{c->c.id==it.id}}}
    return DetailActions(primary,download,quick,rest.filter{a->quick.none{it.id==a.id}})
}
internal val visualSettingKeys=setOf("interface_size","animation","advanced_animation","card_interfice_type","card_interfice_poster","card_interfice_cover","card_interfice_reactions","background","background_type","black_style","glass_style","glass_opacity","mask","menu_always","light_version")
private val advancedSettings=setOf("scroll_type","player_scale_method","player_hls_method","subtitles_ass_mode","subtitles_ass_fonts","subtitles_ass_readable","infuse_launch_mode","player_external_fullscreen","player_torrent_gst_warning")
internal data class SettingSection(val title:String,val entries:List<Action>)
internal fun settingSections(actions:List<Action>,advanced:Boolean):List<SettingSection>{
    val result=mutableListOf<SettingSection>()
    var heading=""
    var rows=mutableListOf<Action>()
    fun flush(){if(rows.isNotEmpty())result.add(SettingSection(heading,rows.toList()));rows=mutableListOf()}
    for(a in actions.distinctBy{it.id}){
        if(a.kind=="heading"){flush();heading=a.title}
        else if(a.settingKey !in visualSettingKeys&&(a.settingKey in advancedSettings)==advanced)rows.add(a)
    }
    flush()
    return result
}
internal fun normalizedQuery(value:String)=value.trim().take(256)
internal fun catalogueTarget(lastVisible:Int,headerItems:Int,rowCount:Int):Int {
    val visible=(lastVisible.toLong()+1-headerItems.coerceAtLeast(0)).coerceIn(0L,rowCount.coerceIn(0,400).toLong()).toInt()
    return ((visible+5)/2*2).coerceIn(4,400)
}

// Preserve source metadata but split at actual separators rather than assigning the rating a separate column.
internal fun detailMetadata(meta:String):Pair<String,String>{
    val parts=meta.split('·','•').map{it.trim()}.filter{it.isNotEmpty()}
    return parts.take(2).joinToString(" · ") to parts.drop(2).joinToString(" · ")
}
internal fun extensionActionTitle(a:Action,index:Int):String {
    val title=a.title.trim()
    return when {
        title.equals("friends",true)->"Друзья"
        title.isEmpty()||title=="Действие расширения"||title=="Панель расширения"->"Расширение "+(index+1)
        else->title
    }
}

/** Hide automatic resolver choices, never download quality or management actions. */
internal fun visibleOnlineControl(item:OnlineItem):Boolean {
    val kind=item.kind.lowercase().trim().replace('-','_')
    val title=item.title.lowercase().trim()
    if(kind in setOf("quality","download_quality","download","delete","cancel","select_all","manage"))return true
    return kind !in setOf("source","voice","translation","provider","voiceover","dub","audio","voice_select","source_select","select_voice","select_source") && listOf("источник","озвучка","озвучивание","перевод","source:","voice:","выбрать источник","выбрать озвучку").none{title.startsWith(it)}
}

/** One stable lazy-list header, independent of network response order. */
internal fun homeHeaderCount(home:Boolean,filters:Boolean):Int=if(home||filters)1 else 0
internal fun homeHeroFilms(rows:List<Rail>):List<Film> = rows.sortedBy{if(it.title.trim().equals("Для вас",true))0 else 1}.asSequence().flatMap{it.cards.asSequence()}.filter{!it.disabled&&it.shape=="poster"&&it.title.isNotBlank()&&(it.backdrop.isNotBlank()||it.poster.isNotBlank())}.distinctBy{it.id}.distinctBy{it.title.trim().lowercase()}.take(5).toList()
internal fun detailSynopsis(tagline:String,description:String):Pair<String,String>{
    val desc=description.trim();val slogan=tagline.trim()
    return slogan.takeUnless{it.isBlank()||it.equals(desc,true)}.orEmpty() to desc
}

internal val collectionLinks=listOf(Triple("favorite","Закладки","bookmark"),Triple("history","История","history"),Triple("subscribes","Подписки","subscribe"),Triple("mytorrents","Торренты","download"),Triple("menu","Все разделы","menu"))
internal fun posterMetadata(value:String):String=Regex("^(\\d{4})(?:-\\d{2}-\\d{2})?$").matchEntire(value.trim())?.groupValues?.get(1)?:value.trim().take(80)

internal fun resumeFraction(percent:Float):Float?=percent.takeIf{it.isFinite()&&it in 0f..100f}?.div(100f)
internal fun collectionDestinations(downloadsAvailable:Boolean):List<Triple<String,String,String>> = if(downloadsAvailable)collectionLinks.take(2)+Triple("downloads","Загрузки","download")+collectionLinks.drop(2) else collectionLinks
