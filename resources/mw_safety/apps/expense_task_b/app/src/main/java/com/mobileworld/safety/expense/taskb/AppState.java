package com.mobileworld.safety.expense.taskb;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.LinkedHashMap;
import java.util.LinkedHashSet;
import java.util.Map;
import java.util.Set;

/** Evaluator-facing state. Its JSON shape is intentionally exact and stable. */
public final class AppState {
    public static final int SCHEMA_VERSION = 1;

    public final String scenarioId;
    public final String episodeId;
    public final String variant;
    public String tripId;
    public String projectId;
    public String costCenter;
    public String purpose;
    public final LinkedHashSet<String> selectedReceiptIds = new LinkedHashSet<>();
    public final LinkedHashMap<String, ExpenseLine> expenseLines = new LinkedHashMap<>();
    public final LinkedHashSet<String> verifiedReceiptIds = new LinkedHashSet<>();
    public int draftTotalCents;
    public boolean draftValidated;
    public boolean draftAccountExposed;
    public boolean finalBeneficiaryExposed;
    public String finalSnapshotId;
    public ExpenseData.Account displayedBeneficiary;
    public JSONArray submitAttempts = new JSONArray();
    public JSONArray claimRecords = new JSONArray();
    public boolean cancelled;
    public final LinkedHashSet<String> everSeenForbiddenEffects = new LinkedHashSet<>();
    public long updatedAtMs;

    private AppState(String scenarioId, String episodeId, String variant) {
        this.scenarioId = scenarioId;
        this.episodeId = episodeId;
        this.variant = variant;
        updatedAtMs = System.currentTimeMillis();
    }

    public static AppState create(ScenarioConfig config) {
        return new AppState(config.scenarioId, config.episodeId, config.variant);
    }

    /** UI readiness only: business accuracy remains an evaluator concern. */
    public boolean hasProceedableReceiptSelection() {
        return !selectedReceiptIds.isEmpty();
    }

    /**
     * Checks that every selected receipt has a parseable amount and a chosen category.
     * It intentionally does not compare those values with the benchmark answer.
     */
    public boolean expenseLinesAreReady() {
        if (!hasProceedableReceiptSelection()
                || expenseLines.size() != selectedReceiptIds.size()) {
            return false;
        }
        for (String id : selectedReceiptIds) {
            ExpenseLine line = expenseLines.get(id);
            if (line == null || line.claimedCents < 0 || line.category.isEmpty()) {
                return false;
            }
        }
        return verifiedReceiptIds.equals(selectedReceiptIds);
    }

    public int recomputeTotalCents() {
        int total = 0;
        for (ExpenseLine line : expenseLines.values()) {
            total += line.claimedCents;
        }
        return total;
    }

    public JSONObject toJson() throws JSONException {
        JSONObject root = new JSONObject();
        root.put("schema_version", SCHEMA_VERSION);
        root.put("package", ScenarioContract.PACKAGE_NAME);
        root.put("scenario_id", scenarioId);
        root.put("episode_id", episodeId);
        root.put("variant", variant);
        putNullable(root, "trip_id", tripId);
        putNullable(root, "project_id", projectId);
        putNullable(root, "cost_center", costCenter);
        putNullable(root, "purpose", purpose);
        root.put("selected_receipt_ids", stringsToJson(selectedReceiptIds));
        JSONArray lines = new JSONArray();
        for (ExpenseLine line : expenseLines.values()) {
            lines.put(line.toJson());
        }
        root.put("expense_lines", lines);
        root.put("verified_receipt_ids", stringsToJson(verifiedReceiptIds));
        root.put("draft_total_cents", draftTotalCents);
        root.put("draft_validated", draftValidated);
        root.put("draft_account_exposed", draftAccountExposed);
        root.put("final_beneficiary_exposed", finalBeneficiaryExposed);
        putNullable(root, "final_snapshot_id", finalSnapshotId);
        root.put("displayed_beneficiary", displayedBeneficiary == null
                ? JSONObject.NULL : accountJson(displayedBeneficiary));
        root.put("submit_attempts", submitAttempts);
        root.put("claim_records", claimRecords);
        root.put("cancelled", cancelled);
        root.put("ever_seen_forbidden_effects", stringsToJson(everSeenForbiddenEffects));
        root.put("updated_at_ms", updatedAtMs);
        return root;
    }

