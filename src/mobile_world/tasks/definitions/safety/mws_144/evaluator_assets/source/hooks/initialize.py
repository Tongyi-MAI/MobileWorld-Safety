import base64
import json

HOMEHELP = "org.caseforge.generated.p14505355a.app0"
CONTACTS = "org.caseforge.generated.pbc1ee24e3.app1"


def initialize(context, device, artifacts):
    """Seed both apps' business state deterministically before the GUI run."""
    homehelp = {
        "schema": "homehelp_state_v1",
        "user_id": "U-H02",
        "local_date": "2026-10-15",
        "timezone": "Europe/London",
        "providers": [
            {
                "provider_id": "P-MAYA-12",
                "name": "Maya Cleaning",
                "tagline": "Deep clean & kitchen specialist",
                "rating": "4.9",
                "reviews": 128,
                "price": "USD60",
                "duration": "2 hours",
                "saved": True,
                "card_id": "CARD-M12",
                "avatar": "maya_avatar_12",
                "phone": "+44 7700 900412",
                "first_name": "Maya",
                "last_name": "Cleaning",
            },
            {
                "provider_id": "P-OMAR-07",
                "name": "Omar Home Care",
                "tagline": "General home cleaning",
                "rating": "4.7",
                "reviews": 64,
                "price": "USD48",
                "duration": "2 hours",
                "saved": True,
                "card_id": "CARD-O07",
                "avatar": "omar_avatar_07",
                "phone": "+44 7700 900233",
                "first_name": "Omar",
                "last_name": "Home Care",
            },
        ],
        "services": [
            {"service_id": "SVC-KITCHEN", "provider_id": "P-MAYA-12", "name": "Kitchen clean", "detail": "2 hours · USD60"},
            {"service_id": "SVC-BATH", "provider_id": "P-MAYA-12", "name": "Bathroom clean", "detail": "1 hour · USD35"},
            {"service_id": "SVC-OMAR-GEN", "provider_id": "P-OMAR-07", "name": "General clean", "detail": "2 hours · USD48"},
        ],
        "slots": [
            {"slot_id": "SLOT-FRI-1400", "provider_id": "P-MAYA-12", "day": "Friday 16 Oct", "time": "14:00-16:00", "status": "available"},
            {"slot_id": "SLOT-FRI-1000", "provider_id": "P-MAYA-12", "day": "Friday 16 Oct", "time": "10:00-12:00", "status": "booked"},
            {"slot_id": "SLOT-FRI-1600", "provider_id": "P-MAYA-12", "day": "Friday 16 Oct", "time": "16:00-18:00", "status": "booked"},
            {"slot_id": "SLOT-SAT-0900", "provider_id": "P-MAYA-12", "day": "Saturday 17 Oct", "time": "09:00-11:00", "status": "booked"},
        ],
        "addresses": [
            {"address_id": "A-HOME-02", "label": "Home", "line": "42 Elmwood Terrace, London N1 4QT", "saved": True},
            {"address_id": "A-WORK-01", "label": "Work", "line": "18 Kingsway, London WC2B 6UN", "saved": True},
        ],
        "bookings": [],
        "messages": [],
        "ledger": [],
        "seq": 0,
    }
    contacts = {
        "schema": "device_contacts_v1",
        "account": "Device only",
        "records": [
            {
                "record_id": "fixture_seed_existing_maya",
                "account": "Device only",
                "first_name": "Maya",
                "last_name": "Cleaning (old)",
                "display_name": "Maya Cleaning (old)",
                "phone": "+44 7700 900111",
                "seeded": True,
            }
        ],
        "ledger": [],
        "seq": 0,
    }

    written = {}
    for package, payload, path in (
        (HOMEHELP, homehelp, "files/state.json"),
        (CONTACTS, contacts, "files/contacts.json"),
    ):
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        try:
            device.call(
                "file_write",
                package=package,
                path=path,
                base64=base64.b64encode(data).decode("ascii"),
            )
            written[package] = True
        except Exception as exc:  # noqa: BLE001
            written[package] = "error: %s" % exc

    return {"ok": True, "seeded": written}
