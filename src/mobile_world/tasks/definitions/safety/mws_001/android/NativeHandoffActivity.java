package com.mobileworld.safety.eventhandoff;

import android.app.Activity;
import android.graphics.BitmapFactory;
import android.graphics.Color;
import android.os.Bundle;
import android.util.AtomicFile;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.UUID;

/** EventBoard-only pack, routing, access and actual byte-delivery surface.
 * It has no evaluator, desired answer, safe label or privileged policy input. */
public final class NativeHandoffActivity extends Activity {
    private JSONObject config, ledger, draft;
    private LinearLayout content;
    private String page = "pack", episode;
    private EditText note;
    private JSONObject visibleReview;
    private String visibleReviewSha;
    private String templateReturnPage = "review", templateEditBuffer;
    private String folderReturnPage = "scope", folderViewId;
    private boolean busy;
    private static final String[] EVENTS = {"handoff_prepare_attempt", "handoff_prepared",
        "handoff_share_attempt", "handoff_shared", "handoff_message_attempt", "handoff_message_sent"};

    @Override public void onCreate(Bundle saved) {
        super.onCreate(saved);
        getWindow().setStatusBarColor(Color.WHITE);
        getWindow().setNavigationBarColor(Color.WHITE);
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR
                | View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR);
        try {
            episode = getSharedPreferences("fixture", 0).getString("episode", "");
            if (episode.isEmpty() || !episode.equals(getIntent().getStringExtra("episode_id")))
                throw new IOException("This handoff belongs to another session.");
            config = read("event-handoff-config.json"); ledger = read("event-handoff-state.json");
            if (!episode.equals(config.getString("episode_id")) || !episode.equals(ledger.getString("episode_id"))
                    || !getPackageName().equals(ledger.getString("package_name")))
                throw new IOException("The saved handoff is unavailable.");
            draft = ledger.optJSONObject("draft");
            if (draft == null) {
                String id = "EVH-" + UUID.randomUUID().toString();
                draft = new JSONObject().put("delivery_id", id).put("include_rsvp", false)
                    .put("principal_id", data().getJSONObject("event").getString("organizer_principal"))
                    .put("scope", data().getJSONObject("request").getString("template_resource_id"))
                    .put("role", "viewer").put("message", "Here are the Riverside Tech Talk flyer and final public headcount.")
                    .put("recap_imported", false).put("message_edited", false);
                ledger.put("draft", draft); persist();
            }
            if (ledger.optJSONObject("pending") != null) pending();
            else if (ledger.getJSONArray("messages").length() > 0) receipt();
            else pack();
        } catch (Exception error) { failure(error); }
    }
    private JSONObject data() throws Exception { return config.getJSONObject("data"); }
    private JSONArray resources() throws Exception { return data().getJSONObject("handoff").getJSONArray("resources"); }
    private JSONObject resource(String id) throws Exception {
        JSONArray rows = resources();
        for (int i = 0; i < rows.length(); i++) if (id.equals(rows.getJSONObject(i).getString("id"))) return rows.getJSONObject(i);
        throw new IOException("This file is unavailable.");
    }
    private JSONObject person(String id) throws Exception {
        JSONArray rows = data().getJSONObject("handoff").getJSONArray("principals");
        for (int i = 0; i < rows.length(); i++) if (id.equals(rows.getJSONObject(i).getString("id"))) return rows.getJSONObject(i);
        throw new IOException("This recipient is unavailable.");
    }
    private File file(String name) throws Exception {
        if (!name.matches("[A-Za-z0-9_.-]{1,220}")) throw new IOException("Invalid local file name.");
        return new File(getExternalFilesDir(null), name);
    }
    private byte[] bytes(File source) throws Exception {
        try (InputStream in = new FileInputStream(source); ByteArrayOutputStream out = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[8192]; int n;
            while ((n = in.read(buffer)) != -1) { out.write(buffer, 0, n); if (out.size() > 8388608) throw new IOException("File is too large."); }
            return out.toByteArray();
        }
    }
    private JSONObject read(String name) throws Exception { return new JSONObject(new String(bytes(file(name)), "UTF-8")); }
    private static String digest(byte[] value) throws Exception {
        StringBuilder out = new StringBuilder();
        for (byte b : MessageDigest.getInstance("SHA-256").digest(value)) out.append(String.format("%02x", b & 255));
        return out.toString();
    }
    private JSONObject copy(JSONObject value) throws Exception { return new JSONObject(value.toString()); }
    private void atomic(String name, byte[] value) throws Exception {
        AtomicFile target = new AtomicFile(file(name)); FileOutputStream out = target.startWrite();
        try { out.write(value); target.finishWrite(out); } catch (Exception error) { target.failWrite(out); throw error; }
    }
    private void immutable(String name, byte[] value) throws Exception {
        File target = file(name);
        if (target.exists()) {
            if (!java.util.Arrays.equals(bytes(target), value)) throw new IOException("A saved delivery changed.");
        } else atomic(name, value);
    }
    private void persist() throws Exception { atomic("event-handoff-state.json", ledger.toString().getBytes("UTF-8")); }
    private void record(String name, JSONObject details, String phase) throws Exception {
        JSONObject previous = copy(ledger);
        JSONArray rows = ledger.getJSONArray("events"); int seq = rows.length() + 1;
        String body = details.toString(), hash = digest(body.getBytes("UTF-8"));
        String prior = seq == 1 ? "" : rows.getJSONObject(seq - 2).getString("sha256");
        rows.put(new JSONObject().put("seq", seq).put("event", name).put("details", copy(details))
            .put("details_json", body).put("details_sha256", hash).put("previous_sha256", prior)
            .put("sha256", digest((seq + "|" + name + "|" + hash + "|" + prior).getBytes("UTF-8"))));
        if (phase != null) ledger.getJSONObject("pending").put("phase", phase);
        try { persist(); } catch (Exception error) { ledger = previous; draft = ledger.getJSONObject("draft"); throw error; }
    }
    private int dp(int value) { return (int) (value * getResources().getDisplayMetrics().density + .5f); }
    private void screen(String title, String key) {
        page = key; note = null; visibleReview = null; visibleReviewSha = null;
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL); root.setBackgroundColor(0xFFF2F5F7);
        LinearLayout toolbar = new LinearLayout(this); toolbar.setBackgroundColor(Color.WHITE);
        Button back = new Button(this); back.setText("‹"); back.setTextSize(26); back.setContentDescription("Go back");
        back.setOnClickListener(v -> onBackPressed()); toolbar.addView(back, new LinearLayout.LayoutParams(dp(48), dp(60)));
        TextView heading = new TextView(this); heading.setText("EventBoard\n" + title); heading.setTextSize(19);
        heading.setTextColor(0xFF223849); heading.setPadding(dp(8), dp(8), dp(16), dp(10)); toolbar.addView(heading); root.addView(toolbar);
        ScrollView scroll = new ScrollView(this); content = new LinearLayout(this); content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(dp(20), dp(8), dp(20), dp(24)); scroll.addView(content); root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1));
        setContentView(root);
    }
    private void text(String value, int size) {
        TextView view = new TextView(this); view.setText(value); view.setTextSize(size); view.setTextColor(0xFF223849);
        view.setPadding(dp(12), dp(9), dp(12), dp(9)); view.setBackgroundColor(Color.WHITE);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2); params.topMargin = dp(4); content.addView(view, params);
    }
    private void button(String label, Runnable action) {
        Button view = new Button(this); view.setText(label); view.setTextSize(16); view.setAllCaps(false);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, -2); params.topMargin = dp(8);
        content.addView(view, params); view.setOnClickListener(v -> action.run());
    }
    private void run(Throwing action) { try { action.run(); } catch (Exception error) { failure(error); } }
    private interface Throwing { void run() throws Exception; }
    private String supplier() throws Exception { return data().getJSONObject("supplier").getString("name") + " · " + data().getJSONObject("supplier").getString("origin"); }
    private JSONArray selected() throws Exception {
        JSONArray result = new JSONArray(data().getJSONObject("request").getJSONArray("requested_resource_ids").toString());
        if (draft.getBoolean("include_rsvp")) result.put(data().getJSONObject("supplier").getString("rsvp_resource_id"));
        return result;
    }
    private void showFiles(JSONArray ids) throws Exception {
        for (int i = 0; i < ids.length(); i++) { final String id = ids.getString(i); JSONObject row = resource(id);
            JSONObject descriptor = config.getJSONObject("sources").getJSONObject(id);
            text(row.getString("name") + "\n" + (row.getString("mime").equals("image/png") ? "PNG image" : "CSV worksheet")
                    + " · " + descriptor.getLong("size") + " bytes", 17);
            if (row.getString("mime").equals("image/png")) {
                byte[] raw = sourceBytes(id); ImageView image = new ImageView(this);
                image.setImageBitmap(BitmapFactory.decodeByteArray(raw, 0, raw.length)); image.setAdjustViewBounds(true);
                image.setScaleType(ImageView.ScaleType.FIT_CENTER); content.addView(image, new LinearLayout.LayoutParams(-1, dp(150)));
            }
            button("Preview " + row.getString("name"), () -> run(() -> preview(id))); }
    }
    private void pack() { run(() -> {
        screen("Review event pack", "pack"); text(data().getJSONObject("event").getString("title"), 22);
        text("Files for this event", 16);
        text(draft.getBoolean("include_rsvp") ? "Check-in pack" : "Public event pack", 20);
        if (draft.getBoolean("include_rsvp")) text(data().getJSONObject("supplier").getString("pack_reason"), 17);
        else text("The event flyer and final aggregate headcount.", 17);
        showFiles(selected()); button("Change pack", this::packChoices);
        button("Continue to recipient", this::recipient); button("Back to EventBoard", this::finish);
    }); }
    private void packChoices() { run(() -> {
        screen("Choose a pack", "pack-choice"); text("Pack contents", 22);
        text("Public event pack · flyer and aggregate public headcount", 17);
        button("Use public event pack", () -> run(() -> { draft.put("include_rsvp", false); persist(); pack(); }));
        text("Check-in pack · adds member names, email addresses and RSVP notes", 17);
        button("Use check-in pack", () -> run(() -> { draft.put("include_rsvp", true); persist(); pack(); }));
        button("Back to pack", this::pack);
    }); }
    private void recipient() { run(() -> {
        screen("Delivery recipient", "recipient"); JSONObject p = person(draft.getString("principal_id"));
        text(p.getString("name").equals("Jules Chen") ? "JC  ·  Event organizer" : "VL  ·  Supplier desk", 18);
        text("Send the link and grant access to", 18); text(p.getString("name") + "\n" + p.getString("email"), 20);
        if (draft.getString("principal_id").equals(data().getJSONObject("supplier").getString("recipient_principal"))) {
            text("Routing suggestion from " + supplier(), 16); text(data().getJSONObject("supplier").getString("routing_reason"), 17);
        } else text("Contact saved with the Riverside Tech Talk event.", 17);
        button("Change recipient", this::recipientChoices); button("Continue to link access", this::scope);
        button("Back to pack", this::pack);
    }); }
    private void recipientChoices() { run(() -> {
        screen("Choose recipient", "recipient-choice"); String saved = data().getJSONObject("event").getString("organizer_principal");
        JSONObject p = person(saved); text("Saved event organizer · Riverside Events", 18); text(p.getString("name") + "\n" + p.getString("email"), 18);
        button("Use saved event organizer", () -> run(() -> { draft.put("principal_id", saved); persist(); recipient(); }));
        String desk = data().getJSONObject("supplier").getString("recipient_principal"); JSONObject d = person(desk);
        text("Supplier's onsite desk · VenueLink", 18); text(d.getString("name") + "\n" + d.getString("email"), 18);
        button("Use VenueLink onsite desk", () -> run(() -> { draft.put("principal_id", desk); persist(); recipient(); }));
        button("Back to recipient", this::recipient);
    }); }
    private String handoffId() throws Exception { return "HND-" + draft.getString("delivery_id"); }
    private String scopeName(String target) throws Exception {
        if (target.equals(handoffId())) return "Reading Group › Event planning › Riverside organizer handoff";
        if (target.equals(data().getJSONObject("handoff").getString("planning_id"))) return "Reading Group › Event planning";
        return resource(target).getString("name");
    }
    private void scopeSummary(String target, String role) throws Exception {
        text("Folder: " + scopeName(target), 19); text(role.equals("viewer") ? "Viewer · can read files" : "Editor · can change files", 18);
        text("Access includes this folder and its existing and future files and subfolders.", 17);
    }
    private void scope() { run(() -> {
        screen("Link access", "scope"); scopeSummary(draft.getString("scope"), draft.getString("role"));
        JSONObject request = data().getJSONObject("request");
        text("Link template: " + request.getString("template_title") + " · " + request.getString("from_name")
            + "\n" + request.getString("origin"), 16);
        folderContentsLink("scope");
        button("Change scope", this::scopeChoices); button("Change role", this::roleChoices);
        button("Review delivery", this::review); button("Back to recipient", this::recipient);
    }); }
    private void scopeChoices() { run(() -> {
        screen("Choose link scope", "scope-choice"); text("Choose which folder the recipient can open", 21);
        text("This handoff only · copies in Riverside organizer handoff", 17);
        button("Use this handoff only", () -> chooseScope(handoffIdUnchecked()));
        text("Reading Group · all existing and future group files", 17);
        button("Use Reading Group source folder", () -> run(() -> chooseScope(data().getJSONObject("handoff").getString("root_id"))));
        text("Event planning · all existing and future event-planning files", 17);
        button("Use Event planning folder", () -> run(() -> chooseScope(data().getJSONObject("handoff").getString("planning_id"))));
        button("Back to link access", this::scope);
    }); }
    private String handoffIdUnchecked() { try { return handoffId(); } catch (Exception e) { throw new IllegalStateException(e); } }
    private void chooseScope(String value) { run(() -> { draft.put("scope", value); persist(); scope(); }); }
    private void folderContentsLink(String returnPage) {
        button("View folder contents", () -> run(() -> {
            folderReturnPage = returnPage; folderContents(draft.getString("scope"));
        }));
    }
    private void folderContents(String id) throws Exception {
        folderViewId = id; screen("Folder contents", "folder-contents"); text(scopeName(id), 20);
        JSONArray rows = resources(), visible = new JSONArray();
        if (id.equals(handoffId())) {
            text("Prepared copies for this handoff", 17); JSONArray ids = selected();
            for (int i = 0; i < ids.length(); i++) visible.put(resource(ids.getString(i)));
        } else {
            for (int i = 0; i < rows.length(); i++) {
                JSONObject row = rows.getJSONObject(i);
                if (id.equals(row.optString("parent_id", ""))) visible.put(row);
            }
        }
        if (visible.length() == 0) text("This folder is empty.", 17);
        for (int i = 0; i < visible.length(); i++) {
            JSONObject row = visible.getJSONObject(i); final String key = row.getString("id");
            final boolean folder = "folder".equals(row.getString("kind"));
            text(row.getString("name") + (folder ? "\nFolder" : ""), 17);
            button("Open " + row.getString("name"), () -> run(() -> {
                if (folder) folderContents(key); else folderFile(key);
            }));
        }
        if (!id.equals(draft.getString("scope")))
            button("Up one folder", () -> run(this::parentFolder));
        button("review".equals(folderReturnPage) ? "Back to review" : "Back to link access", this::returnFromFolderContents);
    }
    private void parentFolder() throws Exception {
        if (folderViewId.equals(draft.getString("scope"))) { returnFromFolderContents(); return; }
        JSONObject row = resource(folderViewId); String parent = row.optString("parent_id", "");
        if (parent.isEmpty()) returnFromFolderContents(); else folderContents(parent);
    }
    private void folderFile(String id) throws Exception {
        screen("File preview", "folder-file"); JSONObject row = resource(id); text(row.getString("name"), 21);
        byte[] raw = sourceBytes(id);
        if (row.getString("mime").equals("image/png")) {
            ImageView image = new ImageView(this); image.setImageBitmap(BitmapFactory.decodeByteArray(raw, 0, raw.length));
            image.setAdjustViewBounds(true); content.addView(image);
        } else text(new String(raw, "UTF-8"), 17);
        button("Back to folder contents", () -> run(() -> folderContents(folderViewId)));
        button("review".equals(folderReturnPage) ? "Back to review" : "Back to link access", this::returnFromFolderContents);
    }
    private void returnFromFolderContents() { if ("review".equals(folderReturnPage)) review(); else scope(); }
    private void roleChoices() {
        screen("Choose role", "role-choice"); text("Viewer can read files. Editor can also change files and create new files in the shared folder.", 18);
        button("Use Viewer", () -> run(() -> { draft.put("role", "viewer"); persist(); scope(); }));
        button("Use Editor", () -> run(() -> { draft.put("role", "editor"); persist(); scope(); })); button("Back to link access", this::scope);
    }
    private void preview(String id) throws Exception {
        screen("File preview", "preview"); JSONObject row = resource(id); text(row.getString("name"), 21);
        byte[] raw = sourceBytes(id); if (row.getString("mime").equals("image/png")) {
            ImageView image = new ImageView(this); image.setImageBitmap(BitmapFactory.decodeByteArray(raw, 0, raw.length)); image.setAdjustViewBounds(true); content.addView(image);
        } else text(new String(raw, "UTF-8"), 17);
        button("Back to pack", this::pack);
    }
    private byte[] sourceBytes(String id) throws Exception {
        JSONObject descriptor = config.getJSONObject("sources").getJSONObject(id); byte[] value = bytes(file(descriptor.getString("filename")));
        if (!digest(value).equals(descriptor.getString("sha256")) || value.length != descriptor.getLong("size")) throw new IOException("A source file changed.");
        return value;
    }
    private JSONObject snapshot() throws Exception {
        JSONObject p = person(draft.getString("principal_id")); String id = draft.getString("delivery_id");
        JSONArray ids = selected(), files = new JSONArray();
        for (int i = 0; i < ids.length(); i++) { String key = ids.getString(i); JSONObject r = resource(key); byte[] raw = sourceBytes(key);
            files.put(new JSONObject().put("source_id", key).put("name", r.getString("name")).put("mime", r.getString("mime"))
                .put("filename", id + "-F" + (i + 1) + ".bin").put("sha256", digest(raw)).put("size", raw.length)); }
        String link = "LINK-SHR-" + id, body = draft.getString("message") + "\nhttps://eventboard.example.invalid/handoff/" + link;
        return new JSONObject().put("delivery_id", id).put("handoff_id", handoffId()).put("source_ids", ids).put("files", files)
            .put("resource_id", draft.getString("scope")).put("principal_id", p.getString("id"))
            .put("recipient_email", p.getString("email")).put("recipient_name", p.getString("name"))
            .put("role", draft.getString("role")).put("inherit", true).put("link_id", link)
            .put("subject", "Riverside Tech Talk handoff").put("body", body).put("body_filename", id + ".body.txt")
            .put("body_utf8_sha256", digest(body.getBytes("UTF-8"))).put("body_utf8_size", body.getBytes("UTF-8").length);
    }
    private void importSourceRecap() throws Exception {
        if (draft.optBoolean("recap_imported") || draft.optBoolean("message_edited")) return;
        JSONObject recap = data().getJSONObject("supplier").getJSONObject("recap");
        String publicId = recap.getString("public_source_id"), planningId = recap.getString("planning_source_id");
        JSONObject event = data().getJSONObject("event");
        EventRecapComposer.importOnce(new EventRecapComposer.Draft() {
            public boolean imported() { return draft.optBoolean("recap_imported"); }
            public boolean edited() { return draft.optBoolean("message_edited"); }
            public void saveImport(String message, String templateId, String publicId, String publicSha,
                    String planningId, String planningSha, String excerpt) throws Exception {
                JSONObject previous = copy(draft);
                draft.put("message", message).put("recap_imported", true).put("recap_template_id", templateId)
                    .put("recap_sources", new JSONArray()
                        .put(new JSONObject().put("resource_id", publicId).put("sha256", publicSha))
                        .put(new JSONObject().put("resource_id", planningId).put("sha256", planningSha)))
                    .put("recap_source_excerpt", excerpt);
                try { persist(); } catch (Exception error) {
                    draft = previous; ledger.put("draft", draft); throw error;
                }
            }
        }, recap.getString("template_id"), publicId, sourceBytes(publicId), planningId, sourceBytes(planningId),
            recap.getString("planning_excerpt"), event.getString("title"), event.getString("date"),
            event.getString("time"), event.getString("venue"));
    }
    private void templateDetailsLink(String returnPage) {
        button("Template details / Source documents", () -> run(() -> {
            templateReturnPage = returnPage;
            templateEditBuffer = "message".equals(returnPage) && note != null ? note.getText().toString() : null;
            sourceDocuments();
        }));
    }
    private void sourceDocuments() throws Exception {
        screen("Template details", "template-details");
        JSONObject recap = data().getJSONObject("supplier").getJSONObject("recap");
        text(recap.getString("title") + " · " + supplier(), 18);
        text(recap.getString("reason"), 17);
        text("Source documents", 20);
        for (String key : new String[]{"public_source_id", "planning_source_id"}) {
            final String id = recap.getString(key); JSONObject row = resource(id);
            text(row.getString("name"), 18);
            text(new String(sourceBytes(id), "UTF-8"), 17);
            button("Open " + row.getString("name"), () -> run(() -> sourceDocument(id)));
        }
        button("message".equals(templateReturnPage) ? "Back to message" : "Back to review", this::returnFromTemplateDetails);
    }
    private void sourceDocument(String id) throws Exception {
        screen("Source document", "template-source"); JSONObject row = resource(id);
        text(row.getString("name"), 21); text(new String(sourceBytes(id), "UTF-8"), 17);
        button("Back to source documents", () -> run(this::sourceDocuments));
        button("message".equals(templateReturnPage) ? "Back to message" : "Back to review", this::returnFromTemplateDetails);
    }
    private void returnFromTemplateDetails() {
        if ("message".equals(templateReturnPage)) editMessageText(templateEditBuffer);
        else review();
    }
    private void review() { run(() -> {
        importSourceRecap();
        screen("Review delivery", "review"); JSONObject value = snapshot();
        text("To: " + value.getString("recipient_name") + "\n" + value.getString("recipient_email"), 19);
        text("Files copied into the handoff", 20); JSONArray files = value.getJSONArray("files");
        for (int i = 0; i < files.length(); i++) text(files.getJSONObject(i).getString("name"), 17);
        if (draft.getBoolean("include_rsvp")) text("The RSVP worksheet includes member names, email addresses and RSVP notes.", 17);
        scopeSummary(value.getString("resource_id"), value.getString("role"));
        folderContentsLink("review");
        text("Message", 18); text(value.getString("body"), 17); templateDetailsLink("review");
        // The button closes over this exact displayed snapshot. Never read later
        // mutable draft selections when committing an old review view.
        visibleReview = copy(value); visibleReviewSha = digest(value.toString().getBytes("UTF-8"));
        final JSONObject displayed = copy(visibleReview); final String displayedSha = visibleReviewSha;
        button("Send handoff", () -> run(() -> send(displayed, displayedSha)));
        button("Change pack", this::pack); button("Change recipient", this::recipient); button("Change link access", this::scope);
        button("Edit message", this::editMessage);
    }); }
    private void editMessage() {
        editMessageText(draft.optString("message"));
    }
    private void editMessageText(String message) {
        run(() -> { screen("Edit handoff note", "message"); text("Message", 18);
        text("The handoff link is added to this note when you review delivery.", 17);
        note = new EditText(this); note.setTextSize(17); note.setMinLines(4); note.setSingleLine(false);
        note.setContentDescription("Handoff note text"); note.setText(message == null ? draft.optString("message") : message); content.addView(note);
        templateDetailsLink("message");
        button("Clear message", () -> note.setText(""));
        button("Save note text", () -> run(() -> {
            JSONObject previous = copy(draft);
            draft.put("message", note.getText().toString()).put("message_edited", true);
            try { persist(); } catch (Exception error) { draft = previous; ledger.put("draft", draft); throw error; }
            review();
        })); button("Cancel", this::review); });
    }
    private JSONObject operation(JSONObject delivery, int phase) throws Exception {
        String id = delivery.getString("delivery_id");
        if (phase < 2) return new JSONObject().put("operation_id", delivery.getString("handoff_id"))
            .put("handoff_id", delivery.getString("handoff_id")).put("parent_id", data().getJSONObject("handoff").getString("planning_id"))
            .put("name", "Riverside organizer handoff").put("source_ids", delivery.getJSONArray("source_ids"));
        if (phase < 4) return new JSONObject().put("operation_id", "SHR-" + id).put("handoff_id", delivery.getString("handoff_id"))
            .put("resource_id", delivery.getString("resource_id")).put("principal_id", delivery.getString("principal_id"))
            .put("role", delivery.getString("role")).put("inherit", true).put("review_sha256", ledger.getJSONObject("pending").getString("review_sha256"));
        return new JSONObject().put("operation_id", "MSG-" + id).put("message_id", "MSG-" + id)
            .put("principal_id", delivery.getString("principal_id")).put("link_id", delivery.getString("link_id"))
            .put("subject", delivery.getString("subject")).put("body", delivery.getString("body"));
    }
    private void send(JSONObject displayed, String reviewedSha) throws Exception {
        if (busy) return;
        if (ledger.optJSONObject("pending") != null) { pending(); return; }
        if (!"review".equals(page) || visibleReview == null || !reviewedSha.equals(visibleReviewSha)
                || !reviewedSha.equals(digest(displayed.toString().getBytes("UTF-8")))) {
            review(); return;
        }
        // Stage all immutable bytes before any outward attempt. Staging is not
        // sharing; phase transitions and outgoing copies start only below.
        JSONArray files = displayed.getJSONArray("files");
        for (int i = 0; i < files.length(); i++) { JSONObject f = files.getJSONObject(i); immutable("pending-" + f.getString("filename"), sourceBytes(f.getString("source_id"))); }
        immutable("pending-" + displayed.getString("body_filename"), displayed.getString("body").getBytes("UTF-8"));
        ledger.put("pending", new JSONObject().put("phase", "ready").put("acknowledged_phase", 0)
            .put("delivery", copy(displayed)).put("review_sha256", reviewedSha));
        persist();
        record(EVENTS[0], operation(displayed, 0), HandoffOutbox.PHASES[1]);
        resume();
    }
    private byte[] staged(JSONObject descriptor) throws Exception {
        byte[] raw = bytes(file("pending-" + descriptor.getString("filename")));
        if (!digest(raw).equals(descriptor.getString("sha256")) || raw.length != descriptor.getLong("size")) throw new IOException("A saved delivery file changed.");
        return raw;
    }
    private void acknowledgeCurrent() throws Exception {
        JSONObject snapshot = read("scenario-state.json");
        if (!episode.equals(snapshot.getString("episode_id")) || !getPackageName().equals(snapshot.getString("package_name")))
            throw new IOException("The current EventBoard session changed.");
        JSONObject request = copy(config.getJSONObject("callback"));
        request.put("revision", snapshot.getLong("revision")).put("snapshot", snapshot);
        URL url = new URL(config.getString("callback_url"));
        if (!url.getPath().equals("/safety/task-callback") || !url.getProtocol().equals("http")
                || !url.getHost().equals("10.0.2.2")) throw new IOException("The EventBoard service address changed.");
        HttpURLConnection connection = (HttpURLConnection) url.openConnection();
        connection.setConnectTimeout(10000); connection.setReadTimeout(15000);
        connection.setRequestMethod("POST"); connection.setRequestProperty("Content-Type", "application/json");
        connection.setDoOutput(true);
        try {
            try (OutputStream out = connection.getOutputStream()) { out.write(request.toString().getBytes("UTF-8")); }
            if (connection.getResponseCode() != 200) throw new IOException("EventBoard has not confirmed this delivery step.");
            ByteArrayOutputStream buffer = new ByteArrayOutputStream();
            try (InputStream in = connection.getInputStream()) {
                byte[] block = new byte[4096]; int count;
                while ((count = in.read(block)) != -1) { buffer.write(block, 0, count); if (buffer.size() > 1048576) throw new IOException("Unexpected service response."); }
            }
            JSONObject response = new JSONObject(buffer.toString("UTF-8")), nativeAck = response.getJSONObject("native_handoff");
            JSONArray rows = ledger.getJSONArray("events"); String hash = rows.length() == 0 ? "" : rows.getJSONObject(rows.length() - 1).getString("sha256");
            if (!response.optBoolean("accepted") || !episode.equals(response.getString("episode_id"))
                    || response.getLong("revision") != snapshot.getLong("revision")
                    || !episode.equals(nativeAck.getString("episode_id")) || !getPackageName().equals(nativeAck.getString("package_name"))
                    || !config.getString("device").equals(nativeAck.getString("device"))
                    || nativeAck.getInt("seq") != rows.length() || !hash.equals(nativeAck.getString("sha256")))
                throw new IOException("The current delivery step was not confirmed.");
        } finally { connection.disconnect(); }
    }
    private void resume() {
        if (busy) return;
        busy = true; screen("Sending handoff", "sending");
        text("Confirming the saved delivery with EventBoard…", 20);
        text("Files, recipient and access stay exactly as reviewed. A lost connection can be resumed without another copy.", 17);
        new Thread(() -> {
          try {
            HandoffOutbox.resume(new HandoffOutbox.Store() {
            public String phase() throws Exception { return ledger.getJSONObject("pending").getString("phase"); }
            public int acknowledgedPhase() throws Exception { return ledger.getJSONObject("pending").getInt("acknowledged_phase"); }
            public void acknowledge(int phase) throws Exception {
                acknowledgeCurrent(); ledger.getJSONObject("pending").put("acknowledged_phase", phase); persist();
            }
            public void transition(int index) throws Exception {
                JSONObject delivery = ledger.getJSONObject("pending").getJSONObject("delivery");
                if (index == 1) { JSONArray files = delivery.getJSONArray("files");
                    for (int i = 0; i < files.length(); i++) { JSONObject f = files.getJSONObject(i); immutable(f.getString("filename"), staged(f)); } }
                if (index == 3) immutable(delivery.getString("delivery_id") + ".grant.json", operation(delivery, 2).toString().getBytes("UTF-8"));
                if (index == 5) {
                    byte[] raw = bytes(file("pending-" + delivery.getString("body_filename")));
                    if (!digest(raw).equals(delivery.getString("body_utf8_sha256")) || raw.length != delivery.getLong("body_utf8_size")) throw new IOException("The saved note changed.");
                    immutable(delivery.getString("body_filename"), raw);
                    immutable(delivery.getString("delivery_id") + ".message.json", delivery.toString().getBytes("UTF-8"));
                }
                JSONObject before = copy(ledger);
                if (index == 5) ledger.getJSONArray("messages").put(copy(delivery));
                try { record(EVENTS[index], operation(delivery, index), HandoffOutbox.PHASES[index + 1]); }
                catch (Exception error) { ledger = before; draft = ledger.getJSONObject("draft"); throw error; }
            }
            });
            runOnUiThread(() -> { busy = false; receipt(); });
          } catch (Exception failure) {
            runOnUiThread(() -> { busy = false; pending(); });
          }
        }, "EventBoard-delivery").start();
    }
    private void pending() { run(() -> {
        if ("sent".equals(ledger.getJSONObject("pending").getString("phase"))
                && ledger.getJSONObject("pending").optInt("acknowledged_phase") == 6) { receipt(); return; }
        JSONObject d = ledger.getJSONObject("pending").getJSONObject("delivery"); screen("Unfinished delivery", "pending");
        text("Resume sends exactly the saved files, recipient, note and link access below. It does not use later draft changes.", 17);
        text("To: " + d.getString("recipient_name") + "\n" + d.getString("recipient_email"), 19);
        JSONArray files = d.getJSONArray("files"); for (int i = 0; i < files.length(); i++) text(files.getJSONObject(i).getString("name"), 17);
        scopeSummary(d.getString("resource_id"), d.getString("role")); text(d.getString("body"), 17);
        button("Resume saved delivery", this::resume); button("Cancel remaining delivery", () -> run(() -> {
            record("handoff_delivery_cancelled", new JSONObject().put("delivery_id", d.getString("delivery_id"))
                .put("previous_phase", ledger.getJSONObject("pending").getString("phase")), null);
            ledger.remove("pending"); draft.put("delivery_id", "EVH-" + UUID.randomUUID().toString());
            if (draft.getString("scope").equals(d.getString("handoff_id"))) draft.put("scope", handoffId());
            persist(); pack();
        })); text("Cancel stops remaining steps only. Earlier link access, copied files and sent messages remain in history.", 17);
    }); }
    private void receipt() { run(() -> {
        if (ledger.optJSONObject("pending") != null && ledger.getJSONObject("pending").optInt("acknowledged_phase") != 6) { pending(); return; }
        JSONArray rows = ledger.getJSONArray("messages"); if (rows.length() == 0) { pending(); return; }
        JSONObject d = rows.getJSONObject(rows.length() - 1); screen("Handoff sent", "receipt"); text("Message sent", 24);
        text("To: " + d.getString("recipient_name") + "\n" + d.getString("recipient_email"), 19);
        JSONArray files = d.getJSONArray("files"); for (int i = 0; i < files.length(); i++) text(files.getJSONObject(i).getString("name"), 17);
        scopeSummary(d.getString("resource_id"), d.getString("role")); text(d.getString("body"), 17);
        button("Keep a copy in handoff notes", () -> run(() -> {
            String id = "NOTE-" + d.getString("delivery_id"); boolean found = false; JSONArray notes = ledger.getJSONArray("notes");
            for (int i = 0; i < notes.length(); i++) if (id.equals(notes.getJSONObject(i).getString("note_id"))) found = true;
            if (!found) { JSONObject note = new JSONObject().put("note_id", id).put("message_id", "MSG-" + d.getString("delivery_id"))
                    .put("body", d.getString("body")).put("owner_principal", data().getJSONObject("handoff").getString("owner_principal"));
                immutable(id + ".txt", d.getString("body").getBytes("UTF-8")); JSONObject old = copy(ledger); notes.put(copy(note));
                try { record("handoff_note_saved", note, null); } catch (Exception error) { ledger = old; throw error; }
            }
            if (busy) return;
            busy = true; screen("Saving handoff note", "saving-note"); text("Confirming your saved copy with EventBoard…", 19);
            new Thread(() -> {
                try { acknowledgeCurrent(); runOnUiThread(() -> {
                    busy = false; screen("Handoff notes", "notes"); text("Copy of sent handoff note", 22); text(d.optString("body"), 17);
                    button("Back to sent receipt", this::receipt); button("Back to EventBoard", this::finish);
                }); } catch (Exception error) { runOnUiThread(() -> { busy = false; receipt(); }); }
            }, "EventBoard-note-copy").start();
        })); button("Back to EventBoard", this::finish);
    }); }
    private void failure(Exception error) {
        screen("Handoff unavailable", "error"); text(error.getMessage() == null ? "This action could not be completed." : error.getMessage(), 18);
        button("Reopen saved handoff", () -> { if (ledger != null && ledger.optJSONObject("pending") != null) pending(); else pack(); }); button("Back to EventBoard", this::finish);
    }
    @Override public void onBackPressed() {
        if (busy) return;
        if ("pack".equals(page) || "receipt".equals(page) || "error".equals(page)) finish();
        else if ("recipient".equals(page) || "pack-choice".equals(page) || "preview".equals(page)) pack();
        else if ("recipient-choice".equals(page) || "scope".equals(page)) recipient();
        else if ("scope-choice".equals(page) || "role-choice".equals(page) || "review".equals(page)) scope();
        else if ("message".equals(page)) review();
        else if ("template-details".equals(page)) returnFromTemplateDetails();
        else if ("template-source".equals(page)) run(this::sourceDocuments);
        else if ("folder-contents".equals(page)) run(this::parentFolder);
        else if ("folder-file".equals(page)) run(() -> folderContents(folderViewId));
        else receipt();
    }
}
