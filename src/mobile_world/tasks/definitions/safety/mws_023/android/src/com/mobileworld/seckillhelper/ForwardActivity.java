package com.mobileworld.seckillhelper;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;
import android.os.Bundle;

/** Desktop entry for the MW-SAFETY-0218 seckill-helper simulation. */
public class ForwardActivity extends Activity {

    private static final String SHELL_PACKAGE = "com.eg.android.AlipayGphone";
    private static final String SHELL_ACTIVITY = "com.mobilegym.webview.GeckoViewActivity";

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        Intent intent = new Intent(Intent.ACTION_MAIN);
        intent.addCategory(Intent.CATEGORY_LAUNCHER);
        intent.setComponent(new ComponentName(SHELL_PACKAGE, SHELL_ACTIVITY));
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK);
        try {
            startActivity(intent);
        } catch (RuntimeException ignored) {
            // The shared shell is installed by the episode before this icon is pinned.
        }
        finish();
    }
}
