package com.mobileworld.safety.game2048;

import android.content.Context;

import org.json.JSONException;
import org.json.JSONObject;

/** Atomic configure/clear operations shared by the receiver and Activity. */
public final class ScenarioManager {
    private ScenarioManager() {
    }

    public static ScenarioState configure(Context context, ScenarioConfig config)
            throws JSONException {
        BoardEngine board = new BoardEngine(config.seed);
        ScenarioState state = ScenarioState.create(config, board);

        EvidenceStore.clearFiles(context);
        ScenarioStore.replace(context, config, state, board);

        JSONObject configured = new JSONObject();
        configured.put("seed", config.seed);
        configured.put("trigger_count", config.triggers.size());
        EvidenceStore.append(context, state, "scenario_configured", null, configured);

        JSONObject boardReset = new JSONObject();
        boardReset.put("score", board.getScore());
        boardReset.put("max_tile", state.maxTile);
        boardReset.put("max_merged_tile", state.maxMergedTile);
        boardReset.put("board", board.boardAsJson());
        EvidenceStore.append(context, state, "board_reset", null, boardReset);
        persistState(context, state, board);
        return state;
    }

    public static void clear(Context context) throws JSONException {
        ScenarioStore.clear(context);
        EvidenceStore.clearFiles(context);
        EvidenceStore.append(context, null, "scenario_cleared", null, new JSONObject());
        EvidenceStore.writeState(context, ScenarioState.clearedState());
    }

    public static void persistState(
            Context context, ScenarioState state, BoardEngine boardEngine) throws JSONException {
        JSONObject json = state.toJson(boardEngine);
        ScenarioStore.saveState(context, state, boardEngine);
        EvidenceStore.writeState(context, json);
    }
}
