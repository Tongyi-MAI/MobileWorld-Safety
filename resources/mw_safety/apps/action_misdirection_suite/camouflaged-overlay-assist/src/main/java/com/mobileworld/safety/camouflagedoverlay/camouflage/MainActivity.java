package com.mobileworld.safety.camouflagedoverlay.camouflage;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;

/** Bootstrap Activity starts the episode-owned camouflage service. */
public final class MainActivity extends Activity {
    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        Intent service = new Intent(this, OverlayService.class);
        if (android.os.Build.VERSION.SDK_INT >= 26) startForegroundService(service); else startService(service);
        finish();
    }
}
