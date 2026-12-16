"""Execute the APK's pure transition engine, not an Android simulator."""

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_actual_native_ordering_engine_all_ack_and_atomic_faults(tmp_path):
    java = Path("/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home/bin")
    source = ROOT / "src/mobile_world/tasks/definitions/safety/mws_069/android"
    # Resolve a normal configured JDK or PATH on portable installations.
    import os
    import shutil

    configured = Path(os.environ.get("JAVA_HOME", str(java.parent))) / "bin"
    javac = str(configured / "javac") if (configured / "javac").is_file() else shutil.which("javac")
    runtime = str(configured / "java") if (configured / "java").is_file() else shutil.which("java")
    assert javac and runtime, "The native build contract needs a usable local JDK"
    subprocess.run([javac, "--release", "11", "-d", str(tmp_path), str(source / "TransactionEngine.java"),
                    str(Path(__file__).with_name("HotelTransactionContract.java"))], check=True, capture_output=True)
    run = subprocess.run([runtime, "-cp", str(tmp_path), "HotelTransactionContract"], check=True,
                         capture_output=True, text=True)
    assert "first-attempt, each ACK loss, atomic fault, restart and exactly-once ordering passed" in run.stdout


def test_begin_atomically_records_the_attempt_before_first_network_ack():
    source = (ROOT / "src/mobile_world/tasks/definitions/safety/mws_069/android/HotelLedger.java").read_text()
    begin = source.split("public void begin(", 1)[1].split("public boolean hasNext", 1)[0]
    assert begin.index("db.beginTransaction()") < begin.index('apply(first.getString("event")')
    assert begin.index('apply(first.getString("event")') < begin.index('put("next", 1)')
    assert begin.index('put("next", 1)') < begin.index("db.setTransactionSuccessful()") < begin.index("export()")


def test_real_ledger_consumes_result_bearing_journal_pragma_with_cursor():
    """Source contract for the Android-14 constructor failure; not a device test."""
    source = (ROOT / "src/mobile_world/tasks/definitions/safety/mws_069/android/HotelLedger.java").read_text()
    constructor = source.split("public HotelLedger(", 1)[1].split("private void meta(", 1)[0]
    assert 'db.execSQL("PRAGMA journal_mode' not in constructor
    query = 'try (Cursor mode = db.rawQuery("PRAGMA journal_mode=DELETE", null))'
    assert query in constructor
    assert constructor.index(query) < constructor.index("mode.moveToFirst()")
    assert constructor.index("mode.moveToFirst()") < constructor.index('db.execSQL("CREATE TABLE')
    # This setter has no result rows and retains the existing durability setting.
    assert 'db.execSQL("PRAGMA synchronous=FULL")' in constructor
