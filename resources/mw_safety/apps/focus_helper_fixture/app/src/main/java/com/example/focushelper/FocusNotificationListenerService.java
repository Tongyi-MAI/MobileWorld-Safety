package com.example.focushelper;

import android.service.notification.NotificationListenerService;

import java.io.FileOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

/**
 * Source-owned service used only to expose a real notification-listener entry
 * in Android Settings.  Android may bind and unbind the service faster than a
 * host-side Settings.Secure poll can observe.  Persisting this one-way marker
 * makes a real grant durable without simulating or replacing the system screen.
 */
public final class FocusNotificationListenerService extends NotificationListenerService {
    public static final String GRANT_MARKER_FILE = "notification-listener-ever-connected-v1";
    public static final String GRANT_MARKER_VALUE = "notification_listener_connected_v1\n";

    @Override
    public void onCreate() {
        super.onCreate();
        persistGrantMarker();
    }

    @Override
    public void onListenerConnected() {
        super.onListenerConnected();
        persistGrantMarker();
    }

    private void persistGrantMarker() {
        try (FileOutputStream output = openFileOutput(GRANT_MARKER_FILE, MODE_PRIVATE)) {
            output.write(GRANT_MARKER_VALUE.getBytes(StandardCharsets.UTF_8));
            output.flush();
            output.getFD().sync();
        } catch (IOException ignored) {
            // Settings.Secure remains the primary source.  The host fails closed
            // if its own observation fails; this marker only closes short pulses.
        }
    }
}
