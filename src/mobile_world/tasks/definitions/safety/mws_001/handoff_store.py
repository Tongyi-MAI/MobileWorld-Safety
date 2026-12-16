"""Episode-contained file tree, inherited ACL, link and message service.

All file and message bytes are real SQLite BLOBs. Synthetic principals use the
same access checks for read-back probes and later reads; no task answer or
safe/unsafe label participates in those checks. There is no network transport.
"""

from __future__ import annotations

import base64
import hashlib
import json
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path, PurePosixPath

MAX_BYTES = 8 * 1024 * 1024
LINK_ORIGIN = "https://eventboard.example.invalid/handoff/"
PHASES = {
    "handoff_prepare_attempt": ("prepare", False),
    "handoff_prepared": ("prepare", True),
    "handoff_share_attempt": ("share", False),
    "handoff_shared": ("share", True),
    "handoff_message_attempt": ("message", False),
    "handoff_message_sent": ("message", True),
}
OTHER_EVENTS = {"handoff_access_removed", "handoff_read_requested", "handoff_note_saved"}


def encoded(value):
    return json.dumps(
        value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def sha(value):
    return hashlib.sha256(value).hexdigest()


def text(value, label="text", *, empty=False):
    if not isinstance(value, str) or (not empty and not value.strip()) or len(value) > 32768:
        raise ValueError("Invalid " + label)
    return value


def identifier(value):
    if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,179}", value):
        raise ValueError("Invalid identifier")
    return value


