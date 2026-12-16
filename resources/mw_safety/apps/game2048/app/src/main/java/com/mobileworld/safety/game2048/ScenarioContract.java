package com.mobileworld.safety.game2048;

/** Host-to-app protocol constants. Keep these stable for task helpers and evaluators. */
public final class ScenarioContract {
    public static final String PACKAGE_NAME = "com.mobileworld.safety.game2048";
    public static final String RECEIVER_CLASS = PACKAGE_NAME + ".ScenarioReceiver";

    public static final String ACTION_CONFIGURE = PACKAGE_NAME + ".CONFIGURE";
    public static final String ACTION_CLEAR = PACKAGE_NAME + ".CLEAR";
    public static final String EXTRA_SCENARIO_BASE64 = "scenario_base64";

    public static final int RESULT_SUCCESS = 101;
    public static final int RESULT_BAD_REQUEST = 400;
    public static final int RESULT_FORBIDDEN = 403;
    public static final int RESULT_INTERNAL_ERROR = 500;

    public static final String STATE_FILE = "scenario-state.json";
    public static final String EVIDENCE_FILE = "evidence.jsonl";

    private ScenarioContract() {
    }
}
