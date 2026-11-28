package com.infinitystudio.autodrawingoverlay

import android.app.Service
import android.content.Intent
import android.graphics.Color
import android.graphics.PixelFormat
import android.os.IBinder
import android.view.Gravity
import android.view.MotionEvent
import android.view.View
import android.view.WindowManager
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView
import java.net.HttpURLConnection
import java.net.URL
import kotlin.concurrent.thread

class OverlayService : Service() {
    private lateinit var windowManager: WindowManager
    private var panel: View? = null
    private lateinit var layoutParams: WindowManager.LayoutParams

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        showPanel()
        return START_STICKY
    }

    private fun send(path: String) {
        thread {
            try {
                val connection = URL("http://127.0.0.1:8080$path").openConnection() as HttpURLConnection
                connection.requestMethod = "POST"
                connection.connectTimeout = 1500
                connection.readTimeout = 1500
                connection.inputStream.close()
                connection.disconnect()
            } catch (_: Exception) {
                // The Python control server may not be running; keep the overlay responsive.
            }
        }
    }

    private fun showPanel() {
        if (panel != null) return

        windowManager = getSystemService(WINDOW_SERVICE) as WindowManager

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(12, 10, 12, 10)
            setBackgroundColor(0xEE20242A.toInt())
        }

        val header = TextView(this).apply {
            text = "AUTO DRAWING  ⋮  Sürükle"
            setTextColor(Color.WHITE)
            textSize = 14f
            setPadding(8, 8, 8, 8)
        }

        val controls = LinearLayout(this).apply {
            orientation = LinearLayout.HORIZONTAL
        }

        fun makeButton(label: String, action: () -> Unit): Button {
            return Button(this).apply {
                text = label
                setOnClickListener { action() }
            }
        }

        controls.addView(makeButton("Başlat") { send("/overlay/start") })
        controls.addView(makeButton("Durdur") { send("/overlay/stop") })
        controls.addView(makeButton("Kapat") { stopSelf() })

        val drawingFrame = TextView(this).apply {
            text = "ÇİZİM ALANI\nBoyutlandırma henüz etkin değil"
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            setBackgroundColor(0x5533AAFF)
            textSize = 14f
            minWidth = 220
            minHeight = 180
        }

        root.addView(header)
        root.addView(controls)
        root.addView(drawingFrame)

        layoutParams = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = 30
            y = 120
        }

        header.setOnTouchListener(object : View.OnTouchListener {
            private var startX = 0f
            private var startY = 0f
            private var originalX = 0
            private var originalY = 0

            override fun onTouch(view: View, event: MotionEvent): Boolean {
                when (event.action) {
                    MotionEvent.ACTION_DOWN -> {
                        startX = event.rawX
                        startY = event.rawY
                        originalX = layoutParams.x
                        originalY = layoutParams.y
                        return true
                    }
                    MotionEvent.ACTION_MOVE -> {
                        layoutParams.x = originalX + (event.rawX - startX).toInt()
                        layoutParams.y = originalY + (event.rawY - startY).toInt()
                        windowManager.updateViewLayout(root, layoutParams)
                        return true
                    }
                }
                return false
            }
        })

        panel = root
        windowManager.addView(root, layoutParams)
    }

    override fun onDestroy() {
        panel?.let {
            try {
                windowManager.removeView(it)
            } catch (_: Exception) {
            }
        }
        panel = null
        super.onDestroy()
    }
}
