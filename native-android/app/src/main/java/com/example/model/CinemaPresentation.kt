package com.example.model

import java.util.Locale

object CinemaPresentation {

    fun formatRating(rating: Double): String {
        return if (rating <= 0.0) "—" else String.format(Locale.US, "%.1f", rating)
    }

    fun formatRuntime(minutes: Int): String {
        if (minutes <= 0) return ""
        val hours = minutes / 60
        val rem = minutes % 60
        return when {
            hours > 0 && rem > 0 -> "${hours}ч ${rem}м"
            hours > 0 -> "${hours}ч"
            else -> "${rem}м"
        }
    }

    fun buildMetaLine(item: MediaItem): String {
        if (item.engineMeta.isNotBlank()) return item.engineMeta
        val parts = buildList {
            if (item.year > 0) add(item.year.toString())
            if (item.genres.isNotEmpty()) add(item.genres.take(2).joinToString(" · "))
            val runtime = formatRuntime(item.runtimeMinutes)
            if (runtime.isNotEmpty()) add(runtime)
            if (item.ageRating.isNotEmpty()) add(item.ageRating)
        }
        return parts.joinToString("  •  ")
    }

    fun formatLatency(ms: Long): String {
        return when {
            ms <= 0L -> "Кэш"
            ms < 1000L -> "${ms} мс"
            else -> String.format(Locale.US, "%.1f с", ms / 1000.0)
        }
    }
}