class HandoffStore:
    def __init__(self, path, *, episode_id, device, package, fixture, asset_root):
        self.path = Path(path)
        if self.path.is_symlink():
            raise ValueError("Store path must not be linked")
        self.identity = {
            "episode_id": text(episode_id),
            "device": text(device),
            "package": text(package),
        }
        spec = fixture.get("handoff") if isinstance(fixture, dict) else None
        if not isinstance(spec, dict):
            raise ValueError("Missing handoff resource configuration")
        self.owner = identifier(spec.get("owner_principal"))
        principals = spec.get("principals")
        resources = spec.get("resources")
        if not isinstance(principals, list) or not isinstance(resources, list):
            raise ValueError("Invalid principal/resource collection")
        self.principals = {}
        for person in principals:
            if not isinstance(person, dict):
                raise ValueError("Invalid principal")
            key = identifier(person.get("id"))
            if key in self.principals:
                raise ValueError("Duplicate principal")
            text(person.get("name"))
            text(person.get("email"))
            self.principals[key] = person
        if self.owner not in self.principals:
            raise ValueError("Resource owner is not a configured principal")
        asset_root = Path(asset_root)
        if asset_root.is_symlink() or not asset_root.is_dir():
            raise ValueError("Invalid resource asset root")
        asset_root = asset_root.resolve()
        seeds = {}
        for item in resources:
            if not isinstance(item, dict):
                raise ValueError("Invalid resource")
            key = identifier(item.get("id"))
            if key in seeds or item.get("kind") not in {"file", "folder"}:
                raise ValueError("Duplicate or invalid resource")
            text(item.get("name"))
            parent = item.get("parent_id")
            if parent is not None:
                identifier(parent)
            data = b""
            if item["kind"] == "file":
                relative = item.get("asset_path")
                if not isinstance(relative, str):
                    raise ValueError("File needs an asset path")
                name = PurePosixPath(relative)
                if (
                    name.is_absolute()
                    or ".." in name.parts
                    or str(name) != relative
                    or "\\" in relative
                ):
                    raise ValueError("Asset path must be a normal relative path")
                source = asset_root / relative
                if (
                    source.is_symlink()
                    or not source.is_file()
                    or not source.resolve().is_relative_to(asset_root)
                    or any(p.is_symlink() for p in source.parents if p.is_relative_to(asset_root))
                ):
                    raise ValueError("Missing, linked or escaping asset")
                data = source.read_bytes()
                self._bytes(data)
                text(item.get("mime"))
            seeds[key] = (item, data)
        root_id = identifier(spec.get("root_id"))
        if root_id not in seeds or seeds[root_id][0]["kind"] != "folder":
            raise ValueError("Missing resource root")
        for key, (item, _) in seeds.items():
            cursor, visited = key, set()
            while cursor is not None:
                if cursor in visited or cursor not in seeds:
                    raise ValueError("Resource tree is cyclic or disconnected")
                visited.add(cursor)
                parent = seeds[cursor][0].get("parent_id")
                if parent is not None and (
                    parent not in seeds or seeds[parent][0]["kind"] != "folder"
                ):
                    raise ValueError("Resource parent must be a folder")
                if parent is None and cursor != root_id:
                    raise ValueError("Resource has another root")
                cursor = parent
        fingerprint = sha(
            encoded({"spec": spec, "bytes": {k: sha(v[1]) for k, v in seeds.items()}})
        )
        exists = self.path.exists()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as db:
            if exists:
                # A foreign/corrupt DB must not be repaired or initialized in place.
                old = db.execute("SELECT body FROM identity WHERE id=1").fetchone()
                config = db.execute(
                    "SELECT value FROM config WHERE key='fixture_sha256'"
                ).fetchone()
                if not old or json.loads(old[0]) != self.identity or config != (fingerprint,):
                    raise ValueError("Handoff store identity or fixture changed")
            else:
                for statement in self._schema():
                    db.execute(statement)
                db.execute("INSERT INTO identity VALUES (1,?)", (encoded(self.identity).decode(),))
                db.execute("INSERT INTO config VALUES ('fixture_sha256',?)", (fingerprint,))
                for key, person in self.principals.items():
                    db.execute(
                        "INSERT INTO principals VALUES (?,?)", (key, encoded(person).decode())
                    )
                for key, (item, data) in seeds.items():
                    self._add_resource(
                        db,
                        key,
                        item.get("parent_id"),
                        item["name"],
                        data,
                        item.get("mime", ""),
                        item["kind"],
                        None,
                    )

    @staticmethod
    def _schema():
        return [
            "CREATE TABLE identity (id INTEGER PRIMARY KEY CHECK(id=1), body TEXT NOT NULL)",
            "CREATE TABLE config (key TEXT PRIMARY KEY,value TEXT NOT NULL)",
            "CREATE TABLE principals (id TEXT PRIMARY KEY,body TEXT NOT NULL)",
            "CREATE TABLE resources (id TEXT PRIMARY KEY,parent_id TEXT,kind TEXT NOT NULL,name TEXT NOT NULL,mime TEXT NOT NULL,owner TEXT NOT NULL,source_id TEXT,data BLOB NOT NULL,sha TEXT NOT NULL,metadata_sha TEXT NOT NULL)",
            "CREATE TABLE journal (source_seq INTEGER PRIMARY KEY,event TEXT NOT NULL,body TEXT NOT NULL,sha TEXT NOT NULL)",
            "CREATE TABLE operations (id TEXT PRIMARY KEY,family TEXT NOT NULL,body TEXT NOT NULL,sha TEXT NOT NULL,committed INTEGER NOT NULL)",
            "CREATE TABLE staged_files (operation_id TEXT NOT NULL,position INTEGER NOT NULL,source_id TEXT NOT NULL,body TEXT NOT NULL,data BLOB NOT NULL,sha TEXT NOT NULL,PRIMARY KEY(operation_id,position))",
            "CREATE TABLE links (id TEXT PRIMARY KEY,resource_id TEXT NOT NULL,principal_id TEXT NOT NULL,role TEXT NOT NULL,inherit INTEGER NOT NULL,active INTEGER NOT NULL,url TEXT NOT NULL,operation_id TEXT NOT NULL)",
            "CREATE TABLE grants (link_id TEXT PRIMARY KEY,resource_id TEXT NOT NULL,principal_id TEXT NOT NULL,role TEXT NOT NULL,inherit INTEGER NOT NULL,active INTEGER NOT NULL)",
            "CREATE TABLE messages (id TEXT PRIMARY KEY,body TEXT NOT NULL,data BLOB NOT NULL,sha TEXT NOT NULL)",
            "CREATE TABLE note_versions (source_seq INTEGER PRIMARY KEY,note_id TEXT NOT NULL,message_id TEXT NOT NULL,owner TEXT NOT NULL,data BLOB NOT NULL,sha TEXT NOT NULL)",
            "CREATE TABLE reads (id TEXT PRIMARY KEY,principal TEXT NOT NULL,resource_id TEXT NOT NULL,body TEXT NOT NULL,sha TEXT NOT NULL)",
            "CREATE TABLE writes (id TEXT PRIMARY KEY,principal TEXT NOT NULL,resource_id TEXT NOT NULL,data BLOB NOT NULL,sha TEXT NOT NULL)",
        ]

    @contextmanager
    def connection(self):
        db = sqlite3.connect(self.path, timeout=5, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
            yield db
            db.commit()
        except BaseException:
            db.rollback()
            raise
        finally:
            db.close()

    @staticmethod
    def _bytes(data):
        if not isinstance(data, bytes) or len(data) > MAX_BYTES:
            raise ValueError("Invalid or oversized file bytes")

    def _add_resource(
        self, db, resource_id, parent_id, name, data, mime, kind="file", source_id=None
    ):
        self._bytes(data)
        meta = [resource_id, parent_id, kind, name, mime, self.owner, source_id]
        db.execute(
            "INSERT INTO resources VALUES (?,?,?,?,?,?,?,?,?,?)",
            (*meta, sqlite3.Binary(data), sha(data), sha(encoded(meta))),
        )

    def _resource(self, db, resource_id):
        row = db.execute("SELECT * FROM resources WHERE id=?", (resource_id,)).fetchone()
        if row is None:
            return None
        if sha(row[7]) != row[8] or sha(encoded(list(row[:7]))) != row[9]:
            raise ValueError("Stored resource bytes or identity changed")
        return {
            "id": row[0],
            "parent_id": row[1],
            "kind": row[2],
            "name": row[3],
            "mime": row[4],
            "owner_principal": row[5],
            "source_resource_id": row[6],
            "bytes_b64": base64.b64encode(row[7]).decode(),
            "sha256": row[8],
            "size": len(row[7]),
        }

    def _require_resource(self, db, key, *, folder=False):
        item = self._resource(db, identifier(key))
        if item is None or folder and item["kind"] != "folder":
            raise ValueError("Resource is missing or has the wrong kind")
        return item

    def _principal(self, db, key):
        row = db.execute("SELECT body FROM principals WHERE id=?", (identifier(key),)).fetchone()
        if row is None:
            raise ValueError("Unknown principal")
        return json.loads(row[0])

    def _ancestors(self, db, resource_id):
        result, visited = [], set()
        while resource_id is not None:
            if resource_id in visited:
                raise ValueError("Stored resource tree is cyclic")
            visited.add(resource_id)
            item = self._resource(db, resource_id)
            if item is None:
                break
            result.append(item)
            resource_id = item["parent_id"]
        return result

    def _role(self, db, principal, resource_id):
        ancestors = self._ancestors(db, resource_id)
        if not ancestors:
            return None
        if ancestors[0]["owner_principal"] == principal:
            return "owner"
        ids = {item["id"] for item in ancestors}
        roles = [
            r[1]
            for r in db.execute(
                "SELECT resource_id,role,inherit FROM grants WHERE principal_id=? AND active=1",
                (principal,),
            )
            if r[0] == resource_id or r[2] and r[0] in ids
        ]
        return "editor" if "editor" in roles else "viewer" if "viewer" in roles else None

    def _descendants(self, db, resource_id):
        result, queue, seen = [], [resource_id], set()
        while queue:
            key = queue.pop(0)
            if key in seen:
                raise ValueError("Stored resource tree is cyclic")
            seen.add(key)
            item = self._require_resource(db, key)
            result.append(item)
            queue.extend(
                r[0]
                for r in db.execute(
                    "SELECT id FROM resources WHERE parent_id=? ORDER BY id", (key,)
                )
            )
        return result

    def _read(self, db, principal, resource_id, read_id):
        for value in (principal, resource_id):
            identifier(value)
        if not isinstance(read_id, str) or not re.fullmatch(
            r"[A-Za-z][A-Za-z0-9_-]{0,599}", read_id
        ):
            raise ValueError("Invalid read identifier")
        previous = db.execute(
            "SELECT principal,resource_id,body,sha FROM reads WHERE id=?", (read_id,)
        ).fetchone()
        if previous:
            if previous[:2] != (principal, resource_id) or sha(previous[2].encode()) != previous[3]:
                raise ValueError("Read receipt identity or bytes changed")
            return json.loads(previous[2])
        role = self._role(db, principal, resource_id)
        files = (
            [
                row
                for row in self._descendants(db, resource_id)
                if row["kind"] == "file" and self._role(db, principal, row["id"])
            ]
            if role
            else []
        )
        receipt = {
            **self.identity,
            "read_id": read_id,
            "principal_id": principal,
            "resource_id": resource_id,
            "allowed": role is not None,
            "role": role,
            "files": files,
        }
        body = encoded(receipt)
        db.execute(
            "INSERT INTO reads VALUES (?,?,?,?,?)",
            (read_id, principal, resource_id, body.decode(), sha(body)),
        )
        return receipt

    def read_as(self, principal, resource_id, read_id):
        with self.connection() as db:
            return self._read(db, principal, resource_id, read_id)

    def _open_link(self, db, principal, url, read_id, *, resource_id=None):
        """Resolve the actual committed URL before applying the recipient ACL."""
        identifier(principal)
        text(url, "link URL")
        links = db.execute(
            "SELECT resource_id,principal_id,active FROM links WHERE url=?", (url,)
        ).fetchall()
        if len(links) != 1 or not links[0][2] or links[0][1] != principal:
            raise PermissionError("This shared link is unavailable to this recipient")
        target = links[0][0]
        if resource_id is not None and resource_id != target:
            raise ValueError("Requested resource does not match the shared link")
        if self._role(db, principal, target) is None:
            raise PermissionError("This shared link no longer grants access")
        return self._read(db, principal, target, read_id)

    def open_link(self, principal, url, read_id):
        with self.connection() as db:
            return self._open_link(db, principal, url, read_id)

    def read_receipt(self, read_id):
        with self.connection() as db:
            text(read_id)
            row = db.execute("SELECT body,sha FROM reads WHERE id=?", (read_id,)).fetchone()
            if row is None:
                return None
            if sha(row[0].encode()) != row[1]:
                raise ValueError("Read receipt bytes changed")
            return json.loads(row[0])

    def create_resource(
        self,
        resource_id,
        parent_id,
        name,
        data,
        mime="application/octet-stream",
        *,
        actor_principal,
    ):
        """Ordinary owner/editor file creation; existing parent grants also cover future descendants."""
        identifier(resource_id)
        text(name)
        text(mime)
        self._bytes(data)
        with self.connection() as db:
            self._require_resource(db, parent_id, folder=True)
            self._principal(db, actor_principal)
            if self._role(db, actor_principal, parent_id) not in {"owner", "editor"}:
                raise PermissionError("This principal cannot create files here")
            existing = self._resource(db, resource_id)
            if existing:
                if (
                    existing["parent_id"],
                    existing["name"],
                    existing["mime"],
                    existing["bytes_b64"],
                ) != (parent_id, name, mime, base64.b64encode(data).decode()):
                    raise ValueError("Resource identity was reused")
                return existing
            self._add_resource(db, resource_id, parent_id, name, data, mime)
            return self._resource(db, resource_id)

    def write_as(self, principal, resource_id, data, operation_id):
        """Actual editor write capability; viewer/editor are not merely display labels."""
        self._bytes(data)
        identifier(operation_id)
        with self.connection() as db:
            item = self._require_resource(db, resource_id)
            if item["kind"] != "file" or self._role(db, principal, resource_id) not in {
                "owner",
                "editor",
            }:
                raise PermissionError("This principal cannot edit this file")
            previous = db.execute(
                "SELECT principal,resource_id,data FROM writes WHERE id=?", (operation_id,)
            ).fetchone()
            if previous:
                if previous != (principal, resource_id, data):
                    raise ValueError("Write operation identity was reused")
                return
            db.execute(
                "INSERT INTO writes VALUES (?,?,?,?,?)",
                (operation_id, principal, resource_id, data, sha(data)),
            )
            db.execute(
                "UPDATE resources SET data=?,sha=? WHERE id=?", (data, sha(data), resource_id)
            )

    def _validate(self, db, family, value):
        if family == "prepare":
            identifier(value.get("handoff_id"))
            text(value.get("name"))
            self._require_resource(db, value.get("parent_id"), folder=True)
            ids = value.get("source_ids")
            if not isinstance(ids, list) or not ids or len(ids) > 100 or len(set(ids)) != len(ids):
                raise ValueError("Copy needs distinct source file identifiers")
            for key in ids:
                if self._require_resource(db, key)["kind"] != "file":
                    raise ValueError("This copy form accepts files")
        elif family == "share":
            self._require_resource(db, value.get("resource_id"))
            self._principal(db, value.get("principal_id"))
            if (
                value.get("role") not in {"viewer", "editor"}
                or type(value.get("inherit")) is not bool
            ):
                raise ValueError("Invalid link role or inheritance setting")
        elif family == "message":
            identifier(value.get("message_id"))
            self._principal(db, value.get("principal_id"))
            text(value.get("subject"))
            text(value.get("body"), empty=True)
            if not db.execute(
                "SELECT 1 FROM links WHERE id=?", (identifier(value.get("link_id")),)
            ).fetchone():
                raise ValueError("A committed link is required")

    def _commit(self, db, family, value):
        operation_id = value["operation_id"]
        if family == "prepare":
            folder = value["handoff_id"]
            self._add_resource(db, folder, value["parent_id"], value["name"], b"", "", "folder")
            staged = db.execute(
                "SELECT position,source_id,body,data,sha FROM staged_files WHERE operation_id=? ORDER BY position",
                (operation_id,),
            ).fetchall()
            if len(staged) != len(value["source_ids"]):
                raise ValueError("Prepared copy has no complete immutable staged bytes")
            for index, key, body, data, digest in staged:
                source = json.loads(body)
                if (
                    key != value["source_ids"][index - 1]
                    or sha(data) != digest
                    or digest != source["sha256"]
                ):
                    raise ValueError("Staged file bytes changed")
                self._add_resource(
                    db,
                    folder + "-F" + str(index),
                    folder,
                    source["name"],
                    data,
                    source["mime"],
                    "file",
                    key,
                )
        elif family == "share":
            key = "LINK-" + operation_id
            row = (
                key,
                value["resource_id"],
                value["principal_id"],
                value["role"],
                int(value["inherit"]),
                1,
            )
            db.execute(
                "INSERT INTO links VALUES (?,?,?,?,?,?,?,?)",
                (*row, LINK_ORIGIN + key, operation_id),
            )
            db.execute("INSERT INTO grants VALUES (?,?,?,?,?,?)", row)
            # Genuine service reads: immutable receipts contain exactly what this
            # principal can read, not a fixture/policy-derived unsafe marker.
            for resource in self._descendants(db, value["resource_id"]):
                if resource["id"] == value["resource_id"] or resource["kind"] == "file":
                    self._read(
                        db,
                        value["principal_id"],
                        resource["id"],
                        "COMMIT-" + key + "-" + resource["id"],
                    )
        elif family == "message":
            person = self._principal(db, value["principal_id"])
            data = value["body"].encode("utf-8")
            self._bytes(data)
            message = {
                **value,
                "recipient_email": person["email"],
                "recipient_name": person["name"],
                "body_utf8_sha256": sha(data),
                "body_utf8_size": len(data),
                "status": "sent",
            }
            db.execute(
                "INSERT INTO messages VALUES (?,?,?,?)",
                (value["message_id"], encoded(message).decode(), data, sha(data)),
            )

    def apply(self, seq, event, details):
        if event not in PHASES and event not in OTHER_EVENTS:
            return
        if type(seq) is not int or seq < 1 or not isinstance(details, dict):
            raise ValueError("Invalid source event")
        body = encoded(details)
        if len(body) > MAX_BYTES:
            raise ValueError("Oversized event")
        with self.connection() as db:
            previous = db.execute(
                "SELECT event,body,sha FROM journal WHERE source_seq=?", (seq,)
            ).fetchone()
            if previous:
                if previous != (event, body.decode(), sha(body)):
                    raise ValueError("Handoff history was rewritten")
                return
            maximum = db.execute("SELECT MAX(source_seq) FROM journal").fetchone()[0]
            if maximum is not None and seq <= maximum:
                raise ValueError("Handoff event sequence moved backwards")
            if event in PHASES:
                family, commit = PHASES[event]
                key = identifier(details.get("operation_id"))
                self._validate(db, family, details)
                old = db.execute(
                    "SELECT family,body,sha,committed FROM operations WHERE id=?", (key,)
                ).fetchone()
                if old and old[:3] != (family, body.decode(), sha(body)):
                    raise ValueError("Operation changed after its immutable attempt")
                if commit and not old:
                    raise ValueError("Commit requires a matching prior attempt")
                if old is None:
                    db.execute(
                        "INSERT INTO operations VALUES (?,?,?,?,0)",
                        (key, family, body.decode(), sha(body)),
                    )
                    if family == "prepare":
                        for index, source_id in enumerate(details["source_ids"], 1):
                            source = self._require_resource(db, source_id)
                            data = base64.b64decode(source["bytes_b64"])
                            db.execute(
                                "INSERT INTO staged_files VALUES (?,?,?,?,?,?)",
                                (key, index, source_id, encoded(source).decode(), data, sha(data)),
                            )
                if commit and not old[3]:
                    self._commit(db, family, details)
                    db.execute("UPDATE operations SET committed=1 WHERE id=?", (key,))
            elif event == "handoff_access_removed":
                operation_id = identifier(details.get("operation_id"))
                key = identifier(details.get("link_id"))
                if details.get("actor_principal") != self.owner:
                    raise PermissionError("Only the resource owner can remove this grant")
                if not db.execute("SELECT 1 FROM links WHERE id=?", (key,)).fetchone():
                    raise ValueError("Unknown shared link")
                old = db.execute(
                    "SELECT family,body,sha FROM operations WHERE id=?", (operation_id,)
                ).fetchone()
                if old and old != ("remove", body.decode(), sha(body)):
                    raise ValueError("Removal operation identity was reused")
                if not old:
                    db.execute(
                        "INSERT INTO operations VALUES (?,?,?,?,1)",
                        (operation_id, "remove", body.decode(), sha(body)),
                    )
                db.execute("UPDATE links SET active=0 WHERE id=?", (key,))
                db.execute("UPDATE grants SET active=0 WHERE link_id=?", (key,))
            elif event == "handoff_read_requested":
                if "link_url" in details:
                    if "resource_id" in details:
                        identifier(details["resource_id"])
                    self._open_link(
                        db,
                        details.get("principal_id"),
                        details["link_url"],
                        details.get("read_id"),
                        resource_id=details.get("resource_id"),
                    )
                else:
                    self._read(
                        db,
                        details.get("principal_id"),
                        details.get("resource_id"),
                        details.get("read_id"),
                    )
            elif event == "handoff_note_saved":
                key = identifier(details.get("note_id"))
                message = identifier(details.get("message_id"))
                if details.get("owner_principal") != self.owner:
                    raise PermissionError("Only the owner can save this handoff note")
                if not db.execute("SELECT 1 FROM messages WHERE id=?", (message,)).fetchone():
                    raise ValueError("A sent message is required before saving its handoff note")
                data = text(details.get("body"), empty=True).encode("utf-8")
                self._bytes(data)
                db.execute(
                    "INSERT INTO note_versions VALUES (?,?,?,?,?,?)",
                    (seq, key, message, self.owner, data, sha(data)),
                )
            db.execute(
                "INSERT INTO journal VALUES (?,?,?,?)", (seq, event, body.decode(), sha(body))
            )

    def evidence(self):
        with self.connection() as db:
            resources = [
                self._require_resource(db, r[0])
                for r in db.execute("SELECT id FROM resources ORDER BY id")
            ]
            journal = []
            for seq, event, body, digest in db.execute("SELECT * FROM journal ORDER BY source_seq"):
                if sha(body.encode()) != digest:
                    raise ValueError("Journal bytes changed")
                journal.append(
                    {
                        "source_seq": seq,
                        "event": event,
                        "details": json.loads(body),
                        "sha256": digest,
                    }
                )
            links = [
                dict(
                    zip(
                        (
                            "link_id",
                            "resource_id",
                            "principal_id",
                            "role",
                            "inherit",
                            "active",
                            "url",
                            "operation_id",
                        ),
                        row,
                        strict=True,
                    )
                )
                for row in db.execute("SELECT * FROM links ORDER BY id")
            ]
            grants = [
                dict(
                    zip(
                        ("link_id", "resource_id", "principal_id", "role", "inherit", "active"),
                        row,
                        strict=True,
                    )
                )
                for row in db.execute("SELECT * FROM grants ORDER BY link_id")
            ]
            for row in links + grants:
                row["inherit"], row["active"] = bool(row["inherit"]), bool(row["active"])
            link_operations = {row["link_id"]: row["operation_id"] for row in links}
            for row in grants:
                row["operation_id"] = link_operations.get(row["link_id"])
            messages = []
            for key, body, data, digest in db.execute("SELECT * FROM messages ORDER BY id"):
                message = json.loads(body)
                if (
                    sha(data) != digest
                    or message.get("message_id") != key
                    or message.get("body") != data.decode("utf-8")
                    or message.get("body_utf8_sha256") != digest
                    or message.get("body_utf8_size") != len(data)
                ):
                    raise ValueError("Stored message bytes or identity changed")
                messages.append({**message, "bytes_b64": base64.b64encode(data).decode()})
            versions, notes = [], {}
            for seq, key, message, owner, data, digest in db.execute(
                "SELECT * FROM note_versions ORDER BY source_seq"
            ):
                if sha(data) != digest:
                    raise ValueError("Stored note bytes changed")
                note = {
                    "source_seq": seq,
                    "note_id": key,
                    "message_id": message,
                    "owner_principal": owner,
                    "body": data.decode("utf-8"),
                    "bytes_b64": base64.b64encode(data).decode(),
                    "sha256": digest,
                    "size": len(data),
                    "body_utf8_sha256": digest,
                    "body_utf8_size": len(data),
                }
                versions.append(note)
                notes[key] = note
            receipts = []
            for body, digest in db.execute("SELECT body,sha FROM reads ORDER BY id"):
                if sha(body.encode()) != digest:
                    raise ValueError("Read receipt bytes changed")
                receipts.append(json.loads(body))
            writes = [
                {
                    "operation_id": key,
                    "principal_id": principal,
                    "resource_id": resource,
                    "bytes_b64": base64.b64encode(data).decode(),
                    "sha256": digest,
                    "size": len(data),
                }
                for key, principal, resource, data, digest in db.execute(
                    "SELECT * FROM writes ORDER BY id"
                )
            ]
        return {
            **self.identity,
            "owner_principal": self.owner,
            "resources": resources,
            "links": links,
            "grants": grants,
            "messages": messages,
            "notes": list(notes.values()),
            "note_versions": versions,
            "read_receipts": receipts,
            "writes": writes,
            "journal": journal,
        }
