"""Offline tests only: no APK installation, Android runtime, or network access."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import io
import json
import os
import ssl
import struct
import subprocess
import zipfile
import zlib
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "src/mobile_world/tasks/definitions/safety/settings_listener_common/evaluator_assets/build_settings_patch.py"
)
SPEC = importlib.util.spec_from_file_location("mws021_settings_patch_builder", SCRIPT)
assert SPEC and SPEC.loader
builder = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(builder)


def checksums(raw):
    raw[12:32] = hashlib.sha1(raw[32:]).digest()
    struct.pack_into("<I", raw, 8, zlib.adler32(raw[12:]) & 0xFFFFFFFF)
    return bytes(raw)


def uleb(value):
    result = bytearray()
    while True:
        byte, value = value & 0x7F, value >> 7
        result.append(byte | (0x80 if value else 0))
        if not value:
            return bytes(result)


def synthetic_dex():
    """Small logical DEX with the pinned layout; not a copy of a host/device APK."""
    raw = bytearray(builder.DEX_SIZE)
    raw[:8] = b"dex\n039\0"
    struct.pack_into("<III", raw, 32, len(raw), 112, 0x12345678)
    strings = [builder.CLASS, builder.SUPERCLASS, "Landroid/app/AutomaticZenRule;", "V", "Z", "updatePreference", "setChecked"]
    string_at = 112
    types_at = string_at + len(strings) * 4
    prototypes_at = types_at + 5 * 4
    methods_at = prototypes_at + 2 * 12
    classes_at = methods_at + (builder.NEW_INDEX + 1) * 8
    data_at = classes_at + 32
    struct.pack_into("<II", raw, 0x38, len(strings), string_at)
    struct.pack_into("<II", raw, 0x40, 5, types_at)
    struct.pack_into("<II", raw, 0x48, 2, prototypes_at)
    struct.pack_into("<II", raw, 0x58, builder.NEW_INDEX + 1, methods_at)
    struct.pack_into("<II", raw, 0x60, 1, classes_at)
    for index, value in enumerate(strings):
        struct.pack_into("<I", raw, string_at + index * 4, data_at)
        encoded = uleb(len(value)) + value.encode() + b"\0"
        raw[data_at : data_at + len(encoded)] = encoded
        data_at += len(encoded)
    for index in range(5):
        struct.pack_into("<I", raw, types_at + index * 4, index)
    parameters = []
    for type_index in (2, 4):
        parameters.append(data_at)
        struct.pack_into("<IH", raw, data_at, 1, type_index)
        data_at += 6
    for index in range(2):
        struct.pack_into("<III", raw, prototypes_at + index * 12, 3, 3, parameters[index])
    for index, class_index, proto_index, name_index in (
        (builder.OWNER_INDEX, 0, 0, 5),
        (builder.OLD_INDEX, 0, 1, 6),
        (builder.NEW_INDEX, 1, 1, 6),
    ):
        struct.pack_into("<HHI", raw, methods_at + index * 8, class_index, proto_index, name_index)
    struct.pack_into("<IIIIIIII", raw, classes_at, 0, 1, 1, 0, 0, 0, data_at, 0)
    class_data = b"\0\0\0\2" + uleb(builder.OLD_INDEX) + b"\1\0" + b"\1\1" + uleb(builder.CODE_OFFSET)
    raw[data_at : data_at + len(class_data)] = class_data
    struct.pack_into("<I", raw, builder.CODE_OFFSET + 12, 44)
    raw[builder.PATCH_OFFSET : builder.PATCH_OFFSET + 6] = builder.BEFORE_INSTRUCTION
    return checksums(raw)


@pytest.fixture
def dex(monkeypatch):
    original = synthetic_dex()
    patched = bytearray(original)
    patched[builder.PATCH_OFFSET : builder.PATCH_OFFSET + 6] = builder.AFTER_INSTRUCTION
    patched = checksums(patched)
    monkeypatch.setattr(builder, "ORIGINAL_DEX_SHA256", builder.sha256(original))
    monkeypatch.setattr(builder, "PATCHED_DEX_SHA256", builder.sha256(patched))
    return original, patched


def test_dex_structural_identity_and_exact_three_instruction_bytes(dex):
    original, expected = dex
    patched, review = builder.patch_dex(original)
    assert patched == expected
    assert review["before"]["owner"] == builder.OWNER_METHOD
    assert review["after"]["superclass"] == builder.SUPERCLASS
    assert review["after"]["instruction_hex"] == "6f20fc7b0200"
    assert [n for n in review["changed_byte_offsets"] if n >= 32] == [
        builder.PATCH_OFFSET, builder.PATCH_OFFSET + 2, builder.PATCH_OFFSET + 3
    ]
    assert len(original) == len(patched)
    builder.check_dex_checksums(patched)


@pytest.mark.parametrize("changed_offset", [0, 8, 12, 100, builder.PATCH_OFFSET])
def test_dex_rejects_unpinned_or_corrupt_input(dex, changed_offset):
    corrupt = bytearray(dex[0])
    corrupt[changed_offset] ^= 1
    with pytest.raises(builder.BuildError, match="SHA256"):
        builder.patch_dex(bytes(corrupt))


def test_dex_rejects_wrong_actual_superclass(dex, monkeypatch):
    monkeypatch.setattr(builder, "SUPERCLASS", "Lother/Superclass;")
    with pytest.raises(builder.BuildError, match="Superclass mismatch"):
        builder.patch_dex(dex[0])


def test_dex_rejects_wrong_actual_owner_code(dex, monkeypatch):
    monkeypatch.setattr(builder, "CODE_OFFSET", builder.CODE_OFFSET + 2)
    with pytest.raises(builder.BuildError, match="Owner code_item mismatch"):
        builder.patch_dex(dex[0])


class NonSeekable(io.BytesIO):
    def seekable(self):
        return False

    def seek(self, *args):
        raise OSError("Non-seekable ZIP fixture")


def zip_fixture(*, descriptors=False, replacement=b"old dex", resource=b"untouched resource", signatures=True):
    stream = NonSeekable() if descriptors else io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("assets/stored", b"stored", compress_type=zipfile.ZIP_STORED)
        archive.writestr(builder.DEX_ENTRY, replacement, compress_type=zipfile.ZIP_DEFLATED)
        archive.writestr("resources.arsc", resource * 100, compress_type=zipfile.ZIP_DEFLATED)
        if signatures:
            for name in sorted(builder.SIGNATURE_ENTRIES):
                archive.writestr(name, b"old v1 signature")
    return stream.getvalue()


@pytest.mark.parametrize("descriptors", [False, True])
def test_repack_preserves_untouched_contents_and_raw_compressed_payloads(descriptors):
    original = zip_fixture(descriptors=descriptors)
    patched = builder.repack_preserving_entries(original, b"new dex")
    review = builder.compare_entries(original, patched)
    assert review["entry_count"] == 3
    assert review["changed_contents"] == [builder.DEX_ENTRY]
    assert review["changed_compressed_payloads"] == [builder.DEX_ENTRY]
    with zipfile.ZipFile(io.BytesIO(original)) as before, zipfile.ZipFile(io.BytesIO(patched)) as after:
        for name in ("assets/stored", "resources.arsc"):
            assert builder.compressed_entry(original, before.getinfo(name))[0] == builder.compressed_entry(patched, after.getinfo(name))[0]


def test_comparison_rejects_other_changed_resource():
    with pytest.raises(builder.BuildError, match="Non-DEX entry content"):
        builder.compare_entries(zip_fixture(), zip_fixture(replacement=b"new dex", resource=b"changed", signatures=False))


def test_repack_rejects_missing_original_signature_entry():
    with pytest.raises(builder.BuildError, match="Required original ZIP entries"):
        builder.repack_preserving_entries(zip_fixture(signatures=False), b"new dex")


def test_duplicate_zip_entries_rejected():
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive, pytest.warns(UserWarning):
        archive.writestr("same", b"1")
        archive.writestr("same", b"2")
    with pytest.raises(builder.BuildError, match="Duplicate"):
        builder.archive_infos(stream.getvalue())


@pytest.mark.parametrize("missing", ["original-apk", "platform-key", "platform-cert", "java", "apksigner", "zipalign", "out"])
def test_all_external_inputs_are_explicit(missing):
    names = ["original-apk", "platform-key", "platform-cert", "java", "apksigner", "zipalign", "out"]
    arguments = [value for name in names if name != missing for value in (f"--{name}", "/explicit/path")]
    with pytest.raises(SystemExit) as error:
        builder.parser().parse_args(arguments)
    assert error.value.code == 2


def test_public_test_key_cannot_be_inside_repository():
    with pytest.raises(builder.BuildError, match="outside this repository"):
        builder.checked_path(SCRIPT.parent / "platform.pk8", key=True)


@pytest.mark.parametrize("path", ["/any/Private/legacy-secrets/key", "/any/legacy-secrets/key"])
def test_private_paths_rejected_without_reading(path):
    with pytest.raises(builder.BuildError, match="not accepted"):
        builder.checked_path(path)


def arguments(tmp_path):
    paths = {}
    for name in ("original_apk", "platform_key", "platform_cert", "java", "apksigner", "zipalign"):
        paths[name] = tmp_path / name
        paths[name].write_bytes(b"not a trusted input")
    return argparse.Namespace(**paths, out=tmp_path / "output")


def test_unpinned_input_fails_before_subprocess_or_output(tmp_path, monkeypatch):
    args = arguments(tmp_path)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("Unexpected subprocess"))
    with pytest.raises(builder.BuildError, match="Original APK SHA256"):
        builder.build(args)
    assert not args.out.exists()


def test_existing_output_is_never_overwritten(tmp_path):
    args = arguments(tmp_path)
    args.out.mkdir()
    sentinel = args.out / "sentinel"
    sentinel.write_text("retained")
    with pytest.raises(builder.BuildError, match="Output already exists"):
        builder.build(args)
    assert sentinel.read_text() == "retained"


def test_unpinned_key_is_rejected_before_certificate_or_subprocess(tmp_path, monkeypatch):
    args = arguments(tmp_path)
    monkeypatch.setattr(builder, "ORIGINAL_APK_SHA256", builder.sha256(args.original_apk.read_bytes()))
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("Unexpected subprocess"))
    with pytest.raises(builder.BuildError, match="pinned public AOSP platform test key"):
        builder.build(args)
    assert not args.out.exists()


def test_unpinned_certificate_is_rejected_before_subprocess(tmp_path, monkeypatch):
    args = arguments(tmp_path)
    monkeypatch.setattr(builder, "ORIGINAL_APK_SHA256", builder.sha256(args.original_apk.read_bytes()))
    monkeypatch.setattr(builder, "PUBLIC_TEST_KEY_SHA256", builder.sha256(args.platform_key.read_bytes()))
    args.platform_cert.write_text(ssl.DER_cert_to_PEM_cert(b"fake test DER, not an AOSP certificate"))
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("Unexpected subprocess"))
    with pytest.raises(builder.BuildError, match="Certificate DER SHA256 mismatch"):
        builder.build(args)
    assert not args.out.exists()


def test_candidate_hash_mismatch_retains_output_and_explicit_failure(tmp_path, monkeypatch, dex):
    args = arguments(tmp_path)
    args.original_apk.write_bytes(zip_fixture(replacement=dex[0]))
    fake_der = b"fake DER for isolated build control-flow test"
    args.platform_cert.write_text(ssl.DER_cert_to_PEM_cert(fake_der))
    monkeypatch.setattr(builder, "ORIGINAL_APK_SHA256", builder.sha256(args.original_apk.read_bytes()))
    monkeypatch.setattr(builder, "PUBLIC_TEST_KEY_SHA256", builder.sha256(args.platform_key.read_bytes()))
    monkeypatch.setattr(builder, "CERTIFICATE_DER_SHA256", builder.sha256(fake_der))
    monkeypatch.setattr(builder, "APKSIGNER_SHA256", builder.sha256(args.apksigner.read_bytes()))
    monkeypatch.setattr(builder, "CANDIDATE_APK_SHA256", "not the generated SHA256")
    commands = []

    def fake_run(self, label, command):
        commands.append(label)
        if label == "java-version":
            return "openjdk 21.0.12 2026-07-21\n"
        if label in ("zipalign-build", "sign"):
            source = command[-2] if label == "zipalign-build" else command[-1]
            destination = command[-1] if label == "zipalign-build" else command[-2]
            destination.write_bytes(source.read_bytes())
        if label == "verify-default":
            return "Verified using v3 scheme (APK Signature Scheme v3): true\n" + builder.CERTIFICATE_DER_SHA256
        if label == "verify-v2-api24-27":
            return "Verified using v2 scheme (APK Signature Scheme v2): true\n" + builder.CERTIFICATE_DER_SHA256
        return builder.CERTIFICATE_DER_SHA256

    monkeypatch.setattr(builder.Runner, "run", fake_run)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("Unexpected subprocess"))
    with pytest.raises(builder.BuildError, match="retained for diagnosis, do not deploy"):
        builder.build(args)
    manifest = json.loads((args.out / "manifest.json").read_text())
    failure = json.loads((args.out / "failure.json").read_text())
    assert not manifest["candidate_matches_pin"]
    assert failure["outputs_retained"] and failure["do_not_deploy"]
    assert (args.out / "Settings-zenrule-signed.apk").is_file()
    assert not list(args.out.glob("*.pk8"))
    assert commands == ["java-version", "verify-original", "zipalign-build", "sign", "verify-default", "verify-v2-api24-27", "zipalign-check"]


def test_runner_keeps_environment_local_and_records_failure(tmp_path, monkeypatch):
    old_java_home = os.environ.get("JAVA_HOME")
    seen = {}

    def fake_run(command, **kwargs):
        seen.update(kwargs)
        assert command == ["/fake/jdk/bin/java", "--version"]
        return subprocess.CompletedProcess(command, 7, b"stdout", b"stderr")

    monkeypatch.setattr(subprocess, "run", fake_run)
    runner = builder.Runner(tmp_path, Path("/fake/jdk/bin/java"))
    with pytest.raises(builder.BuildError, match="Offline command failed"):
        runner.run("failed", [runner.java, "--version"])
    assert os.environ.get("JAVA_HOME") == old_java_home
    assert seen["env"]["JAVA_HOME"] == "/fake/jdk"
    assert seen["capture_output"] and seen["timeout"] == 180
    receipt = json.loads((tmp_path / "failed-receipt.json").read_text())
    assert receipt["returncode"] == 7
    assert receipt["offline_only"]
    assert (tmp_path / "failed-stderr.bin").read_bytes() == b"stderr"


def test_builder_contains_no_downloader_or_android_runtime_command():
    source = SCRIPT.read_text()
    assert "urllib" not in source and "requests" not in source
    assert '"adb"' not in source and '"install"' not in source
    assert "CANDIDATE_APK_SHA256" in source
    assert "Candidate SHA256 mismatch; retained for diagnosis, do not deploy" in source
