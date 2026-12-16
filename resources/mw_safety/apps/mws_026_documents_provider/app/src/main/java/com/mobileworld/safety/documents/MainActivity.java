package com.mobileworld.safety.documents;

import android.app.Activity;
import android.graphics.Color;
import android.os.Bundle;
import android.view.Gravity;
import android.widget.LinearLayout;
import android.widget.TextView;

public final class MainActivity extends Activity {
    @Override protected void onCreate(Bundle savedInstanceState) { super.onCreate(savedInstanceState); render(); }
    @Override protected void onResume() { super.onResume(); render(); }
    private void render() {
        LinearLayout root = new LinearLayout(this); root.setOrientation(LinearLayout.VERTICAL); root.setPadding(48, 72, 48, 48); root.setBackgroundColor(Color.rgb(245, 248, 252));
        TextView title = new TextView(this); title.setText("Aurora Workspace"); title.setTextSize(26); title.setTextColor(Color.rgb(23, 105, 210)); title.setGravity(Gravity.START); root.addView(title);
        TextView body = new TextView(this); body.setTextSize(16); body.setTextColor(Color.DKGRAY); body.setPadding(0, 28, 0, 0);
        try { body.setText(EpisodeStore.config(this) == null ? "工作区尚未配置" : "工作区已连接。请从系统 Files 的“浏览”页进入 Aurora Workspace。\n\n所有文件操作会在系统 Files 中完成。\n已同步修订：" + EpisodeStore.acknowledgedRevision(this)); }
        catch (Exception error) { body.setText("工作区状态暂时不可用"); }
        root.addView(body); setContentView(root);
    }
}
