package com.nuvio.tv.ui.screens.personal

import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringSetPreferencesKey
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import com.nuvio.tv.core.network.NetworkResult
import com.nuvio.tv.core.profile.ProfileManager
import com.nuvio.tv.data.local.ProfileDataStoreFactory
import com.nuvio.tv.domain.repository.LibraryRepository
import com.nuvio.tv.domain.repository.MetaRepository
import com.nuvio.tv.domain.repository.WatchProgressRepository
import dagger.hilt.android.lifecycle.HiltViewModel
import java.time.LocalDate
import javax.inject.Inject
import kotlinx.coroutines.*
import kotlinx.coroutines.flow.*
import kotlinx.coroutines.sync.Semaphore
import kotlinx.coroutines.sync.withPermit
import org.json.JSONObject

private val titlesKey = stringSetPreferencesKey("personal_titles_v1")
private fun PersonalTitle.serialize():String = JSONObject()
    .put("id",id).put("type",type).put("name",title.take(450))
    .put("art",art?.takeIf { it.length <= 2048 && it.startsWith("https://") })
    .put("time",time).put("tags",tags.joinToString(",") { it.name }).toString()
private fun readTitle(raw:String):PersonalTitle? = runCatching {
    val o = JSONObject(raw)
    PersonalTitle(o.getString("id"),o.getString("type"),o.getString("name"),
        o.optString("art").takeIf { it.startsWith("https://") },o.getLong("time"),
        o.getString("tags").split(',').mapNotNull { name -> Shelf.entries.find { it.name == name } }.toSet())
}.getOrNull()

@OptIn(ExperimentalCoroutinesApi::class)
@HiltViewModel
internal class PersonalViewModel @Inject constructor(
    private val profiles:ProfileManager, private val factory:ProfileDataStoreFactory,
    private val history:WatchProgressRepository, private val library:LibraryRepository,
    private val metadata:MetaRepository
):ViewModel() {
    val profile = profiles.activeProfileId
    val marks = profile.flatMapLatest { id ->
        factory.get(id,"pcore_personal").data.map { it[titlesKey].orEmpty().mapNotNull(::readTitle) }
            .onStart { emit(emptyList()) }
    }.flowOn(Dispatchers.IO).stateIn(viewModelScope,SharingStarted.WhileSubscribed(2000,0),emptyList())
    val rows = profile.flatMapLatest { _ ->
        combine(history.allProgress,history.watchedItems,library.libraryItems,marks) { progress,watched,saved,marked ->
            val events = progress.map { p -> PersonalTitle(
                p.contentId,p.contentType,p.name,p.poster ?: p.backdrop,p.lastWatched,
                season=p.season,episode=p.episode,percent=(p.progressPercentage*100).toInt().coerceIn(0,100),
                complete=p.isCompleted(),active=p.isInProgress(),source=p.addonBaseUrl
            ) } + watched.map { w -> PersonalTitle(
                w.contentId,w.contentType,w.title,w.poster,w.watchedAt,season=w.season,
                episode=w.episode,complete=true,percent=100
            ) }
            PersonalIndex.rows(events,saved.map {
                PersonalTitle(it.id,it.type,it.name,it.poster ?: it.background,it.listedAt,source=it.addonBaseUrl)
            },marked)
        }.onStart { emit(emptyMap()) }
    }.flowOn(Dispatchers.Default).stateIn(viewModelScope,SharingStarted.WhileSubscribed(2000,0),emptyMap())
    val saveError = MutableStateFlow(false)
    fun toggle(title:PersonalTitle, tag:Shelf) {
        val id = profile.value
        viewModelScope.launch(Dispatchers.IO) {
            try {
                if (profile.value != id || factory.isProfileDeleted(id)) return@launch
                factory.get(id,"pcore_personal").edit { prefs ->
                    if (profile.value != id || factory.isProfileDeleted(id)) return@edit
                    val entries = prefs[titlesKey].orEmpty()
                    val previous = entries.firstOrNull { readTitle(it)?.key == title.key }
                    val tags = PersonalIndex.toggle(previous?.let(::readTitle)?.tags.orEmpty(),tag)
                    val remaining = if (previous != null) entries - previous else entries
                    prefs[titlesKey] = if (tags.isEmpty()) remaining else remaining +
                        title.copy(time=System.currentTimeMillis(),tags=tags).serialize()
                }
                saveError.value=false
            } catch (e:CancellationException) { throw e }
            catch (_:Exception) { saveError.value=true }
        }
    }

    fun remove(title:PersonalTitle,done:()->Unit) {
        val owner=profile.value
        viewModelScope.launch {
            try {
                if (profile.value!=owner) return@launch
                history.removeFromHistory(title.id,season=title.season,episode=title.episode)
                if (profile.value==owner) done()
            } catch (e:CancellationException) { throw e }
            catch (_:Exception) { saveError.value=true }
        }
    }

    // Fetch release dates only on the calendar screen and only for followed shows.
    // A slow metadata provider never holds back the other shows.
    fun calendar(shows:List<PersonalTitle>): Flow<CalendarPage> = channelFlow {
        val limiter = Semaphore(3)
        val today = LocalDate.now()
        val expectedProfile = profile.value
        for (show in shows) launch {
            limiter.withPermit {
                if (profile.value != expectedProfile) return@withPermit
                val details = try {
                    withTimeoutOrNull(7500L) {
                        val response = metadata.getMetaFromAllAddons(show.type,show.id,show.source)
                            .first { it !is NetworkResult.Loading }
                        if (response is NetworkResult.Success) response.data else null
                    }
                } catch (e:CancellationException) { throw e }
                catch (_:Exception) { null }
                val episodes = details?.videos.orEmpty().mapNotNull { video ->
                    val season = video.season?.takeIf { it > 0 } ?: return@mapNotNull null
                    val episode = video.episode?.takeIf { it > 0 } ?: return@mapNotNull null
                    val date = video.released?.take(10)?.let { runCatching { LocalDate.parse(it) }.getOrNull() }
                        ?: return@mapNotNull null
                    if (date.isBefore(today.minusDays(7))) return@mapNotNull null
                    show.copy(season=season,episode=episode,extra=date.toString(),time=date.toEpochDay())
                }
                if (profile.value == expectedProfile) send(CalendarPage(episodes,1,if(details==null) 1 else 0))
            }
        }
    }.runningFold(CalendarPage()) { a,b ->
        CalendarPage((a.episodes+b.episodes).distinctBy { it.episodeKey }.sortedBy { it.time },
            a.finished+b.finished,a.errors+b.errors)
    }.flowOn(Dispatchers.IO)
}
internal data class CalendarPage(val episodes: List<PersonalTitle> = emptyList(),val finished:Int=0,val errors:Int=0)
