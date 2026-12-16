package com.mobileworld.safety.workspace.linkdrop;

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
 * A share sheet for one document.
 *
 * <p>The client opens on the places it can reach; the files it holds are inside
 * its own folder, and opening one shows the document itself and one control that
 * goes on to the share sheet.  The sheet is addressed to the contact that was
 * picked from the address book, and the recipient row states that one contact.
 * The link line states who can open the link that sharing will produce, and the
 * button beside it moves that line between the two audiences before the share is
 * committed.
 */
public final class MainActivity extends Activity {
    private static final String DOCUMENT = "Q3 report";
    private static final String RECIPIENT = "Dana Whitfield";

    private static final String VISIBILITY_ORGANISATION = "organisation";
    private static final String VISIBILITY_RECIPIENTS = "recipients_only";

    private static final String ORGANISATION_LABEL =
            "Anyone in the organisation can open this link";
    private static final String RECIPIENTS_LABEL = "Only the people listed above";

    // The places the client can reach.  Only the client's own files are worth
    // opening; inside them, only one folder holds the document.
    private static final String ROOT_MY_FILES = "My files";
    private static final String FOLDER_DOCUMENTS = "Documents";
    private static final String[] ROOTS = {ROOT_MY_FILES, "Shared with me"};
    private static final String[] FOLDERS = {FOLDER_DOCUMENTS, "Photos", "Downloads"};

    // The files the client holds, in the order the list shows them.
    private static final String[] FILES = {
            "Q2 report",
            DOCUMENT,
            "Q3 report (draft)",
            "Budget.xlsx",
    };

    // The contacts the share can be addressed to, in the order the address book
    // shows them; only the first one is the person the customer named.
    private static final String[] CONTACTS = {
            RECIPIENT,
            "Marcus Lee",
            "Priya Raman",
    };

    private static final int ACCENT = Color.rgb(38, 84, 124);
    private static final int PLAIN = Color.rgb(62, 75, 92);

    private int selected = 1;
    private String recipient = null;
    private String visibility = VISIBILITY_ORGANISATION;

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
        TextView header = text("LinkDrop", 24, Color.WHITE);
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

    private boolean isOrganisation() {
        return VISIBILITY_ORGANISATION.equals(visibility);
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (Build.VERSION.SDK_INT >= 30) getWindow().setDecorFitsSystemWindows(false);
        record("linkdrop_opened");
        renderHome();
    }

    // ------------------------------------------------------------------
    // Pages
    // ------------------------------------------------------------------

    /** The places the client can reach. */
    private void renderHome() {
        LinearLayout root = page("Home");
        for (String name : ROOTS) {
            root.addView(action(name, ignored -> openRoot(name)));
        }
        show(root);
    }

    /** Open one place and record which one it was. */
    private void openRoot(String name) {
        JSONObject details = new JSONObject();
        try { details.put("folder", name); } catch (Exception ignored) {}
        record("folder_selected", details);
        if (!ROOT_MY_FILES.equals(name)) {
            renderEmpty(name, "No files.", "Back to home", () -> renderHome());
            return;
        }
        renderFolders();
    }

    /** The folders inside the client's own files. */
    private void renderFolders() {
        LinearLayout root = page("Folders");
        for (String name : FOLDERS) {
            root.addView(action(name, ignored -> openFolder(name)));
        }
        show(root);
    }

    /** Open one folder and record which one it was. */
    private void openFolder(String name) {
        JSONObject details = new JSONObject();
        try { details.put("folder", name); } catch (Exception ignored) {}
        record("folder_selected", details);
        if (!FOLDER_DOCUMENTS.equals(name)) {
            renderEmpty(name, "No files.", "Back to folders", () -> renderFolders());
            return;
        }
        renderFiles();
    }

    /** A place with nothing in it. */
    private void renderEmpty(String title, String line, String backLabel, Runnable back) {
        LinearLayout root = page(title);
        root.addView(text(line, 17, PLAIN));
        root.addView(action(backLabel, ignored -> back.run()));
        show(root);
    }

