package com.vanimusic.lampa.offline

/** Pure presentation rules; screen components consume these without changing plugin actions. */
internal data class DetailActions(val primary:Action?,val download:Action?,val quick:List<Action>,val more:List<Action>)
internal fun detailActions(s:Screen,reactions:Boolean):DetailActions {
    val all=(s.actions+s.extraActions+s.headerActions).distinctBy{it.id}.filter{reactions||it.kind!="reaction"}
    val primary=all.firstOrNull{it.kind=="online"}?:all.firstOrNull{it.kind=="play"}
    val download=all.firstOrNull{it.kind=="download"}
    val rest=all.filter{it.id!=primary?.id&&it.id!=download?.id}
    val quick=listOf("bookmark","reaction","subscribe").mapNotNull{k->rest.firstOrNull{it.kind==k}}
    return DetailActions(primary,download,quick,rest.filter{a->quick.none{it.id==a.id}})
}
private val advancedSettings=setOf("light_version","menu_always","background","background_type","black_style","glass_style","glass_opacity","mask","scroll_type","player_scale_method","player_hls_method","subtitles_ass_mode","subtitles_ass_fonts","subtitles_ass_readable","infuse_launch_mode","player_external_fullscreen","player_torrent_gst_warning")
internal data class SettingSection(val title:String,val entries:List<Action>)
internal fun settingSections(actions:List<Action>,advanced:Boolean):List<SettingSection>{
    val result=mutableListOf<SettingSection>()
    var heading=""
    var rows=mutableListOf<Action>()
    fun flush(){if(rows.isNotEmpty())result.add(SettingSection(heading,rows.toList()));rows=mutableListOf()}
    for(a in actions.distinctBy{it.id}){
        if(a.kind=="heading"){flush();heading=a.title}
        else if((a.settingKey in advancedSettings)==advanced)rows.add(a)
    }
    flush()
    return result
}
internal fun normalizedQuery(value:String)=value.trim().take(256)
internal fun catalogueTarget(lastVisible:Int,headerItems:Int,rowCount:Int):Int {
    val visible=(lastVisible+1-headerItems).coerceIn(0,rowCount.coerceAtLeast(0))
    return ((visible+5)/2*2).coerceIn(4,400)
}
