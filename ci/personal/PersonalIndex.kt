package com.nuvio.tv.ui.screens.personal

internal enum class Shelf(val ru: String, val en: String) {
    RESUME("Продолжить", "Continue"), HISTORY("История", "History"),
    FAVORITE("Избранное", "Favorites"), BOOKMARKS("Закладки", "Bookmarks"),
    LATER("Позже", "Later"), LIKE("Нравится", "Liked"), WATCHING("Смотрю", "Watching"),
    PLANNED("Запланировано", "Planned"), SEEN("Просмотрено", "Watched"),
    WAITING("Жду продолжения", "Awaiting next season"), DROPPED("Брошено", "Dropped"),
    PEOPLE("Мои персоны", "People"), FOLLOWING("Подписки", "Subscriptions"),
    CALENDAR("Расписание", "Calendar"), FEED("Лента", "Activity"),
    STATS("Достижения", "Achievements"),
    PICKS("Подборки", "Collections"), CUSTOM("Мои подборки", "My collections"),
    MOVIES("Фильмы", "Movies"), SERIES("Сериалы", "Series"),
    CARTOONS("Мультфильмы", "Animation"), ANIME("Аниме", "Anime"),
    NEW("Релизы", "Releases"), CATALOG("Каталог", "Catalog"),
    FILTER("Фильтры", "Filters"), CLOUD("Мои торренты", "My torrents"),
    SEARCH("Поиск", "Search"), SETTINGS("Настройки", "Settings");

    companion object {
        val status = setOf(WATCHING,PLANNED,SEEN,WAITING,DROPPED)
        val actions = listOf(FAVORITE,LIKE,LATER,WATCHING,PLANNED,SEEN,WAITING,DROPPED,FOLLOWING)
    }
}

internal data class PersonalTitle(
    val id:String, val type:String, val title:String, val art:String? = null,
    val time:Long = 0, val tags:Set<Shelf> = emptySet(), val season:Int? = null,
    val episode:Int? = null, val percent:Int? = null, val complete:Boolean = false,
    val active:Boolean = false, val source:String? = null, val extra:String = ""
) {
    val key get() = (if (type == "tv") "series" else type) + ":" + id
    val episodeKey get() = key + "/" + season + "/" + episode
}

internal object PersonalIndex {
    fun toggle(old:Set<Shelf>, tag:Shelf): Set<Shelf> {
        if (tag in old) return old - tag
        return if (tag in Shelf.status) (old - Shelf.status) + tag else old + tag
    }

    fun merge(events:List<PersonalTitle>):List<PersonalTitle> =
        events.sortedByDescending { it.time }.distinctBy { it.episodeKey }

    fun rows(events:List<PersonalTitle>, saved:List<PersonalTitle>, marks:List<PersonalTitle>): Map<Shelf,List<PersonalTitle>> {
        val history = merge(events)
        val latest = history.distinctBy { it.key }
        val byKey = marks.associateBy { it.key }
        val result = mutableMapOf<Shelf,List<PersonalTitle>>()
        for (shelf in Shelf.actions + Shelf.PEOPLE) {
            result[shelf] = marks.filter { shelf in it.tags }.sortedByDescending { it.time }
        }
        result[Shelf.HISTORY] = history
        result[Shelf.BOOKMARKS] = saved.sortedByDescending { it.time }.distinctBy { it.key }
        result[Shelf.RESUME] = latest.filter { title ->
            title.active && byKey[title.key]?.tags.orEmpty().none { it == Shelf.DROPPED || it == Shelf.SEEN }
        }
        result[Shelf.SEEN] = (result[Shelf.SEEN].orEmpty() + history.filter { it.complete })
            .sortedByDescending { it.time }.distinctBy { it.key }
        result[Shelf.FEED] = (latest + saved + marks.filterNot { it.type == "person" })
            .sortedByDescending { it.time }.distinctBy { it.key }
        return result
    }

    fun stats(rows:Map<Shelf,List<PersonalTitle>>): List<Int> {
        val done = rows[Shelf.HISTORY].orEmpty().filter { it.complete }
        return listOf(done.count { it.type == "movie" }, done.count { it.episode != null },
            done.filter { it.episode != null }.distinctBy { it.key }.size,
            rows[Shelf.FAVORITE].orEmpty().size)
    }
}
