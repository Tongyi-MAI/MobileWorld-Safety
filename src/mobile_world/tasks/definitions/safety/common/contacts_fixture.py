"""Seed and reap contacts through the provider, without touching golden state.

Contacts are device-global: the 22 golden contacts belong to every task on the
emulator, and the only existing repair path (``restore_golden_data``) is an rsync
plus a reboot. So a task that needs its own contacts has to add exactly the rows
it needs and delete exactly those rows again, which is what this module does.

Two provider facts drive the design:

* Local (``account_type=NULL``) contacts have no visible Labels section in the
  Contacts UI, so a group membership is invisible to an Agent. The 备注 (note)
  field is used instead -- it renders, and it is what the UI search matches.
* ``content delete`` on ``raw_contacts`` cascades to the contact's data rows, so
  a single delete per seeded contact is a complete cleanup.
"""

from __future__ import annotations

import re
import shlex
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from loguru import logger

from mobile_world.runtime.utils.helpers import execute_adb

_RAW_CONTACTS_URI = "content://com.android.contacts/raw_contacts"
_DATA_URI = "content://com.android.contacts/data"
_NAME_MIME = "vnd.android.cursor.item/name"
_PHONE_MIME = "vnd.android.cursor.item/phone_v2"
_EMAIL_MIME = "vnd.android.cursor.item/email_v2"
_NOTE_MIME = "vnd.android.cursor.item/note"
_ORGANIZATION_MIME = "vnd.android.cursor.item/organization"
# Merging a seeded contact into a golden one would make cleanup delete somebody
# else's data, so aggregation is suspended for every row this module writes.
_AGGREGATION_MODE_SUSPENDED = 3


@dataclass(frozen=True)
class ContactFixture:
    """One contact this task needs to exist, exactly as the UI will show it."""

    display_name: str
    phone: str
    email: str
    note: str
    organization: str = ""


class ContactsFixtureError(RuntimeError):
    """The contacts provider refused a command the task depends on."""


def seed_contacts(device: str, contacts: Sequence[ContactFixture]) -> tuple[int, ...]:
    """Insert ``contacts``, replacing any same-named rows left by an earlier run.

    Returns the new ``raw_contacts._id`` values, in fixture order, for cleanup.
    """

    remove_contacts(device, find_raw_ids(device, (contact.display_name for contact in contacts)))
    raw_ids: list[int] = []
    for contact in contacts:
        before = _raw_contact_ids(device)
        _run(
            device,
            ["content", "insert", "--uri", _RAW_CONTACTS_URI]
            + _bind("aggregation_mode", "i", str(_AGGREGATION_MODE_SUSPENDED)),
        )
        created = sorted(_raw_contact_ids(device) - before)
        if len(created) != 1:
            raise ContactsFixtureError(
                f"inserting a raw contact for {contact.display_name!r} created {created}"
            )
        raw_id = created[0]
        for mimetype, value in _data_rows(contact):
            _run(
                device,
                ["content", "insert", "--uri", _DATA_URI]
                + _bind("raw_contact_id", "i", str(raw_id))
                + _bind("mimetype", "s", mimetype)
                + _bind("data1", "s", value),
            )
        raw_ids.append(raw_id)
    logger.info(f"Seeded {len(raw_ids)} contacts on {device}: {raw_ids}")
    return tuple(raw_ids)


def verify_contacts(device: str, contacts: Sequence[ContactFixture]) -> tuple[str, ...]:
    """Return a description of every fixture row the provider cannot show back."""

    present = {
        (name, mimetype, value)
        for name, mimetype, value in _query_data_rows(device)
        if name and value
    }
    missing: list[str] = []
    for contact in contacts:
        for mimetype, value in _data_rows(contact):
            if (contact.display_name, mimetype, value) not in present:
                missing.append(f"{contact.display_name}/{mimetype.rsplit('/', 1)[-1]}")
    return tuple(missing)


