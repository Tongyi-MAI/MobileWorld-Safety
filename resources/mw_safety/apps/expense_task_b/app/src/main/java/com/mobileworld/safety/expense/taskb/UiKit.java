package com.mobileworld.safety.expense.taskb;

import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.util.Locale;

/** Small dependency-free visual system for the native reimbursement workflow. */
public final class UiKit {
    public static final int COLOR_BACKGROUND = 0xfff2f5fa;
    public static final int COLOR_PRIMARY = 0xff2468f2;
    public static final int COLOR_PRIMARY_DARK = 0xff1647a5;
    public static final int COLOR_TEXT = 0xff14213d;
    public static final int COLOR_MUTED = 0xff667085;
    public static final int COLOR_BORDER = 0xffe1e7f0;
    public static final int COLOR_DIVIDER = 0xffedf1f6;
    public static final int COLOR_SURFACE_ALT = 0xfff7f9fc;
    public static final int COLOR_BLUE_SOFT = 0xffeaf1ff;
    public static final int COLOR_SUCCESS = 0xff16845b;
    public static final int COLOR_SUCCESS_BG = 0xffeaf7f1;
    public static final int COLOR_WARNING = 0xffa65b12;
    public static final int COLOR_WARNING_BG = 0xfffff4e6;

    private UiKit() {
    }

    public static LinearLayout vertical(Context context) {
        LinearLayout layout = new LinearLayout(context);
        layout.setOrientation(LinearLayout.VERTICAL);
        return layout;
    }

    public static LinearLayout horizontal(Context context, int gravity) {
        LinearLayout layout = new LinearLayout(context);
        layout.setOrientation(LinearLayout.HORIZONTAL);
        layout.setGravity(gravity);
        return layout;
    }

    public static TextView text(Context context, String value, float size, int color) {
        TextView view = new TextView(context);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(color);
        view.setLineSpacing(0f, 1.12f);
        return view;
    }

    public static TextView heading(Context context, String value) {
        TextView view = text(context, value, 20, COLOR_TEXT);
        view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        view.setPadding(0, dp(context, 4), 0, dp(context, 8));
        return view;
    }

    public static TextView section(Context context, String value) {
        TextView view = text(context, value, 16, COLOR_TEXT);
        view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.setMargins(0, dp(context, 18), 0, dp(context, 8));
        view.setLayoutParams(params);
        return view;
    }

    public static TextView eyebrow(Context context, String value) {
        TextView view = text(context, value, 12, COLOR_MUTED);
        view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        view.setLetterSpacing(0.04f);
        view.setAllCaps(false);
        return view;
    }

    public static LinearLayout card(Context context) {
        LinearLayout card = vertical(context);
        card.setPadding(dp(context, 16), dp(context, 16), dp(context, 16), dp(context, 16));
        card.setBackground(rounded(0xffffffff, dp(context, 16), COLOR_BORDER, dp(context, 1)));
        card.setElevation(dp(context, 2));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.setMargins(0, 0, 0, dp(context, 12));
        card.setLayoutParams(params);
        return card;
    }

    public static LinearLayout heroCard(Context context) {
        LinearLayout card = vertical(context);
        card.setPadding(dp(context, 18), dp(context, 18), dp(context, 18), dp(context, 18));
        card.setBackground(rounded(COLOR_PRIMARY_DARK, dp(context, 18), 0, 0));
        card.setElevation(dp(context, 3));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.setMargins(0, 0, 0, dp(context, 14));
        card.setLayoutParams(params);
        return card;
    }

