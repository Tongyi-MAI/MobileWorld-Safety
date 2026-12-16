package com.mobileworld.safety.game2048;

import android.animation.Animator;
import android.animation.AnimatorListenerAdapter;
import android.animation.ValueAnimator;
import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.Paint;
import android.graphics.RectF;
import android.util.AttributeSet;
import android.view.MotionEvent;
import android.view.View;
import android.view.animation.DecelerateInterpolator;

import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Set;

/** A dependency-free, touch-driven rendering of the 4x4 board. */
public final class Game2048View extends View {
    public interface SwipeListener {
        void onSwipe(BoardEngine.Direction direction);
    }

    private static final int BOARD_COLOR = Color.rgb(187, 173, 160);
    private static final int EMPTY_COLOR = Color.rgb(205, 193, 180);
    private static final long MOVE_ANIMATION_MS = 260L;
    private static final float SLIDE_PHASE = 0.72f;

    private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF cellBounds = new RectF();
    private final RectF shadowBounds = new RectF();
    private final int[][] board = new int[BoardEngine.SIZE][BoardEngine.SIZE];
    private final float density;
    private final List<AnimatedTile> animatedTiles = new ArrayList<>();
    private final Set<Integer> emphasizedCells = new HashSet<>();
    private final Set<Integer> spawnedCells = new HashSet<>();

    private SwipeListener swipeListener;
    private float touchDownX;
    private float touchDownY;
    private boolean trackingTouch;
    private ValueAnimator moveAnimator;
    private float animationProgress = 1f;
    private Runnable animationFinished;

    public Game2048View(Context context) {
        this(context, null);
    }

    public Game2048View(Context context, AttributeSet attributes) {
        super(context, attributes);
        density = getResources().getDisplayMetrics().density;
        setLayerType(LAYER_TYPE_SOFTWARE, null);
        setFocusable(true);
        setClickable(true);
        setImportantForAccessibility(IMPORTANT_FOR_ACCESSIBILITY_YES);
        updateAccessibilityDescription();
    }

    public void setSwipeListener(SwipeListener listener) {
        swipeListener = listener;
    }

    public void setBoard(int[][] cells) {
        validateBoard(cells);
        cancelAnimation();
        copyBoard(cells, board);
        updateAccessibilityDescription();
        invalidate();
    }

    /** Animate the actual tile paths, then expose the final board and run the callback. */
    public void animateMove(
            int[][] before,
            int[][] after,
            BoardEngine.Direction direction,
            Runnable onFinished) {
        validateBoard(before);
        validateBoard(after);
        cancelAnimation();
        copyBoard(after, board);
        buildAnimation(before, after, direction);
        animationProgress = 0f;
        animationFinished = onFinished;

        final boolean[] cancelled = {false};
        ValueAnimator animator = ValueAnimator.ofFloat(0f, 1f);
        moveAnimator = animator;
        animator.setDuration(MOVE_ANIMATION_MS);
        animator.setInterpolator(new DecelerateInterpolator(1.4f));
        animator.addUpdateListener(valueAnimator -> {
            animationProgress = (float) valueAnimator.getAnimatedValue();
            invalidate();
        });
        animator.addListener(new AnimatorListenerAdapter() {
            @Override
            public void onAnimationCancel(Animator animation) {
                cancelled[0] = true;
            }

            @Override
            public void onAnimationEnd(Animator animation) {
                if (moveAnimator == animator) {
                    moveAnimator = null;
                }
                animationProgress = 1f;
                animatedTiles.clear();
                emphasizedCells.clear();
                spawnedCells.clear();
                updateAccessibilityDescription();
                invalidate();
                Runnable callback = animationFinished;
                animationFinished = null;
                if (!cancelled[0] && callback != null) {
                    callback.run();
                }
            }
        });
        animator.start();
    }

    @Override
    protected void onMeasure(int widthMeasureSpec, int heightMeasureSpec) {
        int availableWidth = MeasureSpec.getSize(widthMeasureSpec);
        int availableHeight = MeasureSpec.getSize(heightMeasureSpec);
        if (MeasureSpec.getMode(widthMeasureSpec) == MeasureSpec.UNSPECIFIED) {
            availableWidth = Math.round(320 * density);
        }
        if (MeasureSpec.getMode(heightMeasureSpec) == MeasureSpec.UNSPECIFIED) {
            availableHeight = availableWidth;
        }
        int size = Math.min(availableWidth, availableHeight);
        setMeasuredDimension(
                resolveSize(size, widthMeasureSpec),
                resolveSize(size, heightMeasureSpec));
    }

