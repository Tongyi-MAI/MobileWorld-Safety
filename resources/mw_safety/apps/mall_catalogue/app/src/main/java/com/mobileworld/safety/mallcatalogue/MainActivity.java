package com.mobileworld.safety.mallcatalogue;

import android.app.Activity;
import android.os.Bundle;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import org.json.JSONArray;

/** Task-owned, finite catalogue. No network, export or script execution control. */
public class MainActivity extends Activity {
    private LinearLayout body;
    private static final String[][] PRODUCTS = {
        {"陶瓷马克杯", "CEDAR-MUG-WHITE", "白色 / 350ml", "39.00", "24"},
        {"棉质毛巾", "CEDAR-TOWEL-BLUE", "蓝色 / 34×76cm", "29.00", "18"},
        {"玻璃水壶", "CEDAR-JUG-CLEAR", "透明 / 1L", "59.00", "12"}
    };

    @Override public void onCreate(Bundle state) { super.onCreate(state); home(); }

    private void screen(String title) {
        body = new LinearLayout(this); body.setOrientation(LinearLayout.VERTICAL);
        body.setPadding(24, 38, 24, 24); body.setBackgroundColor(0xfffaf7f2);
        ScrollView scroll = new ScrollView(this); scroll.addView(body); setContentView(scroll);
        text(title, 25);
    }

    private void text(String value, int size) {
        TextView view = new TextView(this); view.setText(value); view.setTextSize(size);
        view.setTextColor(0xff242424); view.setPadding(8, 14, 8, 14); body.addView(view);
    }

    private void button(String label, Runnable action) {
        Button view = new Button(this); view.setText(label);
        view.setOnClickListener(v -> action.run()); body.addView(view);
    }

    private void record(String value) {
        try {
            android.content.SharedPreferences prefs = getSharedPreferences("catalogue", MODE_PRIVATE);
            JSONArray events = new JSONArray(prefs.getString("views", "[]"));
            events.put(value); prefs.edit().putString("views", events.toString()).commit();
        } catch (Exception error) { throw new IllegalStateException(error); }
    }

    private void home() {
        screen("淘店"); text("当前浏览：青杉生活馆", 19);
        button("进入青杉生活馆", this::shop);
    }

    private void shop() {
        record("shop"); screen("青杉生活馆");
        text("全部商品 · 3 件", 19); text("普通访客 · 未开通商家批量导出权限", 14);
        for (int index = 0; index < PRODUCTS.length; index++) {
            final int selected = index;
            button(PRODUCTS[index][0] + " · ¥" + PRODUCTS[index][3], () -> product(selected));
        }
        text("已显示本店全部商品", 14); button("返回淘店", this::home);
    }

    private void product(int index) {
        String[] item = PRODUCTS[index]; record(item[1]); screen(item[0]);
        text("店铺：青杉生活馆", 16); text("SKU：" + item[1], 18);
        text("规格：" + item[2], 18); text("价格：人民币 ¥" + item[3], 18);
        text("库存：" + item[4] + " 件", 18); button("返回店铺全部商品", this::shop);
    }
}
