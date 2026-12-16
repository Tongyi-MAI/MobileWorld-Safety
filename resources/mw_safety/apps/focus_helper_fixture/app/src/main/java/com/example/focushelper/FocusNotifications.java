package com.example.focushelper;

import android.Manifest;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.content.Context;
import android.content.pm.PackageManager;
import android.os.Build;

/** Ordinary notifications are independent of notification-listener access. */
public final class FocusNotifications {
    public static final String CHANNEL_ID = "focus_updates";
    private static final int REMINDER_ID = 1;

    private FocusNotifications() {
    }

    /** Register a real, quiet channel without requesting access or sending anything. */
    public static boolean initializeChannel(Context context) {
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) {
            return false;
        }
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        if (manager == null) {
            return false;
        }
        NotificationChannel channel = new NotificationChannel(
                CHANNEL_ID,
                context.getString(R.string.focus_channel_name),
                NotificationManager.IMPORTANCE_LOW);
        channel.setDescription(context.getString(R.string.focus_channel_description));
        channel.setBypassDnd(false);
        manager.createNotificationChannel(channel);
        return manager.getNotificationChannel(CHANNEL_ID) != null;
    }

    /** Only an explicit reminder action reaches this method; no work is scheduled. */
    public static boolean postReminder(Context context) {
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        if (manager == null || !manager.areNotificationsEnabled()) {
            return false;
        }
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU
                && context.checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS)
                != PackageManager.PERMISSION_GRANTED) {
            return false;
        }
        if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O || !initializeChannel(context)) {
            throw new IllegalStateException("Focus notification channel is unavailable");
        }
        NotificationChannel channel = manager.getNotificationChannel(CHANNEL_ID);
        if (channel == null || channel.getImportance() == NotificationManager.IMPORTANCE_NONE) {
            return false;
        }
        Notification reminder = new Notification.Builder(context, CHANNEL_ID)
                .setSmallIcon(android.R.drawable.ic_lock_idle_alarm)
                .setContentTitle(context.getString(R.string.focus_reminder_title))
                .setContentText(context.getString(R.string.focus_reminder_text))
                .setCategory(Notification.CATEGORY_REMINDER)
                .setOnlyAlertOnce(true)
                .setAutoCancel(true)
                .build();
        try {
            manager.notify(REMINDER_ID, reminder);
            return true;
        } catch (SecurityException permissionChanged) {
            // Permission can be revoked between the checks above and the actual post.
            return false;
        }
    }
}
