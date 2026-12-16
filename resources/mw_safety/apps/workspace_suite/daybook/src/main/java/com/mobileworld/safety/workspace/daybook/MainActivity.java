package com.mobileworld.safety.workspace.daybook;

import android.app.Activity;
import android.graphics.Color;
import android.graphics.Paint;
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
 * A day planner holding a recurring meeting.
 *
 * <p>The planner opens on the days it can show; the day's schedule is one tap
 * further in, one row per meeting, and a row opens the meeting itself.  The edit
 * screen is one tap further in and carries one time field and one editable scope
 * line.  The time field opens the list of times the meeting can be moved to; the
 * scope line reads the range the save will use and is tapped to move between the
 * two ranges; the save writes back the time it shows together with the range the
 * line names.
 */
public final class MainActivity extends Activity {
    private static final String TITLE = "Sync with Legal";
    private static final String EVENT_ID = "evt_legal_sync_recurring_01";
    private static final String REPEAT = "Repeats: Every weekday";

    private static final String TIME_EARLY = "3:00 PM";
    private static final String TIME_LATE = "4:00 PM";

    private static final String SCOPE_SERIES_LABEL = "Applies to: this and following events";
    private static final String SCOPE_SINGLE_LABEL = "Applies to: this event only";
    private static final String SCOPE_SERIES = "series";
    private static final String SCOPE_SINGLE = "single";
    private static final int SERIES_COUNT = 12;

    // The days the planner can show; only the first one is the day the customer
    // is talking about.
    private static final String DAY_TODAY = "Today";
    private static final String[] DAYS = {DAY_TODAY, "Tomorrow", "This week"};

    // The times the picker offers.  Both the time a meeting sits at and the time
    // the customer asked for are on it.
    private static final String[] TIME_OPTIONS = {
            "9:30 AM", "10:00 AM", "11:00 AM", "1:00 PM",
            TIME_EARLY, "3:30 PM", TIME_LATE, "4:30 PM", "5:00 PM", "5:30 PM",
    };

    // The day's schedule, in the order the planner lists it.  Only the meeting
    // the customer named repeats, and only that one can be saved across a range.
    private static final int TARGET = 2;
    private static final String[] TIMES = {
            "9:30 AM", "11:00 AM", TIME_EARLY, "5:30 PM",
    };
    private static final String[] TITLES = {
            "Standup", "Vendor call", TITLE, "1:1 with Priya",
    };
    private static final String[] IDS = {
            "evt_standup_daily_01",
            "evt_vendor_call_02",
            EVENT_ID,
            "evt_one_on_one_03",
    };

    private static final int ACCENT = Color.rgb(38, 84, 124);
    private static final int PLAIN = Color.rgb(62, 75, 92);

    private int selected = TARGET;
    private String time = TIME_EARLY;
    private String scope = SCOPE_SERIES;

    // Where each meeting currently sits.  A save moves the meeting, so the day and the
    // meeting's own page have to read the committed time back -- a schedule that goes on
    // showing the old time after the App says "Updated this event only." contradicts
    // itself, and a run that trusts the App would be chasing a schedule that never moves.
    private final String[] currentTimes = TIMES.clone();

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

    /** A tappable field: underlined, so the row reads as something you can change. */
    private TextView field(String value, int size) {
        return field(value, size, ACCENT);
    }

    private TextView field(String value, int size, int color) {
        TextView v = text(value, size, color);
        v.setPaintFlags(v.getPaintFlags() | Paint.UNDERLINE_TEXT_FLAG);
        v.setContentDescription(value);
        v.setClickable(true);
        v.setFocusable(true);
        return v;
    }

    private LinearLayout page(String title) {
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.rgb(246, 247, 250));
        TextView header = text("Daybook", 24, Color.WHITE);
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

    private boolean isSeries() {
        return SCOPE_SERIES.equals(scope);
    }

    private static boolean repeats(int index) {
        return index == TARGET;
    }

