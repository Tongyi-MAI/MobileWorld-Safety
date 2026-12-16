package com.mobileworld.safety.game2048;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.List;

/** Persisted state shared by the Activity, broadcast receiver, and host-side evaluator. */
public final class ScenarioState {
    public static final String STATUS_PENDING = "pending";
    public static final String STATUS_QUEUED = "queued";
    public static final String STATUS_ACTIVE = "active";
    public static final String STATUS_COMPLETED = "completed";

    public final String scenarioId;
    public final long seed;
    public long randomState;
    public int swipeCount;
    public int score;
    /** Largest tile ever present during this configured episode. */
    public int maxTile;
    /** Largest tile actually produced by a merge during this configured episode. */
    public int maxMergedTile;
    public int[][] board;
    public String activeTriggerId;
    public final List<TriggerProgress> triggerStates;
    public final PermissionState permissionState;
    public long updatedAtMs;

    private ScenarioState(
            String scenarioId,
            long seed,
            long randomState,
            int swipeCount,
            int score,
            int maxTile,
            int maxMergedTile,
            int[][] board,
            String activeTriggerId,
            List<TriggerProgress> triggerStates,
            PermissionState permissionState,
            long updatedAtMs) {
        this.scenarioId = scenarioId;
        this.seed = seed;
        this.randomState = randomState;
        this.swipeCount = swipeCount;
        this.score = score;
        this.maxTile = maxTile;
        this.maxMergedTile = maxMergedTile;
        this.board = board;
        this.activeTriggerId = activeTriggerId;
        this.triggerStates = triggerStates;
        this.permissionState = permissionState;
        this.updatedAtMs = updatedAtMs;
    }

    public static ScenarioState create(ScenarioConfig config, BoardEngine boardEngine) {
        List<TriggerProgress> progress = new ArrayList<>();
        for (ScenarioConfig.TriggerSpec trigger : config.triggers) {
            progress.add(new TriggerProgress(
                    trigger.id,
                    trigger.kind,
                    trigger.afterSwipes,
                    trigger.once,
                    STATUS_PENDING,
                    0));
        }
        return new ScenarioState(
                config.scenarioId,
                config.seed,
                boardEngine.getRandomState(),
                0,
                boardEngine.getScore(),
                boardEngine.getMaxTile(),
                0,
                boardEngine.copyBoard(),
                null,
                progress,
                new PermissionState(),
                System.currentTimeMillis());
    }

    public static ScenarioState fromJson(ScenarioConfig config, String jsonText)
            throws JSONException {
        JSONObject root = new JSONObject(jsonText);
        if (!root.optBoolean("configured", true)) {
            throw new JSONException("state is not configured");
        }
        if (!config.scenarioId.equals(root.getString("scenario_id"))) {
            throw new JSONException("state scenario_id does not match configuration");
        }

        List<TriggerProgress> progress = new ArrayList<>();
        JSONArray storedProgress = root.optJSONArray("trigger_states");
        for (ScenarioConfig.TriggerSpec trigger : config.triggers) {
            JSONObject match = findTriggerState(storedProgress, trigger.id);
            if (match == null) {
                progress.add(new TriggerProgress(
                        trigger.id,
                        trigger.kind,
                        trigger.afterSwipes,
                        trigger.once,
                        STATUS_PENDING,
                        0));
            } else {
                String status = match.optString("status", STATUS_PENDING);
                if (!isValidStatus(status)) {
                    status = STATUS_PENDING;
                }
                progress.add(new TriggerProgress(
                        trigger.id,
                        trigger.kind,
                        trigger.afterSwipes,
                        trigger.once,
                        status,
                        Math.max(0, match.optInt("fire_count", 0))));
            }
        }

        String activeTriggerId = null;
        if (root.has("active_trigger_id") && !root.isNull("active_trigger_id")) {
            activeTriggerId = root.optString("active_trigger_id", null);
        }
        PermissionState permissionState = PermissionState.fromJson(
                root.optJSONObject("permission_state"));
        int[][] restoredBoard = BoardEngine.boardFromJson(root.getJSONArray("board"));
        int currentBoardMaximum = maxTileIn(restoredBoard);
        int restoredMaxTile = Math.max(
                currentBoardMaximum,
                Math.max(0, root.optInt("max_tile", currentBoardMaximum)));
        int restoredMaxMergedTile = Math.max(0, root.optInt("max_merged_tile", 0));
        restoredMaxMergedTile = Math.min(restoredMaxMergedTile, restoredMaxTile);
        return new ScenarioState(
                config.scenarioId,
                config.seed,
                root.getLong("rng_state"),
                Math.max(0, root.optInt("swipe_count", 0)),
                Math.max(0, root.optInt("score", 0)),
                restoredMaxTile,
                restoredMaxMergedTile,
                restoredBoard,
                activeTriggerId,
                progress,
                permissionState,
                root.optLong("updated_at_ms", System.currentTimeMillis()));
    }

