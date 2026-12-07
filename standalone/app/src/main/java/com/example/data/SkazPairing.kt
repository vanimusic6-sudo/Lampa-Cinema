package com.example.data

import android.content.Context
import android.os.SystemClock
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import java.security.SecureRandom
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import kotlinx.coroutines.suspendCancellableCoroutine
import kotlinx.coroutines.currentCoroutineContext
import kotlinx.coroutines.ensureActive
import okhttp3.Call
import okhttp3.Callback
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.Response
import okhttp3.HttpUrl.Companion.toHttpUrl
import org.json.JSONObject
import java.io.IOException
import java.util.concurrent.TimeUnit
import kotlin.coroutines.resume
import kotlin.coroutines.resumeWithException

/** Keep approval credentials encrypted at rest; never write a poll token to storage. */
internal class SkazApproval(val email:String,val key:String,val uid:String)
class SkazDeviceStore(context: Context) {
    private val prefs = context.applicationContext.getSharedPreferences("skaz_device_v1", Context.MODE_PRIVATE)
    private val alias = "cinema.skaz.device.v1"
    @Synchronized fun deviceId(): String {
        prefs.getString("uid", null)?.takeIf { it.matches(Regex("[a-f0-9]{8}")) }?.let { return it }
        val uid = ByteArray(4).also { SecureRandom().nextBytes(it) }.joinToString("") { "%02x".format(it.toInt() and 255) }
        check(prefs.edit().putString("uid", uid).commit())
        return uid
    }
    private fun key(): SecretKey {
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (ks.getKey(alias, null) as? SecretKey)?.let { return it }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").apply {
            init(KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM).setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build())
        }.generateKey()
    }
    @Synchronized fun save(email: String, accountKey: String) {
        require(SkazPairingPolicy.validEmail(email) && SkazPairingPolicy.validKey(accountKey))
        val cipher = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.ENCRYPT_MODE, key()) }
        val bytes = cipher.doFinal(JSONObject().put("email", email).put("key", accountKey).toString().toByteArray(Charsets.UTF_8))
        check(prefs.edit().putString("session", Base64.encodeToString(cipher.iv + bytes, Base64.NO_WRAP)).commit())
    }
    @Synchronized internal fun approval(): SkazApproval? = runCatching {
        val data = Base64.decode(prefs.getString("session", null) ?: return null, Base64.NO_WRAP)
        require(data.size > 28)
        val ks = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        val secret = ks.getKey(alias, null) as? SecretKey ?: return null
        val cipher = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.DECRYPT_MODE, secret, GCMParameterSpec(128, data.copyOfRange(0, 12))) }
        val obj = JSONObject(String(cipher.doFinal(data.copyOfRange(12, data.size)), Charsets.UTF_8))
        val email=obj.optString("email");val key=obj.optString("key")
        if(SkazPairingPolicy.validEmail(email)&&SkazPairingPolicy.validKey(key))SkazApproval(email,key,deviceId()) else null
    }.getOrNull()
    @Synchronized fun hasApproval():Boolean=approval()!=null
    /** Local disconnect only. The official cabinet can revoke the server-side device. */
    @Synchronized fun forget() { check(prefs.edit().remove("session").commit()) }
}

sealed interface SkazPairingState {
    data object Idle : SkazPairingState
    data object Loading : SkazPairingState
    data class Waiting(val link: String, val code: String, val connectionLost: Boolean = false) : SkazPairingState
    data object Approved : SkazPairingState
    data class Error(val message: String) : SkazPairingState
}

