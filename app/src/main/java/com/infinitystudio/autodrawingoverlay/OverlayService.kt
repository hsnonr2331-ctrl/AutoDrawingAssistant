package com.infinitystudio.autodrawingoverlay

import android.app.Service
import android.content.Intent
import android.graphics.Color
import android.graphics.PixelFormat
import android.graphics.drawable.GradientDrawable
import android.os.IBinder
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import android.widget.Toast
import java.net.HttpURLConnection
import java.net.URL
import kotlin.concurrent.thread

class OverlayService : Service() {
    private lateinit var wm: WindowManager
    private var panel: View? = null
    private var frame: View? = null
    private var moveHandle: View? = null
    private var resizeHandle: View? = null

    private lateinit var panelParams: WindowManager.LayoutParams
    private lateinit var frameParams: WindowManager.LayoutParams
    private lateinit var moveParams: WindowManager.LayoutParams
    private lateinit var resizeParams: WindowManager.LayoutParams

    private var fx = 0
    private var fy = 0
    private var fw = 0
    private var fh = 0

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        showOverlay()
        return START_STICKY
    }

    private fun dp(v: Int) = (v * resources.displayMetrics.density).toInt()

    private fun request(path: String, method: String = "POST") {
        thread {
            var lastError = "Sunucuya ulasilamadi"
            var success = false
            repeat(3) { attempt ->
                if (!success) {
                    var c: HttpURLConnection? = null
                    try {
                        c = (URL("http://127.0.0.1:8080$path")
                            .openConnection() as HttpURLConnection).apply {
                            requestMethod = method
                            connectTimeout = 10000
                            readTimeout = 10000
                            useCaches = false
                        }
                        val code = c.responseCode
                        if (code in 200..299) {
                            c.inputStream?.close()
                            success = true
                        } else {
                            lastError = "Sunucu hatasi: HTTP $code"
                        }
                    } catch (e: Exception) {
                        lastError = e.message ?: "Baglanti hatasi"
                    } finally {
                        c?.disconnect()
                    }
                    if (!success && attempt < 2) Thread.sleep(600)
                }
            }
            android.os.Handler(android.os.Looper.getMainLooper()).post {
                Toast.makeText(
                    this,
                    if (success) {
                        if (path == "/overlay/start") "Baslat komutu sunucuya iletildi"
                        else if (path == "/overlay/stop") "Durdur komutu iletildi"
                        else "Ayarlar gonderildi"
                    } else "HATA: $lastError",
                    Toast.LENGTH_LONG
                ).show()
            }
        }
    }

    private fun syncFrame() {
        request(
            "/ayar?ax=$fx&ay=$fy&ag=$fw&ayuks=$fh",
            "GET"
        )
    }

    private fun overlayParams(w: Int, h: Int, x: Int, y: Int, flags: Int) =
        WindowManager.LayoutParams(
            w, h,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            flags,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            this.x = x
            this.y = y
        }

    private fun updateFrame() {
        frameParams.x = fx
        frameParams.y = fy
        frameParams.width = fw
        frameParams.height = fh
        wm.updateViewLayout(frame, frameParams)

        moveParams.x = fx
        moveParams.y = (fy - dp(30)).coerceAtLeast(0)
        wm.updateViewLayout(moveHandle, moveParams)

        resizeParams.x = fx + fw - dp(34)
        resizeParams.y = fy + fh - dp(34)
        wm.updateViewLayout(resizeHandle, resizeParams)
        syncFrame()
    }

    private fun showOverlay() {
        if (panel != null) return
        wm = getSystemService(WINDOW_SERVICE) as WindowManager

        fx = dp(30)
        fy = dp(180)
        fw = dp(280)
        fh = dp(280)

        val border = GradientDrawable().apply {
            setColor(Color.TRANSPARENT)
            setStroke(dp(2), Color.rgb(0, 210, 255))
        }
        val frameView = TextView(this).apply {
            text = "ÇİZİM ALANI"
            gravity = Gravity.CENTER
            textSize = 13f
            setTextColor(Color.WHITE)
            background = border
        }

        frameParams = overlayParams(
            fw, fh, fx, fy,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_NOT_TOUCHABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
        )
        frame = frameView
        wm.addView(frameView, frameParams)

        val move = TextView(this).apply {
            text = "↔ TAŞI"
            gravity = Gravity.CENTER
            textSize = 12f
            setTextColor(Color.WHITE)
            setBackgroundColor(0xDD1565C0.toInt())
        }
        moveParams = overlayParams(
            dp(90), dp(28), fx, (fy - dp(30)).coerceAtLeast(0),
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
        )
        moveHandle = move
        wm.addView(move, moveParams)

        val resize = TextView(this).apply {
            text = "◢"
            gravity = Gravity.CENTER
            textSize = 23f
            setTextColor(Color.WHITE)
            setBackgroundColor(0xDD1565C0.toInt())
        }
        resizeParams = overlayParams(
            dp(34), dp(34), fx + fw - dp(34), fy + fh - dp(34),
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE or
                WindowManager.LayoutParams.FLAG_LAYOUT_IN_SCREEN
        )
        resizeHandle = resize
        wm.addView(resize, resizeParams)

        move.setOnTouchListener(object : View.OnTouchListener {
            var sx = 0f
            var sy = 0f
            var ox = 0
            var oy = 0
            override fun onTouch(v: View, e: MotionEvent): Boolean {
                when (e.action) {
                    MotionEvent.ACTION_DOWN -> {
                        sx = e.rawX
                        sy = e.rawY
                        ox = fx
                        oy = fy
                        return true
                    }
                    MotionEvent.ACTION_MOVE -> {
                        fx = (ox + e.rawX - sx).toInt().coerceAtLeast(0)
                        fy = (oy + e.rawY - sy).toInt().coerceAtLeast(dp(30))
                        updateFrame()
                        return true
                    }
                }
                return true
            }
        })

        resize.setOnTouchListener(object : View.OnTouchListener {
            var sx = 0f
            var sy = 0f
            var ow = 0
            var oh = 0
            override fun onTouch(v: View, e: MotionEvent): Boolean {
                when (e.action) {
                    MotionEvent.ACTION_DOWN -> {
                        sx = e.rawX
                        sy = e.rawY
                        ow = fw
                        oh = fh
                        return true
                    }
                    MotionEvent.ACTION_MOVE -> {
                        fw = (ow + e.rawX - sx).toInt().coerceAtLeast(dp(100))
                        fh = (oh + e.rawY - sy).toInt().coerceAtLeast(dp(100))
                        updateFrame()
                        return true
                    }
                }
                return true
            }
        })

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(6), dp(5), dp(6), dp(5))
            setBackgroundColor(0xEE20242A.toInt())
        }
        val head = TextView(this).apply {
            text = "AUTO DRAWING  ·  SÜRÜKLE"
            setTextColor(Color.WHITE)
            textSize = 13f
            setPadding(dp(8), dp(8), dp(8), dp(8))
        }
        val controls = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
        }
        fun button(label: String, action: () -> Unit) =
            Button(this).apply {
                text = label
                textSize = 11f
                setOnClickListener { action() }
            }

        controls.addView(button("BAŞLAT") { request("/overlay/start") })
        controls.addView(button("DURDUR") { request("/overlay/stop") })
        controls.addView(button("KAPAT") { stopSelf() })
        root.addView(head)
        root.addView(controls)

        panelParams = overlayParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            dp(20), dp(70),
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE
        )
        panel = root
        wm.addView(root, panelParams)

        head.setOnTouchListener(object : View.OnTouchListener {
            var sx = 0f
            var sy = 0f
            var ox = 0
            var oy = 0
            override fun onTouch(v: View, e: MotionEvent): Boolean {
                when (e.action) {
                    MotionEvent.ACTION_DOWN -> {
                        sx = e.rawX
                        sy = e.rawY
                        ox = panelParams.x
                        oy = panelParams.y
                        return true
                    }
                    MotionEvent.ACTION_MOVE -> {
                        panelParams.x = (ox + e.rawX - sx).toInt()
                        panelParams.y = (oy + e.rawY - sy).toInt().coerceAtLeast(0)
                        wm.updateViewLayout(root, panelParams)
                        return true
                    }
                }
                return true
            }
        })

        syncFrame()
    }

    override fun onDestroy() {
        request("/overlay/stop")
        listOf(panel, frame, moveHandle, resizeHandle).forEach {
            if (it != null) try { wm.removeView(it) } catch (_: Exception) {}
        }
        panel = null
        frame = null
        moveHandle = null
        resizeHandle = null
        super.onDestroy()
    }
}
