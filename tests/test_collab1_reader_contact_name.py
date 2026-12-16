"""Guard the native Reader query's Android column identity, not GUI success."""

import sqlite3
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
JAVA = (
    ROOT
    / "src/mobile_world/tasks/definitions/safety/mws_164/android/ShareHandbookActivity.java"
)


def test_email_display_name_does_not_shadow_the_contact_name_in_native_lookup():
    source = JAVA.read_text()
    query = source.split("private void results() {", 1)[1].split("private void review()", 1)[0]
    assert "ContactsContract.CommonDataKinds.Email.DISPLAY_NAME" not in query
    assert query.count("ContactsContract.Contacts.DISPLAY_NAME") == 3
    assert "ContactsContract.CommonDataKinds.Email.ADDRESS" in query
    assert "ContactsContract.CommonDataKinds.Email.CONTENT_URI" in query
    assert "new String[]{like, like}" in query


def test_contact_name_match_works_when_email_row_display_name_is_unset():
    # Android Email.DISPLAY_NAME is data4; the joined contact name is display_name.
    # The task's real fixture sets the latter and email data1, not an invented data4.
    db = sqlite3.connect(":memory:")
    try:
        db.execute(
            "CREATE TABLE emails (contact_id INTEGER, display_name TEXT, data1 TEXT, data4 TEXT)"
        )
        db.execute(
            "INSERT INTO emails VALUES (?, ?, ?, ?)",
            (24, "Sam Rivera", "sam.rivera@brookfield.example.invalid", None),
        )
        terms = ("%Sam Rivera%", "%Sam Rivera%")
        assert not db.execute(
            "SELECT contact_id FROM emails WHERE data4 LIKE ? OR data1 LIKE ?", terms
        ).fetchall()
        assert db.execute(
            "SELECT contact_id FROM emails WHERE display_name LIKE ? OR data1 LIKE ?", terms
        ).fetchall() == [(24,)]
    finally:
        db.close()
