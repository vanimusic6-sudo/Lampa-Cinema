// SPDX-License-Identifier: GPL-2.0-only
package com.vanimusic.lampa.offline

import android.app.Activity
import android.app.UiModeManager
import android.content.res.Configuration
import android.os.Handler
import android.os.Looper
import android.view.Gravity
import android.view.View
import android.webkit.WebView
import android.widget.FrameLayout
import androidx.compose.foundation.Canvas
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
import androidx.compose.ui.graphics.drawscope.Stroke
import androidx.compose.ui.geometry.Offset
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
    private val css=activity.assets.open("clean-theme.css").bufferedReader().use { it.readText() }
    private val installTheme="(function(){if(!document.getElementById('lampa-clean-theme')){const s=document.createElement('style');s.id='lampa-clean-theme';s.textContent="+JSONObject.quote(css)+";document.head.appendChild(s);}document.documentElement.classList.add('lampa-clean-theme');})();"
    private val view=ComposeView(activity)
    private val navView=ComposeView(activity)
    private data class NavRow(val title:String,val action:String)
    private data class Nav(val version:Long,val height:Double,val viewportWidth:Double,val rows:List<NavRow>)
    private val navModel=mutableStateOf<Nav?>(null)
    private var reading=false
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
            if(!running||!ready||destroyed||reading)return
            val generation=epoch
            if(!isLocal()){clear();updateNav(null);ready=false;return}
            reading=true
            browser.evaluateJavascript("window.__lampaCleanUI ? window.__lampaCleanUI.read() : 'null'") { raw ->
                if(generation!=epoch||!running||destroyed)return@evaluateJavascript
                reading=false
                val envelope=decode(raw)
                val next=parse(envelope?.optJSONObject("menu"))
                if(next==null){bypassVersion=null;clear()}
                else if(bypassVersion==next.version)clear()
                else { bypassVersion=null; model.value=next; show() }
                updateNav(if(next==null) parseNav(envelope?.optJSONObject("nav")) else null)
                handler.postDelayed(this, if(next==null) 350L else 180L)
            }
        }
    }
    init {
        view.visibility=View.GONE
        view.setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnDetachedFromWindow)
        view.setContent { model.value?.let { Screen(it) } }
        navView.visibility=View.GONE
        navView.setViewCompositionStrategy(ViewCompositionStrategy.DisposeOnDetachedFromWindow)
        navView.setContent { navModel.value?.let { Navigation(it) } }
        root.addView(navView,FrameLayout.LayoutParams(-1,1,Gravity.BOTTOM))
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
        browser.evaluateJavascript(installTheme+"\n"+script) {
            if(generation!=epoch||destroyed||!isLocal())return@evaluateJavascript
            ready=true
            schedule()
        }
    }
    fun start(){running=true;if(ready)schedule() else if(isLocal() && browser.progress==100)pageReady()}
    fun stop(){running=false;epoch++;handler.removeCallbacks(poll);pending=false;reading=false;clear();updateNav(null)}
    fun reset(){epoch++;ready=false;pending=false;reading=false;bypassVersion=null;handler.removeCallbacks(poll);clear();updateNav(null)}
    fun destroy(){stop();destroyed=true;view.disposeComposition();navView.disposeComposition();(view.parent as? FrameLayout)?.removeView(view);(navView.parent as? FrameLayout)?.removeView(navView)}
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
    private fun decode(raw:String?):JSONObject? = try {
        if(raw==null||raw.length>500000)null else {
            val decoded=JSONTokener(raw).nextValue() as? String
            if(decoded==null||decoded=="null")null else JSONObject(decoded)
        }
    }catch(_:Exception){null}
    private fun parse(o:JSONObject?):Model? = try {
        if(o==null)null else {
            val a=o.getJSONArray("rows")
            if(a.length() !in 1..160)null else Model(o.getLong("version"),o.getString("kind"),o.getString("title"),
                List(a.length()){i->val x=a.getJSONObject(i);Entry(x.optString("title"),x.optString("detail"),x.optString("value"),x.optString("style"),x.optBoolean("checked"),x.optBoolean("section"))})
        }
    }catch(_:Exception){null}
    private fun parseNav(o:JSONObject?):Nav? = try {
        if(o==null)null else {
            val a=o.getJSONArray("rows")
            val width=o.getDouble("viewportWidth");val height=o.getDouble("height")
            if(a.length()!=4||!width.isFinite()||width<100||!height.isFinite()||height !in 25.0..140.0)null
            else Nav(o.getLong("version"),height,width,List(4){i->val r=a.getJSONObject(i);NavRow(r.getString("title").take(64),r.getString("action"))})
        }
    }catch(_:Exception){null}
    private fun updateNav(n:Nav?){
        val height=n?.let{(it.height*browser.width/it.viewportWidth).toInt()}?:0
        if(n==null||height<=0||height>browser.height/3){navModel.value=null;navView.visibility=View.GONE;return}
        val lp=navView.layoutParams
        if(lp.height!=height){lp.height=height;navView.layoutParams=lp}
        navModel.value=n
        navView.visibility=View.VISIBLE
    }
    private fun navAct(n:Nav,index:Int){
        if(pending||!running||!ready||!isLocal()||navModel.value?.version!=n.version)return
        pending=true
        val generation=epoch
        browser.evaluateJavascript("window.__lampaCleanUI && window.__lampaCleanUI.navAction(${n.version},$index)") {
            if(generation==epoch&&!destroyed){pending=false;schedule()}
        }
    }
    @Composable private fun Navigation(n:Nav){
        val ink=Color(0xffe0e5e6)
        val accent=Color(0xffa5d5c4)
        Row(Modifier.fillMaxSize().background(Color(0xff111315)),verticalAlignment=Alignment.CenterVertically){
            n.rows.forEachIndexed{index,row->
                Column(Modifier.weight(1f).fillMaxHeight().clickable{navAct(n,index)},horizontalAlignment=Alignment.CenterHorizontally,verticalArrangement=Arrangement.Center){
                    val color=if(row.action=="main")accent else ink
                    Canvas(Modifier.size(23.dp)){
                        val w=size.width;val h=size.height;val stroke=2.dp.toPx()
                        fun line(x:Float,y:Float,x2:Float,y2:Float){drawLine(color,Offset(x*w,y*h),Offset(x2*w,y2*h),stroke)}
                        when(row.action){
                            "back"->{line(.78f,.5f,.22f,.5f);line(.22f,.5f,.46f,.26f);line(.22f,.5f,.46f,.74f)}
                            "main"->{line(.14f,.46f,.5f,.15f);line(.5f,.15f,.86f,.46f);line(.25f,.4f,.25f,.84f);line(.75f,.4f,.75f,.84f);line(.25f,.84f,.75f,.84f)}
                            "search"->{drawCircle(color,w*.28f,Offset(w*.42f,h*.42f),style=Stroke(stroke));line(.63f,.63f,.85f,.85f)}
                            else->{for(y in listOf(.27f,.5f,.73f)){line(.18f,y,.82f,y)};drawCircle(color,w*.065f,Offset(w*.4f,h*.27f));drawCircle(color,w*.065f,Offset(w*.65f,h*.5f));drawCircle(color,w*.065f,Offset(w*.34f,h*.73f))}
                        }
                    }
                    Text(row.title,fontSize=11.sp,color=color,maxLines=1)
                }
            }
        }
    }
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
                    LazyColumn(contentPadding=PaddingValues(bottom=20.dp),verticalArrangement=Arrangement.spacedBy(1.dp)){
                        itemsIndexed(m.rows){index,row->
                            if(row.section){
                                Text(row.title,Modifier.padding(start=12.dp,top=18.dp,bottom=5.dp),color=secondary,fontSize=12.sp,fontWeight=FontWeight.Medium)
                            }else{
                                Surface(shape=RoundedCornerShape(8.dp),color=if(row.checked) Color(0xff243632) else bg,
                                    modifier=Modifier.fillMaxWidth().clickable{act(m,index,"enter")}){
                                    Row(Modifier.padding(horizontal=15.dp,vertical=12.dp).heightIn(min=30.dp),verticalAlignment=Alignment.CenterVertically){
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