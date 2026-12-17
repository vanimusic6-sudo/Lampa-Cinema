        // Index only the chosen provider. A fresh authenticated call and a live
        // media probe are mandatory even on a hit. Bound both time and storage.
        private val canIndex = identity.tmdbType == "tv" && identity.tmdbId > 0 &&
            seasonKey != null && !allSources && !downloadOnly && excludedServerIds.isEmpty()
        private val menus = java.util.concurrent.ConcurrentHashMap<String,MenuIndex>()

        private fun playlistKey(): String {
            val accountDigest = java.security.MessageDigest.getInstance("SHA-256")
                .digest((account.uid + "\u0000" + account.email).toByteArray())
            return accountDigest.joinToString("") { (it.toInt() and 255).toString(16).padStart(2, '0') } +
                "|" + identity.tmdbId + "|" + identity.season + "|" + kids + "|" + heightCap + "|" + seasonKey
        }

        private class MenuIndex(val source: Source, val origin: HttpUrl) {
            private val routes = mutableMapOf<Int,MutableList<Task>>()
            private val directMenus = mutableMapOf<Int,MutableList<Task>>()
            val size: Int get() = (routes.keys + directMenus.keys).size
            fun addMenu(episode: Int, task: Task) {
                if (directMenus.size >= 600) return
                val entries = directMenus.getOrPut(episode) { mutableListOf() }
                // Rebuild title parameters from the current request.
                val clean = task.copy(fields = emptyMap())
                if (entries.size < 4 && clean !in entries) entries.add(clean)
            }
            fun forEpisode(episode: Int, fields: Map<String,String>): List<Task> {
                val menus = directMenus[episode].orEmpty().map {
                    if (it.url == source.path) it.copy(fields = fields) else it
                }
                return (routes[episode].orEmpty() + menus).distinct()
            }
            private val owners = mutableMapOf<HttpUrl,Int>()
            fun add(episode: Int, task: Task) {
                val previous = owners[task.url]
                if (previous != null && previous != episode) {
                    routes[previous]?.removeAll { it.url == task.url }
                    owners[task.url] = -1
                    return
                }
                if (owners.size >= 600 || task.url == source.path) return
                owners[task.url] = episode
                val list = routes.getOrPut(episode) { mutableListOf() }
                if (list.size < 6 && task !in list) list.add(task)
            }
        }
        private class Playlist(val index: MenuIndex, val voice: Int, val quality: Int, val savedAt: Long)
        private object Playlists {
            private val cache = LinkedHashMap<String,Playlist>(4,0.75f,true)
            @Synchronized fun save(key: String, value: Playlist) {
                cache[key] = value
                while (cache.size > 4) cache.remove(cache.keys.first())
            }
            @Synchronized fun get(key: String, now: Long): Playlist? {
                val value = cache[key] ?: return null
                if (now < value.savedAt || now - value.savedAt >= 600_000L) {
                    cache.remove(key)
                    return null
                }
                return value
            }
            @Synchronized fun discard(key: String, value: Playlist) {
                if (cache[key] === value) cache.remove(key)
            }
        }

        private suspend fun fromSeason(): List<VideoServer>? {
            if (!canIndex) return null
            val key = playlistKey()
            val saved = Playlists.get(key, seasonNow()) ?: return null
            val index = saved.index
            val tasks = index.forEpisode(identity.episode,fields).takeIf { it.isNotEmpty() } ?: return null
            if (index.origin !in origins) return null
            val videos = sourceVideos(index.origin,index.source,5_200L,tasks)
            // A changed dub, missing quality or expired menu triggers full selection.
            if (!denied.get() && videos.any { it.voiceOrder() <= saved.voice && it.quality.selectionRank() >= saved.quality }) {
                return videos
            }
            Playlists.discard(key,saved)
            return null
        }
