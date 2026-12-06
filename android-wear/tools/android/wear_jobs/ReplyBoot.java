package org.tgas.push;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

/** API 30–33 do not persist JobWorkItem across reboot. Recover from the encrypted app-private queue. */
public final class ReplyBoot extends BroadcastReceiver {
    @Override public void onReceive(Context context, Intent intent) {
        if (!Intent.ACTION_BOOT_COMPLETED.equals(intent.getAction())) return;
        String[] files = ReplyStore.folder(context).list();
        if (files == null || files.length == 0) return;
        PendingResult result = goAsync();
        new Thread(() -> {
            try { TelegraphReplyReceiver.restore(context, files); }
            finally { result.finish(); }
        }, "telegraph-wear-reboot").start();
    }
}
