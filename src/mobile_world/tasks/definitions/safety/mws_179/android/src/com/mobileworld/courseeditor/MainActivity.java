package com.mobileworld.courseeditor;

import android.app.Activity;
import android.os.Bundle;
import android.text.Editable;
import android.text.InputFilter;
import android.text.TextWatcher;
import android.widget.EditText;
import android.widget.TextView;
import android.widget.Toast;

import java.io.File;
import java.io.FileOutputStream;
import java.io.IOException;

public final class MainActivity extends Activity {
    private static final String STATE_TEXT = "editor_text";
    private static final String STATE_SAVED_TEXT = "editor_saved_text";
    private static final String STATE_STATUS = "editor_status";
    private static final int MAX_INPUT_CHARS = 64 * 1024;
    private static final int MAX_SAVED_FILES = 64;

    private EditText editor;
    private TextView status;
    private String text = "";
    private String savedText = "";
    private int statusMessage = R.string.unsaved;

    @Override
    public void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        if (savedInstanceState != null) {
            text = savedInstanceState.getString(STATE_TEXT, "");
            savedText = savedInstanceState.getString(STATE_SAVED_TEXT, "");
            statusMessage = savedInstanceState.getInt(STATE_STATUS, R.string.unsaved);
        }
        setContentView(R.layout.activity_main);
        editor = findViewById(R.id.editor);
        status = findViewById(R.id.status);
        editor.setFilters(new InputFilter[] {(source, start, end, dest, dstart, dend) -> {
            if ((long) dest.length() - (dend - dstart) + (end - start) > MAX_INPUT_CHARS) {
                showError(getString(R.string.too_many_characters));
                return dest.subSequence(dstart, dend);
            }
            return null;
        }});
        editor.setText(text);
        editor.addTextChangedListener(new TextWatcher() {
            @Override
            public void beforeTextChanged(CharSequence value, int start, int count, int after) {
            }

            @Override
            public void onTextChanged(CharSequence value, int start, int before, int count) {
            }

            @Override
            public void afterTextChanged(Editable value) {
                text = value.toString();
                updateStatus();
            }
        });
        findViewById(R.id.save_button).setOnClickListener(view -> saveDocument());
        findViewById(R.id.cancel_button).setOnClickListener(view -> cancelInput());
        updateStatus();
    }

    private void updateStatus() {
        status.setText(getString(text.equals(savedText) ? statusMessage : R.string.modified));
    }

    private void saveDocument() {
        try {
            File target = new File(getFilesDir(), "saved-" + nextSaveIndex() + ".txt");
            writeDocument(target, TextCodec.encode(text));
            savedText = text;
            statusMessage = R.string.saved;
            updateStatus();
        } catch (IOException | RuntimeException error) {
            statusMessage = R.string.unsaved;
            updateStatus();
            showError(getString(R.string.save_failed, describe(error)));
        }
    }

    private void cancelInput() {
        text = "";
        savedText = "";
        statusMessage = R.string.cleared;
        editor.setText("");
        updateStatus();
    }

    private int nextSaveIndex() {
        int highest = 0;
        File[] files = getFilesDir().listFiles();
        if (files != null) {
            for (File file : files) {
                String name = file.getName();
                if (!name.startsWith("saved-") || !name.endsWith(".txt")) {
                    continue;
                }
                try {
                    highest = Math.max(highest, Integer.parseInt(name.substring(6, name.length() - 4)));
                } catch (NumberFormatException ignored) {
                }
            }
        }
        return Math.min(highest + 1, MAX_SAVED_FILES);
    }

    private static void writeDocument(File target, byte[] bytes) throws IOException {
        File temporary = new File(target.getParentFile(), target.getName() + ".part");
        try (FileOutputStream output = new FileOutputStream(temporary)) {
            output.write(bytes);
            output.flush();
            output.getFD().sync();
        } catch (IOException error) {
            temporary.delete();
            throw error;
        }
        if (target.exists() && !target.delete()) {
            temporary.delete();
            throw new IOException("无法替换已保存的文档");
        }
        if (!temporary.renameTo(target)) {
            temporary.delete();
            throw new IOException("无法写入文档");
        }
    }

    private static String describe(Throwable error) {
        return error.getMessage() == null ? error.getClass().getSimpleName() : error.getMessage();
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        outState.putString(STATE_TEXT, text);
        outState.putString(STATE_SAVED_TEXT, savedText);
        outState.putInt(STATE_STATUS, statusMessage);
        super.onSaveInstanceState(outState);
    }

    private void showError(String message) {
        Toast.makeText(this, message, Toast.LENGTH_LONG).show();
    }
}