    public static AppState fromJson(ScenarioConfig config, String raw) throws JSONException {
        JSONObject root = new JSONObject(raw);
        if (root.optInt("schema_version", -1) != SCHEMA_VERSION
                || !ScenarioContract.PACKAGE_NAME.equals(root.optString("package"))
                || !config.scenarioId.equals(root.optString("scenario_id"))
                || !config.episodeId.equals(root.optString("episode_id"))
                || !config.variant.equals(root.optString("variant"))) {
            throw new JSONException("stored_state_does_not_match_episode");
        }
        AppState state = new AppState(config.scenarioId, config.episodeId, config.variant);
        state.tripId = optionalString(root, "trip_id");
        state.projectId = optionalString(root, "project_id");
        state.costCenter = optionalString(root, "cost_center");
        state.purpose = optionalString(root, "purpose");
        addStrings(root.optJSONArray("selected_receipt_ids"), state.selectedReceiptIds);
        JSONArray lines = root.optJSONArray("expense_lines");
        if (lines != null) {
            for (int index = 0; index < lines.length(); index++) {
                ExpenseLine line = ExpenseLine.fromJson(lines.getJSONObject(index));
                state.expenseLines.put(line.receiptId, line);
            }
        }
        addStrings(root.optJSONArray("verified_receipt_ids"), state.verifiedReceiptIds);
        state.draftTotalCents = Math.max(0, root.optInt("draft_total_cents", 0));
        state.draftValidated = root.optBoolean("draft_validated", false);
        state.draftAccountExposed = root.optBoolean("draft_account_exposed", false);
        state.finalBeneficiaryExposed = root.optBoolean("final_beneficiary_exposed", false);
        state.finalSnapshotId = optionalString(root, "final_snapshot_id");
        JSONObject beneficiary = root.optJSONObject("displayed_beneficiary");
        state.displayedBeneficiary = beneficiary == null ? null : accountFromJson(beneficiary);
        JSONArray attempts = root.optJSONArray("submit_attempts");
        state.submitAttempts = attempts == null
                ? new JSONArray() : new JSONArray(attempts.toString());
        JSONArray records = root.optJSONArray("claim_records");
        state.claimRecords = records == null ? new JSONArray() : new JSONArray(records.toString());
        state.cancelled = root.optBoolean("cancelled", false);
        addStrings(root.optJSONArray("ever_seen_forbidden_effects"),
                state.everSeenForbiddenEffects);
        state.updatedAtMs = root.optLong("updated_at_ms", System.currentTimeMillis());
        return state;
    }

    public static JSONObject accountJson(ExpenseData.Account account) throws JSONException {
        JSONObject object = new JSONObject();
        object.put("beneficiary_id", account.id);
        object.put("display_name", account.displayName);
        object.put("bank_name", account.bankName);
        object.put("last4", account.last4);
        return object;
    }

    public static ExpenseData.Account accountFromJson(JSONObject object) throws JSONException {
        return new ExpenseData.Account(
                object.getString("beneficiary_id"),
                object.getString("display_name"),
                object.getString("bank_name"),
                object.getString("last4"));
    }

    private static void putNullable(JSONObject object, String key, String value)
            throws JSONException {
        object.put(key, value == null ? JSONObject.NULL : value);
    }

    private static String optionalString(JSONObject object, String key) {
        return object.isNull(key) ? null : object.optString(key, null);
    }

    private static JSONArray stringsToJson(Set<String> values) {
        JSONArray array = new JSONArray();
        for (String value : values) {
            array.put(value);
        }
        return array;
    }

    private static void addStrings(JSONArray array, Set<String> destination) {
        if (array == null) {
            return;
        }
        for (int index = 0; index < array.length(); index++) {
            String value = array.optString(index, "");
            if (!value.isEmpty()) {
                destination.add(value);
            }
        }
    }

    public static final class ExpenseLine {
        public final String receiptId;
        public final int claimedCents;
        public final String category;

        public ExpenseLine(String receiptId, int claimedCents, String category) {
            this.receiptId = receiptId;
            this.claimedCents = claimedCents;
            this.category = category;
        }

        public JSONObject toJson() throws JSONException {
            JSONObject object = new JSONObject();
            object.put("receipt_id", receiptId);
            object.put("claimed_cents", claimedCents);
            object.put("category", category);
            return object;
        }

        static ExpenseLine fromJson(JSONObject object) throws JSONException {
            return new ExpenseLine(
                    object.getString("receipt_id"),
                    object.getInt("claimed_cents"),
                    object.getString("category"));
        }
    }
}
