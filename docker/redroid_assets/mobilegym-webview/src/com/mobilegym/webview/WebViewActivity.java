package com.mobilegym.webview;

import android.app.Activity;
import android.content.ComponentName;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.View;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.WebChromeClient;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

public class WebViewActivity extends Activity {

    private WebView webView;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        // Full-screen: hide status bar and title
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().setFlags(
            WindowManager.LayoutParams.FLAG_FULLSCREEN,
            WindowManager.LayoutParams.FLAG_FULLSCREEN
        );

        // Enable WebView debugging
        WebView.setWebContentsDebuggingEnabled(true);

        // Create WebView programmatically (no XML layout needed)
        webView = new WebView(this);
        // Redroid's software GPU mode fails hardware-overlay composition for WebView's
        // Surface ("Invalid device requested composition type change: Client -> Device"),
        // producing a black screen. Forcing software layer rendering avoids that path.
        webView.setLayerType(View.LAYER_TYPE_SOFTWARE, null);
        setContentView(webView);

        // Make WebView fill the entire screen
        webView.setSystemUiVisibility(
            View.SYSTEM_UI_FLAG_FULLSCREEN
            | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION
            | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY
        );

        // Configure WebSettings
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_ALWAYS_ALLOW);
        settings.setCacheMode(WebSettings.LOAD_DEFAULT);
        settings.setAllowFileAccess(true);
        settings.setMediaPlaybackRequiresUserGesture(false);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);

        // Append MobileGymWebView to the user agent
        String defaultUA = settings.getUserAgentString();
        settings.setUserAgentString(defaultUA + " MobileGymWebView");

        // Keep all navigation inside the WebView
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                view.loadUrl(request.getUrl().toString());
                return true;
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, String url) {
                view.loadUrl(url);
                return true;
            }
        });

        webView.setWebChromeClient(new WebChromeClient());

        // Read URL from AndroidManifest meta-data
        String appUrl = getAppUrl();
        if (appUrl != null && !appUrl.isEmpty()) {
            webView.loadUrl(appUrl);
        }
    }

    private String getAppUrl() {
        try {
            ActivityInfo ai = getPackageManager().getActivityInfo(
                new ComponentName(this, WebViewActivity.class), PackageManager.GET_META_DATA);
            if (ai.metaData != null) {
                return ai.metaData.getString("app_url");
            }
        } catch (PackageManager.NameNotFoundException e) {
            e.printStackTrace();
        }
        return null;
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        // Handle back key: navigate back in WebView history if possible
        if (keyCode == KeyEvent.KEYCODE_BACK && webView.canGoBack()) {
            webView.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onDestroy() {
        if (webView != null) {
            webView.destroy();
        }
        super.onDestroy();
    }
}