class SkazPairing(private val store: SkazDeviceStore) {
    private class Rejected(val status: Int) : IOException("Activation request refused")
    private val client = OkHttpClient.Builder().followRedirects(false).followSslRedirects(false)
        .connectTimeout(10, TimeUnit.SECONDS).readTimeout(10, TimeUnit.SECONDS).callTimeout(12, TimeUnit.SECONDS).build()
    private suspend fun json(url: okhttp3.HttpUrl): JSONObject = suspendCancellableCoroutine { continuation ->
        val call = client.newCall(Request.Builder().url(url).header("Accept", "application/json").header("Cache-Control", "no-store").build())
        continuation.invokeOnCancellation { call.cancel() }
        call.enqueue(object : Callback {
            override fun onFailure(call: Call, e: IOException) { if (continuation.isActive) continuation.resumeWithException(e) }
            override fun onResponse(call: Call, response: Response) {
                try {
                    val result = response.use {
                        if (!it.isSuccessful) throw Rejected(it.code)
                        val source = it.body?.source() ?: throw IOException("Missing response")
                        if (source.request(65537)) throw IOException("Oversized response")
                        JSONObject(source.readUtf8())
                    }
                    if (continuation.isActive) continuation.resume(result)
                } catch (e: Exception) { if (continuation.isActive) continuation.resumeWithException(e) }
            }
        })
    }
    suspend fun start(onState: (SkazPairingState) -> Unit) {
        onState(SkazPairingState.Loading)
        try {
            val uid = withContext(Dispatchers.IO) { store.deviceId() }
            val deadline = SystemClock.elapsedRealtime() + SkazPairingPolicy.MAX_SESSION_MS
            // At most one automatic renewal. Never hammer the service after rate limits or refusal.
            repeat(2) {
                if (SystemClock.elapsedRealtime() >= deadline) return@repeat
                onState(SkazPairingState.Loading)
                val initial = json(SkazPairingPolicy.START_URL.toHttpUrl().newBuilder()
                    .addQueryParameter("unic", uid).addQueryParameter("name", "Lampa Cinema")
                    .addQueryParameter("r", System.currentTimeMillis().toString()).build())
                if (!SkazPairingPolicy.startAccepted(initial.opt("ok"))) {
                    onState(SkazPairingState.Error(when(initial.optString("error")) {
                        "too_often" -> "Слишком много попыток. Попробуйте позже."
                        "bad_unic" -> "Не удалось определить устройство."
                        else -> "Сервис не выдал код активации."
                    })); return
                }
                val token = initial.optString("token"); val code = initial.optString("code"); val link = initial.optString("url")
                if (!SkazPairingPolicy.validToken(token) || !SkazPairingPolicy.validCode(code) || !SkazPairingPolicy.allowedLink(link)) {
                    onState(SkazPairingState.Error("Сервер вернул неподдерживаемый код активации.")); return
                }
                onState(SkazPairingState.Waiting(link, code))
                var failures = 0
                while (SystemClock.elapsedRealtime() < deadline) {
                    delay(SkazPairingPolicy.POLL_MS)
                    val result = try {
                        json(SkazPairingPolicy.POLL_URL.toHttpUrl().newBuilder().addQueryParameter("token", token)
                            .addQueryParameter("r", System.currentTimeMillis().toString()).build())
                    } catch(e: CancellationException) { throw e } catch(e: Rejected) {
                        if (e.status in 400..499) { onState(SkazPairingState.Error(if(e.status==429) "Слишком много запросов. Попробуйте позже." else "Сервер отказал в проверке активации. Получите новый код.")); return }
                        if (++failures >= 5) { onState(SkazPairingState.Error("Сервер временно недоступен.")); return }
                        onState(SkazPairingState.Waiting(link, code, true)); continue
                    } catch(e: Exception) {
                        if (++failures >= 5) { onState(SkazPairingState.Error("Связь с сервером потеряна. Повторите подключение.")); return }
                        onState(SkazPairingState.Waiting(link, code, true)); continue
                    }
                    if (failures > 0) { failures = 0; onState(SkazPairingState.Waiting(link, code)) }
                    when(SkazPairingPolicy.poll(result.optString("state"))) {
                        SkazPairingPolicy.Poll.APPROVED -> {
                            val email = result.optString("email"); val accountKey = result.optString("key")
                            if (!SkazPairingPolicy.validEmail(email) || !SkazPairingPolicy.validKey(accountKey)) {
                                onState(SkazPairingState.Error("Подтверждение не содержит корректных данных аккаунта.")); return
                            }
                            withContext(Dispatchers.IO) { currentCoroutineContext().ensureActive(); store.save(email, accountKey) }
                            onState(SkazPairingState.Approved); return
                        }
                        SkazPairingPolicy.Poll.EXPIRED -> break
                        SkazPairingPolicy.Poll.NO_SUB -> { onState(SkazPairingState.Error("Подписка закончилась. Проверьте её в личном кабинете.")); return }
                        SkazPairingPolicy.Poll.WAIT -> Unit
                    }
                }
            }
            onState(SkazPairingState.Error("Время активации истекло. Получите новый код."))
        } catch(e: CancellationException) { throw e } catch(e: Rejected) {
            onState(SkazPairingState.Error(if(e.status==429) "Слишком много запросов. Попробуйте позже." else "Сервис не выдал код активации."))
        } catch(e: Exception) {
            onState(SkazPairingState.Error("Не удалось подключить устройство. Повторите попытку."))
        }
    }
}
