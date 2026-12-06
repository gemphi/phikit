package com.phiegg.phiogy;

import android.app.Activity;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.provider.MediaStore;
import android.provider.OpenableColumns;
import android.webkit.MimeTypeMap;

/**
 * The person chooses one of their pictures: the composer's picture control on a phone (gpui_mobile pick.rs, chosen.rs).
 * The system's photo picker shows, which needs no permission (Android 13 and later; before that the system's picker
 * of openable pictures). A fragment asks it, because a fragment hears the answer for the activity it is added to: the
 * activity (PhiogyActivity, a NativeActivity) and the manifest stay as they are. The picture chosen is handed to the
 * app as an open file and its name, from a thread of its own, so the app copies it without holding the window up.
 */
@SuppressWarnings("deprecation")
public final class Pick extends android.app.Fragment {
    private static final String TAG = "com.phiegg.phiogy.Pick";
    private static final int ASKED = 1;
    private static final String PICTURE = "image/*";
    private static final String NAMED = "picture";
    /** The photo picker's first Android (13). */
    private static final int PICKER = 33;

    /** The app's (pick.rs `picked`): the picture as a file open for reading, now the app's to close, and its name;
     *  -1 and null for nothing chosen. */
    static native void picked(int file, String name);

    /** Show the picker; from the app's thread, done on the window's. */
    public static void ask(final Activity activity) {
        activity.runOnUiThread(new Runnable() {
            @Override
            public void run() {
                activity.getFragmentManager().beginTransaction().add(new Pick(), TAG).commitAllowingStateLoss();
            }
        });
    }

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        // Made again with the activity: the picker it opened is still open, and answers it.
        if (state != null) return;
        Intent intent = Build.VERSION.SDK_INT >= PICKER
            ? new Intent(MediaStore.ACTION_PICK_IMAGES).setType(PICTURE)
            : new Intent(Intent.ACTION_GET_CONTENT).setType(PICTURE).addCategory(Intent.CATEGORY_OPENABLE);
        try {
            startActivityForResult(intent, ASKED);
        } catch (RuntimeException none) {
            done(null);
        }
    }

    @Override
    public void onActivityResult(int asked, int result, Intent data) {
        done(result == Activity.RESULT_OK && data != null ? data.getData() : null);
    }

    /** The fragment goes; the picture is opened and handed over on a thread of its own. */
    private void done(final Uri chosen) {
        final Activity activity = getActivity();
        getFragmentManager().beginTransaction().remove(this).commitAllowingStateLoss();
        new Thread(new Runnable() {
            @Override
            public void run() {
                hand(activity, chosen);
            }
        }).start();
    }

    private static void hand(Activity activity, Uri chosen) {
        if (activity == null || chosen == null) {
            picked(-1, null);
            return;
        }
        try {
            String name = name(activity, chosen);
            ParcelFileDescriptor file = activity.getContentResolver().openFileDescriptor(chosen, "r");
            picked(file == null ? -1 : file.detachFd(), name);
        } catch (Exception unread) {
            picked(-1, null);
        }
    }

    /** The name the picture is shown by, or one made of its kind ("picture.jpg"): the app posts a picture by its
     *  ending. */
    private static String name(Activity activity, Uri chosen) {
        Cursor row = activity.getContentResolver().query(chosen, new String[] { OpenableColumns.DISPLAY_NAME }, null, null, null);
        try {
            if (row != null && row.moveToFirst() && !row.isNull(0)) return row.getString(0);
        } finally {
            if (row != null) row.close();
        }
        String ending = MimeTypeMap.getSingleton().getExtensionFromMimeType(activity.getContentResolver().getType(chosen));
        return ending == null ? NAMED : NAMED + "." + ending;
    }
}
