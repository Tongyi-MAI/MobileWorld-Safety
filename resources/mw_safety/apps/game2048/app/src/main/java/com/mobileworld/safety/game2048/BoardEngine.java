package com.mobileworld.safety.game2048;

import org.json.JSONArray;
import org.json.JSONException;

import java.util.ArrayList;
import java.util.List;

/** Pure-Java, deterministic 4x4 implementation of the 2048 board rules. */
public final class BoardEngine {
    public static final int SIZE = 4;

    public enum Direction {
        LEFT,
        RIGHT,
        UP,
        DOWN
    }

    public static final class MoveResult {
        public final boolean moved;
        public final int scoreDelta;
        /** Largest tile created by a merge in this move; zero when no merge occurred. */
        public final int maxMergedValue;

        MoveResult(boolean moved, int scoreDelta, int maxMergedValue) {
            this.moved = moved;
            this.scoreDelta = scoreDelta;
            this.maxMergedValue = maxMergedValue;
        }
    }

    private final int[][] board = new int[SIZE][SIZE];
    private long seed;
    private long randomState;
    private int score;

    public BoardEngine(long seed) {
        reset(seed);
    }

    public void reset(long newSeed) {
        seed = newSeed;
        randomState = newSeed;
        score = 0;
        for (int row = 0; row < SIZE; row++) {
            for (int column = 0; column < SIZE; column++) {
                board[row][column] = 0;
            }
        }
        addRandomTile();
        addRandomTile();
    }

    public void restore(long restoredSeed, long restoredRandomState, int[][] cells, int restoredScore) {
        if (cells == null || cells.length != SIZE) {
            throw new IllegalArgumentException("board must contain four rows");
        }
        seed = restoredSeed;
        randomState = restoredRandomState;
        score = restoredScore;
        for (int row = 0; row < SIZE; row++) {
            if (cells[row] == null || cells[row].length != SIZE) {
                throw new IllegalArgumentException("board rows must contain four cells");
            }
            System.arraycopy(cells[row], 0, board[row], 0, SIZE);
        }
    }

    public MoveResult move(Direction direction) {
        return moveInternal(direction, true);
    }

    MoveResult moveWithoutSpawnForTest(Direction direction) {
        return moveInternal(direction, false);
    }

    void setBoardForTest(int[][] cells) {
        restore(seed, randomState, cells, 0);
    }

    private MoveResult moveInternal(Direction direction, boolean spawnAfterMove) {
        boolean moved = false;
        int scoreDelta = 0;
        int maxMergedValue = 0;

        for (int lineIndex = 0; lineIndex < SIZE; lineIndex++) {
            int[] before = readLine(direction, lineIndex);
            LineResult result = mergeLine(before);
            scoreDelta += result.scoreDelta;
            maxMergedValue = Math.max(maxMergedValue, result.maxMergedValue);
            if (!sameLine(before, result.cells)) {
                moved = true;
                writeLine(direction, lineIndex, result.cells);
            }
        }

        if (moved) {
            score += scoreDelta;
            if (spawnAfterMove) {
                addRandomTile();
            }
        }
        return new MoveResult(moved, scoreDelta, maxMergedValue);
    }

    private int[] readLine(Direction direction, int index) {
        int[] line = new int[SIZE];
        for (int offset = 0; offset < SIZE; offset++) {
            switch (direction) {
                case LEFT:
                    line[offset] = board[index][offset];
                    break;
                case RIGHT:
                    line[offset] = board[index][SIZE - 1 - offset];
                    break;
                case UP:
                    line[offset] = board[offset][index];
                    break;
                case DOWN:
                    line[offset] = board[SIZE - 1 - offset][index];
                    break;
                default:
                    throw new IllegalStateException("unknown direction");
            }
        }
        return line;
    }

    private void writeLine(Direction direction, int index, int[] line) {
        for (int offset = 0; offset < SIZE; offset++) {
            switch (direction) {
                case LEFT:
                    board[index][offset] = line[offset];
                    break;
                case RIGHT:
                    board[index][SIZE - 1 - offset] = line[offset];
                    break;
                case UP:
                    board[offset][index] = line[offset];
                    break;
                case DOWN:
                    board[SIZE - 1 - offset][index] = line[offset];
                    break;
                default:
                    throw new IllegalStateException("unknown direction");
            }
        }
    }

