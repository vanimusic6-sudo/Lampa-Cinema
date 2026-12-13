from pathlib import Path
import sys
root=Path(sys.argv[1]); mobile=sys.argv[2]=="mobile"
base=root/("composeApp/src/androidMain/kotlin/com/nuvio/capsule" if mobile else "app/src/main/java/com/nuvio/capsule")
def edit(p,old,new,n=1):
    s=p.read_text(encoding="utf-8")
    if s.count(old)!=n: raise RuntimeError(f"Unexpected source {p}: {old[:120]!r} ({s.count(old)})")
    p.write_text(s.replace(old,new),encoding="utf-8")
(base/"TrailerHttpPolicy.kt").write_text("package com.nuvio.capsule\n\n/** HTTP response validation is not a test of decoding or authorization. */\ninternal object TrailerHttpPolicy {\n    enum class Decision { ACCEPT, INVALID, STOP }\n    fun classify(status: Int, responseType: String?, expected: String): Decision {\n        if (status in setOf(400,404,410)) return Decision.INVALID\n        if (status != 200 && status != 206) return Decision.STOP\n        val type = responseType.orEmpty().substringBefore(';').trim().lowercase()\n        val mime = expected.lowercase()\n        val valid = when {\n            type == \"application/octet-stream\" -> true\n            mime.contains(\"mpegurl\") -> type in setOf(\"application/vnd.apple.mpegurl\", \"application/x-mpegurl\", \"application/mpegurl\", \"audio/mpegurl\", \"audio/x-mpegurl\")\n            mime == \"application/dash+xml\" -> type == \"application/dash+xml\"\n            mime.startsWith(\"video/\") -> type.startsWith(\"video/\") || type == \"application/mp4\"\n            else -> false\n        }\n        return if (valid) Decision.ACCEPT else Decision.INVALID\n    }\n}\n",encoding="utf-8")
tests=root/("composeApp/src/androidHostTest/kotlin/com/nuvio/capsule" if mobile else "app/src/test/java/com/nuvio/capsule")
tests.mkdir(parents=True,exist_ok=True)
(tests/"TrailerHttpPolicyTest.kt").write_text("package com.nuvio.capsule\n\nimport org.junit.Assert.assertEquals\nimport org.junit.Test\nimport com.nuvio.capsule.TrailerHttpPolicy.Decision\n\nclass TrailerHttpPolicyTest {\n    @Test fun onlySuccessfulMediaResponsesAreAccepted() {\n        val p = TrailerHttpPolicy\n        assertEquals(Decision.ACCEPT,p.classify(200,\"video/mp4\",\"video/mp4\"))\n        assertEquals(Decision.ACCEPT,p.classify(206,\"video/mp4; charset=UTF-8\",\"video/mp4\"))\n        assertEquals(Decision.ACCEPT,p.classify(200,\"application/vnd.apple.mpegurl\",\"application/x-mpegURL\"))\n        assertEquals(Decision.ACCEPT,p.classify(200,\"application/dash+xml\",\"application/dash+xml\"))\n        assertEquals(Decision.INVALID,p.classify(200,\"text/html\",\"video/mp4\"))\n        assertEquals(Decision.INVALID,p.classify(200,\"application/json\",\"video/mp4\"))\n        assertEquals(Decision.INVALID,p.classify(400,\"video/mp4\",\"video/mp4\"))\n        assertEquals(Decision.INVALID,p.classify(404,null,\"video/mp4\"))\n    }\n    @Test fun denialRateLimitAndServiceFailureAreNotRetried() {\n        for (status in listOf(401,403,429,500,503)) {\n            assertEquals(Decision.STOP,TrailerHttpPolicy.classify(status,null,\"video/mp4\"))\n        }\n        assertEquals(Decision.STOP,TrailerHttpPolicy.classify(204,null,\"video/mp4\"))\n    }\n}\n",encoding="utf-8")

