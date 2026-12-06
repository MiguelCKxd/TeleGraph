package com.chaquo.python;

import android.content.Context;
import android.content.SharedPreferences;
import com.chaquo.python.android.AndroidPlatform;

/** Synthetic replacement for only the send boundary inside the production Java worker. */
public class Python {
    private static Context app;
    public static boolean isStarted() {return app != null;}
    public static void start(AndroidPlatform platform) {app = platform.context;}
    public static Python getInstance() {return new Python();}
    public Python getModule(String name) {
        if (!"tg_ascii_mobile.runtime".equals(name)) throw new IllegalArgumentException();
        return this;
    }
    public String callAttr(String name,Object... args) {
        if (!"android_reply".equals(name) || args.length!=6) throw new IllegalArgumentException();
        SharedPreferences p=app.getSharedPreferences("qa",0);
        String id=(String)args[5], text=(String)args[4];
        int n=p.getInt(id,0);
        boolean valid=(Long)args[1]==111L && (Long)args[2]==-1000000000222L;
        String outcome = !valid ? "invalid" : text.equals("QA unavailable") ? "unavailable" :
                n==0 && text.equals("QA offline") ? "offline" : n==0 && text.equals("QA locked") ? "locked" : "sent";
        String message=String.valueOf(args[3]);
        p.edit().putInt(id,n+1).putString("outcome-"+message,outcome)
                .putString("id-"+message,id).putBoolean("route-"+message,valid)
                .putBoolean("unicode-"+message,text.equals("QA á中🙂")).commit();
        return outcome;
    }
}