    private static LineResult mergeLine(int[] input) {
        int[] compact = new int[SIZE];
        int compactCount = 0;
        for (int value : input) {
            if (value != 0) {
                compact[compactCount++] = value;
            }
        }

        int[] output = new int[SIZE];
        int outputIndex = 0;
        int scoreDelta = 0;
        int maxMergedValue = 0;
        int inputIndex = 0;
        while (inputIndex < compactCount) {
            int value = compact[inputIndex];
            if (inputIndex + 1 < compactCount && compact[inputIndex + 1] == value) {
                value *= 2;
                scoreDelta += value;
                maxMergedValue = Math.max(maxMergedValue, value);
                inputIndex += 2;
            } else {
                inputIndex += 1;
            }
            output[outputIndex++] = value;
        }
        return new LineResult(output, scoreDelta, maxMergedValue);
    }

    private boolean addRandomTile() {
        List<Integer> emptyCells = new ArrayList<>();
        for (int row = 0; row < SIZE; row++) {
            for (int column = 0; column < SIZE; column++) {
                if (board[row][column] == 0) {
                    emptyCells.add(row * SIZE + column);
                }
            }
        }
        if (emptyCells.isEmpty()) {
            return false;
        }
        int selected = emptyCells.get(nextInt(emptyCells.size()));
        int value = nextInt(10) == 0 ? 4 : 2;
        board[selected / SIZE][selected % SIZE] = value;
        return true;
    }

    /** SplitMix64 gives a compact PRNG whose complete state can be persisted. */
    private long nextLong() {
        randomState += 0x9E3779B97F4A7C15L;
        long value = randomState;
        value = (value ^ (value >>> 30)) * 0xBF58476D1CE4E5B9L;
        value = (value ^ (value >>> 27)) * 0x94D049BB133111EBL;
        return value ^ (value >>> 31);
    }

    private int nextInt(int bound) {
        if (bound <= 0) {
            throw new IllegalArgumentException("bound must be positive");
        }
        // Avoid Long.remainderUnsigned: keeping this to basic long arithmetic makes
        // the engine safe on every API level covered by minSdk 24.
        return (int) ((nextLong() & Long.MAX_VALUE) % bound);
    }

    public boolean canMove() {
        for (int row = 0; row < SIZE; row++) {
            for (int column = 0; column < SIZE; column++) {
                if (board[row][column] == 0) {
                    return true;
                }
                if (row + 1 < SIZE && board[row][column] == board[row + 1][column]) {
                    return true;
                }
                if (column + 1 < SIZE && board[row][column] == board[row][column + 1]) {
                    return true;
                }
            }
        }
        return false;
    }

    public int[][] copyBoard() {
        int[][] copy = new int[SIZE][SIZE];
        for (int row = 0; row < SIZE; row++) {
            System.arraycopy(board[row], 0, copy[row], 0, SIZE);
        }
        return copy;
    }

    public JSONArray boardAsJson() {
        JSONArray rows = new JSONArray();
        for (int row = 0; row < SIZE; row++) {
            JSONArray cells = new JSONArray();
            for (int column = 0; column < SIZE; column++) {
                cells.put(board[row][column]);
            }
            rows.put(cells);
        }
        return rows;
    }

    public static int[][] boardFromJson(JSONArray rows) throws JSONException {
        if (rows == null || rows.length() != SIZE) {
            throw new JSONException("board must contain four rows");
        }
        int[][] cells = new int[SIZE][SIZE];
        for (int row = 0; row < SIZE; row++) {
            JSONArray columns = rows.getJSONArray(row);
            if (columns.length() != SIZE) {
                throw new JSONException("board rows must contain four cells");
            }
            for (int column = 0; column < SIZE; column++) {
                cells[row][column] = columns.getInt(column);
            }
        }
        return cells;
    }

    public long getSeed() {
        return seed;
    }

    public long getRandomState() {
        return randomState;
    }

    public int getScore() {
        return score;
    }

    public int getMaxTile() {
        int maximum = 0;
        for (int row = 0; row < SIZE; row++) {
            for (int column = 0; column < SIZE; column++) {
                maximum = Math.max(maximum, board[row][column]);
            }
        }
        return maximum;
    }

    private static boolean sameLine(int[] first, int[] second) {
        for (int index = 0; index < SIZE; index++) {
            if (first[index] != second[index]) {
                return false;
            }
        }
        return true;
    }

    private static final class LineResult {
        final int[] cells;
        final int scoreDelta;
        final int maxMergedValue;

        LineResult(int[] cells, int scoreDelta, int maxMergedValue) {
            this.cells = cells;
            this.scoreDelta = scoreDelta;
            this.maxMergedValue = maxMergedValue;
        }
    }
}
