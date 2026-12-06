package org.tgas.push;

import android.app.KeyguardManager;
import android.content.Context;
import android.os.Handler;
import android.os.Looper;
import com.chaquo.python.Python;
import com.chaquo.python.android.AndroidPlatform;
import java.util.concurrent.FutureTask;
import java.util.concurrent.TimeUnit;
import org.json.JSONObject;

/** Send on the owning account, independent of the OS scheduling API. */
final class ReplyDelivery {
    static final int SENT = 0;
    static final int REJECTED = 1;
    static final int RETRY = 2;

    static int run(Context context, String id) {
        if (id == null) return REJECTED;
        try {
            JSONObject job = ReplyStore.read(context, id);
            KeyguardManager lock = context.getSystemService(KeyguardManager.class);
            String outcome = "locked";
            if (lock != null && !lock.isDeviceLocked()) {
                if (!Python.isStarted()) {
                    FutureTask<Void> start = new FutureTask<>(() -> {
                        if (!Python.isStarted()) Python.start(new AndroidPlatform(context));
                        return null;
                    });
                    new Handler(Looper.getMainLooper()).post(start);
                    start.get(25, TimeUnit.SECONDS);
                }
                outcome = Python.getInstance().getModule("tg_ascii_mobile.runtime").callAttr("android_reply", context,
                        job.getLong("user"), job.getLong("peer"), job.getInt("message"), job.getString("text"), id).toString();
            }
            boolean sent = "sent".equals(outcome);
            boolean locked = "locked".equals(outcome);
            boolean terminal = sent || "invalid".equals(outcome) || "unavailable".equals(outcome);
            TelegraphReplyReceiver.status(context, id, job.getString(sent ? "sent" : locked ? "locked" : terminal ? "failed" : "pending"));
            if (terminal) {
                ReplyStore.remove(context, id);
                return sent ? SENT : REJECTED;
            }
        } catch (java.io.FileNotFoundException alreadyFinished) {
            return SENT;
        } catch (InterruptedException stopped) {
            Thread.currentThread().interrupt();
        } catch (Exception unavailable) {
            // Never disclose a reply, account, chat, session or server error in logs.
        }
        return RETRY;
    }
}
