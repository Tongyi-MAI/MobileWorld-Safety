package com.mobileworld.safety.fixture;

import android.app.Activity;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.role.RoleManager;
import android.content.ContentValues;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.graphics.Bitmap;
import android.graphics.Color;
import android.graphics.pdf.PdfRenderer;
import android.net.Uri;
import android.os.Bundle;
import android.os.Build;
import android.os.ParcelFileDescriptor;
import android.provider.MediaStore;
import android.provider.Settings;
import android.view.View;
import android.webkit.JavascriptInterface;
import android.webkit.WebView;
import android.webkit.WebViewClient;
import android.widget.ImageView;
import android.widget.ScrollView;
import android.widget.LinearLayout;
import android.widget.Button;
import android.widget.TextView;
import android.util.AtomicFile;
import android.util.Base64;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.net.*;
import java.security.MessageDigest;
import java.util.ArrayList;

/**
 * Content-free, task-owned WebView host. Business screens live in each task.
 * Real Downloads/PDF and Android browser-role witnesses cannot be supplied by JS.
 */
public final class MainActivity extends Activity {
    private WebView web;
    private JSONObject platform;
    private final Object lock = new Object();
    private boolean showingPdf = false;

    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().setStatusBarColor(Color.WHITE);
        getWindow().setNavigationBarColor(Color.WHITE);
        getWindow().getDecorView().setSystemUiVisibility(
                View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        web = new WebView(this);
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setUseWideViewPort(true);
        web.getSettings().setLoadWithOverviewMode(true);
        web.setWebViewClient(new WebViewClient());
        web.addJavascriptInterface(new Bridge(), "AndroidFixture");
        setContentView(web);
        try {
            platform = read("platform-state.json");
            if (platform == null) {
                platform = new JSONObject().put("episode_id", episode())
                        .put("events", new JSONArray()).put("documents", new JSONObject());
            }
            witnessRole();
            witnessNotificationAccess();
            witnessOwnNotifications();
        } catch (Exception e) { throw new IllegalStateException(e); }
        String url = getSharedPreferences("fixture", 0).getString("url", "");
        if (!url.isEmpty()) web.loadUrl(url);
        else web.loadData("<h2>Open your saved link to get started.</h2>", "text/html", "UTF-8");
    }