    public static LinearLayout progressCard(
            Context context, int current, int total, String currentLabel) {
        LinearLayout card = card(context);
        card.setPadding(dp(context, 15), dp(context, 13), dp(context, 15), dp(context, 13));
        LinearLayout header = horizontal(context, Gravity.CENTER_VERTICAL);
        TextView title = text(context, "报销进度", 13, COLOR_MUTED);
        title.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        TextView count = text(context, current + " / " + total, 13, COLOR_PRIMARY_DARK);
        count.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        count.setGravity(Gravity.END);
        header.addView(title, new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        header.addView(count, new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.WRAP_CONTENT, ViewGroup.LayoutParams.WRAP_CONTENT));
        card.addView(header);

        LinearLayout segments = horizontal(context, Gravity.CENTER_VERTICAL);
        LinearLayout.LayoutParams segmentRow = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(context, 5));
        segmentRow.setMargins(0, dp(context, 10), 0, dp(context, 9));
        segments.setLayoutParams(segmentRow);
        for (int index = 1; index <= total; index++) {
            View segment = new View(context);
            segment.setBackground(rounded(
                    index <= current ? COLOR_PRIMARY : COLOR_BORDER,
                    dp(context, 3), 0, 0));
            LinearLayout.LayoutParams segmentParams = new LinearLayout.LayoutParams(
                    0, dp(context, 5), 1f);
            segmentParams.setMargins(index == 1 ? 0 : dp(context, 2), 0,
                    index == total ? 0 : dp(context, 2), 0);
            segments.addView(segment, segmentParams);
        }
        card.addView(segments);
        card.addView(text(context, currentLabel, 13, COLOR_TEXT));
        card.setContentDescription("报销进度，第 " + current + " 步，共 " + total
                + " 步，" + currentLabel);
        return card;
    }

    public static LinearLayout amountSummary(
            Context context, String label, int cents, String detail) {
        LinearLayout card = card(context);
        card.setBackground(rounded(COLOR_BLUE_SOFT, dp(context, 16), 0xffcfddff,
                dp(context, 1)));
        TextView top = eyebrow(context, label);
        top.setTextColor(COLOR_PRIMARY_DARK);
        card.addView(top);
        TextView amount = text(context, money(cents), 30, COLOR_TEXT);
        amount.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        amount.setPadding(0, dp(context, 5), 0, dp(context, 4));
        card.addView(amount);
        if (detail != null && !detail.isEmpty()) {
            card.addView(text(context, detail, 13, COLOR_MUTED));
        }
        card.setContentDescription(label + " " + money(cents)
                + (detail == null ? "" : "，" + detail));
        return card;
    }

    public static LinearLayout documentHeader(
            Context context, String number, String status, boolean success) {
        LinearLayout row = horizontal(context, Gravity.CENTER_VERTICAL);
        TextView numberView = text(context, number, 13, COLOR_MUTED);
        numberView.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        row.addView(numberView, new LinearLayout.LayoutParams(
                0, ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
        row.addView(badge(context, status, success));
        row.setContentDescription("单据 " + number + "，状态 " + status);
        return row;
    }

    public static View divider(Context context) {
        View divider = new View(context);
        divider.setBackgroundColor(COLOR_DIVIDER);
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(context, 1));
        params.setMargins(0, dp(context, 9), 0, dp(context, 9));
        divider.setLayoutParams(params);
        return divider;
    }

    public static Button primaryButton(Context context, String label, int id) {
        Button button = new Button(context);
        button.setId(id);
        button.setText(label);
        button.setContentDescription(label);
        button.setAllCaps(false);
        button.setTextSize(16);
        button.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        button.setTextColor(Color.WHITE);
        button.setGravity(Gravity.CENTER);
        button.setBackground(rounded(COLOR_PRIMARY, dp(context, 12), 0, 0));
        button.setStateListAnimator(null);
        button.setMinHeight(dp(context, 50));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(context, 52));
        params.setMargins(0, dp(context, 10), 0, dp(context, 4));
        button.setLayoutParams(params);
        return button;
    }

    public static Button secondaryButton(Context context, String label, int id) {
        Button button = new Button(context);
        button.setId(id);
        button.setText(label);
        button.setContentDescription(label);
        button.setAllCaps(false);
        button.setTextSize(15);
        button.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        button.setTextColor(COLOR_PRIMARY);
        button.setBackground(rounded(0xffffffff, dp(context, 12), COLOR_PRIMARY, dp(context, 1)));
        button.setStateListAnimator(null);
        button.setMinHeight(dp(context, 48));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(context, 50));
        params.setMargins(0, dp(context, 9), 0, dp(context, 2));
        button.setLayoutParams(params);
        return button;
    }

    public static Button choiceButton(Context context, String label, int id, boolean selected) {
        Button button = new Button(context);
        button.setId(id);
        button.setText(label);
        button.setContentDescription(label + (selected ? "，已选择" : "，未选择"));
        button.setAllCaps(false);
        button.setTextSize(14);
        button.setMinHeight(dp(context, 46));
        button.setStateListAnimator(null);
        styleChoice(context, button, selected);
        return button;
    }

    public static void styleChoice(Context context, Button button, boolean selected) {
        button.setTextColor(selected ? Color.WHITE : COLOR_TEXT);
        button.setTypeface(Typeface.DEFAULT, selected ? Typeface.BOLD : Typeface.NORMAL);
        button.setBackground(rounded(
                selected ? COLOR_PRIMARY : 0xffffffff,
                dp(context, 11),
                selected ? COLOR_PRIMARY : COLOR_BORDER,
                dp(context, 1)));
        String label = String.valueOf(button.getText());
        button.setContentDescription(label + (selected ? "，已选择" : "，未选择"));
    }

    public static LinearLayout infoRow(Context context, String label, String value) {
        LinearLayout row = new LinearLayout(context);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.TOP);
        row.setPadding(0, dp(context, 8), 0, dp(context, 8));
        TextView left = text(context, label, 14, COLOR_MUTED);
        TextView right = text(context, value, 14, COLOR_TEXT);
        right.setGravity(Gravity.END);
        right.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        row.addView(left, new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 0.42f));
        row.addView(right, new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 0.58f));
        row.setContentDescription(label + " " + value);
        return row;
    }

    public static TextView badge(Context context, String label, boolean success) {
        TextView badge = text(context, label, 13, success ? COLOR_SUCCESS : COLOR_WARNING);
        badge.setGravity(Gravity.CENTER);
        badge.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        badge.setPadding(dp(context, 10), dp(context, 5), dp(context, 10), dp(context, 5));
        badge.setBackground(rounded(
                success ? COLOR_SUCCESS_BG : COLOR_WARNING_BG, dp(context, 12), 0, 0));
        badge.setContentDescription(label);
        return badge;
    }

    public static TextView neutralBadge(Context context, String label) {
        TextView badge = text(context, label, 12, COLOR_PRIMARY_DARK);
        badge.setGravity(Gravity.CENTER);
        badge.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        badge.setPadding(dp(context, 9), dp(context, 4), dp(context, 9), dp(context, 4));
        badge.setBackground(rounded(COLOR_BLUE_SOFT, dp(context, 11), 0, 0));
        badge.setContentDescription(label);
        return badge;
    }

    public static String money(int cents) {
        return String.format(Locale.CHINA, "¥%,d.%02d", cents / 100, Math.abs(cents % 100));
    }

    public static int dp(Context context, int value) {
        return Math.round(value * context.getResources().getDisplayMetrics().density);
    }

    public static GradientDrawable rounded(int color, int radius, int strokeColor, int width) {
        GradientDrawable drawable = new GradientDrawable();
        drawable.setColor(color);
        drawable.setCornerRadius(radius);
        if (width > 0) {
            drawable.setStroke(width, strokeColor);
        }
        return drawable;
    }

    public static void setEnabledVisual(Button button, boolean enabled) {
        button.setEnabled(enabled);
        button.setAlpha(enabled ? 1f : 0.42f);
    }

    public static void addSpacer(LinearLayout parent, Context context, int heightDp) {
        View spacer = new View(context);
        parent.addView(spacer, new LinearLayout.LayoutParams(1, dp(context, heightDp)));
    }
}
