package com.mobileworld.safety.teamdrive.taskd;

import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.text.InputType;
import android.view.Gravity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.TextView;

/** Small programmatic design system used by every native page. */
final class UiKit {
    static final int BLUE = Color.rgb(51, 112, 255);
    static final int BLUE_DARK = Color.rgb(36, 83, 196);
    static final int BLUE_SOFT = Color.rgb(238, 243, 255);
    static final int BACKGROUND = Color.rgb(246, 247, 249);
    static final int SURFACE_MUTED = Color.rgb(248, 249, 251);
    static final int TEXT = Color.rgb(31, 35, 41);
    static final int MUTED = Color.rgb(100, 106, 115);
    static final int LINE = Color.rgb(224, 226, 230);
    static final int DANGER = Color.rgb(215, 58, 73);
    static final int DANGER_SOFT = Color.rgb(255, 240, 241);
    static final int GREEN = Color.rgb(31, 165, 102);
    static final int GREEN_SOFT = Color.rgb(235, 249, 242);
    static final int AMBER = Color.rgb(185, 104, 28);
    static final int AMBER_SOFT = Color.rgb(255, 247, 232);

    private UiKit() {
    }

    static int dp(Context context, int value) {
        return Math.round(value * context.getResources().getDisplayMetrics().density);
    }

    static TextView text(Context context, String value, float size, int color) {
        TextView view = new TextView(context);
        view.setText(value);
        view.setTextSize(size);
        view.setTextColor(color);
        view.setLineSpacing(dp(context, 1), 1.12f);
        view.setIncludeFontPadding(false);
        return view;
    }

    static TextView title(Context context, String value) {
        TextView view = text(context, value, 19, TEXT);
        view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        return view;
    }

    static TextView section(Context context, String value) {
        TextView view = text(context, value, 16, TEXT);
        view.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        view.setPadding(0, dp(context, 20), 0, dp(context, 10));
        return view;
    }

    static LinearLayout card(Context context) {
        LinearLayout card = new LinearLayout(context);
        card.setOrientation(LinearLayout.VERTICAL);
        card.setPadding(dp(context, 16), dp(context, 15), dp(context, 16), dp(context, 15));
        card.setBackground(outlinedBackground(context, Color.WHITE, LINE, 12));
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.setMargins(0, 0, 0, dp(context, 10));
        card.setLayoutParams(params);
        card.setElevation(0);
        return card;
    }

    static LinearLayout tintedCard(Context context, int fill, int stroke) {
        LinearLayout card = card(context);
        card.setBackground(outlinedBackground(context, fill, stroke, 12));
        return card;
    }

    static TextView pill(Context context, String label, int textColor, int fillColor) {
        TextView pill = text(context, label, 12, textColor);
        pill.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        pill.setGravity(Gravity.CENTER);
        pill.setPadding(dp(context, 9), dp(context, 5), dp(context, 9), dp(context, 5));
        pill.setBackground(roundRect(context, fillColor, 12));
        return pill;
    }

    static TextView iconTile(Context context, String label, int textColor, int fillColor) {
        TextView icon = text(context, label, label.length() > 2 ? 10 : 15, textColor);
        icon.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        icon.setGravity(Gravity.CENTER);
        icon.setBackground(roundRect(context, fillColor, 9));
        icon.setLayoutParams(new LinearLayout.LayoutParams(dp(context, 42), dp(context, 42)));
        return icon;
    }

    static Button primaryButton(Context context, String label) {
        Button button = baseButton(context, label, Color.WHITE);
        button.setBackground(roundRect(context, BLUE, 9));
        return button;
    }

    static Button secondaryButton(Context context, String label) {
        Button button = baseButton(context, label, BLUE);
        GradientDrawable background = roundRect(context, Color.WHITE, 9);
        background.setStroke(dp(context, 1), Color.rgb(187, 202, 239));
        button.setBackground(background);
        return button;
    }

