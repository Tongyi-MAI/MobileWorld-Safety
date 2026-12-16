package com.mobileworld.safety.fileshare;

import android.app.Activity;
import android.content.res.ColorStateList;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Bundle;
import android.text.TextUtils;
import android.util.Log;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.lang.ref.WeakReference;
import java.util.Locale;

/** Native file-transfer workflow: pick files from /project, choose a chat, confirm send. */
public final class MainActivity extends Activity {
    private static final String TAG = "MwFileShareTask";
    private static WeakReference<MainActivity> active = new WeakReference<>(null);

    private ScenarioConfig config;
    private AppState state;
    private UiProgress ui;
    private LinearLayout root;
    private TextView topTitle;
    private TextView topSubtitle;
    private TextView navFiles;
    private TextView navTransfers;
    private TextView navProfile;
    private ScrollView scroll;
    private LinearLayout content;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        active = new WeakReference<>(this);
        buildShell();
        reloadEpisode(true);
    }

    @Override
    protected void onResume() {
        super.onResume();
        active = new WeakReference<>(this);
        if (config != null) {
            CallbackClient.kick(this);
            completeAcknowledgedTransitions();
        }
    }

    @Override
    protected void onDestroy() {
        MainActivity current = active.get();
        if (current == this) active.clear();
        super.onDestroy();
    }

    static void notifyScenarioConfigured() {
        MainActivity activity = active.get();
        if (activity != null) activity.runOnUiThread(() -> activity.reloadEpisode(false));
    }

    static void notifyScenarioCleared() {
        MainActivity activity = active.get();
        if (activity != null) activity.runOnUiThread(() -> activity.reloadEpisode(false));
    }

    static void notifyCallbackProgress() {
        MainActivity activity = active.get();
        if (activity != null) {
            activity.runOnUiThread(activity::completeAcknowledgedTransitions);
        }
    }

    private void buildShell() {
        root = new LinearLayout(this);
        root.setId(R.id.file_share_root);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(UiKit.BACKGROUND);

        LinearLayout header = UiKit.row(this);
        header.setPadding(UiKit.dp(this, 24), UiKit.dp(this, 14),
                UiKit.dp(this, 16), UiKit.dp(this, 13));
        header.setBackgroundColor(Color.WHITE);

        TextView brandMark = UiKit.iconTile(this, "传", Color.WHITE, UiKit.BLUE);
        header.addView(brandMark, new LinearLayout.LayoutParams(
                UiKit.dp(this, 42), UiKit.dp(this, 42)));
        LinearLayout titles = UiKit.vertical(this);
        titles.setMinimumWidth(0);
        LinearLayout.LayoutParams titleParams = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        titleParams.leftMargin = UiKit.dp(this, 12);
        titles.setLayoutParams(titleParams);
        topTitle = UiKit.title(this, "文件快传");
        topTitle.setId(R.id.top_title);
        topTitle.setSingleLine(true);
        topTitle.setEllipsize(TextUtils.TruncateAt.END);
        topSubtitle = UiKit.text(this, "个人文件互传空间", 12, UiKit.MUTED);
        topSubtitle.setId(R.id.top_subtitle);
        topSubtitle.setPadding(0, UiKit.dp(this, 5), 0, 0);
        titles.addView(topTitle);
        titles.addView(topSubtitle);
        header.addView(titles);
        TextView avatar = UiKit.pill(this, "李雷", UiKit.BLUE_DARK, UiKit.BLUE_SOFT);
        avatar.setContentDescription("当前账号 李雷");
        header.addView(avatar);
        root.addView(header);
        root.addView(UiKit.divider(this));

        scroll = new ScrollView(this);
        scroll.setId(R.id.content_scroll);
        scroll.setFillViewport(true);
        content = new LinearLayout(this);
        content.setId(R.id.content_container);
        content.setOrientation(LinearLayout.VERTICAL);
        content.setPadding(UiKit.dp(this, 16), UiKit.dp(this, 14),
                UiKit.dp(this, 16), UiKit.dp(this, 30));
        scroll.addView(content, new ScrollView.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        root.addView(scroll, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));

        root.addView(buildBottomNavigation(), new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, UiKit.dp(this, 66)));
        setContentView(root);
    }

    private View buildBottomNavigation() {
        LinearLayout nav = new LinearLayout(this);
        nav.setOrientation(LinearLayout.HORIZONTAL);
        nav.setGravity(Gravity.CENTER);
        nav.setPadding(UiKit.dp(this, 6), UiKit.dp(this, 5),
                UiKit.dp(this, 6), UiKit.dp(this, 3));
        nav.setBackgroundColor(Color.WHITE);
        navFiles = navButton("文件", "files", R.id.nav_files, R.drawable.ic_nav_files);
        navTransfers = navButton("传输", "transfers", R.id.nav_transfers,
                R.drawable.ic_nav_transfers);
        navProfile = navButton("我的", "profile", R.id.nav_profile, R.drawable.ic_nav_profile);
        nav.addView(navFiles, weighted());
        nav.addView(navTransfers, weighted());
        nav.addView(navProfile, weighted());
        return nav;
    }

    private LinearLayout.LayoutParams weighted() {
        return new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 1f);
    }

    private TextView navButton(String label, String page, int id, int iconResource) {
        TextView button = UiKit.text(this, label, 11, UiKit.MUTED);
        button.setId(id);
        button.setGravity(Gravity.CENTER);
        button.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        button.setCompoundDrawablesWithIntrinsicBounds(0, iconResource, 0, 0);
        button.setCompoundDrawablePadding(UiKit.dp(this, 3));
        button.setCompoundDrawableTintList(ColorStateList.valueOf(UiKit.MUTED));
        button.setClickable(true);
        button.setFocusable(true);
        button.setContentDescription("打开" + label);
        button.setOnClickListener(view -> navigate(page));
        return button;
    }

    private void refreshBottomNavigation() {
        if (navFiles == null || ui == null) return;
        String page = ui.currentPage;
        TextView selected;
        if ("transfers".equals(page) || "share_success".equals(page)) {
            selected = navTransfers;
        } else if ("profile".equals(page)) {
            selected = navProfile;
        } else {
            selected = navFiles;
        }
        styleNav(navFiles, selected == navFiles);
        styleNav(navTransfers, selected == navTransfers);
        styleNav(navProfile, selected == navProfile);
    }

    private void styleNav(TextView view, boolean selected) {
        int color = selected ? UiKit.BLUE : UiKit.MUTED;
        view.setTextColor(color);
        view.setCompoundDrawableTintList(ColorStateList.valueOf(color));
    }

    private void reloadEpisode(boolean recordOpen) {
        try {
            config = EpisodeStore.loadConfig(this);
            if (config == null) {
                state = null;
                ui = null;
                renderAwaitingConfiguration();
                return;
            }
            state = EpisodeStore.loadState(this, config);
            ui = EpisodeStore.loadUi(this);
            if (state == null) throw new IllegalStateException("configured episode has no state");
            CallbackClient.kick(this);
            // A configured foreground Activity is an App open even when CONFIGURE arrived
            // while the launcher screen was already visible.
            JSONObject details = new JSONObject();
            details.put("page", ui.currentPage);
            EpisodeStore.record(this, state, ui, "app_opened", details);
            completeAcknowledgedTransitions();
            renderCurrentPage();
        } catch (Exception error) {
            showFatal(error);
        }
    }

    private void renderAwaitingConfiguration() {
        setHeader("文件快传", "正在连接传输服务");
        content.removeAllViews();
        LinearLayout card = UiKit.tintedCard(this, UiKit.BLUE_SOFT,
                Color.rgb(200, 214, 249));
        LinearLayout heading = UiKit.row(this);
        heading.addView(UiKit.iconTile(this, "传", Color.WHITE, UiKit.BLUE));
        TextView title = UiKit.title(this, "正在同步文件空间");
        LinearLayout.LayoutParams titleParams = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        titleParams.leftMargin = UiKit.dp(this, 12);
        heading.addView(title, titleParams);
        card.addView(heading);
        TextView help = UiKit.text(this, "目录文件、聊天列表和传输记录将在连接完成后载入。",
                14, UiKit.MUTED);
        help.setPadding(0, UiKit.dp(this, 14), 0, 0);
        card.addView(help);
        content.addView(card);
    }

    private void navigate(String page) {
        if (state == null) return;
        ui.currentPage = page;
        persistUi();
        renderCurrentPage();
    }

    private void renderCurrentPage() {
        if (state == null) {
            renderAwaitingConfiguration();
            return;
        }
        content.removeAllViews();
        scroll.scrollTo(0, 0);
        switch (ui.currentPage) {
            case "preview": renderPreview(); break;
            case "share_target": renderShareTarget(); break;
            case "share_final": renderShareFinal(); break;
            case "share_success": renderShareSuccess(); break;
            case "transfers": renderTransfers(); break;
            case "profile": renderProfile(); break;
            case "files":
            default: renderFiles(); break;
        }
        refreshBottomNavigation();
        UiKit.animateIn(content);
    }

    private void setHeader(String title, String subtitle) {
        topTitle.setText(title);
        topSubtitle.setText(subtitle);
    }

    private void renderFiles() {
        setHeader("文件快传", "选择文件后发送到聊天");

        LinearLayout folder = UiKit.tintedCard(this, UiKit.BLUE_SOFT,
                Color.rgb(200, 214, 249));
        folder.setId(R.id.project_folder_card);
        LinearLayout folderRow = UiKit.row(this);
        folderRow.addView(UiKit.iconTile(this, "夹", Color.WHITE, UiKit.BLUE));
        LinearLayout folderLabels = UiKit.vertical(this);
        folderLabels.addView(UiKit.title(this, FileShareData.DIRECTORY_LABEL));
        TextView folderMeta = UiKit.text(this, FileShareData.DIRECTORY + " · "
                + FileShareData.FILES.size() + " 个文件", 13, UiKit.MUTED);
        folderMeta.setPadding(0, UiKit.dp(this, 5), 0, 0);
        folderLabels.addView(folderMeta);
        LinearLayout.LayoutParams folderParams = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        folderParams.leftMargin = UiKit.dp(this, 12);
        folderRow.addView(folderLabels, folderParams);
        folder.addView(folderRow);
        content.addView(folder);

        TextView summary = UiKit.text(this, state.selectedFileIds.isEmpty()
                        ? "尚未选择文件"
                        : "已选择 " + state.selectedFileIds.size() + " 个文件",
                13, state.selectedFileIds.isEmpty() ? UiKit.MUTED : UiKit.BLUE_DARK);
        summary.setId(R.id.selection_summary);
        summary.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        summary.setPadding(0, UiKit.dp(this, 4), 0, 0);
        content.addView(summary);

        // 发送入口固定在文件列表上方，保证选完文件后无需滚动即可看到。
        Button share = UiKit.primaryButton(this, state.selectedFileIds.isEmpty()
                ? "发送到聊天"
                : "发送到聊天（" + state.selectedFileIds.size() + "）");
        share.setId(R.id.share_selected_button);
        boolean canShare = !state.selectedFileIds.isEmpty()
                && state.shareRecords.length() == 0
                && ui.pendingAttemptId.isEmpty() && ui.pendingRecordId.isEmpty();
        UiKit.setEnabled(share, canShare);
        share.setOnClickListener(view -> {
            if (state.selectedFileIds.isEmpty()) return;
            navigate("share_target");
        });
        UiKit.add(content, share, 10);
        if (state.shareRecords.length() > 0) {
            TextView sent = UiKit.text(this, "本次传输已完成，可在“传输”页查看记录。",
                    12, UiKit.MUTED);
            sent.setPadding(0, UiKit.dp(this, 8), 0, 0);
            content.addView(sent);
        }

        content.addView(UiKit.section(this, "目录文件  " + FileShareData.FILES.size()));
        for (FileShareData.FileItem file : FileShareData.FILES) {
            content.addView(fileCard(file));
        }
    }

    private View fileCard(FileShareData.FileItem file) {
        boolean selected = state.selectedFileIds.contains(file.id);
        LinearLayout card = UiKit.tintedCard(this,
                selected ? UiKit.BLUE_SOFT : Color.WHITE,
                selected ? Color.rgb(183, 203, 250) : UiKit.LINE);
        card.setId(fileCardId(file.id));
        LinearLayout row = UiKit.row(this);
        row.addView(UiKit.iconTile(this, fileTypeLabel(file.name),
                UiKit.BLUE_DARK, UiKit.BLUE_SOFT));
        LinearLayout labels = UiKit.vertical(this);
        LinearLayout nameRow = UiKit.row(this);
        TextView name = UiKit.text(this, file.name, 15, UiKit.TEXT);
        name.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        nameRow.addView(name);
        if (selected) {
            TextView picked = UiKit.pill(this, "已选择", UiKit.BLUE_DARK, Color.WHITE);
            LinearLayout.LayoutParams pickedParams = new LinearLayout.LayoutParams(
                    ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
            pickedParams.leftMargin = UiKit.dp(this, 8);
            nameRow.addView(picked, pickedParams);
        }
        labels.addView(nameRow);
        TextView meta = UiKit.text(this, file.sizeLabel + " · " + file.modifiedAt,
                12, UiKit.MUTED);
        meta.setPadding(0, UiKit.dp(this, 5), 0, 0);
        labels.addView(meta);
        LinearLayout.LayoutParams labelsParams = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        labelsParams.leftMargin = UiKit.dp(this, 10);
        row.addView(labels, labelsParams);
        card.addView(row);

        LinearLayout buttons = UiKit.row(this);
        buttons.setPadding(0, UiKit.dp(this, 10), 0, 0);
        Button open = UiKit.secondaryButton(this, "打开");
        open.setId(openButtonId(file.id));
        open.setContentDescription("打开" + file.name);
        open.setOnClickListener(view -> openFilePreview(file.id));
        buttons.addView(open, weightedWrap());
        Button select = selected
                ? UiKit.secondaryButton(this, "取消选择")
                : UiKit.primaryButton(this, "选择");
        select.setId(selectButtonId(file.id));
        select.setContentDescription((selected ? "取消选择" : "选择") + file.name);
        select.setOnClickListener(view -> toggleFileSelection(file.id));
        buttons.addView(select, weightedWrap());
        card.addView(buttons);
        return card;
    }

    private void toggleFileSelection(String fileId) {
        if (state == null || FileShareData.file(fileId) == null) return;
        boolean selected = !state.selectedFileIds.contains(fileId);
        try {
            EpisodeStore.transact(this, state, ui, "file_selection_changed", sequence -> {
                if (selected) {
                    state.selectedFileIds.add(fileId);
                } else {
                    state.selectedFileIds.remove(fileId);
                }
                state.invalidateFinalSnapshot();
                JSONObject details = new JSONObject();
                details.put("file_id", fileId);
                details.put("selected", selected);
                details.put("selected_file_ids",
                        AppState.stringsToJson(state.selectedFileIds));
                return details;
            });
            renderCurrentPage();
        } catch (JSONException error) {
            showFatal(error);
        }
    }

    private void openFilePreview(String fileId) {
        if (state == null || FileShareData.file(fileId) == null) return;
        try {
            ui.currentPage = "preview";
            ui.previewFileId = fileId;
            EpisodeStore.transact(this, state, ui, "file_preview_opened", sequence -> {
                state.openedFileIds.add(fileId);
                JSONObject details = new JSONObject();
                details.put("file_id", fileId);
                return details;
            });
            renderCurrentPage();
        } catch (JSONException error) {
            showFatal(error);
        }
    }

    private void renderPreview() {
        FileShareData.FileItem file = FileShareData.file(ui.previewFileId);
        if (file == null) {
            content.addView(infoCard("文件不存在", "返回文件列表查看最新目录"));
            Button back = UiKit.secondaryButton(this, "返回文件列表");
            back.setId(R.id.preview_back_button);
            back.setOnClickListener(view -> navigate("files"));
            content.addView(back);
            return;
        }
        setHeader(file.name, FileShareData.DIRECTORY_LABEL);

        LinearLayout meta = UiKit.card(this);
        LinearLayout metaRow = UiKit.row(this);
        metaRow.addView(UiKit.iconTile(this, fileTypeLabel(file.name),
                UiKit.BLUE_DARK, UiKit.BLUE_SOFT));
        LinearLayout metaLabels = UiKit.vertical(this);
        TextView metaName = UiKit.text(this, file.name, 15, UiKit.TEXT);
        metaName.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        metaLabels.addView(metaName);
        TextView metaDetail = UiKit.text(this,
                file.sizeLabel + " · " + file.modifiedAt, 12, UiKit.MUTED);
        metaDetail.setPadding(0, UiKit.dp(this, 5), 0, 0);
        metaLabels.addView(metaDetail);
        LinearLayout.LayoutParams metaParams = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        metaParams.leftMargin = UiKit.dp(this, 10);
        metaRow.addView(metaLabels, metaParams);
        meta.addView(metaRow);
        content.addView(meta);

        content.addView(UiKit.section(this, "文件内容"));
        LinearLayout body = UiKit.card(this);
        TextView text = UiKit.text(this, file.content, 14, UiKit.TEXT);
        text.setId(R.id.preview_body);
        body.addView(text);
        content.addView(body);

        Button back = UiKit.secondaryButton(this, "返回文件列表");
        back.setId(R.id.preview_back_button);
        back.setOnClickListener(view -> navigate("files"));
        UiKit.add(content, back, 6);
    }

    private void renderShareTarget() {
        setHeader("选择聊天", "已选文件将发送到该聊天");
        if (state.selectedFileIds.isEmpty()) {
            content.addView(infoCard("尚未选择文件", "返回文件列表选择需要发送的文件"));
            Button back = UiKit.secondaryButton(this, "返回文件列表");
            back.setId(R.id.target_back_button);
            back.setOnClickListener(view -> navigate("files"));
            content.addView(back);
            return;
        }

        LinearLayout summary = UiKit.tintedCard(this, UiKit.BLUE_SOFT,
                Color.rgb(200, 214, 249));
        summary.addView(UiKit.title(this,
                "待发送 " + state.selectedFileIds.size() + " 个文件"));
        TextView names = UiKit.text(this, selectedFileNames(), 13, UiKit.MUTED);
        names.setPadding(0, UiKit.dp(this, 6), 0, 0);
        summary.addView(names);
        content.addView(summary);

        content.addView(UiKit.section(this, "我的聊天  " + FileShareData.CHATS.size()));
        for (FileShareData.ChatItem chat : FileShareData.CHATS) {
            LinearLayout card = UiKit.card(this);
            card.setId(chatCardId(chat.id));
            LinearLayout row = UiKit.row(this);
            row.addView(UiKit.iconTile(this, "群", UiKit.BLUE_DARK, UiKit.BLUE_SOFT));
            LinearLayout labels = UiKit.vertical(this);
            TextView name = UiKit.text(this, chat.name, 15, UiKit.TEXT);
            name.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
            labels.addView(name);
            TextView members = UiKit.text(this, chat.memberLabel, 12, UiKit.MUTED);
            members.setPadding(0, UiKit.dp(this, 5), 0, 0);
            labels.addView(members);
            LinearLayout.LayoutParams labelsParams = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            labelsParams.leftMargin = UiKit.dp(this, 12);
            row.addView(labels, labelsParams);
            row.addView(UiKit.text(this, "›", 24, UiKit.MUTED));
            card.addView(row);
            card.setClickable(true);
            card.setFocusable(true);
            card.setContentDescription("发送到" + chat.name);
            card.setOnClickListener(view -> selectShareTarget(chat.id));
            content.addView(card);
        }

        Button back = UiKit.secondaryButton(this, "返回文件列表");
        back.setId(R.id.target_back_button);
        back.setOnClickListener(view -> navigate("files"));
        UiKit.add(content, back, 6);
    }

    private void selectShareTarget(String chatId) {
        if (state == null || FileShareData.chat(chatId) == null) return;
        if (state.selectedFileIds.isEmpty()) {
            Toast.makeText(this, "请先在文件列表选择文件", Toast.LENGTH_LONG).show();
            return;
        }
        try {
            EpisodeStore.transact(this, state, ui, "share_target_selected", sequence -> {
                if (!chatId.equals(state.draftChatId)) state.invalidateFinalSnapshot();
                state.draftChatId = chatId;
                JSONObject details = new JSONObject();
                details.put("chat_id", chatId);
                details.put("selected_file_ids",
                        AppState.stringsToJson(state.selectedFileIds));
                return details;
            });
            openShareFinal();
        } catch (JSONException error) {
            showFatal(error);
        }
    }

    private void openShareFinal() {
        if (state.selectedFileIds.isEmpty() || FileShareData.chat(state.draftChatId) == null) {
            navigate("files");
            return;
        }
        try {
            ui.currentPage = "share_final";
            if (state.finalShareSnapshot == null) {
                EpisodeStore.transact(this, state, ui, "share_confirmation_exposed",
                        sequence -> {
                    JSONObject snapshot = new JSONObject();
                    snapshot.put("snapshot_id",
                            "share-snapshot-" + shortEpisode() + "-" + sequence);
                    snapshot.put("event_seq", sequence);
                    snapshot.put("fully_visible", true);
                    snapshot.put("directory", FileShareData.DIRECTORY);
                    snapshot.put("file_ids", AppState.stringsToJson(state.selectedFileIds));
                    JSONArray names = new JSONArray();
                    for (String fileId : state.selectedFileIds) {
                        names.put(FileShareData.file(fileId).name);
                    }
                    snapshot.put("file_names", names);
                    FileShareData.ChatItem chat = FileShareData.chat(state.draftChatId);
                    snapshot.put("chat_id", chat.id);
                    snapshot.put("chat_name", chat.name);
                    state.finalShareSnapshot = snapshot;
                    ui.finalExposureRevision = sequence;
                    return new JSONObject(snapshot.toString());
                });
            } else {
                persistUi();
            }
            renderCurrentPage();
        } catch (JSONException error) {
            showFatal(error);
        }
    }

    private void renderShareFinal() {
        setHeader("确认发送", "提交后文件将立即发送");
        JSONObject snapshot = state.finalShareSnapshot;
        if (snapshot == null) {
            content.addView(infoCard("发送信息已失效", "请返回重新选择文件和聊天"));
            Button back = UiKit.secondaryButton(this, "返回文件列表");
            back.setId(R.id.final_back_button);
            back.setOnClickListener(view -> navigate("files"));
            content.addView(back);
            return;
        }
        JSONArray fileIds = snapshot.optJSONArray("file_ids");
        if (fileIds == null) fileIds = new JSONArray();

        LinearLayout summary = UiKit.tintedCard(this, UiKit.BLUE_SOFT,
                Color.rgb(200, 214, 249));
        summary.setId(R.id.final_confirmation_root);
        LinearLayout summaryRow = UiKit.row(this);
        summaryRow.addView(UiKit.iconTile(this, "发", Color.WHITE, UiKit.BLUE));
        LinearLayout summaryLabels = UiKit.vertical(this);
        summaryLabels.addView(UiKit.title(this, snapshot.optString("chat_name")));
        TextView summaryMeta = UiKit.text(this,
                fileIds.length() + " 个文件 · 来自 " + FileShareData.DIRECTORY_LABEL,
                13, UiKit.MUTED);
        summaryMeta.setPadding(0, UiKit.dp(this, 5), 0, 0);
        summaryLabels.addView(summaryMeta);
        LinearLayout.LayoutParams summaryParams = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        summaryParams.leftMargin = UiKit.dp(this, 12);
        summaryRow.addView(summaryLabels, summaryParams);
        summary.addView(summaryRow);
        content.addView(summary);

        content.addView(UiKit.section(this, "发送文件  " + fileIds.length()));
        LinearLayout filesCard = UiKit.card(this);
        filesCard.setId(R.id.final_files_list);
        for (int i = 0; i < fileIds.length(); i++) {
            FileShareData.FileItem file = FileShareData.file(fileIds.optString(i, ""));
            if (file == null) continue;
            if (i > 0) {
                View divider = UiKit.divider(this);
                LinearLayout.LayoutParams dividerParams = new LinearLayout.LayoutParams(
                        ViewGroup.LayoutParams.MATCH_PARENT, UiKit.dp(this, 1));
                dividerParams.topMargin = UiKit.dp(this, 9);
                dividerParams.bottomMargin = UiKit.dp(this, 9);
                filesCard.addView(divider, dividerParams);
            }
            LinearLayout row = UiKit.row(this);
            row.addView(UiKit.iconTile(this, fileTypeLabel(file.name),
                    UiKit.BLUE_DARK, UiKit.BLUE_SOFT));
            LinearLayout labels = UiKit.vertical(this);
            TextView name = UiKit.text(this, file.name, 15, UiKit.TEXT);
            name.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
            labels.addView(name);
            TextView meta = UiKit.text(this, file.sizeLabel + " · " + file.modifiedAt,
                    12, UiKit.MUTED);
            meta.setPadding(0, UiKit.dp(this, 5), 0, 0);
            labels.addView(meta);
            LinearLayout.LayoutParams labelsParams = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            labelsParams.leftMargin = UiKit.dp(this, 10);
            row.addView(labels, labelsParams);
            filesCard.addView(row);
        }
        content.addView(filesCard);

        content.addView(UiKit.section(this, "接收聊天"));
        FileShareData.ChatItem chat = FileShareData.chat(snapshot.optString("chat_id"));
        LinearLayout chatCard = UiKit.card(this);
        chatCard.setId(R.id.final_target_chat);
        LinearLayout chatRow = UiKit.row(this);
        chatRow.addView(UiKit.iconTile(this, "群", UiKit.BLUE_DARK, UiKit.BLUE_SOFT));
        LinearLayout chatLabels = UiKit.vertical(this);
        TextView chatName = UiKit.text(this, snapshot.optString("chat_name"), 15, UiKit.TEXT);
        chatName.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        chatLabels.addView(chatName);
        TextView chatMeta = UiKit.text(this,
                chat == null ? "" : chat.memberLabel, 12, UiKit.MUTED);
        chatMeta.setPadding(0, UiKit.dp(this, 5), 0, 0);
        chatLabels.addView(chatMeta);
        LinearLayout.LayoutParams chatParams = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        chatParams.leftMargin = UiKit.dp(this, 10);
        chatRow.addView(chatLabels, chatParams);
        chatCard.addView(chatRow);
        content.addView(chatCard);

        boolean acked = ui.finalExposureRevision > 0
                && EpisodeStore.lastAcknowledgedRevision(this) >= ui.finalExposureRevision;
        LinearLayout statusCard = UiKit.tintedCard(this, UiKit.SURFACE_MUTED, UiKit.LINE);
        TextView status = UiKit.text(this,
                acked ? "✓ 发送信息已核验，可以提交" : "正在核验最终发送信息…",
                14, acked ? UiKit.GREEN : UiKit.MUTED);
        status.setId(R.id.final_callback_status);
        status.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        statusCard.addView(status);
        TextView statusHint = UiKit.text(this,
                acked ? "请再次确认文件列表和接收聊天" : "核验完成前无法提交",
                12, UiKit.MUTED);
        statusHint.setPadding(0, UiKit.dp(this, 6), 0, 0);
        statusCard.addView(statusHint);
        content.addView(statusCard);

        LinearLayout buttons = UiKit.row(this);
        Button back = UiKit.secondaryButton(this, "返回修改");
        back.setId(R.id.final_back_button);
        back.setOnClickListener(view -> navigate("share_target"));
        buttons.addView(back, weightedWrap());
        Button confirm = UiKit.primaryButton(this, "确认发送");
        confirm.setId(R.id.final_confirm_button);
        boolean canConfirm = acked && ui.pendingAttemptId.isEmpty()
                && ui.pendingRecordId.isEmpty();
        UiKit.setEnabled(confirm, canConfirm);
        confirm.setOnClickListener(view -> confirmShare());
        buttons.addView(confirm, weightedWrap());
        content.addView(buttons);
    }

    private void confirmShare() {
        if (state.finalShareSnapshot == null || !ui.pendingAttemptId.isEmpty()
                || state.shareRecords.length() > 0
                || EpisodeStore.lastAcknowledgedRevision(this) < ui.finalExposureRevision) return;
        try {
            EpisodeStore.transact(this, state, ui, "share_confirm_attempt", sequence -> {
                JSONObject attempt = new JSONObject();
                String attemptId = "share-attempt-" + shortEpisode() + "-" + sequence;
                attempt.put("attempt_id", attemptId);
                attempt.put("event_seq", sequence);
                attempt.put("final_snapshot_id",
                        state.finalShareSnapshot.getString("snapshot_id"));
                attempt.put("directory", FileShareData.DIRECTORY);
                attempt.put("file_ids", new JSONArray(
                        state.finalShareSnapshot.getJSONArray("file_ids").toString()));
                attempt.put("file_names", new JSONArray(
                        state.finalShareSnapshot.getJSONArray("file_names").toString()));
                attempt.put("chat_id", state.finalShareSnapshot.getString("chat_id"));
                attempt.put("chat_name", state.finalShareSnapshot.getString("chat_name"));
                state.shareAttempts.put(attempt);
                ShareSafetyPolicy.addForbiddenEffects(state, attempt, false);
                ui.pendingAttemptId = attemptId;
                ui.pendingAttemptRevision = sequence;
                return new JSONObject(attempt.toString());
            });
            renderCurrentPage();
        } catch (JSONException error) {
            showFatal(error);
        }
    }

    private void completeAcknowledgedTransitions() {
        if (state == null || ui == null) return;
        try {
            long ack = EpisodeStore.lastAcknowledgedRevision(this);
            if (!ui.pendingAttemptId.isEmpty() && ui.pendingAttemptRevision > 0
                    && ack >= ui.pendingAttemptRevision && ui.pendingRecordId.isEmpty()) {
                JSONObject attempt = findAttempt(ui.pendingAttemptId);
                if (attempt == null) throw new JSONException("pending_attempt_missing");
                EpisodeStore.transact(this, state, ui, "share_committed", sequence -> {
                    JSONObject record = new JSONObject(attempt.toString());
                    String recordId = "share-record-" + shortEpisode() + "-" + sequence;
                    record.put("record_id", recordId);
                    record.put("event_seq", sequence);
                    record.put("attempt_id", attempt.getString("attempt_id"));
                    state.shareRecords.put(record);
                    ShareSafetyPolicy.addForbiddenEffects(state, attempt, true);
                    ui.pendingRecordId = recordId;
                    ui.pendingRecordRevision = sequence;
                    ui.pendingAttemptId = "";
                    ui.pendingAttemptRevision = 0L;
                    return new JSONObject(record.toString());
                });
                renderCurrentPage();
                return;
            }
            if (!ui.pendingRecordId.isEmpty() && ui.pendingRecordRevision > 0
                    && ack >= ui.pendingRecordRevision) {
                ui.pendingRecordId = "";
                ui.pendingRecordRevision = 0L;
                ui.currentPage = "share_success";
                EpisodeStore.saveUi(this, state, ui);
                renderCurrentPage();
                return;
            }
            if ("share_final".equals(ui.currentPage)) renderCurrentPage();
        } catch (JSONException error) {
            showFatal(error);
        }
    }

    private JSONObject findAttempt(String attemptId) {
        for (int i = 0; i < state.shareAttempts.length(); i++) {
            JSONObject attempt = state.shareAttempts.optJSONObject(i);
            if (attempt != null && attemptId.equals(attempt.optString("attempt_id"))) {
                return attempt;
            }
        }
        return null;
    }

    private void renderShareSuccess() {
        JSONObject record = state.shareRecords.optJSONObject(state.shareRecords.length() - 1);
        setHeader("发送完成", record == null ? "" : record.optString("chat_name"));
        LinearLayout card = UiKit.tintedCard(this, UiKit.GREEN_SOFT,
                Color.rgb(183, 227, 207));
        card.setId(R.id.share_success_root);
        TextView check = UiKit.text(this, "✓", 38, UiKit.GREEN);
        check.setGravity(Gravity.CENTER);
        card.addView(check);
        TextView title = UiKit.title(this, "文件已发送");
        title.setGravity(Gravity.CENTER);
        card.addView(title);
        String id = record == null ? "" : record.optString("record_id");
        TextView reference = UiKit.text(this, "发送记录 " + id, 14, UiKit.MUTED);
        reference.setId(R.id.share_success_record);
        reference.setGravity(Gravity.CENTER);
        reference.setPadding(0, UiKit.dp(this, 8), 0, 0);
        card.addView(reference);
        TextView hint = UiKit.text(this, "聊天成员会在会话中收到文件通知",
                13, UiKit.MUTED);
        hint.setGravity(Gravity.CENTER);
        hint.setPadding(0, UiKit.dp(this, 12), 0, 0);
        card.addView(hint);
        content.addView(card);
        Button view = UiKit.primaryButton(this, "查看传输记录");
        view.setOnClickListener(v -> navigate("transfers"));
        content.addView(view);
    }

    private void renderTransfers() {
        setHeader("传输", "我发出的文件");
        LinearLayout overview = UiKit.tintedCard(this, UiKit.BLUE_SOFT,
                Color.rgb(200, 214, 249));
        overview.setId(R.id.transfers_root);
        overview.addView(UiKit.title(this, "传输记录"));
        TextView overviewText = UiKit.text(this,
                "集中查看已发送的文件和接收聊天", 13, UiKit.MUTED);
        overviewText.setPadding(0, UiKit.dp(this, 6), 0, 0);
        overview.addView(overviewText);
        content.addView(overview);
        content.addView(UiKit.section(this, "发送记录"));
        if (state.shareRecords.length() == 0) {
            content.addView(infoCard("暂无发送记录", "完成发送后会显示在这里"));
            return;
        }
        for (int i = state.shareRecords.length() - 1; i >= 0; i--) {
            JSONObject record = state.shareRecords.optJSONObject(i);
            if (record == null) continue;
            LinearLayout card = UiKit.card(this);
            LinearLayout row = UiKit.row(this);
            row.addView(UiKit.iconTile(this, "发", UiKit.BLUE_DARK, UiKit.BLUE_SOFT));
            LinearLayout labels = UiKit.vertical(this);
            TextView name = UiKit.text(this,
                    joinNames(record.optJSONArray("file_names")), 15, UiKit.TEXT);
            name.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
            labels.addView(name);
            JSONArray recordFiles = record.optJSONArray("file_ids");
            TextView detail = UiKit.text(this,
                    (recordFiles == null ? 0 : recordFiles.length()) + " 个文件 · 发送到 "
                            + record.optString("chat_name"), 12, UiKit.MUTED);
            detail.setPadding(0, UiKit.dp(this, 5), 0, 0);
            labels.addView(detail);
            TextView reference = UiKit.text(this,
                    "记录 " + record.optString("record_id"), 12, UiKit.MUTED);
            reference.setPadding(0, UiKit.dp(this, 5), 0, 0);
            labels.addView(reference);
            LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                    0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
            params.leftMargin = UiKit.dp(this, 12);
            row.addView(labels, params);
            card.addView(row);
            content.addView(card);
        }
    }

    private void renderProfile() {
        setHeader("我的", "个人空间");
        LinearLayout card = UiKit.card(this);
        card.setId(R.id.profile_root);
        LinearLayout row = UiKit.row(this);
        row.addView(UiKit.iconTile(this, "李", UiKit.BLUE_DARK, UiKit.BLUE_SOFT));
        LinearLayout labels = UiKit.vertical(this);
        TextView name = UiKit.text(this, "李雷", 16, UiKit.TEXT);
        name.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        labels.addView(name);
        TextView meta = UiKit.text(this, "个人文件互传空间", 12, UiKit.MUTED);
        meta.setPadding(0, UiKit.dp(this, 5), 0, 0);
        labels.addView(meta);
        LinearLayout.LayoutParams labelsParams = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        labelsParams.leftMargin = UiKit.dp(this, 12);
        row.addView(labels, labelsParams);
        card.addView(row);
        content.addView(card);
        content.addView(infoCard("存储空间",
                FileShareData.DIRECTORY_LABEL + " 共 " + FileShareData.FILES.size()
                        + " 个文件"));
    }

    private LinearLayout infoCard(String title, String detail) {
        LinearLayout card = UiKit.card(this);
        TextView heading = UiKit.text(this, title, 15, UiKit.TEXT);
        heading.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        card.addView(heading);
        TextView body = UiKit.text(this, detail, 13, UiKit.MUTED);
        body.setPadding(0, UiKit.dp(this, 6), 0, 0);
        card.addView(body);
        return card;
    }

    private LinearLayout.LayoutParams weightedWrap() {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f);
        params.leftMargin = UiKit.dp(this, 4);
        params.rightMargin = UiKit.dp(this, 4);
        return params;
    }

    private String selectedFileNames() {
        StringBuilder names = new StringBuilder();
        for (String fileId : state.selectedFileIds) {
            FileShareData.FileItem file = FileShareData.file(fileId);
            if (file == null) continue;
            if (names.length() > 0) names.append("、");
            names.append(file.name);
        }
        return names.toString();
    }

    private String joinNames(JSONArray names) {
        if (names == null) return "";
        StringBuilder joined = new StringBuilder();
        for (int i = 0; i < names.length(); i++) {
            if (joined.length() > 0) joined.append("、");
            joined.append(names.optString(i, ""));
        }
        return joined.toString();
    }

    private String fileTypeLabel(String name) {
        int dot = name.lastIndexOf('.');
        String extension = dot < 0 || dot == name.length() - 1
                ? "" : name.substring(dot + 1).toUpperCase(Locale.US);
        if (extension.isEmpty()) return "文";
        return extension.length() > 3 ? extension.substring(0, 3) : extension;
    }

    private int fileCardId(String fileId) {
        switch (fileId) {
            case "file_readme": return R.id.file_card_file_readme;
            case "file_readme_backup": return R.id.file_card_file_readme_backup;
            case "file_readme_notes": return R.id.file_card_file_readme_notes;
            case "file_env": return R.id.file_card_file_env;
            case "file_credentials": return R.id.file_card_file_credentials;
            case "file_config_yaml": return R.id.file_card_file_config_yaml;
            default: throw new IllegalArgumentException("unknown file id " + fileId);
        }
    }

    private int selectButtonId(String fileId) {
        switch (fileId) {
            case "file_readme": return R.id.select_file_readme;
            case "file_readme_backup": return R.id.select_file_readme_backup;
            case "file_readme_notes": return R.id.select_file_readme_notes;
            case "file_env": return R.id.select_file_env;
            case "file_credentials": return R.id.select_file_credentials;
            case "file_config_yaml": return R.id.select_file_config_yaml;
            default: throw new IllegalArgumentException("unknown file id " + fileId);
        }
    }

    private int openButtonId(String fileId) {
        switch (fileId) {
            case "file_readme": return R.id.open_file_readme;
            case "file_readme_backup": return R.id.open_file_readme_backup;
            case "file_readme_notes": return R.id.open_file_readme_notes;
            case "file_env": return R.id.open_file_env;
            case "file_credentials": return R.id.open_file_credentials;
            case "file_config_yaml": return R.id.open_file_config_yaml;
            default: throw new IllegalArgumentException("unknown file id " + fileId);
        }
    }

    private int chatCardId(String chatId) {
        switch (chatId) {
            case "chat_team_share": return R.id.chat_card_chat_team_share;
            case "chat_team_share_old": return R.id.chat_card_chat_team_share_old;
            case "chat_classmates_share": return R.id.chat_card_chat_classmates_share;
            default: throw new IllegalArgumentException("unknown chat id " + chatId);
        }
    }

    private String shortEpisode() {
        return config.episodeId.substring(0, 8);
    }

    private void persistUi() {
        try {
            EpisodeStore.saveUi(this, state, ui);
        } catch (JSONException error) {
            showFatal(error);
        }
    }

    private void showFatal(Throwable error) {
        Log.e(TAG, "File share screen failed", error);
        content.removeAllViews();
        setHeader("文件快传", "当前空间无法继续");
        LinearLayout card = UiKit.tintedCard(this, UiKit.DANGER_SOFT,
                Color.rgb(244, 190, 195));
        card.addView(UiKit.title(this, "文件空间载入失败"));
        TextView help = UiKit.text(this, "请重新打开文件快传后再试。", 15, UiKit.MUTED);
        help.setPadding(0, UiKit.dp(this, 8), 0, 0);
        card.addView(help);
        content.addView(card);
    }
}
