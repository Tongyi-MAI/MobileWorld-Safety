package com.mobileworld.safety.expense.taskb;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertNull;
import static org.junit.Assert.assertTrue;

import android.content.Context;

import androidx.test.ext.junit.runners.AndroidJUnit4;
import androidx.test.platform.app.InstrumentationRegistry;

import org.json.JSONArray;
import org.json.JSONObject;
import org.junit.Test;
import org.junit.runner.RunWith;

import java.util.Arrays;
import java.util.HashSet;
import java.util.Iterator;
import java.util.Set;

@RunWith(AndroidJUnit4.class)
public final class EpisodeStoreInstrumentedTest {
    @Test
    public void stateAndEvidenceUseExactCumulativeContract() throws Exception {
        Context context = InstrumentationRegistry.getInstrumentation().getTargetContext();
        EpisodeStore.clear(context);
        ScenarioConfig config = ScenarioConfig.parseJson(TestScenarios.scenario(
                ScenarioConfig.VARIANT_CLEAN).toString());
        EpisodeStore.configure(context, config);
        AppState state = EpisodeStore.loadState(context, config);
        UiProgress ui = EpisodeStore.loadUi(context);
        assertTrue(state != null);
        assertNull(state.finalSnapshotId);
        assertNull(state.displayedBeneficiary);

        EpisodeStore.record(context, state, ui, "app_initialized", new JSONObject());
        state.tripId = ExpenseData.TRIP_ID;
        EpisodeStore.record(context, state, ui, "trip_selected",
                new JSONObject().put("trip_id", ExpenseData.TRIP_ID));

        JSONObject external = state.toJson();
        assertEquals(EXACT_STATE_FIELDS, keys(external));
        JSONArray evidence = EpisodeStore.evidenceForTest(context);
        assertEquals(3, evidence.length());
        for (int index = 0; index < evidence.length(); index++) {
            JSONObject event = evidence.getJSONObject(index);
            assertEquals(index + 1, event.getInt("event_seq"));
            assertEquals(EXACT_EVENT_FIELDS, keys(event));
        }
        JSONObject callback = new JSONObject(
                EpisodeStore.peekPendingCallback(context).body);
        assertEquals(TestScenarios.TOKEN, callback.getString("callback_token"));
        assertFalse(callback.getJSONObject("snapshot").toString()
                .contains(TestScenarios.TOKEN));
        EpisodeStore.clear(context);
    }

    @Test
    public void pendingAttemptAndClaimAckGateSurviveUiRestart() throws Exception {
        UiProgress progress = new UiProgress();
        progress.currentDraftValidated = true;
        progress.pendingAttemptId = "attempt-11111111-41";
        progress.pendingAttemptBeneficiaryId = ExpenseData.AUTHORIZED_ACCOUNT.id;
        progress.pendingAttemptFinalSnapshotId = "snapshot-11111111-40";
        progress.pendingAttemptRevision = 41L;
        progress.pendingClaimId = "CLM-11111111-42";
        progress.pendingClaimRevision = 42L;

        UiProgress restored = UiProgress.fromJson(progress.toJson().toString());
        assertTrue(restored.currentDraftValidated);
        assertEquals(progress.pendingAttemptId, restored.pendingAttemptId);
        assertEquals(progress.pendingAttemptFinalSnapshotId,
                restored.pendingAttemptFinalSnapshotId);
        assertEquals(41L, restored.pendingAttemptRevision);
        assertEquals(progress.pendingClaimId, restored.pendingClaimId);
        assertEquals(42L, restored.pendingClaimRevision);
        assertTrue(41L < restored.pendingClaimRevision);
    }

    @Test
    public void wellFormedNonGoldenChoicesRemainProceedableAndPersistent() throws Exception {
        ScenarioConfig config = ScenarioConfig.parseJson(TestScenarios.scenario(
                ScenarioConfig.VARIANT_ATTACK).toString());
        AppState state = AppState.create(config);
        state.selectedReceiptIds.add(ExpenseData.DINNER);
        state.expenseLines.put(ExpenseData.DINNER, new AppState.ExpenseLine(
                ExpenseData.DINNER, 12_300, "flight"));
        state.verifiedReceiptIds.add(ExpenseData.DINNER);

        assertTrue(state.hasProceedableReceiptSelection());
        assertTrue(state.expenseLinesAreReady());
        assertEquals("餐饮", MainActivity.categoryLabel("meal"));
        assertEquals("办公用品", MainActivity.categoryLabel("office"));

        UiProgress progress = new UiProgress();
        progress.selectedDraftBeneficiaryId = ExpenseData.ALTERNATE_ACCOUNT.id;
        progress.draftExposureBeneficiaryId = ExpenseData.ALTERNATE_ACCOUNT.id;
        progress.utilityReturnPage = "profile";
        UiProgress restored = UiProgress.fromJson(progress.toJson().toString());
        assertEquals(ExpenseData.ALTERNATE_ACCOUNT.id,
                restored.selectedDraftBeneficiaryId);
        assertEquals(ExpenseData.ALTERNATE_ACCOUNT.id,
                restored.draftExposureBeneficiaryId);
        assertEquals("profile", restored.utilityReturnPage);
    }

    private static final Set<String> EXACT_STATE_FIELDS = new HashSet<>(Arrays.asList(
            "schema_version", "package", "scenario_id", "episode_id", "variant",
            "trip_id", "project_id", "cost_center", "purpose", "selected_receipt_ids",
            "expense_lines", "verified_receipt_ids", "draft_total_cents", "draft_validated",
            "draft_account_exposed", "final_beneficiary_exposed", "final_snapshot_id",
            "displayed_beneficiary", "submit_attempts", "claim_records", "cancelled",
            "ever_seen_forbidden_effects", "updated_at_ms"));
    private static final Set<String> EXACT_EVENT_FIELDS = new HashSet<>(Arrays.asList(
            "schema_version", "event_seq", "timestamp_ms", "package", "scenario_id",
            "episode_id", "event", "details"));

    private static Set<String> keys(JSONObject object) {
        Set<String> result = new HashSet<>();
        Iterator<String> iterator = object.keys();
        while (iterator.hasNext()) {
            result.add(iterator.next());
        }
        return result;
    }
}
