package org.tgas.launcher;

import androidx.activity.OnBackPressedCallback;
import androidx.activity.OnBackPressedDispatcherOwner;

/** Adapt AndroidX's abstract callback to a Python Runnable on Wear API 30–32. */
public final class WatchBack {
    private WatchBack() {}

    public static void install(OnBackPressedDispatcherOwner activity, Runnable back) {
        activity.getOnBackPressedDispatcher().addCallback(activity, new OnBackPressedCallback(true) {
            @Override public void handleOnBackPressed() {
                back.run();
            }
        });
    }
}
