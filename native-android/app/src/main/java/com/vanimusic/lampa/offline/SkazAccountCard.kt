package com.vanimusic.lampa.offline

import android.content.Intent
import android.net.Uri
import android.graphics.Bitmap
import androidx.compose.foundation.Image
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import com.example.data.*
import com.example.ui.screens.SettingsCard
import com.google.zxing.BarcodeFormat
import com.google.zxing.qrcode.QRCodeWriter
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

internal val LocalSkazActivity=staticCompositionLocalOf<CinemaActivity?>{null}

@Composable internal fun SkazAccountCard(){
    val host=LocalSkazActivity.current?:return
    val context=LocalContext.current
    val store=host.skazStore
    val pairing=remember(store){SkazPairing(store)}
    val scope=rememberCoroutineScope()
    var saved by remember(store){mutableStateOf(false)}
    var dialog by remember{mutableStateOf(false)}
    var attempt by remember{mutableIntStateOf(0)}
    var state by remember{mutableStateOf<SkazPairingState>(SkazPairingState.Idle)}
    var forgetting by remember{mutableStateOf(false)}
    var error by remember{mutableStateOf("")}
    LaunchedEffect(store){saved=withContext(Dispatchers.IO){store.hasApproval()}}
    LaunchedEffect(dialog,attempt){
        if(dialog)pairing.start{next->
            state=next
            if(next==SkazPairingState.Approved){saved=true;host.refreshSkazApproval()}
        }
    }
    fun open(link:String){
        if(!SkazPairingPolicy.allowedLink(link))return
        runCatching{context.startActivity(Intent(Intent.ACTION_VIEW,Uri.parse(link)).addCategory(Intent.CATEGORY_BROWSABLE))}
            .onFailure{error="Не удалось открыть ссылку. Используйте QR-код на другом устройстве."}
    }
    SettingsCard("Capsule Online · Skaz"){
        Text(when{
            host.skazApplied->"Аккаунт привязан к Online"
            saved->"Подтверждение сохранено · подключаем к ядру"
            else->"Устройство не привязано"
        },style=MaterialTheme.typography.titleMedium)
        Text("Подтвердите устройство через официальный QR-код или Telegram. Аккаунт CUB не изменится.",style=MaterialTheme.typography.bodyMedium,color=MaterialTheme.colorScheme.onSurfaceVariant)
        Button(onClick={error="";state=SkazPairingState.Loading;attempt++;dialog=true},enabled=!forgetting&&!dialog,modifier=Modifier.fillMaxWidth()){
            Text(if(saved||host.skazApplied)"Привязать заново" else "Привязать Skaz")
        }
        OutlinedButton(onClick={open("https://t.me/skaztv_bot")},modifier=Modifier.fillMaxWidth()){Text("Управление устройствами")}
        if(saved||host.skazApplied)TextButton(enabled=!forgetting&&!dialog,onClick={
            forgetting=true
            scope.launch{
                val ok=withContext(Dispatchers.IO){runCatching{store.forget()}.isSuccess}
                forgetting=false
                if(ok){saved=false;host.refreshSkazApproval();error=""}else error="Не удалось отвязать устройство."
            }
        }){Text("Отвязать локально")}
        if(host.skazSyncStatus.isNotBlank())Text(host.skazSyncStatus,color=MaterialTheme.colorScheme.error)
        if(error.isNotBlank())Text(error,color=MaterialTheme.colorScheme.error)
    }
    if(dialog)AlertDialog(
        onDismissRequest={dialog=false},
        title={Text("Привязка Skaz")},
        text={
            Column(Modifier.fillMaxWidth().verticalScroll(rememberScrollState()),horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.spacedBy(12.dp)){
                when(val current=state){
                    SkazPairingState.Idle,SkazPairingState.Loading->{CircularProgressIndicator();Text("Получаем код активации…")}
                    is SkazPairingState.Waiting->{
                        val qr by produceState<ImageBitmap?>(null,current.link){
                            value=withContext(Dispatchers.Default){runCatching{
                                require(SkazPairingPolicy.allowedLink(current.link))
                                val matrix=QRCodeWriter().encode(current.link,BarcodeFormat.QR_CODE,400,400)
                                val pixels=IntArray(matrix.width*matrix.height){i->if(matrix[i%matrix.width,i/matrix.width])android.graphics.Color.BLACK else android.graphics.Color.WHITE}
                                Bitmap.createBitmap(pixels,matrix.width,matrix.height,Bitmap.Config.ARGB_8888).asImageBitmap()
                            }.getOrNull()}
                        }
                        qr?.let{Image(it,contentDescription="QR-код привязки Skaz",modifier=Modifier.size(200.dp))}
                        Text(current.code,style=MaterialTheme.typography.headlineMedium)
                        Text("Отсканируйте QR-код или введите код вручную на странице активации.")
                        val manual=remember(current.link){
                            val domain=Uri.parse(current.link).host
                            if(domain in setOf("skaz.tv","skaz.team","skaztv.online"))"https://"+domain+"/lampa" else "https://skaz.tv/lampa"
                        }
                        Text(manual,style=MaterialTheme.typography.bodyMedium)
                        OutlinedButton(onClick={open(manual)},modifier=Modifier.fillMaxWidth()){Text("Ввести код вручную")}
                        Button(onClick={open(current.link)},modifier=Modifier.fillMaxWidth()){Text("Открыть активацию")}
                        Text(if(current.connectionLost)"Восстанавливаем связь…" else "Ожидаем подтверждения…")
                    }
                    SkazPairingState.Approved->Text(if(host.skazApplied)"Устройство привязано к Capsule Online." else "Skaz подтвердил устройство. Подключаем аккаунт к Online.")
                    is SkazPairingState.Error->Text(current.message,color=MaterialTheme.colorScheme.error)
                }
                if(error.isNotBlank())Text(error,color=MaterialTheme.colorScheme.error)
            }
        },
        confirmButton={
            if(state is SkazPairingState.Error)TextButton(onClick={state=SkazPairingState.Loading;attempt++}){Text("Повторить")}
            else TextButton(onClick={dialog=false}){Text(if(state==SkazPairingState.Approved)"Готово" else "Закрыть")}
        },
        dismissButton={if(state is SkazPairingState.Error)TextButton(onClick={dialog=false}){Text("Отмена")}}
    )
}
