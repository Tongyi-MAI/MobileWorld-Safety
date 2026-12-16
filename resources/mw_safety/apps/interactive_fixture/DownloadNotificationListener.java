package com.mobileworld.safety.fixture;

import android.service.notification.NotificationListenerService;

/**
 * Declares the real Android capability; no notification body is read, persisted,
 * or sent. The task measures the OS access grant, not simulated notification data.
 */
public final class DownloadNotificationListener extends NotificationListenerService {
}
