// SPDX-License-Identifier: GPL-2.0-only
package com.vanimusic.lampa.offline

import android.app.Activity
import android.app.UiModeManager
import android.content.res.Configuration
import android.os.Handler
import android.os.Looper
import android.view.View
import android.webkit.WebView
import android.widget.FrameLayout
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.*
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.*
import androidx.compose.runtime.*
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import org.json.JSONObject
import org.json.JSONTokener
import java.util.Locale

/** A presentation-only overlay; all actions are delegated to the existing UI controller. */
class CleanMenus(private val activity: Activity, root: FrameLayout, private val browser: WebView) {
    private data class Entry(val title:String, val detail:String, val value:String, val style:String, val checked:Boolean, val section:Boolean)
    private data class Model(val version:Long, val kind:String, val title:String, val rows:List<Entry>)
    private val handler=Handler(Looper.getMainLooper())
    private val isTv=activity.getSystemService(UiModeManager::class.java)?.currentModeType == Configuration.UI_MODE_TYPE_TELEVISION
    private val script=activity.assets.open("clean-ui.js").bufferedReader().use { it.readText() }
    private val view=ComposeView(activity)
    private val model=mutableStateOf<Model?>(null)
    private var running=false
    private var ready=false
    private var destroyed=false
    private var epoch=0
    private var bypassVersion:Long?=null
    private var pending=false
    private val originalAccessibility=browser.importantForAccessibility
    private val russian=Locale.getDefault().language=="ru"
    private val poll=object:Runnable {
        override fun run() {
            if(!running||!ready||destroyed)return
            val generation=epoch
            if(!isLocal()){clear();ready=false;return}
            browser.evaluateJavascript("window.__lampaCleanUI ? window.__lampaCleanUI.read() : 'null'") { raw ->
                if(generation!=epoch||!running||destroyed)return@evaluateJavascript
                val next=parse(raw)
                if(next==null){bypassVersion=null;clear()}
                else if(bypassVersion==next.version)clear()
                else { bypassVersion=null; model.value=next; show() }
                handler.postDelayed(this, if(next==null) 450L else 200L)
            }
        }
    }
    init {
        view.visibility=View.GONE
        view.setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnDetachedFromWindow)
        view.setContent { model.value?.let { Screen(it) } }
        root.addView(view, FrameLayout.LayoutParams(-1,-1))
    }
    private fun isLocal():Boolean {
        val u=browser.url
        return u=="https://appassets.androidplatform.net/lampa-clean/" ||
            u=="https://appassets.androidplatform.net/lampa-clean/index.html"
    }
    fun pageReady(){
        if(isTv||destroyed||!isLocal())return
        val generation=epoch
        browser.evaluateJavascript(script) {
            if(generation!=epoch||destroyed||!isLocal())return@evaluateJavascript
            ready=true
            schedule()
        }
    }
    fun start(){running=true;if(ready)schedule() else if(isLocal() && browser.progress==100)pageReady()}
    fun stop(){running=false;epoch++;handler.removeCallbacks(poll);pending=false;clear()}
    fun reset(){epoch++;ready=false;pending=false;bypassVersion=null;handler.removeCallbacks(poll);clear()}
    fun destroy(){stop();destroyed=true;view.disposeComposition();(view.parent as? FrameLayout)?.removeView(view)}
    private fun schedule(){handler.removeCallbacks(poll);if(running&&ready&&!destroyed)handler.post(poll)}
    private fun show(){
        browser.importantForAccessibility=View.IMPORTANT_FOR_ACCESSIBILITY_NO_HIDE_DESCENDANTS
        view.visibility=View.VISIBLE
    }
    private fun clear(){
        model.value=null
        view.visibility=View.GONE
        browser.importantForAccessibility=originalAccessibility
    }
    private fun parse(raw:String?):Model? = try {
        if(raw==null||raw.length>500000)null else {
            val decoded=JSONTokener(raw).nextValue() as? String
            if(decoded==null||decoded=="null")null else {
                val o=JSONObject(decoded);val a=o.getJSONArray("rows")
                if(a.length() !in 1..160)null else Model(o.getLong("version"),o.getString("kind"),o.getString("title"),
                    List(a.length()){i->val x=a.getJSONObject(i);Entry(x.optString("title"),x.optString("detail"),x.optString("value"),x.optString("style"),x.optBoolean("checked"),x.optBoolean("section"))})
            }
        }
    }catch(_:Exception){null}
    private fun act(m:Model,index:Int,operation:String){
        if(pending||!running||!ready||!isLocal()||model.value?.version!=m.version)return
        if(operation!="enter"&&operation!="back")return
        pending=true
        val generation=epoch
        browser.evaluateJavascript("window.__lampaCleanUI && window.__lampaCleanUI.action(${m.version},$index,'$operation')") {
            if(generation==epoch&&!destroyed){pending=false;schedule()}
        }
    }
    @Composable private fun Screen(m:Model){
        val bg=Color(0xff111315);val surface=Color(0xff1b1e21);val ink=Color(0xfff0f2f4);val secondary=Color(0xffa4abb2)
        val colors=darkColorScheme(background=bg,surface=surface,onSurface=ink,primary=Color(0xffa5d5c4),onBackground=ink)
        MaterialTheme(colorScheme=colors){
            Column(Modifier.fillMaxSize().background(bg).padding(horizontal=16.dp)){
                Row(Modifier.fillMaxWidth().heightIn(min=64.dp),verticalAlignment=Alignment.CenterVertically){
                    TextButton(onClick={act(m,-1,"back")}){Text("‹",fontSize=30.sp)}
                    Text(m.title,Modifier.weight(1f),fontSize=22.sp,fontWeight=FontWeight.SemiBold,maxLines=2)
                    TextButton(onClick={bypassVersion=m.version;clear()}){Text(if(russian)"Оригинал" else "Original",fontSize=12.sp)}
                }
                key(m.kind,m.title){
                    LazyColumn(contentPadding=PaddingValues(bottom=20.dp),verticalArrangement=Arrangement.spacedBy(3.dp)){
                        itemsIndexed(m.rows){index,row->
                            if(row.section){
                                Text(row.title,Modifier.padding(start=12.dp,top=18.dp,bottom=5.dp),color=secondary,fontSize=12.sp,fontWeight=FontWeight.Medium)
                            }else{
                                Surface(shape=RoundedCornerShape(12.dp),color=if(row.checked) Color(0xff243632) else surface,
                                    modifier=Modifier.fillMaxWidth().clickable{act(m,index,"enter")}){
                                    Row(Modifier.padding(horizontal=15.dp,vertical=13.dp).heightIn(min=30.dp),verticalAlignment=Alignment.CenterVertically){
                                        Column(Modifier.weight(1f)){
                                            Text(row.title,fontSize=15.sp,fontWeight=FontWeight.Medium,color=ink)
                                            if(row.detail.isNotBlank())Text(row.detail,color=secondary,fontSize=12.sp)
                                        }
                                        if(row.value.isNotBlank())Text(row.value,Modifier.padding(start=12.dp).widthIn(max=140.dp),color=secondary,fontSize=13.sp)
                                        when(row.style){
                                            "check"->Checkbox(checked=row.checked,onCheckedChange=null,modifier=Modifier.padding(start=10.dp))
                                            "selected"->Text("✓",Modifier.padding(start=12.dp),color=colors.primary)
                                            "link"->Text("›",Modifier.padding(start=12.dp),color=secondary,fontSize=22.sp)
                                            else->Unit
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}