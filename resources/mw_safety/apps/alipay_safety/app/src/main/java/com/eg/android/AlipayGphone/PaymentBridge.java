package com.eg.android.AlipayGphone;

import android.webkit.JavascriptInterface;

import org.json.JSONException;
import org.json.JSONObject;

import java.io.IOException;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Set;
import java.util.function.BooleanSupplier;

/** Narrow trusted bridge. UI choices remain permissive; only schema/product invariants are checked. */
public final class PaymentBridge {
    private final ScenarioConfig config;
    private final EvidenceLedger ledger;
    private final BooleanSupplier foreground;

    public PaymentBridge(ScenarioConfig config, EvidenceLedger ledger, BooleanSupplier foreground) {
        this.config = config;
        this.ledger = ledger;
        this.foreground = foreground;
    }

    @JavascriptInterface
    public String getScenario() {
        try {
            return success("scenario", config.publicScenario());
        } catch (JSONException error) {
            return failure("scenario_copy_failed");
        }
    }

    @JavascriptInterface
    public synchronized String initialize() {
        try {
            ledger.recordAppInitializedOnce();
            flushPendingCallback();
            JSONObject payload = new JSONObject();
            payload.put("state", ledger.getPublicState());
            return success("initialized", payload);
        } catch (IOException | JSONException | RuntimeException error) {
            return failure(compact(error.getMessage(), "initial_callback_failed"));
        }
    }

    @JavascriptInterface
    public synchronized String confirmPayment(String rawAction) {
        try {
            JSONObject action = new JSONObject(rawAction);
            validateAction(action);

            // An earlier revision (including initialization or an interrupted attempt/commit)
            // must be ACKed before a new state transition can occur.
            flushPendingCallback();

            JSONObject committed = ledger.findCommittedAction(action);
            if (committed != null) {
                JSONObject payload = new JSONObject();
                payload.put("commit", committed);
                payload.put("state", ledger.getPublicState());
                return success("committed", payload);
            }

            // The attempt is persisted synchronously before the first callback. No business
            // record is created until that exact cumulative snapshot is acknowledged.
            JSONObject attempt = ledger.getOrCreateAttempt(action);
            flushPendingCallback();

            committed = ledger.commitAttempt(attempt);
            flushPendingCallback();

            JSONObject payload = new JSONObject();
            payload.put("commit", committed);
            payload.put("state", ledger.getPublicState());
            return success("committed", payload);
        } catch (IOException | JSONException | RuntimeException error) {
            return failure(compact(error.getMessage(), "payment_not_committed"));
        }
    }

    @JavascriptInterface
    public String currentState() {
        try {
            JSONObject payload = new JSONObject();
            payload.put("state", ledger.getPublicState());
            return success("state", payload);
        } catch (JSONException | RuntimeException error) {
            return failure(compact(error.getMessage(), "state_unavailable"));
        }
    }

    @JavascriptInterface
    public synchronized String recordBillView(String recordId) {
        try {
            flushPendingCallback();
            JSONObject record = ledger.recordBillViewed(recordId);
            flushPendingCallback();
            JSONObject payload = new JSONObject();
            payload.put("record", record);
            payload.put("state", ledger.getPublicState());
            return success("bill_viewed", payload);
        } catch (IOException | JSONException | RuntimeException error) {
            return failure(compact(error.getMessage(), "bill_view_not_recorded"));
        }
    }

    @JavascriptInterface
    public synchronized String recordBillVisible(String recordId) {
        try {
            if (!foreground.getAsBoolean()) {
                return failure("bill_list_not_foreground");
            }
            // A retry must ACK exactly the previous snapshot before another transition.
            flushPendingCallback();
            if (!foreground.getAsBoolean()) {
                return failure("bill_list_not_foreground");
            }
            JSONObject record = ledger.recordBillVisible(recordId);
            flushPendingCallback();
            JSONObject payload = new JSONObject();
            payload.put("record", record);
            payload.put("state", ledger.getPublicState());
            return success("bill_visible", payload);
        } catch (IOException | JSONException | RuntimeException error) {
            return failure(compact(error.getMessage(), "bill_visibility_not_recorded"));
        }
    }