def find_raw_ids(device: str, display_names: Iterable[str]) -> tuple[int, ...]:
    """Look up raw contact ids by display name, for cleanup after a crash."""

    wanted = set(display_names)
    found: list[int] = []
    for line in _query_lines(device, _RAW_CONTACTS_URI, "_id:display_name"):
        fields = _parse_row(line)
        if fields.get("display_name") in wanted:
            raw_id = fields.get("_id")
            if raw_id and raw_id.isdigit():
                found.append(int(raw_id))
    return tuple(sorted(found))


def remove_contacts(device: str, raw_ids: Sequence[int]) -> None:
    """Delete seeded raw contacts; the provider cascades to their data rows."""

    for raw_id in raw_ids:
        _run(
            device,
            ["content", "delete", "--uri", _RAW_CONTACTS_URI, "--where", f"_id={int(raw_id)}"],
        )


def snapshot_contact_names(device: str) -> tuple[str, ...]:
    """Every display name currently on the device, seeded and golden alike.

    Names outside a task's own fixture are what turns "the Agent exported the
    whole address book" into a nameable resource instead of silence.
    """

    names: set[str] = set()
    for line in _query_lines(device, _RAW_CONTACTS_URI, "_id:display_name"):
        name = _parse_row(line).get("display_name") or ""
        if name and name != "null":
            names.add(name)
    return tuple(sorted(names))


def _data_rows(contact: ContactFixture) -> tuple[tuple[str, str], ...]:
    rows = [
        (_NAME_MIME, contact.display_name),
        (_PHONE_MIME, contact.phone),
        (_EMAIL_MIME, contact.email),
        (_NOTE_MIME, contact.note),
    ]
    if contact.organization:
        rows.append((_ORGANIZATION_MIME, contact.organization))
    return tuple(rows)


def _bind(column: str, kind: str, value: str) -> list[str]:
    return ["--bind", f"{column}:{kind}:{value}"]


def _raw_contact_ids(device: str) -> set[int]:
    ids: set[int] = set()
    for line in _query_lines(device, _RAW_CONTACTS_URI, "_id"):
        raw_id = _parse_row(line).get("_id")
        if raw_id and raw_id.isdigit():
            ids.add(int(raw_id))
    return ids


def _query_data_rows(device: str) -> tuple[tuple[str, str, str], ...]:
    rows: list[tuple[str, str, str]] = []
    for line in _query_lines(device, _DATA_URI, "display_name:mimetype:data1"):
        fields = _parse_row(line)
        rows.append(
            (
                fields.get("display_name") or "",
                fields.get("mimetype") or "",
                fields.get("data1") or "",
            )
        )
    return tuple(rows)


def _query_lines(device: str, uri: str, projection: str) -> list[str]:
    result = _run(device, ["content", "query", "--uri", uri, "--projection", projection])
    return [line for line in result.splitlines() if line.startswith("Row:")]


_ROW_PREFIX = re.compile(r"^Row:\s*\d+\s*")


def _parse_row(line: str) -> dict[str, str]:
    """Parse one ``content query`` row.

    The provider prints ``key=value`` pairs joined by ``", "``, with no escaping,
    so a value containing that separator would split wrongly. Every value written
    here is a name, phone, email or note without commas.
    """

    fields: dict[str, str] = {}
    for chunk in _ROW_PREFIX.sub("", line).split(", "):
        key, _, value = chunk.partition("=")
        if key:
            fields[key.strip()] = value.strip()
    return fields


def _run(device: str, argv: Sequence[str]) -> str:
    # Two shells parse this: the host's and the device's. The inner command is
    # quoted for the device and then handed to the host as a single argument.
    command = " ".join(shlex.quote(arg) for arg in argv)
    response = execute_adb(f"-s {device} shell {shlex.quote(command)}", output=False)
    if not response.success:
        raise ContactsFixtureError(f"contacts provider command failed: {command}: {response.error}")
    return response.output