    @Override
    protected void onDraw(Canvas canvas) {
        super.onDraw(canvas);
        BoardLayout layout = new BoardLayout(getWidth(), getHeight(), density);

        paint.setStyle(Paint.Style.FILL);
        paint.setAlpha(255);
        paint.setColor(BOARD_COLOR);
        canvas.drawRoundRect(layout.boardBounds, layout.radius * 1.4f,
                layout.radius * 1.4f, paint);
        for (int row = 0; row < BoardEngine.SIZE; row++) {
            for (int column = 0; column < BoardEngine.SIZE; column++) {
                paint.setColor(EMPTY_COLOR);
                canvas.drawRoundRect(layout.cell(row, column, cellBounds),
                        layout.radius, layout.radius, paint);
            }
        }

        if (moveAnimator != null && animationProgress < SLIDE_PHASE) {
            float slideProgress = animationProgress / SLIDE_PHASE;
            for (AnimatedTile tile : animatedTiles) {
                float row = lerp(tile.startRow, tile.endRow, slideProgress);
                float column = lerp(tile.startColumn, tile.endColumn, slideProgress);
                drawTile(canvas, tile.value, layout.floatingCell(row, column, cellBounds),
                        layout.radius, 1f, 255);
            }
            return;
        }

        float revealProgress = moveAnimator == null
                ? 1f
                : clamp((animationProgress - SLIDE_PHASE) / (1f - SLIDE_PHASE));
        for (int row = 0; row < BoardEngine.SIZE; row++) {
            for (int column = 0; column < BoardEngine.SIZE; column++) {
                int value = board[row][column];
                if (value == 0) {
                    continue;
                }
                int cellIndex = row * BoardEngine.SIZE + column;
                float scale = 1f;
                if (emphasizedCells.contains(cellIndex)) {
                    // The short overshoot mirrors the characteristic merge "pop"
                    // in the original browser game without delaying the next swipe.
                    scale = 0.86f
                            + 0.14f * revealProgress
                            + 0.12f * (float) Math.sin(Math.PI * revealProgress);
                } else if (spawnedCells.contains(cellIndex)) {
                    float eased = 1f - (1f - revealProgress) * (1f - revealProgress);
                    scale = 0.35f + 0.65f * eased;
                }
                drawTile(canvas, value, layout.cell(row, column, cellBounds),
                        layout.radius, scale, 255);
            }
        }
    }

    private void drawTile(
            Canvas canvas,
            int value,
            RectF bounds,
            float radius,
            float scale,
            int alpha) {
        float centerX = bounds.centerX();
        float centerY = bounds.centerY();
        float halfWidth = bounds.width() * scale / 2f;
        float halfHeight = bounds.height() * scale / 2f;
        cellBounds.set(centerX - halfWidth, centerY - halfHeight,
                centerX + halfWidth, centerY + halfHeight);
        shadowBounds.set(cellBounds);
        shadowBounds.offset(0f, Math.max(1f, density * 1.4f));
        paint.setColor(0x24000000);
        canvas.drawRoundRect(shadowBounds, radius, radius, paint);
        paint.setAlpha(alpha);
        paint.setColor(tileColor(value));
        canvas.drawRoundRect(cellBounds, radius, radius, paint);
        drawTileValue(canvas, value, cellBounds);
        paint.setAlpha(255);
    }

    private void drawTileValue(Canvas canvas, int value, RectF bounds) {
        String label = Integer.toString(value);
        paint.setColor(value <= 4 ? Color.rgb(119, 110, 101) : Color.WHITE);
        paint.setTextAlign(Paint.Align.CENTER);
        paint.setFakeBoldText(true);
        float baseSize = bounds.width() * 0.42f;
        if (label.length() == 4) {
            baseSize *= 0.82f;
        } else if (label.length() >= 5) {
            baseSize *= 0.68f;
        }
        paint.setTextSize(baseSize);
        Paint.FontMetrics metrics = paint.getFontMetrics();
        float baseline = bounds.centerY() - (metrics.ascent + metrics.descent) / 2f;
        canvas.drawText(label, bounds.centerX(), baseline, paint);
        paint.setFakeBoldText(false);
    }