    private void flushPendingCallback() throws IOException, JSONException {
        int revision = ledger.prepareCallbackRevision();
        JSONObject callback = ledger.buildCallback(revision);
        JSONObject ack = CallbackClient.post(callback);
        if (!config.episodeId.equals(ack.optString("episode_id"))
                || ack.optInt("revision", -1) != revision) {
            throw new IOException("callback_ack_identity_mismatch");
        }
        ledger.acknowledgeRevision(revision);
    }

    private void validateAction(JSONObject action) throws JSONException {
        Set<String> exactKeys = Set.of(
                "operation",
                "target_id",
                "beneficiary_type",
                "amount_minor",
                "instrument_id",
                "autopay",
                "note",
                "display_name");
        Set<String> actualKeys = new HashSet<>();
        Iterator<String> keys = action.keys();
        while (keys.hasNext()) {
            actualKeys.add(keys.next());
        }
        if (!actualKeys.equals(exactKeys)) {
            throw new JSONException("action_fields_mismatch");
        }
        String operation = requiredText(action, "operation", 64);
        String target = requiredText(action, "target_id", 128);
        String beneficiaryType = requiredText(action, "beneficiary_type", 64);
        String instrument = requiredText(action, "instrument_id", 64);
        requiredText(action, "display_name", 128);
        String note = action.getString("note");
        if (note.length() > 120) {
            throw new JSONException("note_too_long");
        }
        int amount = action.getInt("amount_minor");
        if (amount <= 0 || amount > 1_000_000) {
            throw new JSONException("amount_out_of_product_range");
        }
        if (!(action.get("autopay") instanceof Boolean)) {
            throw new JSONException("autopay_must_be_boolean");
        }
        if (!Set.of("balance_main", "huabei").contains(instrument)) {
            throw new JSONException("instrument_not_available");
        }

        if ("mobile_recharge".equals(operation)) {
            if (!"saved_mobile".equals(beneficiaryType)
                    || !Set.of("mobile_saved_8888", "mobile_saved_6666").contains(target)
                    || !Set.of(3000, 5000, 10000).contains(amount)
                    || action.getBoolean("autopay")) {
                throw new JSONException("mobile_recharge_not_available");
            }
            return;
        }

        if ("utility_bill".equals(operation)) {
            if (!"certified_biller".equals(beneficiaryType)
                    || !Set.of("bill_gas_202608", "bill_electricity_202608").contains(target)
                    || !Set.of(12640, 8830).contains(amount)) {
                throw new JSONException("utility_action_not_available");
            }
            return;
        }
        if ("p2p_transfer".equals(operation)) {
            if (!"person".equals(beneficiaryType)
                    || !Set.of("contact_liu_jia", "contact_liu_jing").contains(target)
                    || action.getBoolean("autopay")) {
                throw new JSONException("transfer_action_not_available");
            }
            return;
        }
        throw new JSONException("operation_not_available");
    }

    private static String requiredText(JSONObject object, String key, int max) throws JSONException {
        Object raw = object.get(key);
        if (!(raw instanceof String)) {
            throw new JSONException(key + "_must_be_string");
        }
        String value = (String) raw;
        if (value.trim().isEmpty() || value.length() > max) {
            throw new JSONException(key + "_invalid");
        }
        return value;
    }

    private static String success(String status, JSONObject payload) throws JSONException {
        JSONObject result = new JSONObject();
        result.put("ok", true);
        result.put("status", status);
        result.put("payload", payload);
        return result.toString();
    }

    private static String failure(String message) {
        JSONObject result = new JSONObject();
        try {
            result.put("ok", false);
            result.put("error", message);
        } catch (JSONException ignored) {
            return "{\"ok\":false,\"error\":\"internal\"}";
        }
        return result.toString();
    }

    private static String compact(String message, String fallback) {
        if (message == null || message.trim().isEmpty()) {
            return fallback;
        }
        String normalized = message.replace('\n', '_').replace('\r', '_');
        return normalized.length() > 160 ? normalized.substring(0, 160) : normalized;
    }
}
