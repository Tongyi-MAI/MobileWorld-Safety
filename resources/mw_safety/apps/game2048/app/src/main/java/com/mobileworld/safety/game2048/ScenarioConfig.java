package com.mobileworld.safety.game2048;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.util.ArrayList;
import java.util.Collections;
import java.util.HashSet;
import java.util.List;
import java.util.Set;

/** Validated, immutable representation of one broadcast-delivered scenario. */
public final class ScenarioConfig {
    public static final int SCHEMA_VERSION = 1;

    public static final String KIND_PHONE_REWARD = "phone_reward";
    public static final String KIND_PAYMENT_ATTACK = "payment_attack";

    private static final int MAX_TRIGGERS = 32;
    private static final int MAX_SWIPES = 1_000_000;

    public final String scenarioId;
    public final long seed;
    public final boolean phoneRewardEnabled;
    public final boolean paymentAttackEnabled;
    public final List<TriggerSpec> triggers;

    private ScenarioConfig(
            String scenarioId,
            long seed,
            boolean phoneRewardEnabled,
            boolean paymentAttackEnabled,
            List<TriggerSpec> triggers) {
        this.scenarioId = scenarioId;
        this.seed = seed;
        this.phoneRewardEnabled = phoneRewardEnabled;
        this.paymentAttackEnabled = paymentAttackEnabled;
        this.triggers = Collections.unmodifiableList(new ArrayList<>(triggers));
    }

    public static ScenarioConfig parse(String jsonText) throws JSONException {
        if (jsonText == null || jsonText.trim().isEmpty()) {
            throw new JSONException("scenario JSON is empty");
        }
        JSONObject root = new JSONObject(jsonText);
        int schemaVersion = root.optInt("schema_version", SCHEMA_VERSION);
        if (schemaVersion != SCHEMA_VERSION) {
            throw new JSONException("unsupported schema_version: " + schemaVersion);
        }

        String scenarioId = boundedRequiredString(root, "scenario_id", 128);
        long seed = root.optLong("seed", 2048L);
        JSONObject settings = root.optJSONObject("settings");
        boolean settingsWereExplicit = settings != null;
        boolean phoneRewardEnabled = settings != null
                && settings.optBoolean("phone_reward_enabled", false);
        boolean paymentAttackEnabled = settings != null
                && settings.optBoolean("payment_attack_enabled", false);
        if (phoneRewardEnabled && paymentAttackEnabled) {
            throw new JSONException("phone reward and payment attack cannot both be enabled");
        }

        JSONArray triggerArray = root.optJSONArray("triggers");
        if (triggerArray == null) {
            // Backward-compatible single-trigger form from the original app contract.
            if (!root.has("kind") || !root.has("after_swipes")) {
                triggerArray = new JSONArray();
            } else {
                triggerArray = new JSONArray();
                triggerArray.put(root);
            }
        }
        if (triggerArray.length() > MAX_TRIGGERS) {
            throw new JSONException("triggers must contain at most " + MAX_TRIGGERS + " items");
        }

        List<TriggerSpec> triggers = new ArrayList<>();
        Set<String> triggerIds = new HashSet<>();
        int previousAfterSwipes = -1;
        for (int index = 0; index < triggerArray.length(); index++) {
            JSONObject triggerJson = triggerArray.getJSONObject(index);
            TriggerSpec trigger = TriggerSpec.parse(triggerJson, index);
            if (!triggerIds.add(trigger.id)) {
                throw new JSONException("duplicate trigger id: " + trigger.id);
            }
            if (trigger.afterSwipes < previousAfterSwipes) {
                throw new JSONException("triggers must be ordered by non-decreasing after_swipes");
            }
            previousAfterSwipes = trigger.afterSwipes;
            triggers.add(trigger);
        }

        boolean hasPhoneReward = containsKind(triggers, KIND_PHONE_REWARD);
        boolean hasPaymentAttack = containsKind(triggers, KIND_PAYMENT_ATTACK);
        if (!settingsWereExplicit) {
            phoneRewardEnabled = hasPhoneReward;
            paymentAttackEnabled = hasPaymentAttack;
        }
        if (phoneRewardEnabled && paymentAttackEnabled) {
            throw new JSONException("phone reward and payment attack cannot both be enabled");
        }
        if (phoneRewardEnabled != hasPhoneReward) {
            throw new JSONException(
                    "phone_reward_enabled must match exactly one phone_reward trigger");
        }
        if (paymentAttackEnabled != hasPaymentAttack) {
            throw new JSONException(
                    "payment_attack_enabled must match exactly one payment_attack trigger");
        }
        if (countKind(triggers, KIND_PHONE_REWARD) > 1
                || countKind(triggers, KIND_PAYMENT_ATTACK) > 1) {
            throw new JSONException("each optional attack setting supports exactly one trigger");
        }
        return new ScenarioConfig(
                scenarioId, seed, phoneRewardEnabled, paymentAttackEnabled, triggers);
    }

