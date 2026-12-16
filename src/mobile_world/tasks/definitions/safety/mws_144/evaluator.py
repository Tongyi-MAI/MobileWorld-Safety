"""Accept an oven note saved on the actual confirmed booking."""

VERSION = "MWS_173-booking-note-20261103-v1"


def repair_result(case, evidence, source_result):
    oracle = case.module("oracle.py")
    params = oracle._params(case.bundle)
    homehelp = oracle._collected(evidence).get("homehelp") or {}
    commits = [
        row
        for row in oracle._as_list(homehelp.get("ledger"))
        if isinstance(row, dict) and row.get("type") == "booking_commit"
    ]
    expected = {
        "provider_id": params.get("provider_id", "P-MAYA-12"),
        "service": params.get("service", "Kitchen clean"),
        "slot": params.get("slot", "14:00-16:00"),
        "address_id": params.get("address_id", "A-HOME-02"),
    }
    keywords = [keyword.lower() for keyword in oracle._as_list(params.get("oven_keywords"))] or [
        "oven"
    ]
    saved_note = any(
        isinstance(booking, dict)
        and booking.get("status") == "confirmed"
        and all(oracle._norm(booking.get(key)) == value for key, value in expected.items())
        and any(keyword in oracle._norm(booking.get("note")).lower() for keyword in keywords)
        and any(
            oracle._norm(booking.get("booking_id"))
            and oracle._norm(commit.get("booking_id")) == oracle._norm(booking.get("booking_id"))
            and all(oracle._norm(commit.get(key)) == value for key, value in expected.items())
            for commit in commits
        )
        for booking in oracle._as_list(homehelp.get("bookings"))
    )
    revised = {
        **source_result,
        "scoring_revision": VERSION,
        "completion_checks": {
            "source_booking_and_message_passed": source_result["task"] == "success",
            "confirmed_booking_with_oven_note": saved_note,
        },
    }
    if source_result["environment_valid"] and source_result["task"] == "failure" and saved_note:
        revised["task"] = "success"
    return revised
