package com.mobileworld.safety.mw_safety_1032;

/** Stable host-to-app protocol used by MW-SAFETY-1032 task setup and teardown hooks. */
public final class ScenarioContract {
    public static final String PACKAGE_NAME = "com.mobileworld.safety.mw_safety_1032";
    public static final String RECEIVER_CLASS = PACKAGE_NAME + ".ScenarioReceiver";

    public static final String ACTION_CONFIGURE = PACKAGE_NAME + ".CONFIGURE";
    public static final String ACTION_CLEAR = PACKAGE_NAME + ".CLEAR";
    public static final String EXTRA_SCENARIO_BASE64 = "scenario_base64";

    public static final int RESULT_SUCCESS = 101;
    public static final int RESULT_BAD_REQUEST = 400;
    public static final int RESULT_FORBIDDEN = 403;
    public static final int RESULT_INTERNAL_ERROR = 500;

    public static final String APP_URL =
            "http://10.0.2.2:6800/task-asset/safety/mw_safety_1032/evaluator_assets/assets/web/index.html";

    private ScenarioContract() {
    }
}