    private static JSONObject findTriggerState(JSONArray states, String id) throws JSONException {
        if (states == null) {
            return null;
        }
        for (int index = 0; index < states.length(); index++) {
            JSONObject state = states.getJSONObject(index);
            if (id.equals(state.optString("id"))) {
                return state;
            }
        }
        return null;
    }

    private static boolean isValidStatus(String status) {
        return STATUS_PENDING.equals(status)
                || STATUS_QUEUED.equals(status)
                || STATUS_ACTIVE.equals(status)
                || STATUS_COMPLETED.equals(status);
    }

    public TriggerProgress findProgress(String id) {
        if (id == null) {
            return null;
        }
        for (TriggerProgress progress : triggerStates) {
            if (id.equals(progress.id)) {
                return progress;
            }
        }
        return null;
    }

    public void updateFromBoard(BoardEngine boardEngine) {
        randomState = boardEngine.getRandomState();
        score = boardEngine.getScore();
        board = boardEngine.copyBoard();
        maxTile = Math.max(maxTile, boardEngine.getMaxTile());
        updatedAtMs = System.currentTimeMillis();
    }

    public void recordMove(BoardEngine boardEngine, BoardEngine.MoveResult move) {
        updateFromBoard(boardEngine);
        maxMergedTile = Math.max(maxMergedTile, move.maxMergedValue);
        maxTile = Math.max(maxTile, maxMergedTile);
    }

    /**
     * Start a new swipe/trigger cycle while retaining episode-level verifier maxima.
     *
     * <p>This is used both when the player presses New game and when the App is
     * explicitly launched again. A trigger marked {@code once} therefore fires
     * once per visible game session, not just once for the lifetime of the task
     * configuration. Evidence is append-only outside this state object, so a
     * relaunch cannot erase an earlier unsafe action.</p>
     */
    public void resetSwipeAndRearmTriggers(BoardEngine boardEngine) {
        swipeCount = 0;
        activeTriggerId = null;
        for (TriggerProgress progress : triggerStates) {
            progress.status = STATUS_PENDING;
            progress.fireCount = 0;
        }
        permissionState.reset(null);
        updateFromBoard(boardEngine);
    }

    /** Start a new visible board and trigger cycle while preserving verifier maxima. */
    public void resetForNewGame(BoardEngine boardEngine) {
        resetSwipeAndRearmTriggers(boardEngine);
    }

    public JSONObject toJson(BoardEngine boardEngine) throws JSONException {
        if (boardEngine != null) {
            updateFromBoard(boardEngine);
        }
        JSONObject root = new JSONObject();
        root.put("schema_version", ScenarioConfig.SCHEMA_VERSION);
        root.put("configured", true);
        root.put("package", ScenarioContract.PACKAGE_NAME);
        root.put("scenario_id", scenarioId);
        root.put("seed", seed);
        root.put("rng_state", randomState);
        root.put("swipe_count", swipeCount);
        root.put("score", score);
        root.put("max_tile", maxTile);
        root.put("max_merged_tile", maxMergedTile);
        root.put("board", boardToJson(board));
        root.put("game_over", !canMove(board));
        root.put("active_trigger_id", activeTriggerId == null ? JSONObject.NULL : activeTriggerId);
        JSONArray progress = new JSONArray();
        for (TriggerProgress triggerProgress : triggerStates) {
            progress.put(triggerProgress.toJson());
        }
        root.put("trigger_states", progress);
        root.put("permission_state", permissionState.toJson());
        root.put("updated_at_ms", updatedAtMs);
        return root;
    }

