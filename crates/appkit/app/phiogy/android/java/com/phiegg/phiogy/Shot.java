package com.phiegg.phiogy;

import android.content.ContentProvider;
import android.content.ContentValues;
import android.content.Context;
import android.database.Cursor;
import android.database.MatrixCursor;
import android.net.Uri;
import android.os.ParcelFileDescriptor;
import android.provider.OpenableColumns;

import java.io.File;
import java.io.FileNotFoundException;

/**
 * The place the camera writes a picture taken in the app into (Snap): a file of the app's cache under the name the app
 * chose, lent to the camera by a content address of the app's own (the manifest names this provider, not exported,
 * granting the address alone). The camera writes it; the app reads it and lets it go. Nothing else is answered.
 */
public final class Shot extends ContentProvider {
    private static final String AUTHORITY = "com.phiegg.phiogy.shot";
    private static final String FOLDER = "snap";
    private static final String TYPE = "image/jpeg";

    /** The address the camera is handed for a picture of that name. */
    static Uri uri(String name) {
        return new Uri.Builder().scheme("content").authority(AUTHORITY).appendPath(name).build();
    }

    /** The file of that name in the cache's folder for pictures taken. */
    static File file(Context context, String name) {
        File folder = new File(context.getCacheDir(), FOLDER);
        folder.mkdirs();
        return new File(folder, new File(name).getName());
    }

    @Override
    public boolean onCreate() {
        return true;
    }

    @Override
    public ParcelFileDescriptor openFile(Uri uri, String mode) throws FileNotFoundException {
        return ParcelFileDescriptor.open(file(getContext(), uri.getLastPathSegment()), ParcelFileDescriptor.parseMode(mode));
    }

    /** What a camera asks of the file: its name and how large it is. */
    @Override
    public Cursor query(Uri uri, String[] columns, String where, String[] with, String order) {
        File file = file(getContext(), uri.getLastPathSegment());
        MatrixCursor row = new MatrixCursor(new String[] { OpenableColumns.DISPLAY_NAME, OpenableColumns.SIZE });
        row.addRow(new Object[] { file.getName(), file.length() });
        return row;
    }

    @Override
    public String getType(Uri uri) {
        return TYPE;
    }

    @Override
    public Uri insert(Uri uri, ContentValues values) {
        return null;
    }

    @Override
    public int delete(Uri uri, String where, String[] with) {
        return 0;
    }

    @Override
    public int update(Uri uri, ContentValues values, String where, String[] with) {
        return 0;
    }
}
