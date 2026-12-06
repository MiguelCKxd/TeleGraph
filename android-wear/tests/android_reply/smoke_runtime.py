"""Packaged Wear smoke entry point with a synthetic Firebase project and in-process fake Telegram calls."""
import asyncio
import json
import toga
from java import jclass
from tg_ascii_mobile import runtime


class Smoke(toga.App):
    def startup(self):
        self.label = toga.Label("Starting QA")
        self.main_window = toga.MainWindow(title="Synthetic QA")
        self.main_window.content = self.label
        self.main_window.show()
        self.loop.create_task(self.exercise())

    async def exercise(self):
        checks = {}
        def reply(_ctx, user, peer, message, text, action):
            assert (int(user),int(peer),int(message),str(text)) == (111,99,4,'Synthetic work')
            assert len(str(action))==36
            checks['reply'] = True
            return 'sent'
        def push(_ctx,payload):
            assert json.loads(str(payload))=={'user_id':111,'custom':{'from_id':99,'msg_id':4}}
            checks['push'] = True
            return 0
        runtime.android_reply, runtime.android_push = reply, push
        try:
            a = self._impl.native
            firebase = jclass('com.google.firebase.messaging.FirebaseMessaging').getInstance()
            assert firebase is not None
            checks['firebase'] = True
            ctx = a.getApplicationContext()
            manager = ctx.getSystemService('notification')
            manager.createNotificationChannel(jclass('android.app.NotificationChannel')('qa','QA',3))
            builder = jclass('android.app.Notification$Builder')(ctx,'qa')
            builder.setSmallIcon(ctx.getApplicationInfo().icon).setContentTitle('Synthetic')
            rec = jclass('org.tgas.push.TelegraphReplyReceiver')
            rec.add(ctx,builder,111,99,4,'Reply','Queued','Locked','Sent','Unavailable')
            card = builder.build()
            rec.post(ctx,42,card)
            action = card.actions[0]
            text = jclass('android.os.Bundle')()
            text.putCharSequence('telegraph.reply','Synthetic work')
            data = jclass('android.content.Intent')()
            jclass('android.app.RemoteInput').addResultsToIntent(action.getRemoteInputs(),data,text)
            action.actionIntent.send(ctx,0,data)
            hint = jclass('androidx.work.Data$Builder')().putString('hint',json.dumps({'user_id':111,'custom':{'from_id':99,'msg_id':4}})).build()
            job = jclass('androidx.work.OneTimeWorkRequest$Builder')(ctx.getClassLoader().loadClass('org.tgas.push.TelegraphPushWorker')).setInputData(hint).build()
            jclass('androidx.work.WorkManager').getInstance(ctx).enqueueUniqueWork('telegraph-synthetic',jclass('androidx.work.ExistingWorkPolicy').KEEP,job)
            for _ in range(90):
                if len(checks)==3:break
                await asyncio.sleep(.5)
            if set(checks)!={'firebase','reply','push'}:raise RuntimeError('checks:'+','.join(checks))
            self.label.text='Firebase + aviso + respuesta OK'
        except Exception as error:
            import traceback
            traceback.print_exc()
            self.label.text='QA ERROR '+type(error).__name__

Smoke(formal_name='TeleGraph QA',app_id='org.tgas.synthetic').main_loop()
