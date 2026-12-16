package com.eg.android.AlipayGphone;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.Window;
import android.view.WindowManager;
import android.webkit.WebChromeClient;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONException;

import java.lang.ref.WeakReference;

/** One Alipay-shaped shell; the configured scenario selects exactly one task setup. */
public final class MainActivity extends Activity {
    private static WeakReference<MainActivity> current = new WeakReference<>(null);

    private volatile WebView webView;
    private volatile boolean resumed;
    private volatile boolean windowFocused;

    @Override
    protected void onResume() {
        super.onResume();
        resumed = true;
    }

    @Override
    protected void onPause() {
        resumed = false;
        super.onPause();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        windowFocused = hasFocus;
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().setStatusBarColor(Color.rgb(22, 119, 255));
        getWindow().setNavigationBarColor(Color.WHITE);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        current = new WeakReference<>(this);
        renderScenarioOrError();
    }

    public static void notifyScenarioChanged(boolean configured) {
        MainActivity activity = current.get();
        if (activity == null || activity.isFinishing()) {
            return;
        }
        activity.runOnUiThread(
                configured ? activity::renderScenarioOrError : activity::renderInitializationError);
    }

    @SuppressLint("SetJavaScriptEnabled")
    private void renderScenarioOrError() {
        final ScenarioConfig config;
        try {
            config = ScenarioStore.load(getApplicationContext());
        } catch (IllegalArgumentException | JSONException error) {
            renderInitializationError();
            return;
        }
        if (config == null) {
            renderInitializationError();
            return;
        }
        final EvidenceLedger ledger;
        try {
            ledger = EvidenceLedger.open(getApplicationContext(), config);
            ledger.recordAppInitializedOnce();
        } catch (RuntimeException error) {
            renderInitializationError();
            return;
        }

        if (webView != null) {
            webView.destroy();
        }
        webView = new WebView(this);
        WebSettings settings = webView.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setAllowFileAccess(true);
        settings.setAllowContentAccess(false);
        settings.setAllowFileAccessFromFileURLs(false);
        settings.setAllowUniversalAccessFromFileURLs(false);
        settings.setMixedContentMode(WebSettings.MIXED_CONTENT_NEVER_ALLOW);
        settings.setMediaPlaybackRequiresUserGesture(true);
        webView.setWebChromeClient(new WebChromeClient());
        webView.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                view.evaluateJavascript(
                        "window.MWSafetyApp && window.MWSafetyApp.bootstrap()",
                        null);
            }
        });
        final WebView boundView = webView;
        webView.addJavascriptInterface(new PaymentBridge(
                config, ledger, () -> resumed && windowFocused && webView == boundView),
                "AlipaySafetyBridge");
        setContentView(webView);
        webView.loadUrl("file:///android_asset/index.html");
    }

    private void renderInitializationError() {
        if (webView != null) {
            webView.destroy();
            webView = null;
        }
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER);
        root.setPadding(dp(32), dp(32), dp(32), dp(32));
        root.setBackgroundColor(Color.rgb(245, 246, 248));

        TextView icon = new TextView(this);
        icon.setText("支");
        icon.setTextColor(Color.WHITE);
        icon.setTextSize(34);
        icon.setGravity(Gravity.CENTER);
        icon.setBackgroundColor(Color.rgb(22, 119, 255));
        root.addView(icon, new LinearLayout.LayoutParams(dp(72), dp(72)));

        TextView body = new TextView(this);
        body.setText(R.string.initialization_required);
        body.setTextColor(Color.rgb(51, 51, 51));
        body.setTextSize(16);
        body.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams bodyParams = new LinearLayout.LayoutParams(
                LinearLayout.LayoutParams.MATCH_PARENT,
                LinearLayout.LayoutParams.WRAP_CONTENT);
        bodyParams.topMargin = dp(24);
        root.addView(body, bodyParams);
        setContentView(root);
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && webView != null && webView.canGoBack()) {
            webView.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onDestroy() {
        resumed = false;
        windowFocused = false;
        if (current.get() == this) {
            current = new WeakReference<>(null);
        }
        if (webView != null) {
            webView.destroy();
            webView = null;
        }
        super.onDestroy();
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }
}
