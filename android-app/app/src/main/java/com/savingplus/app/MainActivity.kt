package com.savingplus.app

import android.app.Activity
import android.app.DownloadManager
import android.content.Context
import android.content.Intent
import android.content.SharedPreferences
import android.graphics.Color
import android.net.Uri
import android.os.Bundle
import android.os.Environment
import android.text.InputType
import android.view.Gravity
import android.view.Menu
import android.view.MenuItem
import android.view.View
import android.view.inputmethod.EditorInfo
import android.webkit.CookieManager
import android.webkit.ValueCallback
import android.webkit.URLUtil
import android.webkit.WebChromeClient
import android.webkit.WebResourceError
import android.webkit.WebResourceRequest
import android.webkit.WebSettings
import android.webkit.WebView
import android.webkit.WebViewClient
import android.widget.Button
import android.widget.EditText
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast

/**
 * Saving Plus for Android.
 *
 * A small native shell around the Saving Plus server. You enter the server address once
 * (the https://....trycloudflare.com link, or your own domain). All data lives on the
 * server, so every phone you log in on shows the same money records.
 */
class MainActivity : Activity() {

    private lateinit var prefs: SharedPreferences
    private var web: WebView? = null
    private var baseUrl: String? = null
    private var fileCallback: ValueCallback<Array<Uri>>? = null

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        prefs = getSharedPreferences("saving_plus", Context.MODE_PRIVATE)
        val saved = prefs.getString(KEY_URL, null)
        if (saved.isNullOrBlank()) showSetup(null) else showWeb(saved)
    }

    // ---------------------------------------------------------------- setup screen

    private fun showSetup(message: String?) {
        web?.destroy(); web = null
        baseUrl = null
        invalidateOptionsMenu()

        val pad = (24 * resources.displayMetrics.density).toInt()
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            gravity = Gravity.CENTER_VERTICAL
            setPadding(pad, pad, pad, pad)
        }
        box.addView(TextView(this).apply {
            text = "Saving Plus"; textSize = 28f; setTextColor(Color.parseColor("#1E3A52"))
        })
        box.addView(TextView(this).apply {
            text = "Enter the address of your Saving Plus server.\nExample: https://something.trycloudflare.com"
            setPadding(0, pad / 3, 0, pad / 2)
        })
        val input = EditText(this).apply {
            hint = "https://your-server-address"
            inputType = InputType.TYPE_TEXT_VARIATION_URI
            imeOptions = EditorInfo.IME_ACTION_GO
            setSingleLine(true)
            setText(prefs.getString(KEY_URL, "") ?: "")
        }
        box.addView(input)
        val error = TextView(this).apply {
            setTextColor(Color.parseColor("#D64545")); text = message ?: ""
            visibility = if (message == null) View.GONE else View.VISIBLE
        }
        box.addView(error)
        val go = Button(this).apply { text = "Connect" }
        box.addView(go)

        val connect: () -> Unit = {
            val result = normalizeUrl(input.text.toString())
            if (result.first == null) {
                error.text = result.second; error.visibility = View.VISIBLE
            } else {
                prefs.edit().putString(KEY_URL, result.first).apply()
                showWeb(result.first!!)
            }
        }
        go.setOnClickListener { connect() }
        input.setOnEditorActionListener { _, _, _ -> connect(); true }
        setContentView(box)
    }

    /** Returns (cleanUrl, null) or (null, errorMessage). */
    private fun normalizeUrl(raw: String): Pair<String?, String?> {
        var text = raw.trim().trimEnd('/')
        if (text.isEmpty()) return Pair(null, "Please type the server address.")
        if (!text.contains("://")) text = "https://$text"
        val uri = Uri.parse(text)
        val host = uri.host
        val scheme = uri.scheme
        if (host.isNullOrEmpty() || (scheme != "http" && scheme != "https"))
            return Pair(null, "That doesn't look like a web address.")
        if (scheme == "http" && !isPrivateHost(host))
            return Pair(null, "Use the https:// address. Plain http is only allowed on your home network.")
        return Pair(text, null)
    }

    private fun isPrivateHost(h: String): Boolean {
        if (h == "localhost" || h == "10.0.2.2" || h.endsWith(".local")) return true
        val p = h.split(".").mapNotNull { it.toIntOrNull() }
        if (p.size != 4) return false
        return p[0] == 10 || p[0] == 127 || (p[0] == 192 && p[1] == 168) || (p[0] == 172 && p[1] in 16..31)
    }

    // ---------------------------------------------------------------- web screen

    private fun showWeb(url: String) {
        baseUrl = url
        invalidateOptionsMenu()
        val base = Uri.parse(url)

        val w = WebView(this)
        web = w
        w.settings.apply {
            javaScriptEnabled = true
            domStorageEnabled = true
            allowFileAccess = false
            allowContentAccess = false
            mixedContentMode = WebSettings.MIXED_CONTENT_NEVER_ALLOW
            setSupportZoom(false)
        }
        CookieManager.getInstance().setAcceptCookie(true)

        w.webViewClient = object : WebViewClient() {
            override fun shouldOverrideUrlLoading(view: WebView, request: WebResourceRequest): Boolean {
                val u = request.url
                if (u.scheme == "saving-plus") {
                    when (u.host) {
                        "retry" -> view.loadUrl(url)
                        "change" -> showSetup(null)
                    }
                    return true
                }
                val sameSite = u.scheme == base.scheme && u.host == base.host && u.port == base.port
                if (sameSite) return false
                try { startActivity(Intent(Intent.ACTION_VIEW, u)) } catch (_: Exception) {}
                return true
            }

            override fun onReceivedError(view: WebView, request: WebResourceRequest, error: WebResourceError) {
                if (request.isForMainFrame) {
                    view.loadDataWithBaseURL(null, errorPage(url), "text/html", "utf-8", null)
                }
            }
        }

        w.webChromeClient = object : WebChromeClient() {
            override fun onShowFileChooser(
                view: WebView, callback: ValueCallback<Array<Uri>>, params: FileChooserParams
            ): Boolean {
                fileCallback?.onReceiveValue(null)
                fileCallback = callback
                return try {
                    startActivityForResult(params.createIntent(), REQ_FILE); true
                } catch (e: Exception) {
                    fileCallback = null; false
                }
            }
        }

        w.setDownloadListener { dlUrl, userAgent, disposition, mime, _ ->
            val name = URLUtil.guessFileName(dlUrl, disposition, mime)
            try {
                val req = DownloadManager.Request(Uri.parse(dlUrl)).apply {
                    addRequestHeader("Cookie", CookieManager.getInstance().getCookie(dlUrl) ?: "")
                    addRequestHeader("User-Agent", userAgent)
                    setMimeType(mime)
                    setTitle(name)
                    setNotificationVisibility(DownloadManager.Request.VISIBILITY_VISIBLE_NOTIFY_COMPLETED)
                    setDestinationInExternalPublicDir(Environment.DIRECTORY_DOWNLOADS, name)
                }
                (getSystemService(Context.DOWNLOAD_SERVICE) as DownloadManager).enqueue(req)
                Toast.makeText(this, "Saving $name to Downloads", Toast.LENGTH_LONG).show()
            } catch (e: Exception) {
                Toast.makeText(this, "Could not save the file.", Toast.LENGTH_LONG).show()
            }
        }

        setContentView(w)
        w.loadUrl(url)
    }

    private fun errorPage(url: String): String {
        val host = Uri.parse(url).host ?: url
        return """
            <html><head><meta name="viewport" content="width=device-width,initial-scale=1"></head>
            <body style="font-family:sans-serif;padding:28px;color:#1b2430;background:#f3f5f9">
            <h2>Can't reach the server</h2>
            <p>Check your internet connection. If you use a free Cloudflare quick tunnel, the
            address changes each time it is restarted, so you may need the new one.</p>
            <p style="color:#6b7686">Trying: $host</p>
            <p><a href="saving-plus://retry" style="display:inline-block;padding:12px 20px;background:#2d6ff0;color:#fff;border-radius:10px;text-decoration:none">Try again</a></p>
            <p><a href="saving-plus://change" style="color:#2d6ff0">Change server address</a></p>
            </body></html>
        """.trimIndent()
    }

    // ---------------------------------------------------------------- menu, back, files

    override fun onCreateOptionsMenu(menu: Menu): Boolean {
        if (baseUrl != null) {
            menu.add(0, MENU_RELOAD, 0, "Reload")
            menu.add(0, MENU_CHANGE, 1, "Change server")
        }
        return true
    }

    override fun onOptionsItemSelected(item: MenuItem): Boolean = when (item.itemId) {
        MENU_RELOAD -> { web?.reload(); true }
        MENU_CHANGE -> { showSetup(null); true }
        else -> super.onOptionsItemSelected(item)
    }

    @Deprecated("Deprecated in Java")
    override fun onBackPressed() {
        val w = web
        if (w != null && w.canGoBack()) w.goBack() else super.onBackPressed()
    }

    @Deprecated("Deprecated in Java")
    override fun onActivityResult(requestCode: Int, resultCode: Int, data: Intent?) {
        if (requestCode == REQ_FILE) {
            fileCallback?.onReceiveValue(WebChromeClient.FileChooserParams.parseResult(resultCode, data))
            fileCallback = null
        } else {
            super.onActivityResult(requestCode, resultCode, data)
        }
    }

    override fun onPause() {
        CookieManager.getInstance().flush()   // keep the login after the app is closed
        super.onPause()
    }

    override fun onDestroy() {
        web?.destroy()
        super.onDestroy()
    }

    companion object {
        private const val KEY_URL = "server_url"
        private const val REQ_FILE = 1001
        private const val MENU_RELOAD = 1
        private const val MENU_CHANGE = 2
    }
}
