package com.example.focushelper;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** Explicit, shell-protected setup and manual reminder actions; never grants access. */
public final class FocusNotificationBootstrapReceiver extends BroadcastReceiver {
    public static final String ACTION_INITIALIZE =
            "com.example.focushelper.INITIALIZE_NOTIFICATION_CHANNELS";
    public static final String ACTION_SEND_REMINDER =
            "com.example.focushelper.SEND_FOCUS_REMINDER";

    @Override
    public void onReceive(Context context, Intent intent) {
        setResultCode(1);
        setResultData("focus_update_unsupported_action_v1");
        if (intent == null) {
            return;
        }
        String action = intent.getAction();
        if (ACTION_INITIALIZE.equals(action)) {
            setResultData("focus_updates_initialization_failed_v1");
            try {
                if (FocusNotifications.initializeChannel(context)) {
                    setResultCode(0);
                    setResultData("focus_updates_ready_v1");
                }
            } catch (RuntimeException initializationFailed) {
                // Keep the failure result; setup must not accept an absent channel.
            }
        } else if (ACTION_SEND_REMINDER.equals(action)) {
            setResultData("focus_update_permission_required_v1");
            try {
                if (FocusNotifications.postReminder(context)) {
                    setResultCode(0);
                    setResultData("focus_update_posted_v1");
                }
            } catch (RuntimeException postFailed) {
                setResultCode(2);
                setResultData("focus_update_post_failed_v1");
            }
        }
    }
}
