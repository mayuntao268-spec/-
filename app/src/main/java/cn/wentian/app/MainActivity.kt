package cn.wentian.app

import android.annotation.SuppressLint
import android.os.Bundle
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.FrameLayout
import android.view.ViewGroup
import android.graphics.Color
import androidx.activity.ComponentActivity
import androidx.activity.OnBackPressedCallback

class MainActivity : ComponentActivity() {
    private lateinit var webView: WebView
    private val onlineUrl = "https://mayuntao268-spec.github.io/-/"

    @SuppressLint("SetJavaScriptEnabled")
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.statusBarColor = Color.rgb(16, 12, 9)
        window.navigationBarColor = Color.rgb(16, 12, 9)

        webView = WebView(this).apply {
            layoutParams = FrameLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT,
                ViewGroup.LayoutParams.MATCH_PARENT
            )
            setBackgroundColor(Color.rgb(16, 12, 9))
            settings.javaScriptEnabled = true
            settings.domStorageEnabled = true
            settings.loadsImagesAutomatically = true
            settings.useWideViewPort = true
            settings.loadWithOverviewMode = true
            settings.allowFileAccess = true
            settings.allowContentAccess = true
            webChromeClient = WebChromeClient()
            webViewClient = object : WebViewClient() {
                override fun shouldOverrideUrlLoading(view: WebView?, request: WebResourceRequest?): Boolean {
                    val url = request?.url?.toString() ?: return false
                    return !url.startsWith("https://mayuntao268-spec.github.io/")
                }
                override fun onReceivedError(view: WebView?, request: WebResourceRequest?, error: WebResourceError?) {
                    if (request?.isForMainFrame == true) loadLocalFallback()
                }
            }
        }
        setContentView(webView)
        webView.loadUrl(onlineUrl)

        onBackPressedDispatcher.addCallback(this, object : OnBackPressedCallback(true) {
            override fun handleOnBackPressed() {
                if (webView.canGoBack()) webView.goBack() else finish()
            }
        })
    }

    private fun loadLocalFallback() {
        webView.loadUrl("file:///android_asset/index.html")
    }

    private fun showOfflineMessage() {
        val html = """
            <html><meta name="viewport" content="width=device-width,initial-scale=1">
            <body style="margin:0;background:#100c09;color:#ead5a8;font-family:sans-serif;display:grid;place-items:center;height:100vh;text-align:center">
            <div><h2>问天暂时无法连接</h2><p>请检查网络后重试，内容更新无需重新安装应用。</p>
            <button onclick="location.reload()" style="padding:14px 28px;border:1px solid #c8a66a;border-radius:8px;background:#342719;color:#f2dfb8">重新连接</button></div></body></html>
        """.trimIndent()
        webView.loadDataWithBaseURL(onlineUrl, html, "text/html", "UTF-8", null)
    }

    override fun onResume() {
        super.onResume()
        if (::webView.isInitialized && (webView.url?.startsWith("data:") == true || webView.url?.startsWith("file:") == true)) webView.postDelayed({ webView.loadUrl("$onlineUrl?refresh=${System.currentTimeMillis()}") }, 500)
    }

    override fun onDestroy() {
        if (::webView.isInitialized) webView.destroy()
        super.onDestroy()
    }
}
