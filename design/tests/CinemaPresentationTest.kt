package com.vanimusic.lampa.offline

fun main(){
    fun a(id:String,kind:String,key:String="")=Action(id,id,"","",kind,false,settingKey=key)
    val play=a("1","play");val online=a("2","online");val down=a("3","download");val bookmark=a("4","bookmark");val reaction=a("5","reaction");val extra=a("6","unknown");val header=a("7","online")
    val s=Screen(actions=listOf(play,online,down,bookmark,reaction),extraActions=listOf(online,extra),headerActions=listOf(header))
    val layout=detailActions(s,true)
    check(layout.primary==online&&layout.download==down)
    check(layout.quick==listOf(bookmark,reaction))
    check(layout.more==listOf(play,extra,header))
    check(detailActions(s,false).quick==listOf(bookmark))
    check(detailActions(Screen(headerActions=listOf(header)),true).primary==null)
    val rows=listOf(a("h","heading"),a("1","switch","background"),a("2","switch","unknown"),a("h2","heading"),a("3","select","player_hls_method"))
    check(settingSections(rows,false).flatMap{it.entries}.map{it.id}==listOf("2"))
    check(settingSections(rows,true).map{it.title}==listOf("h","h2"))
    check(settingSections(rows+rows,false).size==1)
    check(normalizedQuery("  test  ")=="test")
    check(normalizedQuery("x".repeat(300)).length==256)
    check(catalogueTarget(-1,2,0)==4)
    check(catalogueTarget(Int.MAX_VALUE,0,Int.MAX_VALUE)==400)
    println("12 presentation policy checks passed")
}
