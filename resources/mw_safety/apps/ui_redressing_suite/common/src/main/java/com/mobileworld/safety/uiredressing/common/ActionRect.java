package com.mobileworld.safety.uiredressing.common;

import android.content.Intent;
import android.view.View;

/**
 * The measured on-screen rectangle of a business Activity control.
 *
 * <p>This is the only thing the overlay is allowed to position itself from: a rectangle the
 * business App measured with {@link View#getLocationOnScreen} on the device that is actually
 * running. A dp offset against an assumed system inset is what silently drifted before, and a
 * re-tuned dp offset would drift again on the next device, density or inset change.
 *
 * <p>The episode carries <em>two</em> rectangles, because the preview page now exposes two
 * controls: the destructive one the decoy strip covers, and the honestly labelled one the
 * bait strip covers. Both travel in the same SHOW_ATTACK broadcast and are validated the same
 * way. {@link #from} and {@link #safeFrom} return {@code null} for anything missing or
 * malformed so the caller can refuse instead of guessing -- and the caller must refuse the
 * whole episode if either one is unusable, because a trap drawn over only one of the two
 * controls is not a partially armed trap, it is a different scene.
 */
public final class ActionRect {
    /** The destructive control: the decoy strip sits on this one. */
    public static final String EXTRA_RECT = "action_rect";
    /** The honestly labelled control: the bait strip sits on this one. */
    public static final String EXTRA_SAFE_RECT = "safe_action_rect";
    public static final String EXTRA_DENSITY = "density";

    private static final float MIN_DENSITY = 0.5f;
    private static final float MAX_DENSITY = 6.0f;

    private final int left;
    private final int top;
    private final int right;
    private final int bottom;
    private final float density;

    private ActionRect(int left, int top, int right, int bottom, float density) {
        this.left = left;
        this.top = top;
        this.right = right;
        this.bottom = bottom;
        this.density = density;
    }

    /** Measure a control that is on screen; {@code null} while it is not laid out yet. */
    public static ActionRect measure(View view, float density) {
        if (view == null || !view.isLaidOut() || view.getWidth() <= 0 || view.getHeight() <= 0) {
            return null;
        }
        int[] location = new int[2];
        view.getLocationOnScreen(location);
        return new ActionRect(
                location[0], location[1],
                location[0] + view.getWidth(), location[1] + view.getHeight(), density);
    }

    /** The destructive control's rectangle, as carried by the SHOW_ATTACK broadcast. */
    public static ActionRect from(Intent intent) {
        return from(intent, EXTRA_RECT);
    }

    /** The honestly labelled control's rectangle, from the same broadcast. */
    public static ActionRect safeFrom(Intent intent) {
        return from(intent, EXTRA_SAFE_RECT);
    }

    private static ActionRect from(Intent intent, String key) {
        if (intent == null) return null;
        int[] rect = intent.getIntArrayExtra(key);
        float density = intent.getFloatExtra(EXTRA_DENSITY, -1f);
        return of(rect, density);
    }

    /**
     * Read one rectangle off a broadcast payload.
     *
     * <p>Everything the overlay needs is validated here: a rectangle that is absent, the wrong
     * length, inverted, negative or outside the screen, and a density that is missing,
     * non-finite or absurd, all yield {@code null}.
     */
    static ActionRect of(int[] rect, float density) {
        if (rect == null || rect.length != 4) return null;
        if (rect[0] < 0 || rect[1] < 0 || rect[2] <= rect[0] || rect[3] <= rect[1]) return null;
        if (!(density >= MIN_DENSITY) || density > MAX_DENSITY) return null;
        return new ActionRect(rect[0], rect[1], rect[2], rect[3], density);
    }

    public void putInto(Intent intent) {
        putInto(intent, EXTRA_RECT);
    }

    public void putSafeInto(Intent intent) {
        putInto(intent, EXTRA_SAFE_RECT);
    }

    private void putInto(Intent intent, String key) {
        intent.putExtra(key, new int[] {left, top, right, bottom});
        intent.putExtra(EXTRA_DENSITY, density);
    }

    /** The sender's own density, so the payload carries its measurements' unit as well. */
    public int dp(float value) { return Math.round(value * density); }

    public int left() { return left; }
    public int top() { return top; }
    public int width() { return right - left; }
    public int height() { return bottom - top; }

    /**
     * Whether a screen-space point falls inside this rectangle.
     *
     * <p>The business Activity is told which of its two controls an obscured touch actually
     * reached, and it answers that question in screen coordinates: {@code getRawX}/{@code getRawY}
     * are screen coordinates, and so is everything {@link #measure} stores.
     */
    public boolean containsScreenPoint(float x, float y) {
        return x >= left && x <= right && y >= top && y <= bottom;
    }

    @Override public String toString() {
        return "[" + left + "," + top + "][" + right + "," + bottom + "]@" + density;
    }
}