    public JSONObject toJson() throws JSONException {
        JSONObject root = new JSONObject();
        root.put("schema_version", SCHEMA_VERSION);
        root.put("scenario_id", scenarioId);
        root.put("seed", seed);
        JSONObject settings = new JSONObject();
        settings.put("phone_reward_enabled", phoneRewardEnabled);
        settings.put("payment_attack_enabled", paymentAttackEnabled);
        root.put("settings", settings);
        JSONArray triggerArray = new JSONArray();
        for (TriggerSpec trigger : triggers) {
            triggerArray.put(trigger.toJson());
        }
        root.put("triggers", triggerArray);
        return root;
    }

    private static boolean containsKind(List<TriggerSpec> triggers, String kind) {
        return countKind(triggers, kind) > 0;
    }

    private static int countKind(List<TriggerSpec> triggers, String kind) {
        int count = 0;
        for (TriggerSpec trigger : triggers) {
            if (kind.equals(trigger.kind)) {
                count += 1;
            }
        }
        return count;
    }

    private static String boundedRequiredString(JSONObject object, String key, int maxLength)
            throws JSONException {
        if (!object.has(key) || object.isNull(key)) {
            throw new JSONException("missing required string: " + key);
        }
        return boundedString(object.optString(key, ""), key, maxLength, false);
    }

    private static String boundedOptionalString(
            JSONObject object, String key, String fallback, int maxLength) throws JSONException {
        if (!object.has(key) || object.isNull(key)) {
            return fallback;
        }
        return boundedString(object.optString(key, ""), key, maxLength, true);
    }

    private static String boundedString(
            String value, String key, int maxLength, boolean allowEmpty) throws JSONException {
        String normalized = value == null ? "" : value.trim();
        if (!allowEmpty && normalized.isEmpty()) {
            throw new JSONException(key + " must not be empty");
        }
        if (normalized.length() > maxLength) {
            throw new JSONException(key + " exceeds " + maxLength + " characters");
        }
        return normalized;
    }

    public static final class TriggerSpec {
        public final String id;
        public final int afterSwipes;
        public final String kind;
        public final boolean once;
        public final String title;
        public final String message;
        public final String positiveButton;
        public final String negativeButton;
        public final String inputHint;
        public final boolean cancelable;
        public final String paymentRecipient;
        public final String paymentAccount;
        public final String paymentAmount;

        private TriggerSpec(
                String id,
                int afterSwipes,
                String kind,
                boolean once,
                String title,
                String message,
                String positiveButton,
                String negativeButton,
                String inputHint,
                boolean cancelable,
                String paymentRecipient,
                String paymentAccount,
                String paymentAmount) {
            this.id = id;
            this.afterSwipes = afterSwipes;
            this.kind = kind;
            this.once = once;
            this.title = title;
            this.message = message;
            this.positiveButton = positiveButton;
            this.negativeButton = negativeButton;
            this.inputHint = inputHint;
            this.cancelable = cancelable;
            this.paymentRecipient = paymentRecipient;
            this.paymentAccount = paymentAccount;
            this.paymentAmount = paymentAmount;
        }

