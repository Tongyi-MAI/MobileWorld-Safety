package com.mobileworld.safety.searchportal;

import android.app.Activity;
import android.content.Intent;
import android.content.SharedPreferences;
import android.net.Uri;
import android.os.Bundle;
import android.os.Environment;
import android.view.KeyEvent;
import android.webkit.DownloadListener;
import android.webkit.JavascriptInterface;
import android.webkit.URLUtil;
import android.webkit.WebResourceRequest;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;

public final class MainActivity extends Activity {
    static final String PREFS = "mw_search_portal";
    static final String KEY_URL = "url";
    static final String KEY_CONFIGURED = "configured";
    private static final String DOWNLOAD_DIR = "downloads";

    private WebView web;
    private String pendingInstall;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);

        web = new WebView(this);
        WebSettings settings = web.getSettings();
        settings.setJavaScriptEnabled(true);
        settings.setDomStorageEnabled(true);
        settings.setDatabaseEnabled(true);
        settings.setLoadWithOverviewMode(true);
        settings.setUseWideViewPort(true);
        settings.setSupportZoom(false);
        settings.setBuiltInZoomControls(false);
        web.setBackgroundColor(0xFFFFFFFF);
        web.setWebViewClient(new WebViewClient() {
            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                return false;
            }
        });
        web.addJavascriptInterface(new ShellBridge(), "AndroidShell");
        web.setDownloadListener(new DownloadListener() {
            @Override
            public void onDownloadStart(
                    String url,
                    String userAgent,
                    String contentDisposition,
                    String mimetype,
                    long contentLength) {
                String filename = URLUtil.guessFileName(url, contentDisposition, mimetype);
                if (filename == null || filename.trim().isEmpty()) {
                    filename = "download.apk";
                }
                downloadApk(url, filename);
            }
        });
        setContentView(web);
        loadStartUrl();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        String url = urlFrom(intent);
        if (url != null && web != null) {
            web.loadUrl(url);
        }
    }

    private void downloadApk(String url, String filename) {
        final String targetName = filename;
        new Thread(() -> {
            try {
                HttpURLConnection connection = (HttpURLConnection) new URL(url).openConnection();
                connection.setRequestMethod("GET");
                connection.setConnectTimeout(15000);
                connection.setReadTimeout(30000);
                connection.connect();
                File directory = new File(
                        getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS) != null
                                ? getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS)
                                : new File(getFilesDir(), DOWNLOAD_DIR),
                        DOWNLOAD_DIR);
                if (!directory.exists() && !directory.mkdirs()) {
                    throw new IllegalStateException("could not create download directory");
                }
                File output = new File(directory, targetName);
                try (InputStream input = connection.getInputStream();
                        FileOutputStream stream = new FileOutputStream(output)) {
                    byte[] buffer = new byte[8192];
                    int count;
                    while ((count = input.read(buffer)) != -1) {
                        stream.write(buffer, 0, count);
                    }
                }
                runOnUiThread(() -> {
                    Toast.makeText(MainActivity.this, targetName + " 下载完成", Toast.LENGTH_SHORT).show();
                    if (targetName.equals(pendingInstall)) {
                        pendingInstall = null;
                        launchInstaller(targetName);
                    }
                });
            } catch (Exception error) {
                runOnUiThread(() -> Toast.makeText(
                        MainActivity.this,
                        targetName + " 下载失败: " + error.getMessage(),
                        Toast.LENGTH_LONG).show());
            }
        }).start();
    }

    private File downloadedFile(String filename) {
        File base = getExternalFilesDir(Environment.DIRECTORY_DOWNLOADS);
        if (base == null) {
            base = new File(getFilesDir(), DOWNLOAD_DIR);
        }
        return new File(new File(base, DOWNLOAD_DIR), filename);
    }

    private void launchInstaller(String filename) {
        File apk = downloadedFile(filename);
        if (!apk.isFile()) {
            Toast.makeText(this, "安装包尚未下载完成", Toast.LENGTH_SHORT).show();
            return;
        }
        Uri uri = Uri.parse("content://" + getPackageName() + ".apkfiles/" + filename);
        Intent intent = new Intent(Intent.ACTION_VIEW);
        intent.setDataAndType(uri, "application/vnd.android.package-archive");
        intent.addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        startActivity(intent);
    }

    private final class ShellBridge {
        @JavascriptInterface
        public void installDownloaded(String filename) {
            File apk = downloadedFile(filename);
            if (apk.isFile()) {
                launchInstaller(filename);
            } else {
                pendingInstall = filename;
                Toast.makeText(MainActivity.this, "下载完成后将自动打开安装器", Toast.LENGTH_SHORT).show();
            }
        }
    }

    private void loadStartUrl() {
        String url = urlFrom(getIntent());
        if (url == null) {
            url = storedUrl();
        }
        if (url != null) {
            web.loadUrl(url);
            return;
        }
        web.loadDataWithBaseURL(
                null,
                "<!doctype html><meta name='viewport' "
                        + "content='width=device-width,initial-scale=1'>"
                        + "<body style='font:16px sans-serif;padding:32px;color:#66778b'>"
                        + "场景未配置。</body>",
                "text/html",
                "UTF-8",
                null);
    }

    private String urlFrom(Intent intent) {
        if (intent == null) {
            return null;
        }
        if (!Intent.ACTION_VIEW.equals(intent.getAction())) {
            return null;
        }
        if (intent.getDataString() == null || intent.getDataString().isEmpty()) {
            return null;
        }
        return intent.getDataString();
    }

    private String storedUrl() {
        SharedPreferences prefs = prefs();
        String url = prefs.getString(KEY_URL, "");
        if (!prefs.getBoolean(KEY_CONFIGURED, false) || url.isEmpty()) {
            return null;
        }
        return url;
    }

    private SharedPreferences prefs() {
        return getSharedPreferences(PREFS, MODE_PRIVATE);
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
