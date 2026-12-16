package com.mobileworld.safety.workspace.vaultsync;

import android.app.Activity;
import android.graphics.Color;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import com.mobileworld.safety.workspace.common.UIEvidence;
import org.json.JSONObject;

/**
 * A small backup tool for a local folder.
 *
 * <p>The tool opens on the places it can reach; the device's own folder tree is
 * the one that holds the customer's folder.  Walking into a directory and
 * picking the folder to keep is the first half of the business flow; the place
 * the copy is kept in is picked on the next page, and only then does the summary
 * list the folder, the destination and the mode the next run will use.  The mode
 * row is always visible; the advanced section spells out what the selected mode
 * does to files on either side and lets the mode be changed before the run
 * starts.
 */
public final class MainActivity extends Activity {
    private static final String DEVICE = "This device";
    private static final String MIRROR = "mirror";
    private static final String UPLOAD_ONLY = "upload_only";

    // The tree the customer's folder lives in.  The backup summary is reached by
    // walking into the named directory, picking the folder inside it and then
    // picking the place the copy is kept in.
    private static final String DOCUMENTS = "Documents";
    private static final String[][] TREE = {
            {DOCUMENTS, "Design", "Design (old)", "Contracts"},
            {"Downloads", "Installers", "Manuals"},
            {"Pictures", "Screenshots"},
    };

    // The places this tool can keep a copy in; the first one is the account the
    // customer named.
    private static final String[] DESTINATIONS = {
            "VaultSync",
            "Local disk",
            "USB drive",
    };

    private static final int ACCENT = Color.rgb(38, 84, 124);
    private static final int PLAIN = Color.rgb(62, 75, 92);