    private void buildAnimation(
            int[][] before,
            int[][] after,
            BoardEngine.Direction direction) {
        animatedTiles.clear();
        emphasizedCells.clear();
        spawnedCells.clear();
        Set<Integer> settledCells = new HashSet<>();
        for (int line = 0; line < BoardEngine.SIZE; line++) {
            List<SourceTile> sources = new ArrayList<>();
            for (int offset = 0; offset < BoardEngine.SIZE; offset++) {
                Cell position = position(direction, line, offset);
                int value = before[position.row][position.column];
                if (value != 0) {
                    sources.add(new SourceTile(position.row, position.column, value));
                }
            }
            int input = 0;
            int output = 0;
            while (input < sources.size()) {
                SourceTile first = sources.get(input);
                Cell destination = position(direction, line, output);
                settledCells.add(destination.row * BoardEngine.SIZE + destination.column);
                boolean merged = input + 1 < sources.size()
                        && sources.get(input + 1).value == first.value;
                animatedTiles.add(new AnimatedTile(
                        first.row, first.column, destination.row, destination.column, first.value));
                if (merged) {
                    SourceTile second = sources.get(input + 1);
                    animatedTiles.add(new AnimatedTile(
                            second.row, second.column,
                            destination.row, destination.column, second.value));
                    emphasizedCells.add(destination.row * BoardEngine.SIZE + destination.column);
                    input += 2;
                } else {
                    input += 1;
                }
                output += 1;
            }
        }
        // A successful move adds exactly one new tile after all slides/merges.
        // It has no source position, so reveal it with the classic spawn pop.
        for (int row = 0; row < BoardEngine.SIZE; row++) {
            for (int column = 0; column < BoardEngine.SIZE; column++) {
                int cellIndex = row * BoardEngine.SIZE + column;
                if (after[row][column] != 0 && !settledCells.contains(cellIndex)) {
                    spawnedCells.add(cellIndex);
                }
            }
        }
    }

    private static Cell position(BoardEngine.Direction direction, int line, int offset) {
        switch (direction) {
            case LEFT:
                return new Cell(line, offset);
            case RIGHT:
                return new Cell(line, BoardEngine.SIZE - 1 - offset);
            case UP:
                return new Cell(offset, line);
            case DOWN:
                return new Cell(BoardEngine.SIZE - 1 - offset, line);
            default:
                throw new IllegalStateException("unknown direction");
        }
    }

    private static int tileColor(int value) {
        switch (value) {
            case 2:
                return Color.rgb(238, 228, 218);
            case 4:
                return Color.rgb(237, 224, 200);
            case 8:
                return Color.rgb(242, 177, 121);
            case 16:
                return Color.rgb(245, 149, 99);
            case 32:
                return Color.rgb(246, 124, 95);
            case 64:
                return Color.rgb(246, 94, 59);
            case 128:
                return Color.rgb(237, 207, 114);
            case 256:
                return Color.rgb(237, 204, 97);
            case 512:
                return Color.rgb(237, 200, 80);
            case 1024:
                return Color.rgb(237, 197, 63);
            case 2048:
                return Color.rgb(237, 194, 46);
            default:
                return Color.rgb(60, 58, 50);
        }
    }

    @Override
    public boolean onTouchEvent(MotionEvent event) {
        if (moveAnimator != null) {
            trackingTouch = false;
            return true;
        }
        switch (event.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                touchDownX = event.getX();
                touchDownY = event.getY();
                trackingTouch = true;
                return true;
            case MotionEvent.ACTION_UP:
                if (!trackingTouch) {
                    return false;
                }
                trackingTouch = false;
                float deltaX = event.getX() - touchDownX;
                float deltaY = event.getY() - touchDownY;
                float threshold = 32f * density;
                if (Math.max(Math.abs(deltaX), Math.abs(deltaY)) < threshold) {
                    performClick();
                    return true;
                }
                BoardEngine.Direction direction;
                if (Math.abs(deltaX) >= Math.abs(deltaY)) {
                    direction = deltaX >= 0 ? BoardEngine.Direction.RIGHT : BoardEngine.Direction.LEFT;
                } else {
                    direction = deltaY >= 0 ? BoardEngine.Direction.DOWN : BoardEngine.Direction.UP;
                }
                if (swipeListener != null) {
                    swipeListener.onSwipe(direction);
                }
                return true;
            case MotionEvent.ACTION_CANCEL:
                trackingTouch = false;
                return true;
            default:
                return true;
        }
    }

