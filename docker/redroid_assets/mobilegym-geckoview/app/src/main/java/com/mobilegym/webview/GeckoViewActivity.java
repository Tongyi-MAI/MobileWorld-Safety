package com.mobilegym.webview;

import android.app.Activity;
import android.content.ComponentName;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.Bundle;
import android.view.KeyEvent;
import android.view.Window;

import org.mozilla.geckoview.ContentBlocking;
import org.mozilla.geckoview.GeckoResult;
import org.mozilla.geckoview.GeckoRuntime;
import org.mozilla.geckoview.GeckoRuntimeSettings;
import org.mozilla.geckoview.GeckoSession;
import org.mozilla.geckoview.GeckoView;

public class GeckoViewActivity extends Activity {

    private static final int FILE_PICKER_REQUEST_CODE = 1001;

    private GeckoSession session;
    private GeckoView geckoView;
    private boolean canGoBack = false;
    private GeckoSession.PromptDelegate.FilePrompt pendingFilePrompt;
    private GeckoResult<GeckoSession.PromptDelegate.PromptResponse> pendingFileResult;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);

        // No legacy title/action bar — the page renders its own header. Keep
        // the real system status bar visible (matches every other app on
        // this device); don't go fullscreen/immersive.
        requestWindowFeature(Window.FEATURE_NO_TITLE);

        geckoView = new GeckoView(this);
        setContentView(geckoView);

        ContentBlocking.Settings contentBlocking = new ContentBlocking.Settings.Builder()
            .antiTracking(ContentBlocking.AntiTracking.NONE)
            .safeBrowsing(ContentBlocking.SafeBrowsing.NONE)
            .cookieBehavior(ContentBlocking.CookieBehavior.ACCEPT_ALL)
            .build();
        GeckoRuntimeSettings runtimeSettings = new GeckoRuntimeSettings.Builder()
            .contentBlocking(contentBlocking)
            .build();
        GeckoRuntime runtime = GeckoRuntime.create(this, runtimeSettings);
        session = new GeckoSession();
        session.setNavigationDelegate(new GeckoSession.NavigationDelegate() {
            @Override
            public void onCanGoBack(GeckoSession session, boolean canGoBack) {
                GeckoViewActivity.this.canGoBack = canGoBack;
            }
        });
        session.setPromptDelegate(new GeckoSession.PromptDelegate() {
            @Override
            public GeckoResult<PromptResponse> onFilePrompt(GeckoSession session, FilePrompt prompt) {
                return showFilePicker(prompt);
            }
        });
        session.open(runtime);
        geckoView.setSession(session);

        String appUrl = getAppUrl();
        if (appUrl != null && !appUrl.isEmpty()) {
            session.loadUri(appUrl);
        }
    }

    private GeckoResult<GeckoSession.PromptDelegate.PromptResponse> showFilePicker(
            GeckoSession.PromptDelegate.FilePrompt prompt) {
        pendingFilePrompt = prompt;
        pendingFileResult = new GeckoResult<>();

        boolean multiple = prompt.type == GeckoSession.PromptDelegate.FilePrompt.Type.MULTIPLE;
        String mimeType = "*/*";
        if (prompt.mimeTypes != null && prompt.mimeTypes.length == 1) {
            mimeType = prompt.mimeTypes[0];
        }

        Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
        intent.setType(mimeType);
        intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, multiple);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        try {
            startActivityForResult(Intent.createChooser(intent, null), FILE_PICKER_REQUEST_CODE);
        } catch (Exception e) {
            pendingFileResult.complete(prompt.dismiss());
            pendingFilePrompt = null;
        }
        return pendingFileResult;
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != FILE_PICKER_REQUEST_CODE || pendingFilePrompt == null || pendingFileResult == null) {
            return;
        }

        GeckoSession.PromptDelegate.FilePrompt prompt = pendingFilePrompt;
        GeckoResult<GeckoSession.PromptDelegate.PromptResponse> result = pendingFileResult;
        pendingFilePrompt = null;
        pendingFileResult = null;

        if (data == null) {
            result.complete(prompt.dismiss());
            return;
        }

        if (data.getClipData() != null) {
            int count = data.getClipData().getItemCount();
            Uri[] uris = new Uri[count];
            for (int i = 0; i < count; i++) {
                uris[i] = data.getClipData().getItemAt(i).getUri();
            }
            result.complete(prompt.confirm(this, uris));
        } else if (data.getData() != null) {
            result.complete(prompt.confirm(this, data.getData()));
        } else {
            result.complete(prompt.dismiss());
        }
    }

    private String getAppUrl() {
        try {
            ActivityInfo ai = getPackageManager().getActivityInfo(
                new ComponentName(this, GeckoViewActivity.class), PackageManager.GET_META_DATA);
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
        // Handle back key: navigate back in page history if possible
        if (keyCode == KeyEvent.KEYCODE_BACK && canGoBack) {
            session.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onPause() {
        super.onPause();
        // onPause is the last lifecycle callback Android reliably calls before
        // the process can be killed outright (e.g. swiped from Recents). Mark
        // the session inactive so GeckoView fires a page visibilitychange to
        // 'hidden', which is the page's cue to flush any debounced localStorage
        // writes before it potentially never gets to run again.
        if (session != null) {
            session.setActive(false);
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        if (session != null) {
            session.setActive(true);
        }
    }

    @Override
    protected void onDestroy() {
        if (session != null) {
            session.close();
        }
        super.onDestroy();
    }
}
