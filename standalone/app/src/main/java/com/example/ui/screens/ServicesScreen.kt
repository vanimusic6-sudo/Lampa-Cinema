package com.example.ui.screens

import android.content.Intent
import android.net.Uri
import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import com.example.data.SkazAccount
import com.example.data.SkazDeviceStore
import com.example.data.SkazPairing
import com.example.data.SkazPairingPolicy
import com.example.data.SkazPairingState
import com.example.ui.theme.LocalCinemaTokens
import com.example.ui.theme.ObsidianVoid
import com.google.zxing.BarcodeFormat
import com.google.zxing.qrcode.QRCodeWriter
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

@Composable fun ServicesScreen() {
    val tokens = LocalCinemaTokens.current
    LazyColumn(Modifier.fillMaxSize().background(ObsidianVoid).statusBarsPadding(), contentPadding = PaddingValues(start=tokens.screenHorizontalPadding, end=tokens.screenHorizontalPadding, top=18.dp, bottom=120.dp), verticalArrangement = Arrangement.spacedBy(14.dp)) {
        item { Text("Сервисы", style=MaterialTheme.typography.headlineMedium) }
        item { SkazAccountCard() }
        item {
            Surface(shape=RoundedCornerShape(24.dp), color=MaterialTheme.colorScheme.surface) {
                Column(Modifier.fillMaxWidth().padding(20.dp), verticalArrangement=Arrangement.spacedBy(7.dp)) {
                    Text("Capsule Trailer", style=MaterialTheme.typography.titleLarge)
                    Text("Официальные трейлеры из метаданных фильма. При наличии открываются в YouTube.", color=MaterialTheme.colorScheme.onSurfaceVariant)
                }
            }
        }
    }
}

@Composable internal fun SkazAccountCard() {
    val context = LocalContext.current
    val store = remember(context.applicationContext) { SkazDeviceStore(context.applicationContext) }
    val pairing = remember(store) { SkazPairing(store) }
    val scope = rememberCoroutineScope()
    var approved by remember { mutableStateOf(false) }
    var dialog by remember { mutableStateOf(false) }
    var requestId by remember { mutableIntStateOf(0) }
    var state by remember { mutableStateOf<SkazPairingState>(SkazPairingState.Idle) }
    LaunchedEffect(store) { approved = withContext(Dispatchers.IO) { store.hasApproval() } }
    LaunchedEffect(dialog, requestId) {
        if (dialog) pairing.start { next -> state = next; if(next == SkazPairingState.Approved) approved = true }
    }
    fun open(url: String) { if(!SkazPairingPolicy.allowedLink(url))return;runCatching { context.startActivity(Intent(Intent.ACTION_VIEW, Uri.parse(url))) }.onFailure{android.widget.Toast.makeText(context,"Не удалось открыть ссылку. Используйте QR-код.",android.widget.Toast.LENGTH_LONG).show()} }
    Surface(shape=RoundedCornerShape(24.dp), color=MaterialTheme.colorScheme.surface) {
        Column(Modifier.fillMaxWidth().padding(20.dp), verticalArrangement=Arrangement.spacedBy(12.dp)) {
            Text("Capsule Online", style=MaterialTheme.typography.titleLarge)
            Text(if(approved) "Устройство активировано" else "Аккаунт Skaz", style=MaterialTheme.typography.titleMedium)
            Text(if(approved) "Устройство привязано. При просмотре проверяется доступ к источникам; некоторые способы выдачи потока пока не поддерживаются." else "Подтвердите подключение с телефона через QR или официальный Telegram-бот.", color=MaterialTheme.colorScheme.onSurfaceVariant, style=MaterialTheme.typography.bodyMedium)
            Button(onClick={state=SkazPairingState.Loading;requestId++;dialog=true}, modifier=Modifier.fillMaxWidth()) { Text(if(approved) "Привязать заново" else "Привязать аккаунт Skaz") }
            OutlinedButton(onClick={open(SkazAccount.DEVICE_BOT_URL)}, modifier=Modifier.fillMaxWidth()) { Text("Управление устройствами") }
            if(approved) TextButton(onClick={scope.launch { if(withContext(Dispatchers.IO){runCatching{store.forget()}.isSuccess}) approved=false }}) { Text("Отвязать локально") }
        }
    }
    if(dialog) AlertDialog(onDismissRequest={dialog=false},title={Text("Активация устройства")},text={
        Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)) {
            when(val current=state) {
                SkazPairingState.Idle, SkazPairingState.Loading -> { CircularProgressIndicator();Text("Получаем код активации…") }
                is SkazPairingState.Waiting -> {
                    val qr by produceState<androidx.compose.ui.graphics.ImageBitmap?>(null, current.link) {
                        value = null
                        value = withContext(Dispatchers.Default) {
                            runCatching {
                                val matrix = QRCodeWriter().encode(current.link, BarcodeFormat.QR_CODE, 480, 480)
                                val pixels = IntArray(matrix.width*matrix.height) { i ->
                                    if(matrix[i%matrix.width,i/matrix.width]) android.graphics.Color.BLACK else android.graphics.Color.WHITE
                                }
                                Bitmap.createBitmap(pixels,matrix.width,matrix.height,Bitmap.Config.ARGB_8888).asImageBitmap()
                            }.getOrNull()
                        }
                    }
                    Text("Отсканируйте QR и подтвердите вход в личном кабинете или Telegram.")
                    qr?.let { Image(it,contentDescription="QR-код активации Skaz",modifier=Modifier.sizeIn(maxWidth=200.dp,maxHeight=200.dp).fillMaxWidth().aspectRatio(1f)) } ?: CircularProgressIndicator(modifier=Modifier.size(28.dp))
                    Text(current.code, style=MaterialTheme.typography.headlineMedium, letterSpacing=3.sp,maxLines=1)
                    Button(onClick={if(SkazPairingPolicy.allowedLink(current.link))open(current.link)},modifier=Modifier.fillMaxWidth()){Text("Открыть ссылку активации")}
                    Text(if(current.connectionLost) "Восстанавливаем связь…" else "Ожидаем подтверждения…", color=MaterialTheme.colorScheme.onSurfaceVariant)
                }
                SkazPairingState.Approved -> Text("Устройство активировано сервером Skaz.")
                is SkazPairingState.Error -> Text(current.message)
            }
        }
    },confirmButton={
        if(state is SkazPairingState.Error) TextButton(onClick={state=SkazPairingState.Loading;requestId++}){Text("Повторить")}
        else TextButton(onClick={dialog=false}){Text(if(state==SkazPairingState.Approved)"Готово" else "Закрыть")}
    },dismissButton={if(state is SkazPairingState.Error)TextButton(onClick={dialog=false}){Text("Отмена")}})
}
