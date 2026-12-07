package com.example.data

import java.net.URI
import java.util.Locale

/** Server-issued device pairing links only. No external QR generation or token export. */
object SkazPairingPolicy {
    const val START_URL = "https://skaz.tv/lampa/start.php"
    const val POLL_URL = "https://skaz.tv/lampa/poll.php"
    const val POLL_MS = 3000L
    const val MAX_SESSION_MS = 600000L
    fun allowedLink(value: String): Boolean = runCatching {
        val uri = URI(value)
        val host = uri.host?.lowercase(Locale.ROOT)
        value.length in 1..2048 && uri.scheme.equals("https", true) && uri.userInfo == null &&
            uri.port in setOf(-1, 443) && uri.fragment == null &&
            (host in setOf("skaz.tv", "skaz.team", "skaztv.online") ||
                host == "t.me" && uri.path == "/skaztv_bot")
    }.getOrDefault(false)
    fun startAccepted(value:Any?):Boolean = value == true || value == 1 || value == 1L || value == "1" || value == "true"
    fun validToken(s: String) = s.length in 1..2048 && s.none { it.isWhitespace() || it.isISOControl() }
    fun validCode(s: String) = s.matches(Regex("[A-Za-z0-9 -]{1,32}"))
    fun validEmail(s: String) = s.length in 3..254 && s.count { it == '@' } == 1 && s.substringBefore('@').isNotBlank() && s.substringAfter('@').isNotBlank() && s.none { it.isWhitespace() || it.isISOControl() }
    fun validKey(s: String) = s.isEmpty() || validToken(s)
    enum class Poll { APPROVED, EXPIRED, NO_SUB, WAIT }
    fun poll(state: String): Poll = when(state) {
        "approved" -> Poll.APPROVED
        "expired" -> Poll.EXPIRED
        "no_sub" -> Poll.NO_SUB
        else -> Poll.WAIT
    }
}
