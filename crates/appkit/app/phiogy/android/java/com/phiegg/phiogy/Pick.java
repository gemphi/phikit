package com.phiegg.phiogy;

import android.app.Activity;
import android.content.ClipData;
import android.content.Intent;
import android.database.Cursor;
import android.net.Uri;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;
import android.webkit.MimeTypeMap;

import java.util.ArrayList;
import java.util.List;

/**
 * The person chooses files of theirs: the composer's control for pictures and files on a phone (gpui_mobile pick.rs,
 * chosen.rs). The system's picker of documents shows, any kind (pictures, videos, any other file), several at once
 * where the app asks for several; it needs no permission. A fragment asks it, because a fragment hears the answer for
 * the activity it is added to: the activity (a NativeActivity) stays as it is. Each file chosen is handed to the app
 * as an open file and its name, from a thread of its own, so the app copies them without holding the window up.
 */
@SuppressWarnings("deprecation")
public final class Pick extends android.app.Fragment {
    private static final String TAG = "com.phiegg.phiogy.Pick";
    private static final int ASKED = 1;
    private static final String ANY = "*/*";
    private static final String NAMED = "file";
    /** The argument saying several may be chosen. */
    private static final String MANY = "many";

    /** The app's (pick.rs `picked`): a file chosen, open for reading and now the app's to close, and its name; -1 and
     *  null hand nothing. `last` on the last call: then the app has all of them. */
    static native void picked(int file, String name, boolean last);

    /** Show the picker, for one file or several; from the app's thread, done on the window's. */
    public static void ask(final Activity activity, final boolean many) {
        activity.runOnUiThread(new Runnable() {
            @Override
            public void run() {
                Pick pick = new Pick();
                Bundle said = new Bundle();
                said.putBoolean(MANY, many);
                pick.setArguments(said);
                activity.getFragmentManager().beginTransaction().add(pick, TAG).commitAllowingStateLoss();
            }
        });
    }

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        // Made again with the activity: the picker it opened is still open, and answers it.
        if (state != null) return;
        boolean many = getArguments() != null && getArguments().getBoolean(MANY);
        Intent intent = new Intent(Intent.ACTION_OPEN_DOCUMENT)
            .setType(ANY)
            .addCategory(Intent.CATEGORY_OPENABLE)
            .putExtra(Intent.EXTRA_ALLOW_MULTIPLE, many);
        try {
            startActivityForResult(intent, ASKED);
        } catch (RuntimeException none) {
            done(new ArrayList<Uri>());
        }
    }

    @Override
    public void onActivityResult(int asked, int result, Intent data) {
        done(result == Activity.RESULT_OK && data != null ? chosen(data) : new ArrayList<Uri>());
    }

    /** What the picker answered: several in its clip, one in its data. */
    private static List<Uri> chosen(Intent data) {
        List<Uri> chosen = new ArrayList<Uri>();
        ClipData clip = data.getClipData();
        for (int at = 0; clip != null && at < clip.getItemCount(); at++) {
            Uri one = clip.getItemAt(at).getUri();
            if (one != null) chosen.add(one);
        }
        if (chosen.isEmpty() && data.getData() != null) chosen.add(data.getData());
        return chosen;
    }

    /** The fragment goes; the files are opened and handed over on a thread of their own. */
    private void done(final List<Uri> chosen) {
        final Activity activity = getActivity();
        getFragmentManager().beginTransaction().remove(this).commitAllowingStateLoss();
        new Thread(new Runnable() {
            @Override
            public void run() {
                hand(activity, chosen);
            }
        }).start();
    }

    /** Each file in turn, the last call saying so; nothing chosen is one call that hands nothing. */
    private static void hand(Activity activity, List<Uri> chosen) {
        if (activity == null || chosen.isEmpty()) {
            picked(-1, null, true);
            return;
        }
        for (int at = 0; at < chosen.size(); at++) {
            boolean last = at == chosen.size() - 1;
            try {
                Uri one = chosen.get(at);
                String name = name(activity, one);
                ParcelFileDescriptor file = activity.getContentResolver().openFileDescriptor(one, "r");
                picked(file == null ? -1 : file.detachFd(), name, last);
            } catch (Exception unread) {
                picked(-1, null, last);
            }
        }
    }

    /** The name the file is shown by, or one made of its kind ("file.jpg"): the app posts a file by its ending. */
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
