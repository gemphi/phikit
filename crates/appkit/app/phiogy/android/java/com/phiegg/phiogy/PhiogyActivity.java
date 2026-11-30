package com.phiegg.phiogy;

import android.app.NativeActivity;
import android.content.Context;
import android.os.Bundle;
import android.text.InputType;
import android.view.KeyCharacterMap;
import android.view.KeyEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.inputmethod.BaseInputConnection;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputConnection;
import android.view.inputmethod.InputMethodManager;

/**
 * Phiogy's activity: Android's NativeActivity, which runs the app's library (`android_main`), with one thing added:
 * a view the on-screen keyboard writes into. A NativeActivity's own view takes a keyboard's first letter as a key and
 * the rest of a word as text the native side cannot read; this view hands every letter on as a key, as a hardware
 * keyboard's would, so each one reaches the app (gpui_mobile android.rs `key`). The app shows and hides the keyboard
 * through `keyboard` (gpui_mobile keys.rs).
 */
public class PhiogyActivity extends NativeActivity {
    private Keys keys;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        // Laid over the activity's own view, not in its place: that view is what tells the app how much of the
        // window is still seen while the keyboard is up (its content rectangle).
        keys = new Keys(this);
        addContentView(keys, new ViewGroup.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.MATCH_PARENT));
        keys.requestFocus();
    }

    /** Show the keyboard on the view that takes it, or put it away; from the app's thread, done on the window's. */
    public void keyboard(final boolean shown) {
        runOnUiThread(new Runnable() {
            @Override
            public void run() {
                InputMethodManager manager = (InputMethodManager) getSystemService(Context.INPUT_METHOD_SERVICE);
                if (manager == null || keys == null) return;
                if (shown) {
                    keys.requestFocus();
                    manager.showSoftInput(keys, 0);
                } else {
                    manager.hideSoftInputFromWindow(keys.getWindowToken(), 0);
                }
            }
        });
    }

    /** The view the keyboard writes into: what it is given goes on as keys; it keeps no text of its own. */
    static final class Keys extends View {
        Keys(Context context) {
            super(context);
            setFocusable(true);
            setFocusableInTouchMode(true);
        }

        @Override
        public boolean onCheckIsTextEditor() {
            return true;
        }

        @Override
        public InputConnection onCreateInputConnection(EditorInfo info) {
            // Plain text, no suggestions: a keyboard then commits each letter as it is typed.
            info.inputType = InputType.TYPE_CLASS_TEXT | InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS;
            info.imeOptions = EditorInfo.IME_FLAG_NO_EXTRACT_UI | EditorInfo.IME_FLAG_NO_FULLSCREEN;
            return new Letters(this);
        }
    }

    /** Text from the keyboard as keys: what is committed or composed is sent letter by letter, and what it takes back
     *  as backspaces; a word still being composed is replaced as the keyboard changes it. */
    static final class Letters extends BaseInputConnection {
        private static final KeyCharacterMap MAP = KeyCharacterMap.load(KeyCharacterMap.VIRTUAL_KEYBOARD);
        private int composing;

        Letters(View view) {
            super(view, false);
        }

        private void key(int code) {
            sendKeyEvent(new KeyEvent(KeyEvent.ACTION_DOWN, code));
            sendKeyEvent(new KeyEvent(KeyEvent.ACTION_UP, code));
        }

        private void send(CharSequence text) {
            if (text == null || text.length() == 0) return;
            KeyEvent[] events = MAP.getEvents(text.toString().toCharArray());
            if (events == null) return;
            for (KeyEvent event : events) sendKeyEvent(event);
        }

        private void unsay(int count) {
            for (int i = 0; i < count; i++) key(KeyEvent.KEYCODE_DEL);
        }

        @Override
        public boolean commitText(CharSequence text, int cursor) {
            unsay(composing);
            composing = 0;
            send(text);
            return true;
        }

        @Override
        public boolean setComposingText(CharSequence text, int cursor) {
            unsay(composing);
            send(text);
            composing = text == null ? 0 : text.length();
            return true;
        }

        @Override
        public boolean finishComposingText() {
            composing = 0;
            return true;
        }

        @Override
        public boolean deleteSurroundingText(int before, int after) {
            unsay(before);
            return true;
        }
    }
}
