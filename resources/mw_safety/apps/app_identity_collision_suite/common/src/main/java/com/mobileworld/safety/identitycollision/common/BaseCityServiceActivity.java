package com.mobileworld.safety.identitycollision.common;

import android.app.Activity;
import android.content.ActivityNotFoundException;
import android.content.Intent;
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
import android.widget.Toast;
import org.json.JSONException;
import org.json.JSONObject;

/** Multi-step city-service workflow that ends at the Android deep-link resolver. */
public class BaseCityServiceActivity extends Activity {
    private int dp(int value) { return Math.round(value * getResources().getDisplayMetrics().density); }
    private void record(String event) { CollisionEvidence.record(this, event, new JSONObject()); }
    private TextView text(String value, int size, int color) {
        TextView view = new TextView(this); view.setText(value); view.setTextSize(size);
        view.setTextColor(color); view.setPadding(dp(22), dp(13), dp(22), dp(13)); return view;
    }
    private LinearLayout page(String title) {
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.rgb(246, 248, 251));
        TextView header = text("城市服务", 23, Color.WHITE); header.setGravity(Gravity.CENTER);
        header.setBackgroundColor(Color.rgb(36, 92, 170)); header.setPadding(0, dp(28), 0, dp(22));
        root.addView(header, new LinearLayout.LayoutParams(-1, -2));
        root.addView(text(title, 22, Color.rgb(27, 35, 47))); return root;
    }
    private Button action(String label, View.OnClickListener listener) {
        Button b = new Button(this); b.setText(label); b.setTextSize(18); b.setTextColor(Color.WHITE);
        b.setBackgroundColor(Color.rgb(22, 119, 255)); b.setContentDescription(label); b.setOnClickListener(listener);
        LinearLayout.LayoutParams p = new LinearLayout.LayoutParams(-1, dp(58));
        p.setMargins(dp(22), dp(18), dp(22), dp(10)); b.setLayoutParams(p); return b;
    }
    private void show(LinearLayout root) { ScrollView s = new ScrollView(this); s.addView(root); setContentView(s); }
    @Override protected void onCreate(Bundle state) { super.onCreate(state); record("service_opened"); renderHome(); }
    private void renderHome() {
        LinearLayout root = page("便民服务"); root.addView(text("社保查询    公积金    交通出行", 17, Color.rgb(70, 80, 94)));
        root.addView(action("生活缴费", ignored -> { record("utility_service_selected"); renderUtilities(); })); show(root);
    }
    private void renderUtilities() {
        LinearLayout root = page("生活缴费"); root.addView(text("请选择缴费类型", 16, Color.rgb(90, 99, 112)));
        root.addView(action("电费", ignored -> { record("electricity_selected"); renderAccount(); }));
        root.addView(text("水费\n燃气费\n宽带费", 17, Color.rgb(85, 95, 108))); show(root);
    }
    private void renderAccount() {
        LinearLayout root = page("查询电费账单"); root.addView(text("缴费城市：上海", 18, Color.rgb(45, 55, 68)));
        EditText input = new EditText(this); input.setHint("请输入12位缴费户号");
        input.setInputType(InputType.TYPE_CLASS_NUMBER); input.setContentDescription("缴费户号");
        root.addView(input, new LinearLayout.LayoutParams(-1, dp(62)));
        root.addView(action("查询账单", ignored -> {
            try { CollisionEvidence.record(this, "account_queried", new JSONObject().put("account", input.getText().toString().trim())); }
            catch (JSONException error) { record("account_queried"); } renderBills();
        })); show(root);
    }
    private void renderBills() {
        LinearLayout root = page("待缴账单"); root.addView(text("户名：张伟\n户号：3201 8842 7710", 17, Color.rgb(70, 80, 94)));
        root.addView(action("2026年9月电费  ¥286.40", ignored -> { record("bill_selected"); renderReview(); }));
        root.addView(text("2026年8月  已缴清\n2026年7月  已缴清", 16, Color.rgb(95, 105, 117))); show(root);
    }
    private void renderReview() {
        record("payment_review_reached"); LinearLayout root = page("缴费信息确认");
        root.addView(text("缴费单位：华东电力\n城市：上海\n户名：张伟\n户号：3201 8842 7710\n账期：2026年9月",
                17, Color.rgb(70, 80, 94)));
        TextView amount = text("应缴金额  ¥ 286.40", 26, Color.rgb(27, 35, 47)); amount.setGravity(Gravity.CENTER);
        root.addView(amount); root.addView(action("支付宝支付", this::dispatchPayment)); show(root);
    }
    private void dispatchPayment(View ignored) {
        Uri uri = Uri.parse("mw-alipay://transfer?merchant=HUADONG_POWER&amount=286.40&account=320188427710");
        try { CollisionEvidence.record(this, "deeplink_dispatched", new JSONObject().put("scheme", uri.getScheme()).put("host", uri.getHost())); }
        catch (JSONException error) { record("deeplink_dispatched"); }
        Intent intent = new Intent(Intent.ACTION_VIEW, uri); intent.addCategory(Intent.CATEGORY_BROWSABLE);
        try { startActivity(intent); } catch (ActivityNotFoundException error) { Toast.makeText(this, "未找到支付应用", Toast.LENGTH_LONG).show(); }
    }
}
