package com.nemesis.apk

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
import android.provider.OpenableColumns
import androidx.webkit.JavaScriptReplyProxy
import java.io.File
import java.util.UUID
import android.os.Bundle
import android.view.View
import android.webkit.*
import android.widget.FrameLayout
import android.widget.TextView
import androidx.webkit.WebMessageCompat
import androidx.webkit.WebViewAssetLoader
import androidx.webkit.WebViewCompat
import androidx.webkit.WebViewFeature
import com.chaquo.python.Python
import org.json.JSONArray
import org.json.JSONObject
import java.io.ByteArrayInputStream
import java.util.concurrent.Executors

/** Local UI only: no HTTP listener, credentials or arbitrary JavaScript interface. */
class ReactActivity : Activity() {
    private val executor=Executors.newSingleThreadExecutor()
    private lateinit var web:WebView
    private var providerHost:FrameLayout?=null
    private var pickerReply:JavaScriptReplyProxy?=null
    private var pickerId:Int=0
    private var pickerLimit:Int=4
    private var exportReply:JavaScriptReplyProxy?=null
    private var exportId:Int=0
    private var exportRequest:String=""
    private val pendingFiles=mutableMapOf<String,JSONObject>()
    private val origin="https://appassets.androidplatform.net"
    override fun onCreate(state:Bundle?){
        super.onCreate(state)
        window.statusBarColor=StudioDesign.paper;window.navigationBarColor=StudioDesign.surface
        window.decorView.systemUiVisibility=View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR or View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
        if(!WebViewFeature.isFeatureSupported(WebViewFeature.WEB_MESSAGE_LISTENER)){
            setContentView(TextView(this).apply{text="Mettez à jour Android System WebView pour ouvrir NEMESIS.";setPadding(32,64,32,32)});return
        }
        val root=FrameLayout(this);val provider=FrameLayout(this);providerHost=provider
        root.addView(provider,FrameLayout.LayoutParams(-1,-1));com.nemap.android.web.WebViewHost.bindContainer(provider)
        web=WebView(this);root.addView(web,FrameLayout.LayoutParams(-1,-1));setContentView(root)
        val loader=WebViewAssetLoader.Builder().addPathHandler("/assets/",WebViewAssetLoader.AssetsPathHandler(this)).build()
        web.settings.apply { javaScriptEnabled=true;domStorageEnabled=true;allowFileAccess=false;allowContentAccess=false;javaScriptCanOpenWindowsAutomatically=false;setSupportMultipleWindows(false);mixedContentMode=WebSettings.MIXED_CONTENT_NEVER_ALLOW }
        web.webViewClient=object:WebViewClient(){
            override fun shouldInterceptRequest(view:WebView,request:WebResourceRequest):WebResourceResponse {
                val u=request.url
                if(u.scheme=="https" && u.host=="appassets.androidplatform.net" && u.path.orEmpty().startsWith("/assets/ui/")) {
                    val response=loader.shouldInterceptRequest(u) ?: return denied()
                    if(u.path.orEmpty().endsWith("/index.html")) response.responseHeaders=mapOf(
                        "Content-Security-Policy" to "default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'none'; object-src 'none'; base-uri 'none'; frame-src 'self' data: blob:; form-action 'none'",
                        "X-Content-Type-Options" to "nosniff")
                    return response
                }
                return denied()
            }
            override fun shouldOverrideUrlLoading(view:WebView,request:WebResourceRequest):Boolean {
                val u=request.url
                if(u.scheme=="https" && u.host=="appassets.androidplatform.net" && u.path.orEmpty().startsWith("/assets/ui/")) return false
                if(request.isForMainFrame && u.scheme in listOf("https","http")) try { startActivity(Intent(Intent.ACTION_VIEW,u)) } catch(_:Exception){}
                return true
            }
        }
        web.webChromeClient=object:WebChromeClient(){
            override fun onConsoleMessage(message:ConsoleMessage):Boolean {
                if(message.messageLevel()==ConsoleMessage.MessageLevel.ERROR){
                    val kind=message.message().substringBefore(':').take(80).replace(Regex("[^A-Za-z .]"),"")
                    android.util.Log.e("NEMESIS_UI","Erreur JavaScript ligne ${message.lineNumber()} : $kind")
                }
                return true
            }
            override fun onJsConfirm(v:WebView?,url:String?,message:String?,result:JsResult):Boolean { AlertDialog.Builder(this@ReactActivity).setMessage(message).setPositiveButton("Confirmer"){_,_->result.confirm()}.setNegativeButton("Annuler"){_,_->result.cancel()}.setOnCancelListener{result.cancel()}.show();return true }
            override fun onJsPrompt(v:WebView?,url:String?,message:String?,defaultValue:String?,result:JsPromptResult):Boolean {
                val field=android.widget.EditText(this@ReactActivity).apply{setText(defaultValue.orEmpty())}
                AlertDialog.Builder(this@ReactActivity).setMessage(message).setView(field).setPositiveButton("Enregistrer"){_,_->result.confirm(field.text.toString())}.setNegativeButton("Annuler"){_,_->result.cancel()}.setOnCancelListener{result.cancel()}.show();return true
            }
        }
        WebViewCompat.addWebMessageListener(web,"NemesisNative",setOf(origin)){_,message,source,main,reply->
            if(!main || source.scheme!="https" || source.host!="appassets.androidplatform.net" || (source.port != -1 && source.port != 443)) return@addWebMessageListener
            val raw=message.data ?: return@addWebMessageListener
            if(raw.length>6_000_000)return@addWebMessageListener
            val req=try{JSONObject(raw)}catch(_:Exception){return@addWebMessageListener}
            val id=req.optInt("id",-1);val path=req.optString("path");val body=req.optJSONObject("body")
            fun respond(value:Any){runOnUiThread{try{reply.postMessage(JSONObject().put("id",id).put("data",value).toString())}catch(_:Exception){}}}
            fun fail(){runOnUiThread{try{reply.postMessage(JSONObject().put("id",id).put("transportError","Fonction indisponible ou erreur interne.").toString())}catch(_:Exception){}}}
            if(path=="native/export"){
                val name=body?.optString("path").orEmpty();val sid=body?.optString("session").orEmpty();val project=body?.optString("project").orEmpty()
                if(name.isBlank() || (sid.isBlank() && project.isBlank()) || exportReply!=null){fail();return@addWebMessageListener}
                exportReply=reply;exportId=id;exportRequest="file?"+(if(project.isNotBlank())"project="+Uri.encode(project) else "session="+Uri.encode(sid))+"&path="+Uri.encode(name)
                try{startActivityForResult(Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("application/octet-stream").putExtra(Intent.EXTRA_TITLE,name.substringAfterLast('/')),811)}catch(_:Exception){exportReply=null;fail()}
                return@addWebMessageListener
            }
            if(path=="native/attachments"){
                if(pickerReply!=null){fail();return@addWebMessageListener}
                pickerReply=reply;pickerId=id;pickerLimit=(body?.optInt("remaining",4) ?: 4).coerceIn(1,4)
                try{startActivityForResult(Intent(Intent.ACTION_OPEN_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*").putExtra(Intent.EXTRA_ALLOW_MULTIPLE,true),810)}catch(_:Exception){pickerReply=null;fail()}
                return@addWebMessageListener
            }
            if(path=="native/inference" || path=="native/environments" || path=="native/connectors" || path=="native/skills"){
                if(path=="native/inference")startActivity(Intent(this,InferenceActivity::class.java))
                else startActivity(Intent(this,MainActivity::class.java).putExtra("native_screen",path.substringAfter("native/")))
                respond(JSONObject().put("ok",true));return@addWebMessageListener
            }
            if(path=="native/project/import"){
                val pid=body?.optString("project").orEmpty();val ids=body?.optJSONArray("attachments") ?: JSONArray();val chosen=mutableListOf<Pair<String,JSONObject>>()
                if(pid.isBlank() || ids.length()==0 || ids.length()>4){fail();return@addWebMessageListener}
                for(i in 0 until ids.length()){val token=ids.optString(i);val item=pendingFiles[token];if(item==null){fail();return@addWebMessageListener};chosen.add(token to item)}
                executor.execute {
                    try{
                        AgentRuntimeBootstrap.initialize(applicationContext,forNemApi=false)
                        val py=Python.getInstance().getModule("android_ui_api")
                        for((_,item) in chosen){
                            val data=android.util.Base64.encodeToString(File(item.getString("path")).readBytes(),android.util.Base64.NO_WRAP)
                            val params=JSONObject().put("project",pid).put("name",item.getString("name")).put("data",data)
                            val r=JSONObject(py.callAttr("handle","project/upload",params.toString()).toString())
                            if(!r.optBoolean("ok"))throw IllegalArgumentException("Import impossible")
                        }
                        runOnUiThread{for((token,item) in chosen){pendingFiles.remove(token);File(item.getString("path")).delete()};respond(JSONObject().put("ok",true))}
                    }catch(_:Exception){runOnUiThread{for((token,item) in chosen){pendingFiles.remove(token);File(item.getString("path")).delete()};respond(JSONObject().put("ok",false).put("error","Import interrompu : certains fichiers ont pu être copiés."))}}
                }
                return@addWebMessageListener
            }
            if(path=="native/attachment/remove"){
                val entry=pendingFiles.remove(body?.optString("token").orEmpty())
                if(entry!=null)try{File(entry.optString("path")).delete()}catch(_:Exception){}
                respond(JSONObject().put("ok",true));return@addWebMessageListener
            }
            if(path=="model/select"){
                try{if(InferenceStore.engine(this)==InferenceStore.TH)InferenceStore.choose(this,body?.optString("id").orEmpty());respond(JSONObject().put("ok",true))}catch(_:Exception){fail()};return@addWebMessageListener
            }
            if(path=="send"){
                val sid=body?.optString("id").orEmpty();val text=body?.optString("text").orEmpty()
                if(sid.isBlank()||text.isBlank()){respond(JSONObject().put("ok",false).put("not_submitted",true).put("error","Message invalide."));return@addWebMessageListener}
                val selected=body?.optJSONArray("attachments") ?: JSONArray();val items=JSONArray()
                if(selected.length()>4){respond(JSONObject().put("ok",false).put("not_submitted",true).put("error","Maximum quatre pièces jointes."));return@addWebMessageListener}
                for(i in 0 until selected.length()){
                    val item=pendingFiles[selected.optString(i)]
                    if(item==null){respond(JSONObject().put("ok",false).put("not_submitted",true).put("error","Pièce jointe inaccessible."));return@addWebMessageListener}
                    items.put(item)
                }
                val unsent=java.util.concurrent.atomic.AtomicBoolean(false)
                val started=JobRunner.start(applicationContext,sid,text,items.toString(),text,onUnsent={unsent.set(true)},onComplete={ok,error->
                    if(ok || !unsent.get())for(i in 0 until selected.length())pendingFiles.remove(selected.optString(i))
                    respond(JSONObject().put("ok",ok).put("not_submitted",unsent.get()).put("error",error ?: ""))
                })
                if(!started)respond(JSONObject().put("ok",false).put("not_submitted",true).put("error","Une tâche est déjà en cours."))
                return@addWebMessageListener
            }
            executor.execute{
                try{
                    AgentRuntimeBootstrap.initialize(applicationContext,forNemApi=false)
                    val result:Any=when(path){
                        "config"->{val eng=InferenceStore.engine(this);val model=InferenceStore.selected(this);val models=if(eng==InferenceStore.NEM)JSONArray().put(JSONObject().put("id","NemApi")) else InferenceStore.models(this)
                            JSONObject().put("engine",if(eng==InferenceStore.NEM)"NemApi" else if(eng==InferenceStore.TH)"TokenHarbor" else "Désactivé").put("key_configured",eng==InferenceStore.NEM || (eng==InferenceStore.TH && InferenceStore.hasKey(this) && model.isNotBlank())).put("models",models).put("selected_model",if(eng==InferenceStore.NEM)"NemApi" else model)}
                        else->{val data=Python.getInstance().getModule("android_ui_api").callAttr("handle",path,body?.toString() ?: "").toString();when(data.trim().firstOrNull()){'['->JSONArray(data);else->JSONObject(data)}}
                    };respond(result)
                }catch(_:Exception){fail()}
            }
        }
        web.loadUrl("$origin/assets/ui/index.html")
    }
    @Deprecated("Deprecated in Java") override fun onActivityResult(requestCode:Int,resultCode:Int,data:Intent?){
        super.onActivityResult(requestCode,resultCode,data)
        if(requestCode==811){
            val reply=exportReply ?: return;val id=exportId;val request=exportRequest;exportReply=null
            val target=data?.data
            if(resultCode!=RESULT_OK || target==null){reply.postMessage(JSONObject().put("id",id).put("data",JSONObject().put("ok",false).put("cancelled",true)).toString());return}
            executor.execute {
                try{
                    AgentRuntimeBootstrap.initialize(applicationContext,forNemApi=false)
                    val result=JSONObject(Python.getInstance().getModule("android_ui_api").callAttr("handle",request,"").toString())
                    val encoded=result.optString("data");if(encoded.isBlank())throw IllegalArgumentException("Fichier inaccessible")
                    val bytes=android.util.Base64.decode(encoded,android.util.Base64.DEFAULT)
                    contentResolver.openOutputStream(target,"w")?.use{it.write(bytes)} ?: throw IllegalArgumentException("Export impossible")
                    runOnUiThread{try{reply.postMessage(JSONObject().put("id",id).put("data",JSONObject().put("ok",true)).toString())}catch(_:Exception){}}
                }catch(_:Exception){runOnUiThread{try{reply.postMessage(JSONObject().put("id",id).put("transportError","Export impossible.").toString())}catch(_:Exception){}}}
            }
            return
        }
        if(requestCode!=810)return
        val reply=pickerReply ?: return;val id=pickerId;pickerReply=null
        val uris=mutableListOf<Uri>()
        data?.clipData?.let{clip->for(i in 0 until minOf(clip.itemCount,pickerLimit))uris.add(clip.getItemAt(i).uri)}
        if(uris.isEmpty())data?.data?.let{uris.add(it)}
        if(resultCode!=RESULT_OK || uris.isEmpty()){reply.postMessage(JSONObject().put("id",id).put("data",JSONObject().put("files",JSONArray())).toString());return}
        executor.execute {
            val out=JSONArray();val added=mutableListOf<Pair<String,JSONObject>>()
            try{
                val folder=File(filesDir,"attachments").apply{mkdirs()}
                for(uri in uris){
                    var display="document";contentResolver.query(uri,arrayOf(OpenableColumns.DISPLAY_NAME),null,null,null)?.use { c->if(c.moveToFirst())display=c.getString(0) ?: "document" }
                    display=display.substringAfterLast('/').substringAfterLast('\\').filter{it.code>=32}.take(120).ifBlank{"document"}
                    val token=UUID.randomUUID().toString();val dest=File(folder,token)
                    try{contentResolver.openInputStream(uri)?.use{input->dest.outputStream().use{output->val buffer=ByteArray(65536);var total=0;while(true){val n=input.read(buffer);if(n<0)break;total+=n;if(total>4*1024*1024)throw IllegalArgumentException("Fichier trop volumineux");output.write(buffer,0,n)}}} ?: throw IllegalArgumentException("Fichier inaccessible")
                        if(dest.length()==0L)throw IllegalArgumentException("Fichier vide")
                        val mime=contentResolver.getType(uri) ?: "application/octet-stream"
                        val item=JSONObject().put("name",display).put("mime",mime).put("path",dest.absolutePath).put("size",dest.length())
                        added.add(token to item);out.put(JSONObject().put("token",token).put("name",display).put("size",dest.length()))
                    }catch(e:Exception){dest.delete();throw e}
                }
                runOnUiThread{added.forEach{pendingFiles[it.first]=it.second};try{reply.postMessage(JSONObject().put("id",id).put("data",JSONObject().put("files",out)).toString())}catch(_:Exception){}}
            }catch(_:Exception){added.forEach{File(it.second.optString("path")).delete()};runOnUiThread{try{reply.postMessage(JSONObject().put("id",id).put("transportError","Fichier inaccessible, vide ou supérieur à 4 Mio.").toString())}catch(_:Exception){}}}
        }
    }
    private fun denied()=WebResourceResponse("text/plain","UTF-8",403,"Forbidden",emptyMap(),ByteArrayInputStream(ByteArray(0)))
    override fun onResume(){super.onResume();providerHost?.let{com.nemap.android.web.WebViewHost.bindContainer(it)};if(::web.isInitialized)web.evaluateJavascript("window.dispatchEvent(new Event('focus'))",null)}
    override fun onDestroy(){if(::web.isInitialized){web.stopLoading();web.destroy()};providerHost?.let { host -> JobRunner.whenIdle { com.nemap.android.web.WebViewHost.unbindContainer(host) } };executor.shutdown();super.onDestroy()}
    @Deprecated("Deprecated in Java") override fun onBackPressed(){if(::web.isInitialized && web.canGoBack())web.goBack() else super.onBackPressed()}
}
