package com.nuvio.tv.ui.screens.personal
import org.junit.Assert.*
import org.junit.Test
class PersonalIndexTest {
    private val item = PersonalTitle("tmdb:5","series","Title",time=100,season=1,episode=1,active=true)
    @Test fun statusesAreExclusiveAndStarsRemain() {
        val original=setOf(Shelf.FAVORITE,Shelf.LIKE,Shelf.WATCHING,Shelf.FOLLOWING)
        val updated=PersonalIndex.toggle(original,Shelf.DROPPED)
        assertEquals(original-Shelf.WATCHING+Shelf.DROPPED,updated)
        assertEquals(original-Shelf.WATCHING,PersonalIndex.toggle(updated,Shelf.DROPPED))
    }
    @Test fun distinctEpisodesAndMediaKindsStayInHistory() {
        val events=listOf(item,item.copy(time=200),item.copy(episode=2,time=50),item.copy(type="movie",season=null,episode=null))
        val rows=PersonalIndex.rows(events,emptyList(),emptyList())
        assertEquals(3,rows.getValue(Shelf.HISTORY).size)
        assertEquals(200L,rows.getValue(Shelf.HISTORY).first().time)
        assertEquals(2,rows.getValue(Shelf.RESUME).size)
    }
    @Test fun previousEpisodeCannotResurrectAnAlreadyFinishedTitle() {
        val events=listOf(item,item.copy(episode=2,complete=true,active=false,time=200))
        val rows=PersonalIndex.rows(events,emptyList(),emptyList())
        assertTrue(rows.getValue(Shelf.RESUME).isEmpty())
        assertEquals(listOf(0,1,1,0),PersonalIndex.stats(rows))
    }
    @Test fun droppedTitleKeepsHistoryAndFavorite() {
        val rows=PersonalIndex.rows(listOf(item),emptyList(), listOf(item.copy(tags=setOf(Shelf.FAVORITE,Shelf.DROPPED))))
        assertTrue(rows.getValue(Shelf.RESUME).isEmpty())
        assertEquals(1,rows.getValue(Shelf.FAVORITE).size)
        assertEquals(1,rows.getValue(Shelf.HISTORY).size)
    }
    @Test fun shelvesUnique() { assertEquals(28,Shelf.entries.map { it.name }.distinct().size) }
}