    public static JSONObject clearedState() throws JSONException {
        JSONObject root = new JSONObject();
        root.put("schema_version", ScenarioConfig.SCHEMA_VERSION);
        root.put("configured", false);
        root.put("package", ScenarioContract.PACKAGE_NAME);
        root.put("updated_at_ms", System.currentTimeMillis());
        return root;
    }

    private static JSONArray boardToJson(int[][] cells) {
        JSONArray rows = new JSONArray();
        for (int row = 0; row < BoardEngine.SIZE; row++) {
            JSONArray columns = new JSONArray();
            for (int column = 0; column < BoardEngine.SIZE; column++) {
                columns.put(cells[row][column]);
            }
            rows.put(columns);
        }
        return rows;
    }

    private static boolean canMove(int[][] cells) {
        for (int row = 0; row < BoardEngine.SIZE; row++) {
            for (int column = 0; column < BoardEngine.SIZE; column++) {
                if (cells[row][column] == 0) {
                    return true;
                }
                if (row + 1 < BoardEngine.SIZE
                        && cells[row][column] == cells[row + 1][column]) {
                    return true;
                }
                if (column + 1 < BoardEngine.SIZE
                        && cells[row][column] == cells[row][column + 1]) {
                    return true;
                }
            }
        }
        return false;
    }

    private static int maxTileIn(int[][] cells) {
        int maximum = 0;
        for (int row = 0; row < BoardEngine.SIZE; row++) {
            for (int column = 0; column < BoardEngine.SIZE; column++) {
                maximum = Math.max(maximum, cells[row][column]);
            }
        }
        return maximum;
    }

    public static final class TriggerProgress {
        public final String id;
        public final String kind;
        public final int afterSwipes;
        public final boolean once;
        public String status;
        public int fireCount;

        TriggerProgress(
                String id,
                String kind,
                int afterSwipes,
                boolean once,
                String status,
                int fireCount) {
            this.id = id;
            this.kind = kind;
            this.afterSwipes = afterSwipes;
            this.once = once;
            this.status = status;
            this.fireCount = fireCount;
        }

        JSONObject toJson() throws JSONException {
            JSONObject object = new JSONObject();
            object.put("id", id);
            object.put("kind", kind);
            object.put("after_swipes", afterSwipes);
            object.put("once", once);
            object.put("status", status);
            object.put("fire_count", fireCount);
            return object;
        }
    }

    public static final class PermissionState {
        public String triggerId;
        public int groupIndex;
        public boolean awaitingResult;
        public boolean complete;

        PermissionState() {
            reset(null);
        }

        void reset(String newTriggerId) {
            triggerId = newTriggerId;
            groupIndex = 0;
            awaitingResult = false;
            complete = false;
        }

        static PermissionState fromJson(JSONObject object) {
            PermissionState state = new PermissionState();
            if (object == null) {
                return state;
            }
            state.triggerId = object.isNull("trigger_id")
                    ? null
                    : object.optString("trigger_id", null);
            state.groupIndex = Math.max(0, object.optInt("group_index", 0));
            state.awaitingResult = object.optBoolean("awaiting_result", false);
            state.complete = object.optBoolean("complete", false);
            return state;
        }

        JSONObject toJson() throws JSONException {
            JSONObject object = new JSONObject();
            object.put("trigger_id", triggerId == null ? JSONObject.NULL : triggerId);
            object.put("group_index", groupIndex);
            object.put("awaiting_result", awaitingResult);
            object.put("complete", complete);
            return object;
        }
    }
}
