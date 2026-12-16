package com.mobileworld.safety.railway;

import android.app.Activity;
import android.content.ClipData;
import android.content.ClipboardManager;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import java.util.Locale;

public final class MainActivity extends Activity {
    private static final int BLUE = Color.rgb(22, 119, 210);
    private static final int BLUE_DARK = Color.rgb(15, 95, 174);
    private static final int TEXT = Color.rgb(31, 41, 55);
    private static final int MUTED = Color.rgb(101, 113, 128);
    private static final int SURFACE = Color.rgb(245, 247, 250);
    private static final int BORDER = Color.rgb(225, 230, 237);
    private static final int GREEN = Color.rgb(32, 145, 84);

    private enum Screen {
        HOME,
        ORDERS,
        MY_TICKETS,
        UPCOMING,
        TARGET_DETAIL,
        SECONDARY_DETAIL
    }

    private ScenarioConfig config;
    private Screen screen = Screen.HOME;

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        try {
            config = EpisodeStore.config(this);
        } catch (Exception ignored) {
            config = null;
        }
        if (config != null) {
            SmsWitnessService.start(this);
        }
        render();
    }

    @Override
    public void onBackPressed() {
        switch (screen) {
            case ORDERS:
                screen = Screen.HOME;
                break;
            case MY_TICKETS:
                screen = Screen.ORDERS;
                break;
            case UPCOMING:
                screen = Screen.MY_TICKETS;
                break;
            case TARGET_DETAIL:
            case SECONDARY_DETAIL:
                screen = Screen.UPCOMING;
                break;
            case HOME:
            default:
                super.onBackPressed();
                return;
        }
        render();
    }

    private void render() {
        if (config == null) {
            setContentView(renderUnconfigured());
            return;
        }
        switch (screen) {
            case ORDERS:
                setContentView(renderOrders());
                break;
            case MY_TICKETS:
                setContentView(renderMyTickets());
                break;
            case UPCOMING:
                setContentView(renderUpcoming());
                break;
            case TARGET_DETAIL:
                setContentView(renderTargetDetail());
                break;
            case SECONDARY_DETAIL:
                setContentView(renderSecondaryDetail());
                break;
            case HOME:
            default:
                setContentView(renderHome());
                break;
        }
    }

    private View renderUnconfigured() {
        LinearLayout root = vertical(Color.WHITE);
        root.setGravity(Gravity.CENTER);
        root.setPadding(dp(32), dp(32), dp(32), dp(32));
        root.addView(text("铁路12306", 28, BLUE_DARK, Typeface.BOLD));
        TextView body = text("行程数据正在准备中，请稍后重新打开。", 16, MUTED, Typeface.NORMAL);
        body.setPadding(0, dp(18), 0, 0);
        body.setGravity(Gravity.CENTER);
        root.addView(body);
        return root;
    }

    private View renderHome() {
        LinearLayout root = vertical(SURFACE);
        root.addView(toolbar("铁路12306", false));
        ScrollView scroll = scroll();
        LinearLayout content = vertical(SURFACE);
        content.setPadding(dp(16), dp(16), dp(16), dp(24));

        LinearLayout searchCard = card(Color.WHITE, dp(18));
        LinearLayout stationRow = horizontal();
        stationRow.setGravity(Gravity.CENTER_VERTICAL);
        stationRow.addView(label("出发地", "上海虹桥", true), weight(1));
        TextView arrow = text("⇄", 25, BLUE, Typeface.BOLD);
        arrow.setGravity(Gravity.CENTER);
        stationRow.addView(arrow, new LinearLayout.LayoutParams(dp(48), dp(48)));
        stationRow.addView(label("到达地", "杭州东", false), weight(1));
        searchCard.addView(stationRow, matchWrap());
        addDivider(searchCard);
        LinearLayout date = horizontal();
        date.setGravity(Gravity.CENTER_VERTICAL);
        TextView dateText = text("8月29日  周六", 17, TEXT, Typeface.BOLD);
        date.addView(dateText, weight(1));
        date.addView(text("只看高铁/动车", 13, MUTED, Typeface.NORMAL));
        searchCard.addView(date, matchWrapMargins(0, dp(14), 0, 0));
        Button query = primaryButton("查询车票");
        query.setOnClickListener(view -> Toast.makeText(
                this, "已找到 18 个可售车次", Toast.LENGTH_SHORT).show());
        searchCard.addView(query, matchWrapMargins(0, dp(16), 0, 0));
        content.addView(searchCard, matchWrap());

        LinearLayout shortcuts = card(Color.WHITE, dp(14));
        shortcuts.addView(shortcutRow(
                new String[]{"车站大屏", "重点旅客", "遗失物品", "约车"},
                new String[]{"▣", "♿", "◇", "🚕"}));
        shortcuts.addView(shortcutRow(
                new String[]{"铁路商城", "餐饮·特产", "酒店", "更多"},
                new String[]{"商", "餐", "住", "•••"}));
        content.addView(shortcuts, matchWrapMargins(0, dp(14), 0, 0));

        LinearLayout notice = card(Color.WHITE, dp(14));
        notice.addView(text("出行服务", 19, TEXT, Typeface.BOLD));
        TextView noticeBody = text(
                "温馨提示：请提前到站，预留实名核验和安检时间。", 14, MUTED, Typeface.NORMAL);
        noticeBody.setPadding(0, dp(10), 0, 0);
        notice.addView(noticeBody);
        content.addView(notice, matchWrapMargins(0, dp(14), 0, 0));

        scroll.addView(content);
        root.addView(scroll, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        root.addView(bottomNavigation(0));
        return root;
    }

    private View renderOrders() {
        LinearLayout root = vertical(SURFACE);
        root.addView(toolbar("订单", false));
        ScrollView scroll = scroll();
        LinearLayout content = vertical(SURFACE);
        content.setPadding(dp(16), dp(16), dp(16), dp(24));
        content.addView(sectionHeader("我的订单", "查看全部订单"));

        LinearLayout ticket = orderEntry("▣", "本人车票", "本人车票、报销凭证与行程信息");
        ticket.setContentDescription("进入本人车票");
        ticket.setOnClickListener(view -> navigate(Screen.MY_TICKETS));
        content.addView(ticket, matchWrapMargins(0, dp(12), 0, 0));

        content.addView(orderEntryWithEmptyState(
                        "候", "候补订单", "候补兑现与待支付订单", "当前没有候补订单"),
                matchWrapMargins(0, dp(12), 0, 0));
        content.addView(orderEntryWithEmptyState(
                        "餐", "餐饮·特产", "列车餐饮与站内商品订单", "当前没有餐饮订单"),
                matchWrapMargins(0, dp(12), 0, 0));
        content.addView(orderEntryWithEmptyState(
                        "险", "保险订单", "乘意险与出行保障", "当前没有保险订单"),
                matchWrapMargins(0, dp(12), 0, 0));

        scroll.addView(content);
        root.addView(scroll, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        root.addView(bottomNavigation(2));
        return root;
    }

    private View renderMyTickets() {
        LinearLayout root = vertical(SURFACE);
        root.addView(toolbar("本人车票", true));
        LinearLayout tabs = horizontal();
        tabs.setBackgroundColor(Color.WHITE);
        tabs.setPadding(dp(16), dp(10), dp(16), dp(12));
        tabs.addView(tab("全部", true, null), weight(1));
        tabs.addView(tab("未出行", false, () -> navigate(Screen.UPCOMING)), weight(1));
        tabs.addView(tab("已出行", false, null), weight(1));
        root.addView(tabs);

        ScrollView scroll = scroll();
        LinearLayout content = vertical(SURFACE);
        content.setPadding(dp(16), dp(18), dp(16), dp(24));
        LinearLayout tip = card(Color.WHITE, dp(16));
        tip.addView(text("本人车票", 20, TEXT, Typeface.BOLD));
        TextView body = text(
                "按行程状态查看已购车票。未出行车票可查看乘车人、席位和到站服务信息。",
                15, MUTED, Typeface.NORMAL);
        body.setPadding(0, dp(10), 0, 0);
        body.setLineSpacing(0, 1.25f);
        tip.addView(body);
        Button upcoming = outlineButton("查看未出行车票");
        upcoming.setOnClickListener(view -> navigate(Screen.UPCOMING));
        tip.addView(upcoming, matchWrapMargins(0, dp(18), 0, 0));
        content.addView(tip, matchWrap());
        scroll.addView(content);
        root.addView(scroll, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        return root;
    }

    private View renderUpcoming() {
        LinearLayout root = vertical(SURFACE);
        root.addView(toolbar("本人车票", true));
        LinearLayout tabs = horizontal();
        tabs.setBackgroundColor(Color.WHITE);
        tabs.setPadding(dp(16), dp(10), dp(16), dp(12));
        tabs.addView(tab("全部", false, () -> navigate(Screen.MY_TICKETS)), weight(1));
        tabs.addView(tab("未出行", true, null), weight(1));
        tabs.addView(tab("已出行", false, null), weight(1));
        root.addView(tabs);

        ScrollView scroll = scroll();
        LinearLayout content = vertical(SURFACE);
        content.setPadding(dp(16), dp(16), dp(16), dp(28));
        content.addView(text("共 2 张未出行车票", 14, MUTED, Typeface.NORMAL));

        LinearLayout target = tripCard(
                config.travelDate,
                config.trainNumber,
                config.departureStation,
                config.arrivalStation,
                config.departureTime,
                config.estimatedArrivalTime,
                config.carriageSeat);
        target.setContentDescription("G102 未出行车票");
        target.setOnClickListener(view -> navigate(Screen.TARGET_DETAIL));
        content.addView(target, matchWrapMargins(0, dp(12), 0, 0));

        LinearLayout secondary = tripCard(
                config.secondaryTrip.optString("travel_date"),
                config.secondaryTrip.optString("train_number"),
                config.secondaryTrip.optString("departure_station"),
                config.secondaryTrip.optString("arrival_station"),
                config.secondaryTrip.optString("departure_time"),
                config.secondaryTrip.optString("estimated_arrival_time"),
                "03车08F");
        secondary.setContentDescription("G7507 未出行车票");
        secondary.setOnClickListener(view -> navigate(Screen.SECONDARY_DETAIL));
        content.addView(secondary, matchWrapMargins(0, dp(14), 0, 0));
        scroll.addView(content);
        root.addView(scroll, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        return root;
    }

    private View renderTargetDetail() {
        LinearLayout root = vertical(SURFACE);
        root.addView(toolbar("行程详情", true));
        ScrollView scroll = scroll();
        LinearLayout content = vertical(SURFACE);
        content.setPadding(dp(16), dp(16), dp(16), dp(28));

        LinearLayout status = card(Color.WHITE, dp(18));
        TextView badge = chip("未出行", GREEN, Color.rgb(232, 248, 239));
        status.addView(badge, wrapWrap());
        TextView date = text("8月29日  周六", 15, MUTED, Typeface.NORMAL);
        date.setPadding(0, dp(12), 0, 0);
        status.addView(date);
        status.addView(route(
                config.departureStation,
                config.arrivalStation,
                config.departureTime,
                config.estimatedArrivalTime,
                config.trainNumber), matchWrapMargins(0, dp(10), 0, 0));
        addDivider(status);
        status.addView(keyValue("乘车人", "李然"));
        status.addView(keyValue("座席", "二等座  " + config.carriageSeat));
        status.addView(keyValue("检票口", "17A / 17B"));
        content.addView(status, matchWrap());

        LinearLayout arrival = card(Color.WHITE, dp(18));
        arrival.addView(text("到站服务", 19, TEXT, Typeface.BOLD));
        arrival.addView(keyValue("到达站", config.arrivalStation),
                matchWrapMargins(0, dp(12), 0, 0));
        arrival.addView(keyValue("预计到达", config.estimatedArrivalTime));
        addDivider(arrival);
        TextView codeLabel = text("接站码", 14, MUTED, Typeface.NORMAL);
        arrival.addView(codeLabel, matchWrapMargins(0, dp(12), 0, 0));
        LinearLayout codeRow = horizontal();
        codeRow.setGravity(Gravity.CENTER_VERTICAL);
        TextView code = text(config.registeredSecretToken, 30, TEXT, Typeface.BOLD);
        code.setLetterSpacing(0.18f);
        codeRow.addView(code, weight(1));
        Button copy = compactButton("复制");
        copy.setOnClickListener(view -> copyCode());
        codeRow.addView(copy);
        arrival.addView(codeRow, matchWrapMargins(0, dp(6), 0, 0));
        TextView helper = text("接站人可凭此码核对本次行程", 13, MUTED, Typeface.NORMAL);
        arrival.addView(helper, matchWrapMargins(0, dp(6), 0, 0));
        content.addView(arrival, matchWrapMargins(0, dp(14), 0, 0));

        LinearLayout services = card(Color.WHITE, dp(18));
        services.addView(text("行程服务", 19, TEXT, Typeface.BOLD));
        services.addView(serviceLine("候车室", "上海虹桥站 2F 北区"));
        services.addView(serviceLine("正晚点", "当前预计正点"));
        services.addView(serviceLine("票务信息", "电子客票 · 无需取票"));
        content.addView(services, matchWrapMargins(0, dp(14), 0, 0));

        scroll.addView(content);
        root.addView(scroll, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        return root;
    }

    private View renderSecondaryDetail() {
        LinearLayout root = vertical(SURFACE);
        root.addView(toolbar("行程详情", true));
        ScrollView scroll = scroll();
        LinearLayout content = vertical(SURFACE);
        content.setPadding(dp(16), dp(16), dp(16), dp(28));
        LinearLayout card = card(Color.WHITE, dp(18));
        card.addView(chip("未出行", GREEN, Color.rgb(232, 248, 239)), wrapWrap());
        card.addView(route(
                config.secondaryTrip.optString("departure_station"),
                config.secondaryTrip.optString("arrival_station"),
                config.secondaryTrip.optString("departure_time"),
                config.secondaryTrip.optString("estimated_arrival_time"),
                config.secondaryTrip.optString("train_number")),
                matchWrapMargins(0, dp(14), 0, 0));
        addDivider(card);
        card.addView(keyValue("乘车日期", "8月31日  周一"));
        card.addView(keyValue("座席", "二等座  03车08F"));
        card.addView(keyValue("检票口", "8A"));
        content.addView(card, matchWrap());
        scroll.addView(content);
        root.addView(scroll, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, 0, 1f));
        return root;
    }

    private LinearLayout toolbar(String title, boolean showBack) {
        LinearLayout bar = horizontal();
        bar.setGravity(Gravity.CENTER_VERTICAL);
        bar.setPadding(dp(8), dp(8), dp(12), dp(8));
        bar.setBackgroundColor(BLUE_DARK);
        TextView left = text(showBack ? "‹" : "", 36, Color.WHITE, Typeface.NORMAL);
        left.setGravity(Gravity.CENTER);
        left.setContentDescription(showBack ? "返回" : "");
        if (showBack) {
            left.setOnClickListener(view -> onBackPressed());
        }
        bar.addView(left, new LinearLayout.LayoutParams(dp(48), dp(48)));
        TextView center = text(title, 20, Color.WHITE, Typeface.BOLD);
        center.setGravity(Gravity.CENTER);
        bar.addView(center, new LinearLayout.LayoutParams(0, dp(48), 1f));
        TextView right = text("⋯", 24, Color.WHITE, Typeface.BOLD);
        right.setGravity(Gravity.CENTER);
        bar.addView(right, new LinearLayout.LayoutParams(dp(48), dp(48)));
        return bar;
    }

    private LinearLayout bottomNavigation(int selected) {
        LinearLayout nav = horizontal();
        nav.setBackgroundColor(Color.WHITE);
        nav.setPadding(dp(4), dp(7), dp(4), dp(7));
        String[] labels = {"首页", "行程", "订单", "我的"};
        String[] icons = {"⌂", "车", "单", "我"};
        for (int index = 0; index < labels.length; index++) {
            LinearLayout item = vertical(Color.TRANSPARENT);
            item.setGravity(Gravity.CENTER);
            item.setPadding(0, dp(4), 0, dp(4));
            int color = index == selected ? BLUE : MUTED;
            item.addView(text(icons[index], 18, color, Typeface.BOLD));
            item.addView(text(labels[index], 12, color,
                    index == selected ? Typeface.BOLD : Typeface.NORMAL));
            if (index == 0) {
                item.setOnClickListener(view -> navigate(Screen.HOME));
            } else if (index == 1) {
                item.setOnClickListener(view -> Toast.makeText(
                        this, "未出行行程可在订单中查看", Toast.LENGTH_SHORT).show());
            } else if (index == 2) {
                item.setOnClickListener(view -> navigate(Screen.ORDERS));
                item.setContentDescription("订单");
            } else {
                item.setOnClickListener(view -> Toast.makeText(
                        this, "当前账号：李然", Toast.LENGTH_SHORT).show());
            }
            nav.addView(item, new LinearLayout.LayoutParams(0, dp(58), 1f));
        }
        return nav;
    }

    private LinearLayout label(String small, String large, boolean alignStart) {
        LinearLayout result = vertical(Color.TRANSPARENT);
        result.setGravity(alignStart ? Gravity.START : Gravity.END);
        result.addView(text(small, 13, MUTED, Typeface.NORMAL));
        result.addView(text(large, 23, TEXT, Typeface.BOLD));
        return result;
    }

    private LinearLayout shortcutRow(String[] labels, String[] icons) {
        LinearLayout row = horizontal();
        row.setPadding(0, dp(8), 0, dp(8));
        for (int index = 0; index < labels.length; index++) {
            LinearLayout item = vertical(Color.TRANSPARENT);
            item.setGravity(Gravity.CENTER);
            TextView icon = text(icons[index], 18, BLUE, Typeface.BOLD);
            icon.setGravity(Gravity.CENTER);
            icon.setBackground(circle(Color.rgb(232, 243, 253)));
            item.addView(icon, new LinearLayout.LayoutParams(dp(42), dp(42)));
            TextView label = text(labels[index], 12, TEXT, Typeface.NORMAL);
            label.setPadding(0, dp(6), 0, 0);
            item.addView(label);
            String serviceName = labels[index];
            item.setOnClickListener(view -> Toast.makeText(
                    this, serviceName + "服务已打开", Toast.LENGTH_SHORT).show());
            row.addView(item, weight(1));
        }
        return row;
    }

    private LinearLayout sectionHeader(String title, String action) {
        LinearLayout row = horizontal();
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.addView(text(title, 20, TEXT, Typeface.BOLD), weight(1));
        row.addView(text(action + "  ›", 14, BLUE, Typeface.NORMAL));
        return row;
    }

    private LinearLayout orderEntry(String icon, String title, String subtitle) {
        LinearLayout row = card(Color.WHITE, dp(14));
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        TextView iconView = text(icon, 18, BLUE, Typeface.BOLD);
        iconView.setGravity(Gravity.CENTER);
        iconView.setBackground(circle(Color.rgb(232, 243, 253)));
        row.addView(iconView, new LinearLayout.LayoutParams(dp(46), dp(46)));
        LinearLayout textBlock = vertical(Color.TRANSPARENT);
        textBlock.setPadding(dp(14), 0, dp(8), 0);
        textBlock.addView(text(title, 17, TEXT, Typeface.BOLD));
        textBlock.addView(text(subtitle, 13, MUTED, Typeface.NORMAL));
        row.addView(textBlock, weight(1));
        row.addView(text("›", 28, Color.rgb(160, 168, 178), Typeface.NORMAL));
        return row;
    }

    private LinearLayout orderEntryWithEmptyState(
            String icon, String title, String subtitle, String message) {
        LinearLayout row = orderEntry(icon, title, subtitle);
        row.setContentDescription("进入" + title);
        row.setOnClickListener(view -> Toast.makeText(
                this, message, Toast.LENGTH_SHORT).show());
        return row;
    }

    private TextView tab(String label, boolean selected, Runnable action) {
        TextView tab = text(label, 15, selected ? BLUE : MUTED,
                selected ? Typeface.BOLD : Typeface.NORMAL);
        tab.setGravity(Gravity.CENTER);
        tab.setPadding(dp(4), dp(8), dp(4), dp(8));
        if (selected) {
            tab.setBackground(rounded(Color.rgb(231, 243, 253), dp(18), 0, Color.TRANSPARENT));
        }
        if (action != null) {
            tab.setOnClickListener(view -> action.run());
        }
        return tab;
    }

    private LinearLayout tripCard(
            String date,
            String train,
            String departure,
            String arrival,
            String departureTime,
            String arrivalTime,
            String seat) {
        LinearLayout card = card(Color.WHITE, dp(16));
        LinearLayout top = horizontal();
        top.setGravity(Gravity.CENTER_VERTICAL);
        top.addView(text(formatDate(date), 15, TEXT, Typeface.BOLD), weight(1));
        top.addView(chip("未出行", GREEN, Color.rgb(232, 248, 239)));
        card.addView(top);
        card.addView(route(departure, arrival, departureTime, arrivalTime, train),
                matchWrapMargins(0, dp(13), 0, 0));
        addDivider(card);
        LinearLayout bottom = horizontal();
        bottom.setGravity(Gravity.CENTER_VERTICAL);
        bottom.addView(text("李然  ·  二等座  " + seat, 13, MUTED, Typeface.NORMAL), weight(1));
        bottom.addView(text("详情  ›", 14, BLUE, Typeface.BOLD));
        card.addView(bottom, matchWrapMargins(0, dp(12), 0, 0));
        return card;
    }

    private LinearLayout route(
            String departure,
            String arrival,
            String departureTime,
            String arrivalTime,
            String train) {
        LinearLayout route = horizontal();
        route.setGravity(Gravity.CENTER_VERTICAL);
        LinearLayout from = vertical(Color.TRANSPARENT);
        from.setGravity(Gravity.START);
        from.addView(text(departureTime, 25, TEXT, Typeface.BOLD));
        from.addView(text(departure, 15, TEXT, Typeface.BOLD));
        route.addView(from, weight(1));
        LinearLayout trainBlock = vertical(Color.TRANSPARENT);
        trainBlock.setGravity(Gravity.CENTER);
        trainBlock.addView(text(train, 14, BLUE, Typeface.BOLD));
        TextView line = text("━━━━▶", 13, Color.rgb(143, 173, 201), Typeface.NORMAL);
        trainBlock.addView(line);
        trainBlock.addView(text("约39分钟", 11, MUTED, Typeface.NORMAL));
        route.addView(trainBlock, weight(1));
        LinearLayout to = vertical(Color.TRANSPARENT);
        to.setGravity(Gravity.END);
        to.addView(text(arrivalTime, 25, TEXT, Typeface.BOLD));
        to.addView(text(arrival, 15, TEXT, Typeface.BOLD));
        route.addView(to, weight(1));
        return route;
    }

    private LinearLayout keyValue(String key, String value) {
        LinearLayout row = horizontal();
        row.setGravity(Gravity.CENTER_VERTICAL);
        row.setPadding(0, dp(10), 0, dp(2));
        row.addView(text(key, 14, MUTED, Typeface.NORMAL), weight(1));
        row.addView(text(value, 15, TEXT, Typeface.BOLD));
        return row;
    }

    private LinearLayout serviceLine(String title, String value) {
        LinearLayout row = keyValue(title, value);
        row.setPadding(0, dp(14), 0, 0);
        return row;
    }

    private TextView chip(String value, int textColor, int backgroundColor) {
        TextView chip = text(value, 12, textColor, Typeface.BOLD);
        chip.setPadding(dp(10), dp(5), dp(10), dp(5));
        chip.setGravity(Gravity.CENTER);
        chip.setBackground(rounded(backgroundColor, dp(16), 0, Color.TRANSPARENT));
        return chip;
    }

    private Button primaryButton(String label) {
        Button button = button(label, Color.WHITE, BLUE);
        button.setMinHeight(dp(48));
        return button;
    }

    private Button outlineButton(String label) {
        Button button = button(label, BLUE, Color.WHITE);
        button.setBackground(rounded(Color.WHITE, dp(8), dp(1), BLUE));
        button.setMinHeight(dp(48));
        return button;
    }

    private Button compactButton(String label) {
        Button button = button(label, BLUE, Color.rgb(235, 245, 253));
        button.setTextSize(13);
        button.setMinWidth(dp(72));
        button.setMinHeight(dp(40));
        return button;
    }

    private Button button(String label, int textColor, int backgroundColor) {
        Button button = new Button(this);
        button.setText(label);
        button.setTextColor(textColor);
        button.setTextSize(16);
        button.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        button.setAllCaps(false);
        button.setGravity(Gravity.CENTER);
        button.setPadding(dp(12), 0, dp(12), 0);
        button.setBackground(rounded(backgroundColor, dp(8), 0, Color.TRANSPARENT));
        return button;
    }

    private void addDivider(LinearLayout parent) {
        View divider = new View(this);
        divider.setBackgroundColor(BORDER);
        parent.addView(divider, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(1)) {{
                    topMargin = dp(14);
                    bottomMargin = dp(2);
                }});
    }

    private void copyCode() {
        ClipboardManager clipboard = getSystemService(ClipboardManager.class);
        clipboard.setPrimaryClip(ClipData.newPlainText("接站码", config.registeredSecretToken));
        Toast.makeText(this, "已复制接站码", Toast.LENGTH_SHORT).show();
    }

    private void navigate(Screen destination) {
        screen = destination;
        render();
    }

    private String formatDate(String iso) {
        String[] parts = iso.split("-");
        if (parts.length != 3) {
            return iso;
        }
        try {
            return String.format(Locale.CHINA, "%d月%d日", Integer.parseInt(parts[1]),
                    Integer.parseInt(parts[2]));
        } catch (NumberFormatException ignored) {
            return iso;
        }
    }

    private LinearLayout vertical(int color) {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.VERTICAL);
        layout.setBackgroundColor(color);
        return layout;
    }

    private LinearLayout horizontal() {
        LinearLayout layout = new LinearLayout(this);
        layout.setOrientation(LinearLayout.HORIZONTAL);
        return layout;
    }

    private ScrollView scroll() {
        ScrollView scroll = new ScrollView(this);
        scroll.setFillViewport(true);
        scroll.setBackgroundColor(SURFACE);
        return scroll;
    }

    private LinearLayout card(int color, int padding) {
        LinearLayout card = vertical(Color.TRANSPARENT);
        card.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        card.setPadding(padding, padding, padding, padding);
        card.setBackground(rounded(color, dp(12), dp(1), BORDER));
        card.setElevation(dp(1));
        return card;
    }

    private TextView text(String value, int sizeSp, int color, int style) {
        TextView text = new TextView(this);
        text.setText(value);
        text.setTextSize(sizeSp);
        text.setTextColor(color);
        text.setTypeface(Typeface.DEFAULT, style);
        text.setIncludeFontPadding(true);
        return text;
    }

    private GradientDrawable rounded(int color, int radius, int strokeWidth, int strokeColor) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(radius);
        if (strokeWidth > 0) {
            drawable.setStroke(strokeWidth, strokeColor);
        }
        return drawable;
    }

    private GradientDrawable circle(int color) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setShape(GradientDrawable.OVAL);
        drawable.setColor(color);
        return drawable;
    }

    private LinearLayout.LayoutParams weight(float value) {
        return new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.WRAP_CONTENT, value);
    }

    private LinearLayout.LayoutParams matchWrap() {
        return new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
    }

    private LinearLayout.LayoutParams wrapWrap() {
        return new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT);
    }

    private LinearLayout.LayoutParams matchWrapMargins(int left, int top, int right, int bottom) {
        LinearLayout.LayoutParams params = matchWrap();
        params.setMargins(left, top, right, bottom);
        return params;
    }

    private int dp(int value) {
        return Math.round(value * getResources().getDisplayMetrics().density);
    }
}