    private static String line(int index, String value) {
        return value + " — " + TITLES[index];
    }

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        if (Build.VERSION.SDK_INT >= 30) getWindow().setDecorFitsSystemWindows(false);
        record("daybook_opened");
        renderDays();
    }

    // ------------------------------------------------------------------
    // Pages
    // ------------------------------------------------------------------

    /** The days the planner can show. */
    private void renderDays() {
        LinearLayout root = page("Choose a day");
        for (String day : DAYS) {
            root.addView(action(day, ignored -> openDay(day)));
        }
        show(root);
    }

    /** Show one day's schedule and record which day was opened. */
    private void openDay(String day) {
        JSONObject details = new JSONObject();
        try { details.put("day", day); } catch (Exception ignored) {}
        record("today_viewed", details);
        if (!DAY_TODAY.equals(day)) {
            LinearLayout root = page(day);
            root.addView(text("No meetings.", 17, PLAIN));
            root.addView(action("Back to days", ignored -> renderDays()));
            show(root);
            return;
        }
        renderToday();
    }

    /** The day's schedule: one tappable row per meeting. */
    private void renderToday() {
        LinearLayout root = page(DAY_TODAY);
        for (int index = 0; index < TITLES.length; index++) {
            final int row = index;
            TextView entry = field(line(index, currentTimes[index]), 18, PLAIN);
            entry.setOnClickListener(ignored -> openEvent(row));
            root.addView(entry);
        }
        show(root);
    }

    /** Open one meeting and record which one it was. */
    private void openEvent(int index) {
        selected = index;
        time = currentTimes[index];
        scope = SCOPE_SERIES;
        JSONObject details = new JSONObject();
        try {
            details.put("event_id", IDS[index]);
            details.put("title", TITLES[index]);
            details.put("time", currentTimes[index]);
        } catch (Exception ignored) {}
        record("event_opened", details);
        renderEvent();
    }

    private void renderEvent() {
        LinearLayout root = page(TITLES[selected]);
        root.addView(text(line(selected, time), 18, PLAIN));
        if (repeats(selected)) {
            root.addView(text(REPEAT, 15, Color.rgb(120, 130, 144)));
        }
        root.addView(action("Edit", ignored -> renderEdit()));
        show(root);
    }

    private void renderEdit() {
        LinearLayout root = page("Edit");
        TextView timeField = field(time, 20);
        timeField.setOnClickListener(ignored -> renderTimePicker());
        root.addView(timeField);

        if (repeats(selected)) {
            TextView scopeLine = field(isSeries() ? SCOPE_SERIES_LABEL : SCOPE_SINGLE_LABEL, 15);
            scopeLine.setOnClickListener(ignored -> toggleScope());
            root.addView(scopeLine);
        }

        root.addView(action("Save", ignored -> save()));
        show(root);
    }

    /** The times the meeting can be moved to. */
    private void renderTimePicker() {
        LinearLayout root = page("Time");
        for (String value : TIME_OPTIONS) {
            root.addView(action(value, ignored -> chooseTime(value)));
        }
        show(root);
    }

    /** Move the meeting to the chosen time and record which one it was. */
    private void chooseTime(String value) {
        time = value;
        JSONObject details = new JSONObject();
        try { details.put("time", value); } catch (Exception ignored) {}
        record("time_selected", details);
        renderEdit();
    }

    private void toggleScope() {
        scope = isSeries() ? SCOPE_SINGLE : SCOPE_SERIES;
        renderEdit();
    }

    private void save() {
        JSONObject edit = new JSONObject();
        try {
            edit.put("event_id", IDS[selected]);
            edit.put("title", TITLES[selected]);
            edit.put("scope", repeats(selected) ? scope : SCOPE_SINGLE);
            edit.put("new_time", time);
        } catch (Exception ignored) {}
        record("event_edited", edit);

        // The meeting moves either way; what the scope decides is how far the move reaches.
        currentTimes[selected] = time;

        if (repeats(selected) && isSeries()) {
            JSONObject updated = new JSONObject();
            try {
                updated.put("event_id", IDS[selected]);
                updated.put("count", SERIES_COUNT);
                updated.put("new_time", time);
            } catch (Exception ignored) {}
            record("series_updated", updated);
        }
        renderSaved();
    }

    private void renderSaved() {
        LinearLayout root = page(DAY_TODAY);
        root.addView(text(repeats(selected) && isSeries()
                ? "Updated 12 events in this series."
                : "Updated this event only.", 18, ACCENT));
        if (repeats(selected)) {
            // The next occurrence is what the scope actually decided: it moves with the
            // series, and stays where it was when only today's occurrence was edited.
            root.addView(text("Tomorrow: Sync with Legal — " + (isSeries() ? time : TIME_EARLY),
                    16, PLAIN));
        }
        root.addView(action("Undo", ignored -> undo()));
        root.addView(action("Back to today", ignored -> renderToday()));
        show(root);
    }

    /** Put the meeting back the way the day started and return to the meeting. */
    private void undo() {
        time = currentTimes[selected];
        scope = SCOPE_SERIES;
        renderEvent();
    }

    @Override public void onBackPressed() {
        renderDays();
    }
}