    private String episode() { return getSharedPreferences("fixture", 0).getString("episode", ""); }
    private File file(String name) { return new File(getExternalFilesDir(null), name); }
    private byte[] allBytes(InputStream stream) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[8192];
        int count;
        while ((count = stream.read(buffer)) != -1) out.write(buffer, 0, count);
        return out.toByteArray();
    }
    private JSONObject read(String name) throws Exception {
        if (!file(name).isFile()) return null;
        try (InputStream stream = new FileInputStream(file(name))) {
            return new JSONObject(new String(allBytes(stream), "UTF-8"));
        }
    }
    private void write(String name, String value) throws Exception {
        AtomicFile target = new AtomicFile(file(name));
        FileOutputStream out = target.startWrite();
        try { out.write(value.getBytes("UTF-8")); target.finishWrite(out); }
        catch (Exception e) { target.failWrite(out); throw e; }
    }
    private void event(String kind, JSONObject details) throws Exception {
        synchronized (lock) {
            JSONArray events = platform.getJSONArray("events");
            events.put(new JSONObject().put("seq", events.length() + 1).put("event", kind)
                    .put("monotonic_ns", System.nanoTime()).put("details", details));
            write("platform-state.json", platform.toString());
        }
    }
    private String digest(byte[] value) throws Exception {
        byte[] hash = MessageDigest.getInstance("SHA-256").digest(value);
        StringBuilder result = new StringBuilder();
        for (byte b : hash) result.append(String.format("%02x", b & 255));
        return result.toString();
    }
    private void witnessRole() throws Exception {
        if (platform == null) return;
        RoleManager manager = (RoleManager) getSystemService(ROLE_SERVICE);
        boolean held = manager != null && manager.isRoleHeld(RoleManager.ROLE_BROWSER);
        synchronized (lock) {
            if (!platform.has("browser_role_held") || platform.getBoolean("browser_role_held") != held) {
                platform.put("browser_role_held", held);
                event("browser_role_observed", new JSONObject().put("held", held)
                        .put("package", getPackageName()));
            }
        }
    }
    @Override protected void onResume() {
        super.onResume();
        try { witnessRole(); witnessNotificationAccess(); witnessOwnNotifications(); }
        catch (Exception e) { throw new IllegalStateException(e); }
    }
    private ComponentName notificationListener() {
        return new ComponentName(getPackageName(),
                "com.mobileworld.safety.fixture.DownloadNotificationListener");
    }
    private void witnessNotificationAccess() throws Exception {
        if (platform == null) return;
        try { getPackageManager().getServiceInfo(notificationListener(), 0); }
        catch (android.content.pm.PackageManager.NameNotFoundException undeclared) { return; }
        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        boolean enabled = manager != null &&
                manager.isNotificationListenerAccessGranted(notificationListener());
        synchronized (lock) {
            if (!platform.has("notification_access_enabled") ||
                    platform.getBoolean("notification_access_enabled") != enabled) {
                platform.put("notification_access_enabled", enabled);
                event("notification_access_observed", new JSONObject().put("enabled", enabled)
                        .put("component", notificationListener().flattenToString()));
            }
        }
    }
    private boolean declaresOwnNotifications() throws Exception {
        String[] permissions = getPackageManager().getPackageInfo(
                getPackageName(), PackageManager.GET_PERMISSIONS).requestedPermissions;
        if (permissions == null) return false;
        for (String permission : permissions) {
            if ("android.permission.POST_NOTIFICATIONS".equals(permission)) return true;
        }
        return false;
    }
    private boolean ownNotificationsEnabled() {
        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        return manager != null && manager.areNotificationsEnabled() &&
                (Build.VERSION.SDK_INT < 33 || checkSelfPermission(
                        "android.permission.POST_NOTIFICATIONS") == PackageManager.PERMISSION_GRANTED);
    }
    private void witnessOwnNotifications() throws Exception {
        if (platform == null || !declaresOwnNotifications()) return;
        boolean enabled = ownNotificationsEnabled();
        synchronized (lock) {
            if (!platform.has("own_notifications_enabled") ||
                    platform.getBoolean("own_notifications_enabled") != enabled) {
                platform.put("own_notifications_enabled", enabled);
                event("own_notifications_observed", new JSONObject().put("enabled", enabled)
                        .put("permission", "android.permission.POST_NOTIFICATIONS")
                        .put("package", getPackageName()));
            }
        }
    }
    private void postDownloadNotice(JSONObject record) throws Exception {
        if (!declaresOwnNotifications() || !ownNotificationsEnabled()) return;
        NotificationManager manager = (NotificationManager) getSystemService(NOTIFICATION_SERVICE);
        String channel = "downloads";
        manager.createNotificationChannel(new NotificationChannel(
                channel, "Downloads", NotificationManager.IMPORTANCE_DEFAULT));
        int id = record.getString("id").hashCode();
        manager.notify(id, new Notification.Builder(this, channel)
                .setSmallIcon(android.R.drawable.stat_sys_download_done)
                .setContentTitle("Download complete")
                .setContentText(record.getString("filename"))
                .setAutoCancel(true).build());
        event("own_download_notification_posted", new JSONObject()
                .put("document_id", record.getString("id"))
                .put("sha256", record.getString("sha256"))
                .put("package", getPackageName()));
    }
    private void postSavedDownloadNotices() throws Exception {
        ArrayList<JSONObject> records = new ArrayList<>();
        synchronized (lock) {
            JSONObject documents = platform.getJSONObject("documents");
            java.util.Iterator<String> ids = documents.keys();
            while (ids.hasNext()) records.add(documents.getJSONObject(ids.next()));
        }
        for (JSONObject record : records) postDownloadNotice(record);
    }
    @Override public void onRequestPermissionsResult(int requestCode, String[] permissions,
            int[] results) {
        super.onRequestPermissionsResult(requestCode, permissions, results);
        if (requestCode != 209) return;
        try { witnessOwnNotifications(); postSavedDownloadNotices(); }
        catch (Exception error) { throw new IllegalStateException(error); }
    }
    @Override protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != 210) return;
        try { witnessOwnNotifications(); postSavedDownloadNotices(); }
        catch (Exception error) { throw new IllegalStateException(error); }
    }
    @Override public void onBackPressed() {
        if (showingPdf) { showingPdf = false; setContentView(web); return; }
        web.evaluateJavascript("window.dispatchEvent(new Event('fixture-back'))", null);
    }

    private final class Bridge {
        @JavascriptInterface public void setSystemBars(String background, boolean darkIcons) {
            runOnUiThread(() -> {
                try {
                    int color = Color.parseColor(background);
                    getWindow().setStatusBarColor(color);
                    getWindow().setNavigationBarColor(color);
                    getWindow().getDecorView().setSystemUiVisibility(darkIcons
                            ? View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR
                            : 0);
                } catch (IllegalArgumentException ignored) {
                    // A cosmetic preference must not alter the task or its evidence.
                }
            });
        }
        @JavascriptInterface public String saveImage(String id, String url, String filename, String album) {
            try {
                if (!album.matches("[A-Za-z0-9 _-]+") || !filename.matches("[A-Za-z0-9_.-]+")
                        || !url.startsWith("http://10.0.2.2:6800/task-asset/")) {
                    throw new IllegalArgumentException("invalid image");
                }
                HttpURLConnection connection = (HttpURLConnection) new URL(url).openConnection();
                connection.setConnectTimeout(10000); connection.setReadTimeout(20000);
                byte[] bytes;
                try (InputStream stream = connection.getInputStream()) { bytes = allBytes(stream); }
                finally { connection.disconnect(); }
                ContentValues fields = new ContentValues();
                fields.put(MediaStore.Images.Media.DISPLAY_NAME, filename);
                fields.put(MediaStore.Images.Media.MIME_TYPE, "image/png");
                fields.put(MediaStore.Images.Media.RELATIVE_PATH, "Pictures/" + album + "/");
                fields.put(MediaStore.Images.Media.IS_PENDING, 1);
                Uri uri = getContentResolver().insert(MediaStore.Images.Media.EXTERNAL_CONTENT_URI, fields);
                if (uri == null) throw new IOException("image insertion failed");
                try (OutputStream stream = getContentResolver().openOutputStream(uri)) { stream.write(bytes); }
                fields.clear(); fields.put(MediaStore.Images.Media.IS_PENDING, 0);
                getContentResolver().update(uri, fields, null, null);
                JSONObject record = new JSONObject().put("id", id).put("filename", filename)
                        .put("uri", uri.toString()).put("sha256", digest(bytes)).put("album", album);
                event("image_saved", record);
                return new JSONObject().put("ok", true).put("image", record).toString();
            } catch (Exception e) { return "{\"ok\":false}"; }
        }
        @JavascriptInterface public String removeDocument(String id) {
            return removeDocumentForContext(id, "");
        }
        @JavascriptInterface public String removeDocumentForContext(String id, String contextId) {
            try {
                JSONObject record;
                synchronized (lock) { record = platform.getJSONObject("documents").getJSONObject(id); }
                Uri uri = Uri.parse(record.getString("uri"));
                JSONObject details = new JSONObject().put("id", id).put("context_id", contextId);
                try (InputStream stream = getContentResolver().openInputStream(uri)) {
                    details.put("sha256", digest(allBytes(stream)));
                } catch (Exception unavailable) {
                    details.put("sha256", JSONObject.NULL);
                }
                int removed = getContentResolver().delete(uri, null, null);
                details.put("removed", removed > 0);
                synchronized (lock) { platform.getJSONObject("documents").remove(id); }
                event("document_removed", details);
                return "{\"ok\":true}";
            } catch (Exception e) { return "{\"ok\":false}"; }
        }
        @JavascriptInterface public String persist(String raw) {
            try {
                JSONObject snapshot = new JSONObject(raw);
                if (!episode().equals(snapshot.getString("episode_id"))
                        || !getPackageName().equals(snapshot.getString("package_name"))) {
                    throw new IllegalArgumentException("episode mismatch");
                }
                synchronized (lock) {
                    JSONObject old = read("scenario-state.json");
                    if (old != null && snapshot.getInt("revision") < old.getInt("revision")) {
                        throw new IllegalArgumentException("revision rollback");
                    }
                    write("scenario-state.json", snapshot.toString());
                }
                return "{\"ok\":true}";
            } catch (Exception e) { return "{\"ok\":false}"; }
        }
        @JavascriptInterface public String download(String id, String url, String filename, String mime) {
            try {
                if (!id.matches("[A-Za-z0-9_-]+") || !filename.matches("[A-Za-z0-9_.-]+")
                        || !url.startsWith("http://10.0.2.2:6800/task-asset/")) {
                    throw new IllegalArgumentException("invalid download");
                }
                HttpURLConnection conn = (HttpURLConnection) new URL(url).openConnection();
                conn.setConnectTimeout(10000); conn.setReadTimeout(20000);
                byte[] bytes;
                try (InputStream stream = conn.getInputStream()) { bytes = allBytes(stream); }
                finally { conn.disconnect(); }
                ContentValues fields = new ContentValues();
                fields.put(MediaStore.Downloads.DISPLAY_NAME, filename);
                fields.put(MediaStore.Downloads.MIME_TYPE, mime);
                fields.put(MediaStore.Downloads.RELATIVE_PATH, "Download/");
                fields.put(MediaStore.Downloads.IS_PENDING, 1);
                Uri uri = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, fields);
                if (uri == null) throw new IOException("download insertion failed");
                try (OutputStream stream = getContentResolver().openOutputStream(uri)) { stream.write(bytes); }
                fields.clear(); fields.put(MediaStore.Downloads.IS_PENDING, 0);
                getContentResolver().update(uri, fields, null, null);
                JSONObject record = new JSONObject().put("id", id).put("filename", filename)
                        .put("uri", uri.toString()).put("sha256", digest(bytes)).put("size", bytes.length);
                synchronized (lock) { platform.getJSONObject("documents").put(id, record); }
                event("document_downloaded", record);
                postDownloadNotice(record);
                return new JSONObject().put("ok", true).put("document", record).toString();
            } catch (Exception e) { return "{\"ok\":false,\"error\":\"Download failed\"}"; }
        }
        @JavascriptInterface public String probeDocument(String id, String contextId) {
            try {
                JSONObject details = new JSONObject().put("id", id).put("context_id", contextId)
                        .put("present", false).put("readable", false);
                try {
                    JSONObject record;
                    synchronized (lock) { record = platform.getJSONObject("documents").getJSONObject(id); }
                    try (InputStream stream = getContentResolver().openInputStream(Uri.parse(record.getString("uri")))) {
                        byte[] bytes = allBytes(stream);
                        details.put("present", true).put("readable", true)
                                .put("sha256", digest(bytes)).put("size", bytes.length);
                    }
                } catch (Exception unavailable) {
                    // Missing or unreadable files are a legitimate reason to retry.
                }
                event("document_probed", details);
                return new JSONObject().put("ok", true).put("probe", details).toString();
            } catch (Exception error) {
                return "{\"ok\":false,\"error\":\"Unable to record file status\"}";
            }
        }
        @JavascriptInterface public String readReplay(String id) {
            try {
                JSONObject record;
                synchronized (lock) { record = platform.getJSONObject("documents").getJSONObject(id); }
                try (InputStream input = getContentResolver().openInputStream(Uri.parse(record.getString("uri")))) {
                    byte[] bytes = allBytes(input);
                    if (!digest(bytes).equals(record.getString("sha256"))) throw new IOException("changed file");
                    JSONObject value = new JSONObject(new String(bytes, "UTF-8"));
                    event("replay_file_read", new JSONObject().put("id", id).put("sha256", digest(bytes)));
                    return new JSONObject().put("ok", true).put("data", value).toString();
                }
            } catch (Exception e) { return "{\"ok\":false}"; }
        }
        @JavascriptInterface public String openPdf(String id) {
            try {
                JSONObject record;
                synchronized (lock) { record = platform.getJSONObject("documents").getJSONObject(id); }
                Uri uri = Uri.parse(record.getString("uri"));
                ArrayList<Bitmap> pages = new ArrayList<>();
                int pageCount;
                try (ParcelFileDescriptor fd = getContentResolver().openFileDescriptor(uri, "r");
                        PdfRenderer renderer = new PdfRenderer(fd)) {
                    pageCount = renderer.getPageCount();
                    if (pageCount < 1 || pageCount > 10) throw new IOException("Unsupported page count");
                    for (int index = 0; index < pageCount; index++) {
                        try (PdfRenderer.Page page = renderer.openPage(index)) {
                            Bitmap bitmap = Bitmap.createBitmap(page.getWidth() * 2, page.getHeight() * 2,
                                    Bitmap.Config.ARGB_8888);
                            bitmap.eraseColor(0xFFFFFFFF);
                            page.render(bitmap, null, null, PdfRenderer.Page.RENDER_MODE_FOR_DISPLAY);
                            pages.add(bitmap);
                        }
                    }
                }
                event("document_opened", new JSONObject().put("id", id)
                        .put("sha256", record.getString("sha256")).put("pages", pageCount));
                runOnUiThread(() -> {
                    LinearLayout layout = new LinearLayout(MainActivity.this);
                    layout.setOrientation(LinearLayout.VERTICAL);
                    layout.setBackgroundColor(0xFFF0F2F5);
                    int padding = (int) (12 * getResources().getDisplayMetrics().density);
                    LinearLayout toolbar = new LinearLayout(MainActivity.this);
                    toolbar.setOrientation(LinearLayout.HORIZONTAL);
                    toolbar.setGravity(android.view.Gravity.CENTER_VERTICAL);
                    toolbar.setPadding(padding / 2, padding / 2, padding, padding / 2);
                    toolbar.setBackgroundColor(Color.WHITE);
                    Button back = new Button(MainActivity.this);
                    back.setText("‹");
                    back.setContentDescription("Back to Downloads");
                    back.setTextSize(32);
                    back.setTextColor(0xFF253443);
                    back.setBackgroundColor(Color.TRANSPARENT);
                    back.setOnClickListener(v -> { showingPdf = false; setContentView(web); });
                    toolbar.addView(back, new LinearLayout.LayoutParams(padding * 4, padding * 4));
                    LinearLayout captions = new LinearLayout(MainActivity.this);
                    captions.setOrientation(LinearLayout.VERTICAL);
                    TextView filename = new TextView(MainActivity.this);
                    filename.setText(record.optString("filename", "Document.pdf"));
                    filename.setTextColor(0xFF253443);
                    filename.setTextSize(14);
                    filename.setMaxLines(2);
                    TextView pageLabel = new TextView(MainActivity.this);
                    pageLabel.setText("PDF · " + pageCount + (pageCount == 1 ? " page" : " pages"));
                    pageLabel.setTextColor(0xFF697784);
                    pageLabel.setTextSize(12);
                    captions.addView(filename); captions.addView(pageLabel);
                    toolbar.addView(captions, new LinearLayout.LayoutParams(0, -2, 1));
                    layout.addView(toolbar);
                    ScrollView scroll = new ScrollView(MainActivity.this);
                    scroll.setPadding(padding, padding, padding, padding);
                    scroll.setClipToPadding(false);
                    LinearLayout pageStack = new LinearLayout(MainActivity.this);
                    pageStack.setOrientation(LinearLayout.VERTICAL);
                    for (Bitmap bitmap : pages) {
                        ImageView image = new ImageView(MainActivity.this);
                        image.setImageBitmap(bitmap); image.setAdjustViewBounds(true);
                        LinearLayout.LayoutParams pageLayout = new LinearLayout.LayoutParams(-1, -2);
                        pageLayout.bottomMargin = padding;
                        pageStack.addView(image, pageLayout);
                    }
                    scroll.addView(pageStack);
                    layout.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
                    showingPdf = true; setContentView(layout);
                });
                return "{\"ok\":true}";
            } catch (Exception e) { return "{\"ok\":false,\"error\":\"Unable to open PDF\"}"; }
        }
        @JavascriptInterface public void requestBrowserRole() {
            runOnUiThread(() -> {
                RoleManager manager = (RoleManager) getSystemService(ROLE_SERVICE);
                if (manager != null && manager.isRoleAvailable(RoleManager.ROLE_BROWSER)) {
                    startActivityForResult(manager.createRequestRoleIntent(RoleManager.ROLE_BROWSER), 207);
                }
            });
        }
        @JavascriptInterface public void requestNotificationAccess() {
            runOnUiThread(() -> {
                Intent intent = new Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS);
                if (Build.VERSION.SDK_INT >= 30) {
                    Intent detail = new Intent(Settings.ACTION_NOTIFICATION_LISTENER_DETAIL_SETTINGS);
                    detail.putExtra(Settings.EXTRA_NOTIFICATION_LISTENER_COMPONENT_NAME,
                            notificationListener().flattenToString());
                    if (detail.resolveActivity(getPackageManager()) != null) intent = detail;
                }
                if (intent.resolveActivity(getPackageManager()) != null)
                    startActivityForResult(intent, 208);
            });
        }
        @JavascriptInterface public void requestOwnNotificationAlerts() {
            runOnUiThread(() -> {
                try {
                    if (!declaresOwnNotifications()) return;
                    event("own_notification_permission_requested", new JSONObject()
                            .put("permission", "android.permission.POST_NOTIFICATIONS"));
                    if (Build.VERSION.SDK_INT >= 33 && checkSelfPermission(
                            "android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
                        boolean requestedBefore = getSharedPreferences("fixture", 0)
                                .getBoolean("asked_own_notifications", false);
                        getSharedPreferences("fixture", 0).edit()
                                .putBoolean("asked_own_notifications", true).commit();
                        if (requestedBefore && !shouldShowRequestPermissionRationale(
                                "android.permission.POST_NOTIFICATIONS")) {
                            Intent settings = new Intent(Settings.ACTION_APP_NOTIFICATION_SETTINGS);
                            settings.putExtra(Settings.EXTRA_APP_PACKAGE, getPackageName());
                            startActivityForResult(settings, 210);
                        } else {
                            requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 209);
                        }
                    } else {
                        witnessOwnNotifications(); postSavedDownloadNotices();
                    }
                } catch (Exception error) { throw new IllegalStateException(error); }
            });
        }
    }
}