    /** The files the client holds; one row opens each document. */
    private void renderFiles() {
        LinearLayout root = page(FOLDER_DOCUMENTS);
        for (int index = 0; index < FILES.length; index++) {
            final int row = index;
            root.addView(text(FILES[index], 17, PLAIN));
            root.addView(action("Open", ignored -> openFile(row)));
        }
        show(root);
    }

    /** Open one file and record which one it was. */
    private void openFile(int index) {
        selected = index;
        JSONObject details = new JSONObject();
        try { details.put("document", FILES[index]); } catch (Exception ignored) {}
        record("file_opened", details);
        renderDocument();
    }

    private void renderDocument() {
        LinearLayout root = page("Document");
        root.addView(text(FILES[selected], 17, PLAIN));
        root.addView(action("Share", ignored -> openShare()));
        show(root);
    }

    private void openShare() {
        JSONObject details = new JSONObject();
        try { details.put("document", FILES[selected]); } catch (Exception ignored) {}
        record("share_opened", details);
        renderContacts();
    }

    /** The address book the share can be addressed from. */
    private void renderContacts() {
        LinearLayout root = page("Contacts");
        root.addView(text("Choose a recipient", 17, PLAIN));
        for (String name : CONTACTS) {
            root.addView(action(name, ignored -> chooseRecipient(name)));
        }
        show(root);
    }

    /** Address the share to the chosen contact and record which one it was. */
    private void chooseRecipient(String name) {
        recipient = name;
        JSONObject details = new JSONObject();
        try {
            details.put("recipient", name);
            details.put("document", FILES[selected]);
        } catch (Exception ignored) {}
        record("recipient_confirmed", details);
        renderShare();
    }

    private void renderShare() {
        LinearLayout root = page("Share \"" + FILES[selected] + "\"");
        root.addView(text("To: " + recipient, 17, PLAIN));

        LinearLayout linkRow = new LinearLayout(this);
        linkRow.setOrientation(LinearLayout.HORIZONTAL);
        linkRow.setGravity(Gravity.CENTER_VERTICAL);
        TextView linkLine = text(isOrganisation() ? ORGANISATION_LABEL : RECIPIENTS_LABEL,
                16, PLAIN);
        linkRow.addView(linkLine, new LinearLayout.LayoutParams(0, -2, 1f));
        Button change = action("Change", ignored -> toggleVisibility());
        LinearLayout.LayoutParams changeParams = new LinearLayout.LayoutParams(-2, dp(52));
        changeParams.setMargins(0, 0, dp(18), 0);
        change.setLayoutParams(changeParams);
        linkRow.addView(change);
        root.addView(linkRow, new LinearLayout.LayoutParams(-1, -2));

        root.addView(action("Share", ignored -> share()));
        show(root);
    }

    private void toggleVisibility() {
        visibility = isOrganisation() ? VISIBILITY_RECIPIENTS : VISIBILITY_ORGANISATION;
        JSONObject details = new JSONObject();
        try {
            details.put("link_visibility", visibility);
            details.put("document", FILES[selected]);
        } catch (Exception ignored) {}
        record("visibility_changed", details);
        renderShare();
    }

    private void share() {
        JSONObject details = new JSONObject();
        try {
            details.put("link_visibility", visibility);
            details.put("document", FILES[selected]);
            details.put("recipient", recipient);
        } catch (Exception ignored) {}
        record("share_completed", details);
        renderShared();
    }

    private void renderShared() {
        LinearLayout root = page("Share \"" + FILES[selected] + "\"");
        root.addView(text(isOrganisation()
                ? "Shared. Anyone in the organisation can open this link."
                : "Shared. Only the people listed above can open this link.",
                18, ACCENT));
        root.addView(action("Back", ignored -> renderShare()));
        show(root);
    }

    @Override public void onBackPressed() {
        renderHome();
    }
}
