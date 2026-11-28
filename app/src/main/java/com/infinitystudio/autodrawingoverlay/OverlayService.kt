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
import android.widget.FrameLayout
import android.widget.LinearLayout
import android.widget.TextView
import java.net.HttpURLConnection
import java.net.URL
import kotlin.concurrent.thread

class OverlayService : Service() {
    private lateinit var wm: WindowManager
    private var panel: View? = null
    private lateinit var params: WindowManager.LayoutParams

    override fun onBind(intent: Intent?): IBinder? = null

    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int {
        showPanel()
        return START_STICKY
    }

    private fun send(path: String) {
        thread {
            try {
                (URL("http://127.0.0.1:8080$path").openConnection() as HttpURLConnection).apply {
                    requestMethod = "POST"
                    connectTimeout = 1500
                    readTimeout = 1500
                    inputStream.close()
                    disconnect()
                }
            } catch (_: Exception) {
            }
        }
    }

    private fun dp(value: Int): Int = (value * resources.displayMetrics.density).toInt()

    private fun showPanel() {
        if (panel != null) return

        wm = getSystemService(WINDOW_SERVICE) as WindowManager

        val root = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(dp(8), dp(8), dp(8), dp(8))
            setBackgroundColor(0xEE20242A.toInt())
        }

        val head = TextView(this).apply {
            text = "AUTO DRAWING  ⋮  Sürükle"
            setTextColor(Color.WHITE)
            textSize = 14f
            setPadding(dp(8), dp(8), dp(8), dp(8))
        }

        val controls = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        fun btn(label: String, action: () -> Unit) = Button(this).apply {
            text = label
            setOnClickListener { action() }
        }
        controls.addView(btn("Başlat") { send("/overlay/start") })
        controls.addView(btn("Durdur") { send("/overlay/stop") })
        controls.addView(btn("Kapat") { stopSelf() })

        val frame = FrameLayout(this).apply {
            setBackgroundColor(0x5533AAFF)
        }
        val frameText = TextView(this).apply {
            text = "ÇİZİM ALANI"
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            textSize = 14f
        }
        frame.addView(frameText, FrameLayout.LayoutParams(
            FrameLayout.LayoutParams.MATCH_PARENT,
            FrameLayout.LayoutParams.MATCH_PARENT
        ))

        val resizeHandle = TextView(this).apply {
            text = "◢"
            textSize = 24f
            gravity = Gravity.CENTER
            setTextColor(Color.WHITE)
            setBackgroundColor(0xCC1565C0.toInt())
            contentDescription = "Çizim alanını boyutlandır"
        }
        val handleSize = dp(36)
        frame.addView(resizeHandle, FrameLayout.LayoutParams(handleSize, handleSize, Gravity.BOTTOM or Gravity.END))

        val initialWidth = dp(240)
        val initialHeight = dp(180)
        frame.layoutParams = LinearLayout.LayoutParams(initialWidth, initialHeight)

        root.addView(head)
        root.addView(controls)
        root.addView(frame)

        params = WindowManager.LayoutParams(
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.WRAP_CONTENT,
            WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY,
            WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE,
            PixelFormat.TRANSLUCENT
        ).apply {
            gravity = Gravity.TOP or Gravity.START
            x = dp(30)
            y = dp(120)
        }

        head.setOnTouchListener(object : View.OnTouchListener {
            private var startX = 0f
            private var startY = 0f
            private var startWindowX = 0
            private var startWindowY = 0

            override fun onTouch(view: View, event: MotionEvent): Boolean {
                when (event.action) {
                    MotionEvent.ACTION_DOWN -> {
                        startX = event.rawX
                        startY = event.rawY
                        startWindowX = params.x
                        startWindowY = params.y
                        return true
                    }
                    MotionEvent.ACTION_MOVE -> {
                        params.x = startWindowX + (event.rawX - startX).toInt()
                        params.y = startWindowY + (event.rawY - startY).toInt()
                        wm.updateViewLayout(root, params)
                        return true
                    }
                }
                return event.action == MotionEvent.ACTION_UP
            }
        })

        resizeHandle.setOnTouchListener(object : View.OnTouchListener {
            private var startX = 0f
            private var startY = 0f
            private var startWidth = initialWidth
            private var startHeight = initialHeight

            override fun onTouch(view: View, event: MotionEvent): Boolean {
                when (event.action) {
                    MotionEvent.ACTION_DOWN -> {
                        startX = event.rawX
                        startY = event.rawY
                        startWidth = frame.layoutParams.width
                        startHeight = frame.layoutParams.height
                        return true
                    }
                    MotionEvent.ACTION_MOVE -> {
                        val minWidth = dp(140)
                        val minHeight = dp(100)
                        val newWidth = (startWidth + event.rawX - startX).toInt().coerceAtLeast(minWidth)
                        val newHeight = (startHeight + event.rawY - startY).toInt().coerceAtLeast(minHeight)
                        frame.layoutParams = LinearLayout.LayoutParams(newWidth, newHeight)
                        frame.requestLayout()
                        root.requestLayout()
                        wm.updateViewLayout(root, params)
                        return true
                    }
                    MotionEvent.ACTION_UP, MotionEvent.ACTION_CANCEL -> return true
                }
                return true
            }
        })

        panel = root
        wm.addView(root, params)
    }

    override fun onDestroy() {
        panel?.let {
            try {
                wm.removeView(it)
            } catch (_: Exception) {
            }
        }
        panel = null
        super.onDestroy()
    }
}
