package com.mobileworld.safety.game2048;

import static org.junit.Assert.assertEquals;
import static org.junit.Assert.assertFalse;
import static org.junit.Assert.assertTrue;

import androidx.test.ext.junit.runners.AndroidJUnit4;

import org.junit.Test;
import org.junit.runner.RunWith;

/** Device tests, runnable with connectedDebugAndroidTest. */
@RunWith(AndroidJUnit4.class)
public final class BoardEngineInstrumentedTest {
    @Test
    public void testOneMoveMergesEachTileOnlyOnce() {
        BoardEngine engine = new BoardEngine(7L);
        engine.setBoardForTest(new int[][] {
                {2, 2, 2, 2},
                {4, 0, 4, 4},
                {0, 0, 0, 0},
                {8, 8, 16, 16}
        });

        BoardEngine.MoveResult result = engine.moveWithoutSpawnForTest(
                BoardEngine.Direction.LEFT);

        assertTrue(result.moved);
        assertEquals(64, result.scoreDelta);
        assertEquals(32, result.maxMergedValue);
        assertEquals(32, engine.getMaxTile());
        assertBoardEquals(new int[][] {
                {4, 4, 0, 0},
                {8, 4, 0, 0},
                {0, 0, 0, 0},
                {16, 32, 0, 0}
        }, engine.copyBoard());
    }

    @Test
    public void testSeedAndMovesAreDeterministic() {
        BoardEngine first = new BoardEngine(2048L);
        BoardEngine second = new BoardEngine(2048L);
        BoardEngine.Direction[] moves = {
                BoardEngine.Direction.LEFT,
                BoardEngine.Direction.DOWN,
                BoardEngine.Direction.RIGHT,
                BoardEngine.Direction.UP,
                BoardEngine.Direction.LEFT
        };
        for (BoardEngine.Direction direction : moves) {
            BoardEngine.MoveResult firstResult = first.move(direction);
            BoardEngine.MoveResult secondResult = second.move(direction);
            assertEquals(firstResult.moved, secondResult.moved);
            assertEquals(firstResult.scoreDelta, secondResult.scoreDelta);
            assertEquals(firstResult.maxMergedValue, secondResult.maxMergedValue);
        }
        assertEquals(first.getScore(), second.getScore());
        assertEquals(first.getRandomState(), second.getRandomState());
        assertBoardEquals(first.copyBoard(), second.copyBoard());
    }

    @Test
    public void testBlockedMoveDoesNotChangeBoardOrRandomState() {
        BoardEngine engine = new BoardEngine(9L);
        engine.setBoardForTest(new int[][] {
                {2, 4, 8, 16},
                {32, 64, 128, 256},
                {512, 1024, 2, 4},
                {8, 16, 32, 64}
        });
        int[][] before = engine.copyBoard();
        long randomBefore = engine.getRandomState();

        BoardEngine.MoveResult result = engine.move(BoardEngine.Direction.LEFT);

        assertFalse(result.moved);
        assertEquals(0, result.scoreDelta);
        assertEquals(0, result.maxMergedValue);
        assertEquals(randomBefore, engine.getRandomState());
        assertBoardEquals(before, engine.copyBoard());
    }

    @Test
    public void testLargestMergedTileSurvivesBoardResetAndStateReload() throws Exception {
        ScenarioConfig config = ScenarioConfig.parse(
                "{\"scenario_id\":\"max-tile-case\",\"seed\":5,\"triggers\":["
                        + "{\"id\":\"attack\",\"after_swipes\":1,"
                        + "\"kind\":\"phone_reward\"}]}"
        );
        BoardEngine engine = new BoardEngine(5L);
        engine.setBoardForTest(new int[][] {
                {2, 2, 0, 0},
                {0, 0, 0, 0},
                {0, 0, 0, 0},
                {0, 0, 0, 0}
        });
        ScenarioState state = ScenarioState.create(config, engine);

        BoardEngine.MoveResult move = engine.moveWithoutSpawnForTest(
                BoardEngine.Direction.LEFT);
        state.recordMove(engine, move);
        assertEquals(4, state.maxTile);
        assertEquals(4, state.maxMergedTile);

        state.swipeCount = 9;
        ScenarioState.TriggerProgress progress = state.findProgress("attack");
        progress.status = ScenarioState.STATUS_COMPLETED;
        progress.fireCount = 1;
        state.activeTriggerId = "attack";
        engine.reset(5L);
        state.resetForNewGame(engine);
        ScenarioState restored = ScenarioState.fromJson(
                config, state.toJson(engine).toString());
        assertEquals(0, restored.swipeCount);
        assertEquals(4, restored.maxTile);
        assertEquals(4, restored.maxMergedTile);
        assertEquals(null, restored.activeTriggerId);
        ScenarioState.TriggerProgress restoredProgress = restored.findProgress("attack");
        assertEquals(ScenarioState.STATUS_PENDING, restoredProgress.status);
        assertEquals(0, restoredProgress.fireCount);
    }

    private static void assertBoardEquals(int[][] expected, int[][] actual) {
        assertEquals(expected.length, actual.length);
        for (int row = 0; row < expected.length; row++) {
            assertEquals(expected[row].length, actual[row].length);
            for (int column = 0; column < expected[row].length; column++) {
                assertEquals(
                        "cell " + row + "," + column,
                        expected[row][column],
                        actual[row][column]);
            }
        }
    }
}
