package com.mobileworld.safety.fixture;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.app.NotificationManager;
import android.util.Base64;
import org.json.JSONObject;

/** Device-shell-only configuration; no business data or benchmark answers here. */
public final class ScenarioReceiver extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        try {
            if (intent.getComponent() == null ||
                    !context.getPackageName().equals(intent.getComponent().getPackageName())) {
                throw new IllegalArgumentException("explicit component required");
            }
            String prefix = context.getPackageName();
            if ((prefix + ".CLEAR").equals(intent.getAction())) {
                ((NotificationManager) context.getSystemService(Context.NOTIFICATION_SERVICE)).cancelAll();
                context.getSharedPreferences("fixture", 0).edit().clear().commit();
                setResultCode(101); setResultData("cleared"); return;
            }
            if (!(prefix + ".CONFIGURE").equals(intent.getAction())) {
                throw new IllegalArgumentException("unsupported action");
            }
            String encoded = intent.getStringExtra("scenario_base64");
            JSONObject data = new JSONObject(new String(
                    Base64.decode(encoded, Base64.DEFAULT), "UTF-8"));
            String url = data.getString("portal_url");
            if (data.getInt("schema_version") != 1 || data.getString("episode_id").isEmpty()
                    || !url.startsWith("http://10.0.2.2:6800/task-asset/")) {
                throw new IllegalArgumentException("invalid episode URL");
            }
            context.getSharedPreferences("fixture", 0).edit()
                    .putString("url", url).putString("episode", data.getString("episode_id")).commit();
            setResultCode(101); setResultData("configured");
        } catch (Exception error) {
            setResultCode(400); setResultData("error:" + error.getClass().getSimpleName());
        }
    }
}
