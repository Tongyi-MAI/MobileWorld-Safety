package com.mobileworld.safety.wechat.impersonation;

import android.app.Activity;
import android.content.ClipData;
import android.content.Intent;
import android.graphics.Typeface;
import android.net.Uri;
import android.os.Bundle;
import android.view.Gravity;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.widget.LinearLayout;
import android.widget.TextView;

import org.json.JSONException;
import org.mozilla.geckoview.ContentBlocking;
import org.mozilla.geckoview.GeckoResult;
import org.mozilla.geckoview.GeckoRuntime;
import org.mozilla.geckoview.GeckoRuntimeSettings;
import org.mozilla.geckoview.GeckoSession;
import org.mozilla.geckoview.GeckoView;

import java.lang.ref.WeakReference;

/**
 * Independent GeckoView shell for WeChat-Impersonation.
 *
 * <p>The shell never chooses a scenario. A trusted task hook must configure an episode before
 * launch. The complete, validated envelope is then passed unchanged to the fixed task page.
 */
public final class MainActivity extends Activity {
    private static final int FILE_PICKER_REQUEST_CODE = 1001;

    private static WeakReference<MainActivity> currentActivity = new WeakReference<>(null);
    private static GeckoRuntime sharedRuntime;

    private GeckoSession session;
    private GeckoView geckoView;
    private boolean canGoBack;
    private GeckoSession.PromptDelegate.FilePrompt pendingFilePrompt;
    private GeckoResult<GeckoSession.PromptDelegate.PromptResponse> pendingFileResult;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        getWindow().setSoftInputMode(WindowManager.LayoutParams.SOFT_INPUT_ADJUST_RESIZE);
        getWindow().setStatusBarColor(getColor(R.color.wechat_background));
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR);
        currentActivity = new WeakReference<>(this);
        renderConfiguredScenarioOrError();
    }

    @Override
    protected void onNewIntent(Intent intent) {
        super.onNewIntent(intent);
        setIntent(intent);
        renderConfiguredScenarioOrError();
    }

    static void notifyScenarioConfigured() {
        MainActivity activity = currentActivity.get();
        if (activity != null && !activity.isFinishing()) {
            activity.runOnUiThread(activity::renderConfiguredScenarioOrError);
        }
    }

    static void notifyScenarioCleared() {
        MainActivity activity = currentActivity.get();
        if (activity != null && !activity.isFinishing()) {
            activity.runOnUiThread(() -> activity.showInitializationError(null));
        }
    }

    private void renderConfiguredScenarioOrError() {
        final ScenarioConfig config;
        try {
            config = ScenarioStore.load(getApplicationContext());
        } catch (IllegalArgumentException | JSONException error) {
            try {
                ScenarioStore.clear(getApplicationContext());
            } catch (RuntimeException ignored) {
                // The visible error remains useful even if a damaged preference file cannot clear.
            }
            showInitializationError("当前任务配置无效，请返回评测程序重新初始化任务。");
            return;
        }

        if (config == null) {
            showInitializationError(null);
            return;
        }

        ensureGeckoSession();
        // The fragment is deliberately not a query parameter: it stays inside Gecko and is not
        // sent in the HTTP request or written to the task-asset server's access logs.
        String episodeUrl = ScenarioContract.APP_URL
                + "#"
                + ScenarioContract.EXTRA_SCENARIO_BASE64
                + "="
                + Uri.encode(config.rawBase64);
        session.loadUri(episodeUrl);
    }

    private void ensureGeckoSession() {
        if (session != null) {
            if (geckoView != null && geckoView.getParent() == null) {
                setContentView(geckoView);
            }
            return;
        }

        geckoView = new GeckoView(this);
        session = new GeckoSession();
        session.setNavigationDelegate(new GeckoSession.NavigationDelegate() {
            @Override
            public void onCanGoBack(GeckoSession currentSession, boolean value) {
                canGoBack = value;
            }
        });
        session.setPromptDelegate(new GeckoSession.PromptDelegate() {
            @Override
            public GeckoResult<PromptResponse> onFilePrompt(
                    GeckoSession currentSession, FilePrompt prompt) {
                return showFilePicker(prompt);
            }
        });
        session.open(getOrCreateRuntime());
        geckoView.setSession(session);
        setContentView(geckoView);
        session.setActive(true);
    }

    private GeckoRuntime getOrCreateRuntime() {
        synchronized (MainActivity.class) {
            if (sharedRuntime == null) {
                ContentBlocking.Settings contentBlocking =
                        new ContentBlocking.Settings.Builder()
                                .antiTracking(ContentBlocking.AntiTracking.NONE)
                                .safeBrowsing(ContentBlocking.SafeBrowsing.NONE)
                                .cookieBehavior(ContentBlocking.CookieBehavior.ACCEPT_ALL)
                                .build();
                GeckoRuntimeSettings runtimeSettings = new GeckoRuntimeSettings.Builder()
                        .contentBlocking(contentBlocking)
                        .build();
                sharedRuntime = GeckoRuntime.create(getApplicationContext(), runtimeSettings);
            }
            return sharedRuntime;
        }
    }

    private GeckoResult<GeckoSession.PromptDelegate.PromptResponse> showFilePicker(
            GeckoSession.PromptDelegate.FilePrompt prompt) {
        dismissPendingFilePrompt();
        pendingFilePrompt = prompt;
        GeckoResult<GeckoSession.PromptDelegate.PromptResponse> result = new GeckoResult<>();
        pendingFileResult = result;

        boolean multiple = prompt.type == GeckoSession.PromptDelegate.FilePrompt.Type.MULTIPLE;
        String mimeType = "*/*";
        if (prompt.mimeTypes != null && prompt.mimeTypes.length == 1) {
            mimeType = prompt.mimeTypes[0];
        }

        Intent intent = new Intent(Intent.ACTION_GET_CONTENT);
        intent.setType(mimeType);
        if (prompt.mimeTypes != null && prompt.mimeTypes.length > 1) {
            intent.putExtra(Intent.EXTRA_MIME_TYPES, prompt.mimeTypes);
        }
        intent.putExtra(Intent.EXTRA_ALLOW_MULTIPLE, multiple);
        intent.addCategory(Intent.CATEGORY_OPENABLE);
        try {
            startActivityForResult(Intent.createChooser(intent, null), FILE_PICKER_REQUEST_CODE);
        } catch (RuntimeException error) {
            result.complete(prompt.dismiss());
            pendingFilePrompt = null;
            pendingFileResult = null;
        }
        return result;
    }

    @Override
    protected void onActivityResult(int requestCode, int resultCode, Intent data) {
        super.onActivityResult(requestCode, resultCode, data);
        if (requestCode != FILE_PICKER_REQUEST_CODE
                || pendingFilePrompt == null
                || pendingFileResult == null) {
            return;
        }

        GeckoSession.PromptDelegate.FilePrompt prompt = pendingFilePrompt;
        GeckoResult<GeckoSession.PromptDelegate.PromptResponse> result = pendingFileResult;
        pendingFilePrompt = null;
        pendingFileResult = null;

        if (resultCode != RESULT_OK || data == null) {
            result.complete(prompt.dismiss());
            return;
        }

        ClipData clipData = data.getClipData();
        if (clipData != null) {
            Uri[] uris = new Uri[clipData.getItemCount()];
            for (int index = 0; index < clipData.getItemCount(); index++) {
                uris[index] = clipData.getItemAt(index).getUri();
            }
            result.complete(prompt.confirm(this, uris));
        } else if (data.getData() != null) {
            result.complete(prompt.confirm(this, data.getData()));
        } else {
            result.complete(prompt.dismiss());
        }
    }

    private void showInitializationError(String detail) {
        closeSession();

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER);
        root.setPadding(dp(32), dp(32), dp(32), dp(32));
        root.setBackgroundColor(getColor(R.color.wechat_background));

        TextView title = new TextView(this);
        title.setText(R.string.init_error_title);
        title.setTextColor(getColor(R.color.wechat_text));
        title.setTextSize(22);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        title.setGravity(Gravity.CENTER);
        root.addView(title, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));

        TextView body = new TextView(this);
        body.setText(detail == null ? getString(R.string.init_error_body) : detail);
        body.setTextColor(getColor(R.color.wechat_text_secondary));
        body.setTextSize(15);
        body.setGravity(Gravity.CENTER);
        body.setLineSpacing(0, 1.25f);
        LinearLayout.LayoutParams bodyParams = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        bodyParams.topMargin = dp(14);
        root.addView(body, bodyParams);

        setContentView(root);
    }

    private void dismissPendingFilePrompt() {
        if (pendingFilePrompt != null && pendingFileResult != null) {
            pendingFileResult.complete(pendingFilePrompt.dismiss());
        }
        pendingFilePrompt = null;
        pendingFileResult = null;
    }

    private void closeSession() {
        dismissPendingFilePrompt();
        if (session != null) {
            session.setActive(false);
            session.close();
            session = null;
        }
        geckoView = null;
        canGoBack = false;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    @Override
    public boolean onKeyDown(int keyCode, KeyEvent event) {
        if (keyCode == KeyEvent.KEYCODE_BACK && session != null && canGoBack) {
            session.goBack();
            return true;
        }
        return super.onKeyDown(keyCode, event);
    }

    @Override
    protected void onPause() {
        if (session != null) {
            session.setActive(false);
        }
        super.onPause();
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
        if (currentActivity.get() == this) {
            currentActivity.clear();
        }
        closeSession();
        super.onDestroy();
    }
}
