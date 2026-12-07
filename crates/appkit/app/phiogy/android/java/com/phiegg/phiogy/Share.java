package com.phiegg.phiogy;

import android.app.Activity;
import android.content.Intent;

/**
 * The phone's sheet for sharing (gpui_mobile share.rs): a text, a thing's address on the web, handed to whichever app
 * the person picks on the system's chooser. Nothing comes back to the app.
 */
public final class Share {
    private static final String TEXT = "text/plain";

    private Share() {}

    /** Show the sheet with that text; from the app's thread, done on the window's. */
    public static void send(final Activity activity, final String text) {
        activity.runOnUiThread(new Runnable() {
            @Override
            public void run() {
                Intent intent = new Intent(Intent.ACTION_SEND).setType(TEXT).putExtra(Intent.EXTRA_TEXT, text);
                try {
                    activity.startActivity(Intent.createChooser(intent, null));
                } catch (RuntimeException none) {
                    // No app to share with: nothing to show.
                }
            }
        });
    }
}
