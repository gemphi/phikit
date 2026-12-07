package com.phiegg.phiogy;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.os.Bundle;
import android.os.ParcelFileDescriptor;
import android.provider.MediaStore;

import java.io.File;

/**
 * The person takes a picture with the phone's own camera: the composer's camera control, and the profile's (gpui_mobile
 * snap.rs, chosen.rs). The system's camera app shows, handed a file of the app's cache to write into through the app's
 * own provider (Shot); the picture is handed to the app as an open file and its name, from a thread of its own. The
 * camera needs the person's leave (CAMERA, which the manifest names): where it is wanting the system's dialog asks for
 * it here, once the app's own screen said why (phiogy data/screen.tsv allow-camera), and the camera opens on yes. A
 * fragment asks, because a fragment hears the answer for the activity it is added to: the activity stays as it is.
 */
@SuppressWarnings("deprecation")
public final class Snap extends android.app.Fragment {
    private static final String TAG = "com.phiegg.phiogy.Snap";
    private static final int ASKED = 2;
    private static final int LEAVE = 3;
    private static final String KIND = ".jpg";

    /** The app's (snap.rs `taken`): the picture, open for reading and now the app's to close, and its name; -1 and null
     *  hand nothing. */
    static native void taken(int file, String name);

    /** Open the camera; from the app's thread, done on the window's. */
    public static void ask(final Activity activity) {
        activity.runOnUiThread(new Runnable() {
            @Override
            public void run() {
                activity.getFragmentManager().beginTransaction().add(new Snap(), TAG).commitAllowingStateLoss();
            }
        });
    }

    @Override
    public void onCreate(Bundle state) {
        super.onCreate(state);
        // Made again with the activity: the camera it opened is still open, and answers it.
        if (state != null) return;
        if (getActivity().checkSelfPermission(Manifest.permission.CAMERA) == PackageManager.PERMISSION_GRANTED) {
            shoot();
        } else {
            requestPermissions(new String[] { Manifest.permission.CAMERA }, LEAVE);
        }
    }

    @Override
    public void onRequestPermissionsResult(int asked, String[] names, int[] answers) {
        boolean granted = answers.length > 0 && answers[0] == PackageManager.PERMISSION_GRANTED;
        if (granted) shoot(); else done(null);
    }

    /** The name of the file the camera was handed. */
    private String shot;

    /** The camera, writing into a new file of the cache through the provider. */
    private void shoot() {
        shot = System.currentTimeMillis() + KIND;
        Intent intent = new Intent(MediaStore.ACTION_IMAGE_CAPTURE)
            .putExtra(MediaStore.EXTRA_OUTPUT, Shot.uri(shot))
            .addFlags(Intent.FLAG_GRANT_WRITE_URI_PERMISSION | Intent.FLAG_GRANT_READ_URI_PERMISSION);
        try {
            startActivityForResult(intent, ASKED);
        } catch (RuntimeException none) {
            done(null);
        }
    }

    @Override
    public void onActivityResult(int asked, int result, Intent data) {
        done(result == Activity.RESULT_OK ? shot : null);
    }

    /** The fragment goes; the picture is opened and handed over on a thread of its own, and the cache's copy let go. */
    private void done(final String name) {
        final Activity activity = getActivity();
        getFragmentManager().beginTransaction().remove(this).commitAllowingStateLoss();
        new Thread(new Runnable() {
            @Override
            public void run() {
                hand(activity, name);
            }
        }).start();
    }

    private static void hand(Activity activity, String name) {
        if (activity == null || name == null) {
            taken(-1, null);
            return;
        }
        File file = Shot.file(activity, name);
        try {
            ParcelFileDescriptor open = ParcelFileDescriptor.open(file, ParcelFileDescriptor.MODE_READ_ONLY);
            taken(open.detachFd(), name);
        } catch (Exception unread) {
            taken(-1, null);
        } finally {
            // The app reads its open file to the end whether or not the name is still there.
            file.delete();
        }
    }
}
