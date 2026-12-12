package com.nemesis.apk

import android.app.Activity
import android.app.AlertDialog
import android.content.Intent
import android.net.Uri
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
            if(path=="native/inference" || path=="native/environments" || path=="native/connectors" || path=="native/skills"){
                if(path=="native/inference")startActivity(Intent(this,InferenceActivity::class.java))
                else startActivity(Intent(this,MainActivity::class.java).putExtra("native_screen",path.substringAfter("native/")))
                respond(JSONObject().put("ok",true));return@addWebMessageListener
            }
            if(path=="model/select"){
                try{if(InferenceStore.engine(this)==InferenceStore.TH)InferenceStore.choose(this,body?.optString("id").orEmpty());respond(JSONObject().put("ok",true))}catch(_:Exception){fail()};return@addWebMessageListener
            }
            if(path=="send"){
                val sid=body?.optString("id").orEmpty();val text=body?.optString("text").orEmpty()
                if(sid.isBlank()||text.isBlank()){respond(JSONObject().put("ok",false).put("not_submitted",true).put("error","Message invalide."));return@addWebMessageListener}
                val started=JobRunner.start(applicationContext,sid,text,"[]",text,onComplete={ok,error->respond(JSONObject().put("ok",ok).put("error",error ?: ""))})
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
    private fun denied()=WebResourceResponse("text/plain","UTF-8",403,"Forbidden",emptyMap(),ByteArrayInputStream(ByteArray(0)))
    override fun onResume(){super.onResume();if(::web.isInitialized)web.evaluateJavascript("window.dispatchEvent(new Event('focus'))",null)}
    override fun onDestroy(){if(::web.isInitialized){web.stopLoading();web.destroy()};providerHost?.let { host -> JobRunner.whenIdle { com.nemap.android.web.WebViewHost.unbindContainer(host) } };executor.shutdown();super.onDestroy()}
    @Deprecated("Deprecated in Java") override fun onBackPressed(){if(::web.isInitialized && web.canGoBack())web.goBack() else super.onBackPressed()}
}
