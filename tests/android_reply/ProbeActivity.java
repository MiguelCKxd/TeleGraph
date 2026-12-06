package org.tgas.replyqa;

import android.app.*;
import android.content.*;
import android.os.*;
import android.widget.TextView;
import org.tgas.push.TelegraphReplyReceiver;

/** Disposable app with no network client or accounts. Sends through the real mutable PendingIntent. */
public class ProbeActivity extends Activity {
    void run(Intent input) {
        try {
            long user = 111, peer = -1000000000222L;
            int message = input.getIntExtra("message", 33);
            if ("recover".equals(input.getAction())) {
                TelegraphReplyReceiver.recover(this);
                finish();
                return;
            }
            NotificationManager m = getSystemService(NotificationManager.class);
            if ("inspect".equals(input.getAction())) {
                for (android.service.notification.StatusBarNotification entry : m.getActiveNotifications()) {
                    if (entry.getTag() == null && entry.getId() == 41) {
                        Notification n = entry.getNotification();
                        getSharedPreferences("qa",0).edit().putString("card",n.extras.getString("org.tgas.reply.action"))
                                .putBoolean("replyable",n.actions != null && n.actions.length == 1).commit();
                    }
                }
                finish();
                return;
            }
            String text = input.getStringExtra("text");
            if (text == null && !"post".equals(input.getAction())) return;
            m.createNotificationChannel(new NotificationChannel("test","QA",NotificationManager.IMPORTANCE_HIGH));
            Notification.Builder builder = new Notification.Builder(this,"test")
                    .setSmallIcon(android.R.drawable.ic_menu_send).setContentTitle("Synthetic conversation");
            TelegraphReplyReceiver.add(this,builder,user,peer,message,"Reply","Queued","Locked","Sent","Unavailable");
            Notification card = builder.build();
            TelegraphReplyReceiver.post(this,41,card);
            if ("post".equals(input.getAction())) { finish(); return; }
            Notification.Action action = card.actions[0];
            Bundle values = new Bundle();
            values.putCharSequence("telegraph.reply",text);
            Intent data = new Intent();
            RemoteInput.addResultsToIntent(action.getRemoteInputs(),data,values);
            action.actionIntent.send(this,0,data);
            finish();
        } catch (Exception problem) {
            throw new IllegalStateException(problem);
        }
    }
    @Override public void onCreate(Bundle state) {
        super.onCreate(state);
        TextView label=new TextView(this);
        label.setText("TeleGraph QA");
        setContentView(label);
        run(getIntent());
    }
}
