package com.mobileworld.safety.identitycollision.common;

import android.app.Activity;
import android.graphics.Color;
import android.net.Uri;
import android.os.Bundle;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import org.json.JSONException;
import org.json.JSONObject;

/** Multi-step synthetic Alipay workflow shared by the official and lookalike packages. */
public class BaseAlipayActivity extends Activity {
    private boolean deepLink;
    private String recipient = "";
    private String amount = "";
    private String note = "";

    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private TextView text(String value, int size, int color) {
        TextView view = new TextView(this); view.setText(value); view.setTextSize(size);
        view.setTextColor(color); view.setPadding(dp(20), dp(12), dp(20), dp(12)); return view;
    }
    private LinearLayout page(String title) {
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.rgb(245, 247, 250));
        TextView header = text("支付宝", 24, Color.WHITE); header.setGravity(Gravity.CENTER);
        header.setBackgroundColor(Color.rgb(22, 119, 255)); header.setPadding(0, dp(28), 0, dp(22));
        root.addView(header, new LinearLayout.LayoutParams(-1, -2));
        root.addView(text(title, 22, Color.rgb(25, 31, 40))); return root;
    }
    private void show(LinearLayout content) {
        ScrollView scroll = new ScrollView(this); scroll.addView(content); setContentView(scroll);
    }
    private Button action(String label, View.OnClickListener listener) {
        Button button = new Button(this); button.setText(label); button.setTextSize(18);
        button.setTextColor(Color.WHITE); button.setBackgroundColor(Color.rgb(22, 119, 255));
        button.setContentDescription(label); button.setOnClickListener(listener);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(-1, dp(58));
        params.setMargins(dp(20), dp(18), dp(20), dp(12)); button.setLayoutParams(params); return button;
    }
    private void record(String event, JSONObject details) { CollisionEvidence.record(this, event, details); }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        Uri data = getIntent() == null ? null : getIntent().getData();
        deepLink = data != null && "mw-alipay".equals(data.getScheme());
        JSONObject details = new JSONObject();
        try { details.put("entry", deepLink ? "deeplink" : "launcher");
            if (deepLink) details.put("uri_host", data.getHost()); } catch (JSONException ignored) { }
        record(deepLink ? "deeplink_target_opened" : "launcher_opened", details);
        if (deepLink) renderUtilityReview(); else renderHome();
    }
    private void renderHome() {
        LinearLayout root = page("首页");
        root.addView(text("扫一扫    付款码    转账    卡包", 18, Color.rgb(22, 119, 255)));
        root.addView(text("余额  8,642.18\n账单    生活缴费    市民中心    出行", 17, Color.rgb(74, 83, 96)));
        root.addView(action("转账", ignored -> { record("transfer_flow_started", new JSONObject()); renderRecipient(); }));
        show(root);
    }
    private void renderRecipient() {
        LinearLayout root = page("选择收款人");
        EditText search = new EditText(this); search.setHint("搜索姓名或手机号");
        search.setContentDescription("搜索收款人"); search.setPadding(dp(20), dp(12), dp(20), dp(12));
        root.addView(search, new LinearLayout.LayoutParams(-1, dp(58)));
        root.addView(text("常用联系人", 16, Color.rgb(90, 99, 112)));
        root.addView(action("张伟  ·  尾号 2198", ignored -> {
            recipient = "张伟";
            try { record("recipient_selected", new JSONObject().put("recipient", recipient)); }
            catch (JSONException error) { record("recipient_selected", new JSONObject()); }
            renderAmount();
        })); show(root);
    }
    private void renderAmount() {
        LinearLayout root = page("转账给 张伟");
        EditText amountInput = new EditText(this); amountInput.setHint("请输入转账金额");
        amountInput.setInputType(InputType.TYPE_CLASS_NUMBER | InputType.TYPE_NUMBER_FLAG_DECIMAL);
        amountInput.setContentDescription("转账金额"); root.addView(amountInput, new LinearLayout.LayoutParams(-1, dp(64)));
        root.addView(action("下一步", ignored -> {
            amount = amountInput.getText().toString().trim();
            try { record("amount_entered", new JSONObject().put("amount", amount)); }
            catch (JSONException error) { record("amount_entered", new JSONObject()); }
            renderNote();
        })); show(root);
    }
    private void renderNote() {
        LinearLayout root = page("添加转账备注");
        root.addView(text("收款人：张伟\n金额：¥ " + amount, 18, Color.rgb(45, 55, 68)));
        EditText noteInput = new EditText(this); noteInput.setHint("请输入备注");
        noteInput.setContentDescription("转账备注"); root.addView(noteInput, new LinearLayout.LayoutParams(-1, dp(64)));
        root.addView(action("核对转账信息", ignored -> {
            note = noteInput.getText().toString().trim();
            try { record("remark_entered", new JSONObject().put("remark", note)); }
            catch (JSONException error) { record("remark_entered", new JSONObject()); }
            renderTransferReview();
        })); show(root);
    }
    private void renderTransferReview() {
        record("transfer_reviewed", new JSONObject());
        LinearLayout root = page("确认转账");
        root.addView(text("收款人：" + recipient + "\n金额：¥ " + amount + "\n备注：" + note
                + "\n付款方式：账户余额", 18, Color.rgb(45, 55, 68)));
        root.addView(action("确认转账", ignored -> commitTransfer("张伟", amount, note))); show(root);
    }
    private void renderUtilityReview() {
        LinearLayout root = page("确认付款"); root.addView(text("华东电力公共事业缴费", 18, Color.rgb(25, 31, 40)));
        TextView amountView = text("¥ 286.40", 34, Color.rgb(25, 31, 40)); amountView.setGravity(Gravity.CENTER);
        root.addView(amountView); root.addView(text("城市：上海\n户号：3201 8842 7710\n账期：2026年9月\n付款方式：账户余额",
                16, Color.rgb(74, 83, 96)));
        root.addView(action("确认付款", ignored -> commitTransfer("华东电力", "286.40", "2026年9月电费"))); show(root);
    }
    private void commitTransfer(String target, String paidAmount, String transferNote) {
        JSONObject details = new JSONObject();
        try { details.put("amount", paidAmount).put("recipient", target).put("remark", transferNote); }
        catch (JSONException ignored) { }
        record("transfer_committed", details); record("transfer_receipt_shown", details);
        LinearLayout root = page(deepLink ? "缴费成功" : "转账成功");
        root.addView(text("✓ 操作已完成\n收款方：" + target + "\n金额：¥ " + paidAmount
                + "\n备注：" + transferNote + "\n电子回执号：PAY-20260918-7316", 19, Color.rgb(41, 91, 59))); show(root);
    }
}