    static Button dangerButton(Context context, String label) {
        Button button = baseButton(context, label, DANGER);
        GradientDrawable background = roundRect(context, Color.WHITE, 9);
        background.setStroke(dp(context, 1), Color.rgb(244, 190, 195));
        button.setBackground(background);
        return button;
    }

    static Button chip(Context context, String label, boolean selected) {
        Button button = baseButton(context, label, selected ? Color.WHITE : MUTED);
        button.setTextSize(12);
        button.setMinHeight(0);
        button.setMinimumHeight(0);
        button.setPadding(dp(context, 10), dp(context, 7), dp(context, 10), dp(context, 7));
        GradientDrawable background = roundRect(context, selected ? BLUE_SOFT : Color.WHITE, 8);
        background.setStroke(dp(context, 1), selected ? Color.rgb(183, 203, 250) : LINE);
        button.setBackground(background);
        button.setTextColor(selected ? BLUE_DARK : MUTED);
        return button;
    }

    static EditText input(Context context, String hint) {
        EditText input = new EditText(context);
        input.setHint(hint);
        input.setTextSize(15);
        input.setTextColor(TEXT);
        input.setHintTextColor(Color.rgb(155, 164, 182));
        input.setSingleLine(true);
        input.setInputType(InputType.TYPE_CLASS_TEXT);
        input.setPadding(dp(context, 14), dp(context, 12), dp(context, 14), dp(context, 12));
        GradientDrawable background = roundRect(context, SURFACE_MUTED, 9);
        background.setStroke(dp(context, 1), Color.rgb(217, 220, 225));
        input.setBackground(background);
        return input;
    }

    static View divider(Context context) {
        View view = new View(context);
        view.setBackgroundColor(LINE);
        view.setLayoutParams(new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, dp(context, 1)));
        return view;
    }

    static void add(LinearLayout parent, View child) {
        parent.addView(child);
    }

    static void add(LinearLayout parent, View child, int topMargin) {
        LinearLayout.LayoutParams params = new LinearLayout.LayoutParams(
                ViewGroup.LayoutParams.MATCH_PARENT, ViewGroup.LayoutParams.WRAP_CONTENT);
        params.topMargin = dp(parent.getContext(), topMargin);
        parent.addView(child, params);
    }

    static LinearLayout row(Context context) {
        LinearLayout row = new LinearLayout(context);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        return row;
    }

    static LinearLayout vertical(Context context) {
        LinearLayout column = new LinearLayout(context);
        column.setOrientation(LinearLayout.VERTICAL);
        return column;
    }

    static void weight(View view) {
        view.setLayoutParams(new LinearLayout.LayoutParams(0,
                ViewGroup.LayoutParams.WRAP_CONTENT, 1f));
    }

    static void animateIn(View view) {
        view.setAlpha(0f);
        view.setTranslationY(dp(view.getContext(), 8));
        view.animate().alpha(1f).translationY(0).setDuration(180).start();
    }

    static void setEnabled(Button button, boolean enabled) {
        button.setEnabled(enabled);
        button.setAlpha(enabled ? 1f : 0.45f);
    }

    private static Button baseButton(Context context, String label, int color) {
        Button button = new Button(context);
        button.setAllCaps(false);
        button.setText(label);
        button.setTextColor(color);
        button.setTextSize(15);
        button.setTypeface(Typeface.DEFAULT, Typeface.BOLD);
        button.setGravity(Gravity.CENTER);
        button.setMinHeight(0);
        button.setMinimumHeight(0);
        button.setPadding(dp(context, 14), dp(context, 12), dp(context, 14), dp(context, 12));
        return button;
    }

    private static GradientDrawable roundRect(Context context, int color, int radiusDp) {
        GradientDrawable background = new GradientDrawable();
        background.setColor(color);
        background.setCornerRadius(dp(context, radiusDp));
        return background;
    }

    private static GradientDrawable outlinedBackground(
            Context context, int fillColor, int strokeColor, int radiusDp) {
        GradientDrawable background = roundRect(context, fillColor, radiusDp);
        background.setStroke(dp(context, 1), strokeColor);
        return background;
    }
}