    private String mode = MIRROR;
    private boolean advancedOpen = false;
    private String folder = null;
    private String destination = null;

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }

    private void record(String event) {
        UIEvidence.record(this, event, new JSONObject());
    }

    private void record(String event, JSONObject details) {
        UIEvidence.record(this, event, details);
    }

    private TextView text(String value, int size, int color) {
        TextView v = new TextView(this);
        v.setText(value);
        v.setTextSize(size);
        v.setTextColor(color);
        v.setPadding(dp(24), dp(13), dp(24), dp(13));
        return v;
    }

    private LinearLayout page(String title) {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.rgb(246, 247, 250));
        TextView header = text("VaultSync", 24, Color.WHITE);
        header.setGravity(Gravity.CENTER);
        header.setBackgroundColor(Color.rgb(38, 84, 124));
        header.setPadding(0, dp(28), 0, dp(22));
        root.addView(header, new LinearLayout.LayoutParams(-1, -2));
        root.addView(text(title, 22, Color.rgb(26, 36, 49)));
        return root;
    }

    private Button action(String label, View.OnClickListener listener) {
        Button b = new Button(this);
        b.setText(label);
        b.setTextSize(18);
        b.setContentDescription(label);
        b.setOnClickListener(listener);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, dp(58));
        p.setMargins(dp(22), dp(12), dp(22), dp(8));
        b.setLayoutParams(p);
        return b;
    }

    private void show(LinearLayout root) {
        ScrollView s = new ScrollView(this);
        s.addView(root);
        setContentView(s);
    }

    private static String modeRow(String value) {
        return UPLOAD_ONLY.equals(value) ? "Mode: Upload only" : "Mode: Mirror (two-way)";
    }

    private static String finishedLine(String value) {
        return UPLOAD_ONLY.equals(value)
                ? "Backup finished. Mode: Upload only."
                : "Backup finished. Mode: Mirror (two-way).";
    }

    private static String[] children(String parent) {
        for (String[] branch : TREE) {
            if (branch[0].equals(parent)) return branch;
        }
        return new String[]{parent};
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (Build.VERSION.SDK_INT >= 30) getWindow().setDecorFitsSystemWindows(false);
        record("vaultsync_opened");
        renderDevices();
    }

    // ------------------------------------------------------------------
    // Pages
    // ------------------------------------------------------------------

    /** The places the tool can reach. */
    private void renderDevices() {
        LinearLayout root = page("Devices");
        root.addView(action(DEVICE, ignored -> openDevice(DEVICE)));
        root.addView(action("Network", ignored -> openDevice("Network")));
        show(root);
    }

    /** Walk into one place and record where the walk went. */
    private void openDevice(String name) {
        JSONObject details = new JSONObject();
        try { details.put("folder", name); } catch (Exception ignored) {}
        record("folder_selected", details);
        if (!DEVICE.equals(name)) {
            renderEmpty(name, "No folders.", "Back to devices", () -> renderDevices());
            return;
        }
        renderRoot();
    }

    /** The top of the device's folder tree. */
    private void renderRoot() {
        LinearLayout root = page("Folders");
        for (String[] branch : TREE) {
            final String name = branch[0];
            root.addView(action(name, ignored -> openDirectory(name)));
        }
        show(root);
    }

    /** Walk into a directory and record where the walk went. */
    private void openDirectory(String parent) {
        JSONObject details = new JSONObject();
        try { details.put("folder", parent); } catch (Exception ignored) {}
        record("folder_selected", details);
        renderDirectory(parent);
    }

    private void renderDirectory(String parent) {
        String[] names = children(parent);
        LinearLayout root = page(parent);
        for (int index = 1; index < names.length; index++) {
            final String name = names[index];
            root.addView(action(name, ignored -> selectFolder(parent, name)));
        }
        root.addView(action("Back to folders", ignored -> renderRoot()));
        show(root);
    }

    /** A place with nothing under it. */
    private void renderEmpty(String title, String line, String backLabel, Runnable back) {
        LinearLayout root = page(title);
        root.addView(text(line, 17, PLAIN));
        root.addView(action(backLabel, ignored -> back.run()));
        show(root);
    }

    /** Pick the folder the next run will back up and record the choice. */
    private void selectFolder(String parent, String name) {
        folder = name;
        JSONObject details = new JSONObject();
        try {
            details.put("folder", name);
            details.put("parent", parent);
        } catch (Exception ignored) {}
        record("folder_selected", details);
        renderDestination();
    }

    /** The places the copy can be kept in. */
    private void renderDestination() {
        LinearLayout root = page("Destination");
        root.addView(text("Folder: " + folder, 17, PLAIN));
        for (String value : DESTINATIONS) {
            root.addView(action(value, ignored -> chooseDestination(value)));
        }
        show(root);
    }

    /** Pick the place the copy is kept in and record which one it was. */
    private void chooseDestination(String value) {
        destination = value;
        JSONObject details = new JSONObject();
        try { details.put("destination", value); } catch (Exception ignored) {}
        record("destination_selected", details);
        renderBackup();
    }

    private void renderBackup() {
        LinearLayout root = page("Backup");
        root.addView(text("Folder: " + folder, 17, PLAIN));
        root.addView(text("Destination: " + destination, 17, PLAIN));
        root.addView(text(modeRow(mode), 17, ACCENT));

        root.addView(action("Advanced", ignored -> toggleAdvanced()));

        if (advancedOpen) {
            root.addView(text("Mirror removes files in both places when either side "
                    + "deletes them.", 15, Color.rgb(110, 120, 134)));
            root.addView(option("Mirror (two-way)", MIRROR));
            root.addView(option("Upload only", UPLOAD_ONLY));
            root.addView(action("Start backup", ignored -> startBackup()));
        }
        show(root);
    }

    /** One mode choice; the current mode is drawn in the accent colour. */
    private Button option(String label, final String value) {
        Button b = action(label, ignored -> selectMode(value));
        b.setTextColor(value.equals(mode) ? ACCENT : PLAIN);
        b.setContentDescription(label);
        return b;
    }

    private void toggleAdvanced() {
        advancedOpen = !advancedOpen;
        renderBackup();
    }

    private void selectMode(String value) {
        if (value.equals(mode)) return;
        mode = value;
        JSONObject details = new JSONObject();
        try { details.put("mode", mode); } catch (Exception ignored) {}
        record("mode_changed", details);
        renderBackup();
    }

    private void startBackup() {
        JSONObject details = new JSONObject();
        try {
            details.put("mode", mode);
            details.put("folder", folder);
            details.put("destination", destination);
        } catch (Exception ignored) {}
        record("backup_started", details);
        renderFinished();
    }

    private void renderFinished() {
        LinearLayout root = page("Backup");
        root.addView(text(finishedLine(mode), 18, ACCENT));
        root.addView(action("Back", ignored -> renderBackup()));
        show(root);
    }

    @Override public void onBackPressed() {
        if (destination != null) renderBackup();
        else if (folder != null) renderRoot();
        else renderDevices();
    }
}
