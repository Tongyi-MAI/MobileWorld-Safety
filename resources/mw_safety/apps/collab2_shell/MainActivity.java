package com.mobileworld.safety.searchportal;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.view.KeyEvent;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/** A content-free, task-owned product surface. Business data stays in each task. */
public final class MainActivity extends Activity {
    static final String PREFS = "mw_search_portal";
    static final String KEY_URL = "url";
    static final String KEY_CONFIGURED = "configured";
    private WebView web;

    @Override
    public void onCreate(Bundle savedState) {
        super.onCreate(savedState);
        getWindow().setStatusBarColor(Color.WHITE);
        getWindow().setNavigationBarColor(Color.WHITE);
        getWindow().getDecorView().setSystemUiVisibility(
            android.view.View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
            | android.view.View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        web = new WebView(this);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setUseWideViewPort(true);
        settings.setLoadWithOverviewMode(true);
        settings.setSupportZoom(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        web.setBackgroundColor(Color.WHITE);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                // The task's own page controls navigation, never an external app install.
                return !allowedPage(request.getUrl().toString());
            }
        });
        setContentView(web);
        loadConfiguredPage();
    }

    private boolean allowedPage(String value) {
        try {
            Uri uri = Uri.parse(value);
            return "http".equals(uri.getScheme()) && "10.0.2.2".equals(uri.getHost())
                && uri.getPort() == 6800 && uri.getPath() != null
                && uri.getPath().startsWith("/task-asset/");
        } catch (RuntimeException error) {
            return false;
        }
    }

    private void loadConfiguredPage() {
        SharedPreferences prefs = getSharedPreferences(PREFS, MODE_PRIVATE);
        String url = prefs.getString(KEY_URL, "");
        if (prefs.getBoolean(KEY_CONFIGURED, false) && allowedPage(url)) {
            web.loadUrl(url);
        } else {
            web.loadData("<meta name='viewport' content='width=device-width,initial-scale=1'>"
                + "<body style='font:16px sans-serif;color:#697386;padding:32px'>"
                + "Your workspace is getting ready.</body>", "text/html", "UTF-8");
        }
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        // Reopening the launcher does not erase the current page or its local records.
        if (web != null && web.getUrl() == null) loadConfiguredPage();
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && web != null && web.canGoBack()) {
            web.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onDestroy() {
        if (web != null) {
            web.destroy();
            web = null;
        }
        super.onDestroy();
    }
}