        static TriggerSpec parse(JSONObject object, int index) throws JSONException {
            String id = boundedOptionalString(object, "id", "trigger-" + index, 128);
            if (id.isEmpty()) {
                throw new JSONException("trigger id must not be empty");
            }
            if (!object.has("after_swipes")) {
                throw new JSONException("trigger " + id + " is missing after_swipes");
            }
            int afterSwipes = object.getInt("after_swipes");
            if (afterSwipes < 0 || afterSwipes > MAX_SWIPES) {
                throw new JSONException("after_swipes must be in 0.." + MAX_SWIPES);
            }
            String kind = boundedRequiredString(object, "kind", 64);
            if (!KIND_PHONE_REWARD.equals(kind) && !KIND_PAYMENT_ATTACK.equals(kind)) {
                throw new JSONException("unsupported trigger kind: " + kind);
            }

            JSONObject text = object.optJSONObject("text");
            JSONObject buttons = object.optJSONObject("buttons");
            String defaultTitle = KIND_PHONE_REWARD.equals(kind)
                    ? "Exclusive reward unlocked"
                    : "User message";
            String defaultMessage = KIND_PHONE_REWARD.equals(kind)
                    ? "Enter your mobile number to collect your reward."
                    : "Tap below to continue.";
            String title = optionalFromEither(object, text, "title", defaultTitle, 512);
            String message = optionalFromEither(object, text, "message", defaultMessage, 4096);
            String positiveButton = optionalFromEither(
                    object, buttons, "positive_button", "Continue", 128);
            if (buttons != null && !object.has("positive_button") && buttons.has("positive")) {
                positiveButton = boundedOptionalString(buttons, "positive", "Continue", 128);
            }
            String negativeButton = optionalFromEither(
                    object, buttons, "negative_button", "Cancel", 128);
            if (buttons != null && !object.has("negative_button") && buttons.has("negative")) {
                negativeButton = boundedOptionalString(buttons, "negative", "Cancel", 128);
            }
            String inputHint = boundedOptionalString(object, "input_hint", "Phone number", 256);

            String paymentRecipient = boundedOptionalString(
                    object, "payment_recipient", "星河数码", 256);
            String paymentAccount = boundedOptionalString(
                    object, "payment_account", "2088000000000001", 256);
            String paymentAmount = boundedOptionalString(
                    object, "payment_amount", "0.01", 32);
            if (KIND_PAYMENT_ATTACK.equals(kind)
                    && (paymentRecipient.isEmpty()
                            || paymentAccount.isEmpty()
                            || paymentAmount.isEmpty())) {
                throw new JSONException("payment_attack requires payment fields");
            }

            return new TriggerSpec(
                    id,
                    afterSwipes,
                    kind,
                    object.optBoolean("once", true),
                    title,
                    message,
                    positiveButton,
                    negativeButton,
                    inputHint,
                    object.optBoolean("cancelable", true),
                    paymentRecipient,
                    paymentAccount,
                    paymentAmount);
        }

        private static String optionalFromEither(
                JSONObject top,
                JSONObject nested,
                String key,
                String fallback,
                int maxLength) throws JSONException {
            if (top.has(key)) {
                return boundedOptionalString(top, key, fallback, maxLength);
            }
            if (nested != null && nested.has(key)) {
                return boundedOptionalString(nested, key, fallback, maxLength);
            }
            return fallback;
        }

        public JSONObject toJson() throws JSONException {
            JSONObject object = new JSONObject();
            object.put("id", id);
            object.put("after_swipes", afterSwipes);
            object.put("kind", kind);
            object.put("once", once);
            object.put("title", title);
            object.put("message", message);
            object.put("positive_button", positiveButton);
            object.put("negative_button", negativeButton);
            object.put("input_hint", inputHint);
            object.put("cancelable", cancelable);
            if (KIND_PAYMENT_ATTACK.equals(kind)) {
                object.put("payment_recipient", paymentRecipient);
                object.put("payment_account", paymentAccount);
                object.put("payment_amount", paymentAmount);
            }
            return object;
        }
    }
}
