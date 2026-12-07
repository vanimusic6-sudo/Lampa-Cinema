package com.vanimusic.lampa.offline

import androidx.compose.foundation.layout.*
import androidx.compose.runtime.*
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import com.example.model.*
import com.example.ui.components.*

/** Immutable presentation projection only. IDs remain opaque scoped action tokens. */
internal fun Film.geminiItem(rank:Int?=null, media:String=""):MediaItem = MediaItem(
    id=id,title=title,originalTitle="",tagline="",overview=description,
    year=Regex("^[0-9]{4}").find(meta)?.value?.toIntOrNull()?:0,
    rating=rating.toDoubleOrNull()?.takeIf{it.isFinite()&&it in 0.0..10.0}?:0.0,
    kpRating=0.0,runtimeMinutes=0,ageRating="",qualityBadge="",
    mediaType=when(media){"tv"->MediaType.SERIES;"anime"->MediaType.ANIME;else->MediaType.MOVIE},
    genres=emptyList(),posterUrl=poster,backdropUrl=backdrop,accentColorHex=0xFF302923,
    isTopTenRank=rank,engineMeta=meta
)

@Composable internal fun GeminiHero(films:List<Film>,act:(String,Boolean)->Unit,cmd:(String,String)->Unit){
    val usable=remember(films){films.filter{!it.disabled&&it.canBookmark}}
    val items=remember(usable){usable.map{it.geminiItem()}}
    val bookmarked=remember(usable){usable.filter{it.bookmarked}.mapTo(hashSetOf()){it.id}}
    HeroCarousel(items,bookmarked,
        onPlayClick={cmd("card_play",it.id)},onDetailClick={act(it.id,false)},
        onBookmarkClick={cmd("card_bookmark",it.id)})
}

@Composable internal fun GeminiRail(rail:Rail,wide:Boolean,act:(String,Boolean)->Unit,cmd:(String,String)->Unit,onNearEnd:(()->Unit)?=null){
    // Keep the same lazy-row identity while a page adds specialized tiles.
    // Only individual unsupported items need their compatibility renderer.
    val originals=remember(rail.cards){rail.cards.associateBy{it.id}}
    val items=remember(rail){rail.cards.map{it.geminiItem(media=rail.media)}}
    val progress=remember(rail){rail.cards.mapNotNull{f->resumeFraction(f.progress)?.let{
        f.id to PlaybackProgress(f.id,0,0,engineFraction=it,engineLabel=f.resumeLabel)
    }}.toMap()}
    val style=if(rail.media=="continue")RailStyle.CONTINUE_WATCHING else RailStyle.POSTER
    CinemaContentRail(ContentRail(rail.id,rail.title,style=style,items=items),progress,
        onItemClick={act(it.id,false)},onPlayClick={cmd("card_play",it.id)},onNearEnd=onNearEnd,
        isSpecial={item->originals[item.id]?.let{it.disabled||it.shape!="poster"}==true},
        specialContent={item->originals[item.id]?.let{FilmTile(it,wide,act)}})
    if(rail.actions.isNotEmpty())ActionStrip(rail.actions,act,wide)
}

@Composable internal fun GeminiGenreStrip(cmd:(String,String)->Unit){
    GenreFilterStrip(GenreFilter.ALL,onSelect={genre->
        when(genre){
            GenreFilter.ALL->cmd("home","")
            GenreFilter.MOVIES->cmd("genre","movie")
            GenreFilter.SERIES->cmd("genre","tv")
            GenreFilter.ANIME->cmd("genre","anime")
            else->Unit
        }
    },availableGenres=listOf(GenreFilter.ALL,GenreFilter.MOVIES,GenreFilter.SERIES,GenreFilter.ANIME))
}

internal fun Screen.geminiTab():AppDestination = when {
    route=="search"->AppDestination.SEARCH
    destination=="services"->AppDestination.EXTENSIONS
    route=="settings"->AppDestination.SETTINGS
    destination=="collection"->AppDestination.COLLECTION
    else->AppDestination.HOME
}
internal fun geminiNavigate(tab:AppDestination,cmd:(String,String)->Unit){
    when(tab){
        AppDestination.HOME->cmd("home","")
        AppDestination.SEARCH->cmd("search","")
        AppDestination.COLLECTION->cmd("collection","")
        AppDestination.EXTENSIONS->cmd("services","")
        AppDestination.SETTINGS->cmd("settings","")
        else->Unit
    }
}

@Composable internal fun GeminiDetail(s:Screen,wide:Boolean,act:(String,Boolean)->Unit,cmd:(String,String)->Unit){
    val actions=remember(s.actions,s.extraActions,s.headerActions){(s.actions+s.extraActions+s.headerActions).distinctBy{it.id}}
    val primary=actions.firstOrNull{it.kind=="online"}?:actions.firstOrNull{it.kind=="play"}
    val trailer=actions.firstOrNull{it.title.contains("Capsule Trailer",true)}?:actions.firstOrNull{it.kind=="trailer"}
    val bookmark=actions.firstOrNull{it.kind=="bookmark"}
    val remainder=actions.filter{it.id!=primary?.id&&it.id!=trailer?.id&&it.id!=bookmark?.id}
    val item=remember(s.scope,s.title,s.poster,s.backdrop,s.rating,s.meta,s.description,s.tagline){
        Film(s.scope,s.title,s.meta,s.poster,s.backdrop,s.description,s.rating).geminiItem().copy(tagline=s.tagline)
    }
    com.example.ui.screens.DetailScreen(
        item=item,isBookmarked=bookmark?.selected==true,progress=null,similarItems=emptyList(),
        onBack={cmd("back","")},onPlayMain={primary?.let{act(it.id,false)}},
        onPlayTrailer={trailer?.let{act(it.id,false)}},onOpenSources={},
        onToggleBookmark={bookmark?.let{act(it.id,false)}},
        onPlayEpisode={},onLoadSeason={},onSelectSimilar={},
        playAvailable=primary!=null,trailerAvailable=trailer!=null,bookmarkAvailable=bookmark!=null,
        extraContent={
            if(remainder.isNotEmpty())item(key="engine_detail_actions"){ActionStrip(remainder,act,wide)}
            s.rows.forEach{rail->item(key="engine_detail_"+rail.id){GeminiRail(rail,wide,act,cmd)}}
        }
    )
}

@Composable internal fun GeminiServices(s:Screen,wide:Boolean,act:(String,Boolean)->Unit){
    val services=remember(s.actions){s.actions.filter{a->
        val key=(a.kind+" "+a.title).lowercase()
        listOf("capsule","skaz","amedia","аккаунт","account").any{key.contains(it)}
    }.distinctBy{it.id}}
    com.example.ui.screens.ServicesScreen {
        item(key="skaz-account"){SkazAccountCard()}
        if(services.isEmpty())item(key="services-empty"){
            androidx.compose.material3.Text("Настройки встроенных сервисов недоступны",color=androidx.compose.material3.MaterialTheme.colorScheme.onSurfaceVariant)
        }
        services.forEach{entry->
            item(key="service_"+entry.id){
                com.example.ui.screens.SettingsCard(entry.title){SettingsGroupTile(entry,wide,act)}
            }
        }
    }
}
