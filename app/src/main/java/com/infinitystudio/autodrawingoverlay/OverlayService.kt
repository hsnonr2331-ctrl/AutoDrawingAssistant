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
    private lateinit var wm: WindowManager
    private var panel: View? = null
    private lateinit var params: WindowManager.LayoutParams
    override fun onBind(intent: Intent?): IBinder? = null
    override fun onStartCommand(intent: Intent?, flags: Int, startId: Int): Int { showPanel(); return START_STICKY }
    private fun send(path: String) { thread { try { (URL("http://127.0.0.1:8080$path").openConnection() as HttpURLConnection).apply { requestMethod = "POST"; connectTimeout = 1500; readTimeout = 1500; inputStream.close(); disconnect() } } catch (_: Exception) {} } }
    private fun showPanel() {
        if (panel != null) return
        wm = getSystemService(WINDOW_SERVICE) as WindowManager
        val root = LinearLayout(this).apply { orientation = LinearLayout.VERTICAL; setPadding(12, 10, 12, 10); setBackgroundColor(0xEE20242A.toInt()) }
        val head = TextView(this).apply { text = "AUTO DRAWING  ⋮  Sürükle"; setTextColor(Color.WHITE); textSize = 14f; setPadding(8,8,8,8) }
        val controls = LinearLayout(this).apply { orientation = LinearLayout.HORIZONTAL }
        fun btn(label: String, action: () -> Unit) = Button(this).apply { text = label; setOnClickListener { action() } }
        controls.addView(btn("Başlat") { send("/overlay/start") })
        controls.addView(btn("Durdur") { send("/overlay/stop") })
        controls.addView(btn("Kapat") { stopSelf() })
        val frame = TextView(this).apply { text = "ÇİZİM ALANI\nKöşesinden boyutlandır"; gravity = Gravity.CENTER; setTextColor(Color.WHITE); setBackgroundColor(0x5533AAFF); textSize = 14f; minWidth = 220; minHeight = 180 }
        root.addView(head); root.addView(controls); root.addView(frame)
        params = WindowManager.LayoutParams(WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.WRAP_CONTENT, WindowManager.LayoutParams.TYPE_APPLICATION_OVERLAY, WindowManager.LayoutParams.FLAG_NOT_FOCUSABLE, PixelFormat.TRANSLUCENT).apply { gravity = Gravity.TOP or Gravity.START; x = 30; y = 120 }
        head.setOnTouchListener(object : View.OnTouchListener { var sx=0f; var sy=0f; var ox=0; var oy=0
            override fun onTouch(v: View, e: MotionEvent): Boolean { when(e.action) { MotionEvent.ACTION_DOWN -> { sx=e.rawX; sy=e.rawY; ox=params.x; oy=params.y; return true }; MotionEvent.ACTION_MOVE -> { params.x=ox+(e.rawX-sx).toInt(); params.y=oy+(e.rawY-sy).toInt(); wm.updateViewLayout(root,params); return true } }; return false }
        })
        panel = root; wm.addView(root, params)
    }
    override fun onDestroy() { panel?.let { try { wm.removeView(it) } catch (_: Exception) {} }; panel=null; super.onDestroy() }
}