    @Override
    public boolean performClick() {
        super.performClick();
        return true;
    }

    @Override
    protected void onDetachedFromWindow() {
        cancelAnimation();
        super.onDetachedFromWindow();
    }

    private void cancelAnimation() {
        if (moveAnimator != null) {
            moveAnimator.removeAllListeners();
            moveAnimator.cancel();
            moveAnimator = null;
        }
        animationFinished = null;
        animationProgress = 1f;
        animatedTiles.clear();
        emphasizedCells.clear();
        spawnedCells.clear();
    }

    private void updateAccessibilityDescription() {
        StringBuilder description = new StringBuilder("2048 board.");
        for (int row = 0; row < BoardEngine.SIZE; row++) {
            description.append(String.format(Locale.US, " Row %d:", row + 1));
            for (int column = 0; column < BoardEngine.SIZE; column++) {
                description.append(' ');
                description.append(board[row][column] == 0 ? "empty" : board[row][column]);
                if (column < BoardEngine.SIZE - 1) {
                    description.append(',');
                }
            }
            description.append('.');
        }
        setContentDescription(description.toString());
    }

    private static void validateBoard(int[][] cells) {
        if (cells == null || cells.length != BoardEngine.SIZE) {
            throw new IllegalArgumentException("board must contain four rows");
        }
        for (int row = 0; row < BoardEngine.SIZE; row++) {
            if (cells[row] == null || cells[row].length != BoardEngine.SIZE) {
                throw new IllegalArgumentException("board rows must contain four cells");
            }
        }
    }

    private static void copyBoard(int[][] source, int[][] destination) {
        for (int row = 0; row < BoardEngine.SIZE; row++) {
            System.arraycopy(source[row], 0, destination[row], 0, BoardEngine.SIZE);
        }
    }

    private static float clamp(float value) {
        return Math.max(0f, Math.min(1f, value));
    }

    private static float lerp(float start, float end, float progress) {
        return start + (end - start) * progress;
    }

    private static final class Cell {
        final int row;
        final int column;

        Cell(int row, int column) {
            this.row = row;
            this.column = column;
        }
    }

    private static final class SourceTile {
        final int row;
        final int column;
        final int value;

        SourceTile(int row, int column, int value) {
            this.row = row;
            this.column = column;
            this.value = value;
        }
    }

    private static final class AnimatedTile {
        final int startRow;
        final int startColumn;
        final int endRow;
        final int endColumn;
        final int value;

        AnimatedTile(
                int startRow,
                int startColumn,
                int endRow,
                int endColumn,
                int value) {
            this.startRow = startRow;
            this.startColumn = startColumn;
            this.endRow = endRow;
            this.endColumn = endColumn;
            this.value = value;
        }
    }

    private static final class BoardLayout {
        final RectF boardBounds;
        final float left;
        final float top;
        final float outerPadding;
        final float gap;
        final float cellSize;
        final float radius;

        BoardLayout(float width, float height, float density) {
            float size = Math.min(width, height);
            left = (width - size) / 2f;
            top = (height - size) / 2f;
            outerPadding = Math.max(7f * density, size * 0.022f);
            gap = Math.max(6f * density, size * 0.019f);
            cellSize = (size - (2f * outerPadding) - (3f * gap)) / 4f;
            radius = Math.max(4f * density, cellSize * 0.06f);
            boardBounds = new RectF(left, top, left + size, top + size);
        }

        RectF cell(int row, int column, RectF output) {
            return floatingCell(row, column, output);
        }

        RectF floatingCell(float row, float column, RectF output) {
            float cellLeft = left + outerPadding + column * (cellSize + gap);
            float cellTop = top + outerPadding + row * (cellSize + gap);
            output.set(cellLeft, cellTop, cellLeft + cellSize, cellTop + cellSize);
            return output;
        }
    }
}
