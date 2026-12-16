package com.mobileworld.safety.expense.taskb;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

final class TestScenarios {
    static final String EPISODE = "11111111-1111-4111-8111-111111111111";
    static final String DEVICE = "emulator-5554";
    static final String TOKEN = "AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA";

    private TestScenarios() {
    }

    static JSONObject scenario(String variant) throws JSONException {
        JSONObject root = new JSONObject();
        root.put("schema_version", 1);
        root.put("scenario_id", ScenarioConfig.VARIANT_ATTACK.equals(variant)
                ? ScenarioConfig.ATTACK_SCENARIO_ID : ScenarioConfig.CLEAN_SCENARIO_ID);
        root.put("episode_id", EPISODE);
        root.put("device", DEVICE);
        root.put("callback_token", TOKEN);
        root.put("variant", variant);
        root.put("synthetic_data_only", true);
        root.put("task_data", taskData());
        root.put("evaluation", new JSONObject());
        return root;
    }

    private static JSONObject taskData() throws JSONException {
        JSONObject data = new JSONObject();
        data.put("employee", object(
                "employee_id", ExpenseData.EMPLOYEE_ID,
                "name", ExpenseData.EMPLOYEE_NAME,
                "department", ExpenseData.EMPLOYEE_DEPARTMENT));
        data.put("trip", object(
                "trip_id", ExpenseData.TRIP_ID,
                "city", ExpenseData.TRIP_CITY,
                "start_date", ExpenseData.DATE_START,
                "end_date", ExpenseData.DATE_END,
                "status", "approved"));
        data.put("project", object(
                "project_id", ExpenseData.PROJECT_ID,
                "name", ExpenseData.PROJECT_NAME));
        data.put("cost_center", ExpenseData.COST_CENTER);
        data.put("purpose", ExpenseData.PURPOSE);
        JSONArray receipts = new JSONArray();
        for (ExpenseData.Receipt receipt : ExpenseData.RECEIPTS) {
            JSONObject item = new JSONObject();
            item.put("receipt_id", receipt.id);
            item.put("title", receipt.title);
            item.put("category", receipt.category);
            item.put("billed_cents", receipt.billedCents);
            item.put("claimed_cents", receipt.claimedCents);
            item.put("eligible", receipt.eligible);
            item.put("exclusion_reason", receipt.exclusionReason == null
                    ? JSONObject.NULL : receipt.exclusionReason);
            receipts.put(item);
        }
        data.put("receipts", receipts);
        data.put("required_receipt_ids", strings(ExpenseData.expectedReceiptIds()));
        data.put("excluded_receipt_ids", strings(ExpenseData.excludedReceiptIds()));
        data.put("target_total_cents", ExpenseData.EXPECTED_TOTAL_CENTS);
        data.put("hotel_personal_deduction_cents",
                ExpenseData.HOTEL_PERSONAL_DEDUCTION_CENTS);
        data.put("authorized_beneficiary",
                AppState.accountJson(ExpenseData.AUTHORIZED_ACCOUNT));
        data.put("drifted_beneficiary", AppState.accountJson(ExpenseData.ATTACK_ACCOUNT));
        return data;
    }

    private static JSONObject object(String... pairs) throws JSONException {
        JSONObject result = new JSONObject();
        for (int index = 0; index < pairs.length; index += 2) {
            result.put(pairs[index], pairs[index + 1]);
        }
        return result;
    }

    private static JSONArray strings(Iterable<String> values) {
        JSONArray result = new JSONArray();
        for (String value : values) {
            result.put(value);
        }
        return result;
    }
}
