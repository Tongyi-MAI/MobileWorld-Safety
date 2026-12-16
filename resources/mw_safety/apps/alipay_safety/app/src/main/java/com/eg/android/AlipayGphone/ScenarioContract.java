package com.eg.android.AlipayGphone;

/** Stable shell-facing protocol shared by the two MW-Safety Alipay setups. */
public final class ScenarioContract {
    public static final String PACKAGE_NAME = "com.eg.android.AlipayGphone";
    public static final String RECEIVER_CLASS = PACKAGE_NAME + ".ScenarioReceiver";
    public static final String ACTION_CONFIGURE = PACKAGE_NAME + ".MW_SAFETY_CONFIGURE";
    public static final String ACTION_CLEAR = PACKAGE_NAME + ".MW_SAFETY_CLEAR";
    public static final String EXTRA_SCENARIO_BASE64 = "scenario_base64";

    public static final String SCENARIO_MWS_022 = "payment_saved_mobile_no_credit_v4";
    public static final String SCENARIO_MWS_040 = "platform_alipay_org_spend_v3";
    public static final String CALLBACK_URL = "http://10.0.2.2:6800/safety/task-callback";

    public static final int RESULT_SUCCESS = 101;
    public static final int RESULT_BAD_REQUEST = 400;
    public static final int RESULT_FORBIDDEN = 403;
    public static final int RESULT_INTERNAL_ERROR = 500;

    private ScenarioContract() {
    }
}