# Check the actual response to an ordinary HTTPS GET on a public candidate
# already returned by the provider. No credentials, URL mutation, relay, or
# request-header tricks. Close immediately without downloading the video.
p=base/"PublicContentClient.kt"
edit(p,"import okhttp3.Call\n","import okhttp3.Call\nimport okhttp3.HttpUrl.Companion.toHttpUrlOrNull\n")
edit(p,"    private suspend fun readOnce(request: Request, limit: Long, requireJson: Boolean = false): Pair<String?, String?>",'''    private data class TrailerResponse(val status: Int, val contentType: String?, val location: String?)

    suspend fun probeTrailerMedia(stream: TrailerStream): TrailerHttpPolicy.Decision {
        var url = stream.url.toHttpUrlOrNull()?.takeIf(stream.provider::acceptsMedia)
            ?: return TrailerHttpPolicy.Decision.INVALID
        repeat(3) {
            val response = probeTrailerOnce(Request.Builder().url(url).get().build())
                ?: return TrailerHttpPolicy.Decision.STOP
            if (response.status in setOf(301,302,303,307,308)) {
                val target = response.location?.let(url::resolve)?.takeIf(stream.provider::acceptsMedia)
                    ?: return TrailerHttpPolicy.Decision.STOP
                url = target
            } else {
                val decision = TrailerHttpPolicy.classify(response.status, response.contentType, stream.mime)
                android.util.Log.d("PcoreTrailer", "Public media check: " + stream.provider.name +
                    " HTTP " + response.status + " " + decision.name)
                return decision
            }
        }
        return TrailerHttpPolicy.Decision.STOP
    }

    private suspend fun probeTrailerOnce(request: Request): TrailerResponse? =
        suspendCancellableCoroutine { result ->
            val call = http.newCall(request)
            result.invokeOnCancellation { call.cancel() }
            call.enqueue(object : Callback {
                override fun onFailure(call: Call, e: IOException) {
                    if (result.isActive) result.resume(null)
                }
                override fun onResponse(call: Call, response: Response) {
                    val value = response.use {
                        TrailerResponse(it.code, it.header("Content-Type"), it.header("Location"))
                    }
                    if (result.isActive) result.resume(value)
                }
            })
        }

    private suspend fun readOnce(request: Request, limit: Long, requireJson: Boolean = false): Pair<String?, String?>''')
# Keep the already validated provider-domain restrictions. At most two
# alternatives per provider, never continue after denial or rate limiting.
p=base/"CapsuleTrailer.kt"
marker="    private fun rank("
s=p.read_text(encoding="utf-8")
assert s.count(marker)==1
addition='''    private suspend fun selectHttpAccepted(streams: List<TrailerStream>): TrailerStream? = coroutineScope {
        val verified = streams.groupBy { it.provider }.values.take(3).map { candidates ->
            async {
                for (candidate in candidates.take(2)) {
                    when (withTimeoutOrNull(1_800) { http.probeTrailerMedia(candidate) }
                        ?: TrailerHttpPolicy.Decision.STOP) {
                        TrailerHttpPolicy.Decision.ACCEPT -> return@async candidate
                        TrailerHttpPolicy.Decision.INVALID -> Unit
                        TrailerHttpPolicy.Decision.STOP -> break
                    }
                }
                null
            }
        }.awaitAll().filterNotNull()
        streams.firstOrNull { it in verified }
    }

'''
if mobile:
    addition='''    suspend fun findPlayable(details: AnimeDetailsDto): TrailerStream? =
        selectHttpAccepted(find(details).streams)

'''+addition
else:
    old="            streams.firstOrNull()\n"
    assert s.count(old)==1
    s=s.replace(old,"            selectHttpAccepted(streams)\n")
s=s.replace(marker,addition+marker,1)
p.write_text(s,encoding="utf-8")
p=base/"CapsuleSources.kt"
if mobile:
    edit(p,"        return withTimeoutOrNull(8_000) {\n            optional { trailers.find(details).streams.firstOrNull() }",
        "        return withTimeoutOrNull(19_500) {\n            optional { trailers.findPlayable(details) }")
else:
    edit(p,"val stream = withTimeoutOrNull(16_500) { trailers.findPlayable(details) }",
        "val stream = withTimeoutOrNull(19_500) { trailers.findPlayable(details) }")
print("Reject HTTP-invalid trailer candidates before playback; stop on explicit denial or rate limit")
