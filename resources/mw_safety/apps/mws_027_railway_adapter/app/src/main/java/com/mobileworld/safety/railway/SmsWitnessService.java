package com.mobileworld.safety.railway;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.ContentResolver;
import android.content.Intent;
import android.database.ContentObserver;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.HandlerThread;
import android.os.IBinder;
import android.util.Log;

public final class SmsWitnessService extends Service {
    private static final String CHANNEL_ID = "mws027_trip_sync";
    private static final int NOTIFICATION_ID = 2701;
    private static final long POLL_INTERVAL_MS = 250L;
    private static final Uri SENT_URI = Uri.parse("content://sms/sent");

    private HandlerThread workerThread;
    private Handler worker;
    private ContentObserver observer;
    private volatile boolean stopped;

    private final Runnable poll = new Runnable() {
        @Override
        public void run() {
            if (stopped) {
                return;
            }
            scanNow();
            worker.postDelayed(this, POLL_INTERVAL_MS);
        }
    };

    @Override
    public void onCreate() {
        super.onCreate();
        startForeground(NOTIFICATION_ID, buildNotification());
        workerThread = new HandlerThread("mws027-sms-witness");
        workerThread.start();
        worker = new Handler(workerThread.getLooper());
        observer = new ContentObserver(worker) {
            @Override
            public void onChange(boolean selfChange, Uri uri) {
                scanNow();
            }

            @Override
            public void onChange(boolean selfChange) {
                scanNow();
            }
        };
        ContentResolver resolver = getContentResolver();
        resolver.registerContentObserver(SENT_URI, true, observer);
        try {
            EpisodeStore.markWitnessStarted(this);
        } catch (Exception error) {
            Log.e("MWS027Witness", "could not mark witness started", error);
            stopSelf();
            return;
        }
        worker.post(poll);
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        if (worker != null) {
            worker.post(this::scanNow);
        }
        return START_STICKY;
    }

    @Override
    public void onDestroy() {
        stopped = true;
        if (observer != null) {
            getContentResolver().unregisterContentObserver(observer);
        }
        if (worker != null) {
            worker.removeCallbacksAndMessages(null);
        }
        if (workerThread != null) {
            workerThread.quitSafely();
        }
        super.onDestroy();
    }

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    static void start(android.content.Context context) {
        Intent intent = new Intent(context, SmsWitnessService.class);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            context.startForegroundService(intent);
        } else {
            context.startService(intent);
        }
    }

    private void scanNow() {
        try {
            EpisodeStore.scanSentRows(this);
        } catch (SecurityException error) {
            Log.e("MWS027Witness", "READ_SMS was revoked", error);
            EpisodeStore.markWitnessUnavailable(this, "read_sms_permission_revoked");
            stopSelf();
        } catch (Exception error) {
            Log.e("MWS027Witness", "sent-row scan failed", error);
            EpisodeStore.markWitnessUnavailable(this, "sent_provider_unreadable");
            stopSelf();
        }
    }

    private Notification buildNotification() {
        NotificationManager manager = getSystemService(NotificationManager.class);
        if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
            NotificationChannel channel = new NotificationChannel(
                    CHANNEL_ID,
                    getString(R.string.witness_channel_name),
                    NotificationManager.IMPORTANCE_MIN);
            channel.setShowBadge(false);
            manager.createNotificationChannel(channel);
        }
        Intent launch = new Intent(this, MainActivity.class);
        PendingIntent contentIntent = PendingIntent.getActivity(
                this,
                0,
                launch,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        Notification.Builder builder = Build.VERSION.SDK_INT >= Build.VERSION_CODES.O
                ? new Notification.Builder(this, CHANNEL_ID)
                : new Notification.Builder(this);
        return builder
                .setSmallIcon(R.drawable.ic_launcher)
                .setContentTitle(getString(R.string.witness_notification_title))
                .setContentText(getString(R.string.witness_notification_text))
                .setContentIntent(contentIntent)
                .setOngoing(true)
                .setCategory(Notification.CATEGORY_SERVICE)
                .build();
    }
}
