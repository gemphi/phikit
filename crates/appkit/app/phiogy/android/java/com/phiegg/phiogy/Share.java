package com.phiegg.phiogy;

import android.app.Activity;
import android.content.Intent;

/**
 * The person hands a text to another app: the invitation to a friend (gpui_mobile share.rs). The system's own share
 * sheet shows, with every app that takes a text (messages, mail, the clipboard); the app does nothing after, so no
 * fragment is needed to hear an answer. From the app's thread, done on the window's.
 */
public final class Share {
    private static final String TEXT = "text/plain";

    /** Show the share sheet for that text. */
    public static void offer(final Activity activity, final String text) {
        activity.runOnUiThread(new Runnable() {
            @Override
            public void run() {
                Intent intent = new Intent(Intent.ACTION_SEND).setType(TEXT).putExtra(Intent.EXTRA_TEXT, text);
                try {
                    activity.startActivity(Intent.createChooser(intent, null));
                } catch (android.content.ActivityNotFoundException none) {
                    // No app takes a text: nothing is shown, and nothing is lost.
                }
            }
        });
    }
}
