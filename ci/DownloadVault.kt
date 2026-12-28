package com.nuvio.app.features.downloads

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.Base64
import java.security.KeyStore
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** A unique, provider-generated IV for each write. Bind records to their profile key or file name. */
internal object DownloadVault {
    private const val PREFIX = "pcore-dl-1:"
    private const val ALIAS = "pcore.downloads.v1"
    private const val STORE = "AndroidKeyStore"
    private const val MODE = "AES/GCM/NoPadding"
    private val key: SecretKey by lazy {
        val store = KeyStore.getInstance(STORE).apply { load(null) }
        (store.getKey(ALIAS, null) as? SecretKey) ?: KeyGenerator.getInstance(
            KeyProperties.KEY_ALGORITHM_AES, STORE
        ).run {
            init(KeyGenParameterSpec.Builder(ALIAS, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                .setKeySize(256)
                .build())
            generateKey()
        }
    }

    fun legacy(value: String) = value.trimStart().startsWith("{")

    fun seal(id: String, value: String): String {
        val cipher = Cipher.getInstance(MODE)
        cipher.init(Cipher.ENCRYPT_MODE, key)
        cipher.updateAAD(id.encodeToByteArray())
        val iv = cipher.iv
        check(iv.size == 12)
        return PREFIX + Base64.encodeToString(iv + cipher.doFinal(value.encodeToByteArray()), Base64.NO_WRAP)
    }

    fun open(id: String, value: String): String {
        if (legacy(value)) return value
        require(value.startsWith(PREFIX))
        val bytes = Base64.decode(value.substring(PREFIX.length), Base64.NO_WRAP)
        require(bytes.size >= 28)
        val cipher = Cipher.getInstance(MODE)
        cipher.init(Cipher.DECRYPT_MODE, key, GCMParameterSpec(128, bytes, 0, 12))
        cipher.updateAAD(id.encodeToByteArray())
        return cipher.doFinal(bytes, 12, bytes.size - 12).decodeToString()
    }
}
