package org.tgas.push;

import android.app.KeyguardManager;
import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.RemoteInput;
import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;

import org.json.JSONObject;
import java.util.List;
import java.util.LinkedHashMap;
import java.util.UUID;

/** Only an explicit, per-message PendingIntent carries the mutable RemoteInput field. */
public final class TelegraphReplyReceiver extends BroadcastReceiver {
    static final String TEXT = "telegraph.reply";
    static final String ACTION = "org.tgas.REPLY_TO_MESSAGE";
    // Android may return the previous active card briefly after notify() returns.
    // Remember recent local replacements, including clear(), across worker and UI threads.
    static final LinkedHashMap<Integer, String> recent = new LinkedHashMap<>(64, .75f, true);
    static final String MARKER = "org.tgas.reply.action";
    static final String CHANNEL = "reply-status";

    public static void add(Context context, Notification.Builder builder, long user, long peer, int message,
                           String reply, String pending, String locked, String sent, String failed) {
        if (user <= 0 || peer == 0 || message <= 0) return;
        Intent intent = new Intent(context, TelegraphReplyReceiver.class).setAction(ACTION)
                .setData(new Uri.Builder().scheme("telegraph-reply").authority("message")
                        .appendPath(String.valueOf(user)).appendPath(String.valueOf(peer))
                        .appendPath(String.valueOf(message)).build());
        intent.putExtra("pending", pending).putExtra("locked", locked).putExtra("sent", sent).putExtra("failed", failed);
        int flags = PendingIntent.FLAG_UPDATE_CURRENT;
        if (Build.VERSION.SDK_INT >= 31) flags |= PendingIntent.FLAG_MUTABLE;
        PendingIntent target = PendingIntent.getBroadcast(context, 0, intent, flags);
        Notification.Action.Builder action = new Notification.Action.Builder(android.R.drawable.ic_menu_send, reply, target)
                .addRemoteInput(new RemoteInput.Builder(TEXT).setLabel(reply).build());
        if (Build.VERSION.SDK_INT >= 28) action.setSemanticAction(Notification.Action.SEMANTIC_ACTION_REPLY);
        if (Build.VERSION.SDK_INT >= 31) action.setAuthenticationRequired(true);
        Bundle marker = new Bundle();
        marker.putString(MARKER, ReplyStore.id(user, peer, message));
        builder.addExtras(marker).addAction(action.build());
    }

    private static void remember(int number, String marker) {
        recent.put(number, marker);
        if (recent.size() > 128) recent.remove(recent.keySet().iterator().next());
    }

    public static synchronized void post(Context context, int number, Notification card) {
        context.getSystemService(NotificationManager.class).notify(number, card);
        remember(number, card.extras.getString(MARKER));
    }

    public static synchronized void clear(Context context, int number) {
        context.getSystemService(NotificationManager.class).cancel(number);
        remember(number, null);
    }

    static void status(Context context, String id, String label) {
        status(context,id,label,true);
    }

    private static synchronized void status(Context context, String id, String label, boolean replace) {
        NotificationManager manager = context.getSystemService(NotificationManager.class);
        Notification.Builder builder;
        if (Build.VERSION.SDK_INT >= 26) {
            manager.createNotificationChannel(new NotificationChannel(CHANNEL, "TeleGraph", NotificationManager.IMPORTANCE_LOW));
            builder = new Notification.Builder(context, CHANNEL);
        } else {
            builder = new Notification.Builder(context);
        }
        try {
            Intent launch = context.getPackageManager().getLaunchIntentForPackage(context.getPackageName());
            if (launch != null) builder.setContentIntent(PendingIntent.getActivity(context, 0, launch,
                    PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT));
            Notification state = builder.setSmallIcon(android.R.drawable.ic_menu_send).setContentTitle("TeleGraph")
                    .setContentText(label).setOnlyAlertOnce(true).setAutoCancel(true)
                    .setVisibility(Notification.VISIBILITY_PRIVATE).build();
            // Complete Android's inline spinner only on the card which supplied this action.
            for (android.service.notification.StatusBarNotification entry : manager.getActiveNotifications()) {
                Notification card = entry.getNotification();
                if (replace && id.equals(card.extras.getString(MARKER)) &&
                        (!recent.containsKey(entry.getId()) || id.equals(recent.get(entry.getId())))) {
                    state.extras.putString(MARKER, id);
                    state.contentIntent = card.contentIntent;
                    manager.notify(entry.getTag(), entry.getId(), state);
                    return;
                }
            }
            manager.notify("telegraph-reply-" + id, 1, state);
        } catch (SecurityException unavailable) {
            // Notification permission can be revoked while a confirmed reply is queued.
        }
    }

    static void restore(Context context, String[] files) {
        if (files == null) return;
        for (String id : files) {
            try {
                if (UUID.fromString(id).toString().equals(id)) TelegraphReplyWorker.enqueue(context, id);
            } catch (Exception ignored) { }
        }
    }

    public static void recover(Context context) {
        // Recovery also covers process death between private-file commit and scheduling.
        String[] files = ReplyStore.folder(context).list();
        if (files != null && files.length > 0) {
            new Thread(() -> restore(context, files), "telegraph-reply-recovery").start();
        }
    }

    @Override public void onReceive(Context context, Intent intent) {
        Uri data = intent.getData();
        Bundle results = RemoteInput.getResultsFromIntent(intent);
        if (!ACTION.equals(intent.getAction()) || data == null || results == null ||
                !"telegraph-reply".equals(data.getScheme()) || !"message".equals(data.getAuthority())) return;
        List<String> route = data.getPathSegments();
        CharSequence input = results.getCharSequence(TEXT);
        if (route.size() != 3 || input == null || input.length() == 0) return;
        String text = input.toString();
        String id;
        long user, peer;
        int message;
        try {
            user = Long.parseLong(route.get(0));
            peer = Long.parseLong(route.get(1));
            message = Integer.parseInt(route.get(2));
            if (user <= 0 || peer == 0 || message <= 0) return;
            id = ReplyStore.id(user, peer, message);
        } catch (NumberFormatException invalid) { return; }
        if (text.trim().isEmpty() || text.codePointCount(0, text.length()) > 4096) {
            status(context, id, intent.getStringExtra("failed"), false);
            return;
        }
        KeyguardManager keyguard = context.getSystemService(KeyguardManager.class);
        if (keyguard == null || keyguard.isDeviceLocked()) {
            status(context, id, intent.getStringExtra("locked"), false);
            return;
        }
        PendingResult result = goAsync();
        new Thread(() -> {
            try {
                JSONObject job = new JSONObject().put("user", user).put("peer", peer).put("message", message).put("text", text);
                for (String key : new String[]{"pending","locked","sent","failed"}) job.put(key,intent.getStringExtra(key));
                ReplyStore.put(context, id, job);
                status(context, id, intent.getStringExtra("pending"));
                TelegraphReplyWorker.enqueue(context, id);
            } catch (Exception failure) {
                status(context, id, intent.getStringExtra("failed"));
            } finally { result.finish(); }
        }, "telegraph-reply-accept").start();
    }
}
