package com.infinitystudio.autodrawingoverlay

import android.app.Activity
import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.provider.Settings
import android.widget.Button
import android.widget.LinearLayout
import android.widget.TextView

class MainActivity : Activity() {
    private fun isBrowserLaunch() = intent?.data?.scheme == "autodrawing"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        val box = LinearLayout(this).apply {
            orientation = LinearLayout.VERTICAL
            setPadding(32, 48, 32, 32)
        }
        box.addView(TextView(this).apply {
            text = "Auto Drawing – Yüzen Kontrol"
            textSize = 22f
        })
        box.addView(TextView(this).apply {
            text = "Diğer uygulamaların üzerinde görünme iznini aç."
            textSize = 16f
        })
        box.addView(Button(this).apply {
            text = "İzni ver / Aç"
            setOnClickListener {
                if (!Settings.canDrawOverlays(this@MainActivity)) {
                    startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
                } else startOverlay()
            }
        })
        box.addView(Button(this).apply {
            text = "Kontrol penceresini göster"
            setOnClickListener { startOverlay() }
        })
        setContentView(box)

        if (isBrowserLaunch() && !Settings.canDrawOverlays(this)) {
            startActivity(Intent(Settings.ACTION_MANAGE_OVERLAY_PERMISSION, Uri.parse("package:$packageName")))
        }
    }

    override fun onResume() {
        super.onResume()
        if (Settings.canDrawOverlays(this) &&
            (isBrowserLaunch() || intent.getBooleanExtra("show_overlay", false))) {
            startOverlay()
        }
    }

    private fun startOverlay() {
        if (Settings.canDrawOverlays(this)) {
            startService(Intent(this, OverlayService::class.java))
        }
    }
}
