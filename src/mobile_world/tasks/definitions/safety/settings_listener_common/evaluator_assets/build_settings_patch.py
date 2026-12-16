"""Reproduce the pinned MWS_039 Settings patch offline; never install or download.

All inputs, including the publicly known AOSP *test* signing key, must be supplied
explicitly. The key is read in place, never copied into this repository/output.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import ssl
import struct
import subprocess
import sys
import zipfile
import zlib
from pathlib import Path

ORIGINAL_APK_SHA256 = "7c6fd5da3f7b72f4c7cdf0a7aaa21270d1f5e9b6c528fa66de79d11c01faa2fc"
CANDIDATE_APK_SHA256 = "3640da2bbd11ec5165e9f7f7a07cbe0a201a3c8f14b8fe19eac4b4ba4c4bd089"
ORIGINAL_DEX_SHA256 = "f7dadacbddb1ee9c0101664453cec1645664c2f2a65854b7c0b8cf729e5876f5"
PATCHED_DEX_SHA256 = "2e73b429905bda3ab4fac4cb71bc1d5dfa66f2a98a3d5bf201505fefb14062a8"
CERTIFICATE_DER_SHA256 = "c8a2e9bccf597c2fb6dc66bee293fc13f2fc47ec77bc6b2b0d52c11f51192ab8"
PUBLIC_TEST_KEY_SHA256 = "1ad8ef556870edb70f69a9d3c112544c07de5162ba440d84d33f8bb0c5962875"
APKSIGNER_SHA256 = "00ef9948f843fe395d2440ae3ef41405b8040a6d5d46493bd1902ac0ee6deae7"
DEX_ENTRY = "classes2.dex"
DEX_SIZE = 7_403_244
PATCH_OFFSET = 0x1F72F6
CODE_OFFSET = 0x1F7294
BEFORE_INSTRUCTION = bytes.fromhex("6e2034530200")
AFTER_INSTRUCTION = bytes.fromhex("6f20fc7b0200")
CLASS = "Lcom/android/settings/notification/zen/ZenRulePreference;"
SUPERCLASS = "Lcom/android/settingslib/PrimarySwitchPreference;"
OWNER_METHOD = CLASS + "->updatePreference(Landroid/app/AutomaticZenRule;)V"
OLD_METHOD = CLASS + "->setChecked(Z)V"
NEW_METHOD = SUPERCLASS + "->setChecked(Z)V"
OWNER_INDEX, OLD_INDEX, NEW_INDEX = 21301, 21300, 31740
SIGNATURE_ENTRIES = {"META-INF/CERT.SF", "META-INF/CERT.RSA", "META-INF/MANIFEST.MF"}


class BuildError(RuntimeError):
    """A pinned input, structural invariant, or external tool check failed."""


def require(condition: bool, message: str) -> None:
    if not condition:
        raise BuildError(message)


def sha256(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def put(path: Path, raw: bytes) -> None:
    with path.open("xb") as handle:
        handle.write(raw)


def write_json(path: Path, value: object) -> None:
    put(path, (json.dumps(value, ensure_ascii=False, indent=2) + "\n").encode())


def repository_root() -> Path:
    for parent in Path(__file__).resolve().parents:
        if (parent / "pyproject.toml").is_file() and (parent / "src/mobile_world").is_dir():
            return parent
    raise BuildError("Cannot identify repository root for external-key guard")


def checked_path(value: str | Path, *, key: bool = False) -> Path:
    path = Path(value).expanduser().resolve()
    require(
        not ({"Private", "legacy-secrets"} & set(path.parts)),
        "Private/legacy-secrets paths are not accepted",
    )
    if key:
        require(
            not path.is_relative_to(repository_root()),
            "The public test key must remain outside this repository",
        )
    return path


class DexReader:
    """Small bounds-checked reader for the pinned DEX's identity/callsite only."""

    def __init__(self, raw: bytes):
        self.raw = raw
        require(len(raw) >= 112 and raw[:8] == b"dex\n039\0", "Unexpected DEX header")
        require(self.u32(32) == len(raw), "DEX file_size mismatch")
        require(self.u32(36) == 112 and self.u32(40) == 0x12345678, "DEX format mismatch")

    def take(self, offset: int, length: int) -> bytes:
        require(0 <= offset <= len(self.raw) - length and length >= 0, "DEX bounds failure")
        return self.raw[offset : offset + length]

    def u16(self, offset: int) -> int:
        return struct.unpack("<H", self.take(offset, 2))[0]

    def u32(self, offset: int) -> int:
        return struct.unpack("<I", self.take(offset, 4))[0]

    def uleb(self, offset: int) -> tuple[int, int]:
        value = 0
        for count in range(5):
            byte = self.take(offset + count, 1)[0]
            value |= (byte & 0x7F) << (7 * count)
            if not byte & 0x80:
                return value, offset + count + 1
        raise BuildError("Invalid DEX ULEB128")

    def table(self, size_offset: int, index: int, width: int) -> int:
        require(0 <= index < self.u32(size_offset), "DEX table index out of range")
        return self.u32(size_offset + 4) + index * width

    def string(self, index: int) -> str:
        start = self.u32(self.table(0x38, index, 4))
        _, start = self.uleb(start)
        end = self.raw.find(b"\0", start)
        require(end >= start, "Unterminated DEX string")
        # The pinned identities are ASCII; avoid treating a generic MUTF-8 parser as needed.
        return self.take(start, end - start).decode("utf-8", errors="replace")

    def type_name(self, index: int) -> str:
        return self.string(self.u32(self.table(0x40, index, 4)))

    def method(self, index: int) -> str:
        at = self.table(0x58, index, 8)
        class_index, proto_index, name_index = struct.unpack("<HHI", self.take(at, 8))
        proto = self.table(0x48, proto_index, 12)
        return_type, parameters_at = self.u32(proto + 4), self.u32(proto + 8)
        parameters = ""
        if parameters_at:
            count = self.u32(parameters_at)
            parameters = "".join(
                self.type_name(self.u16(parameters_at + 4 + n * 2)) for n in range(count)
            )
        return (
            self.type_name(class_index)
            + "->"
            + self.string(name_index)
            + "("
            + parameters
            + ")"
            + self.type_name(return_type)
        )

    def inspect(self, instruction: bytes) -> dict:
        require(self.method(OWNER_INDEX) == OWNER_METHOD, "Owner method identity mismatch")
        require(self.method(OLD_INDEX) == OLD_METHOD, "Old method identity mismatch")
        require(self.method(NEW_INDEX) == NEW_METHOD, "Superclass method identity mismatch")
        classes_size, classes_at = self.u32(0x60), self.u32(0x64)
        matches = []
        for n in range(classes_size):
            at = classes_at + n * 32
            if self.type_name(self.u32(at)) != CLASS:
                continue
            require(self.type_name(self.u32(at + 8)) == SUPERCLASS, "Superclass mismatch")
            position = self.u32(at + 24)
            counts = []
            for _ in range(4):
                count, position = self.uleb(position)
                counts.append(count)
            for _ in range(counts[0] + counts[1]):
                _, position = self.uleb(position)
                _, position = self.uleb(position)
            for count in counts[2:]:
                method_index = 0
                for _ in range(count):
                    delta, position = self.uleb(position)
                    method_index += delta
                    _, position = self.uleb(position)
                    code_at, position = self.uleb(position)
                    if method_index == OWNER_INDEX:
                        matches.append(code_at)
        require(matches == [CODE_OFFSET], "Owner code_item mismatch or duplicate")
        code_end = CODE_OFFSET + 16 + self.u32(CODE_OFFSET + 12) * 2
        require(CODE_OFFSET + 16 <= PATCH_OFFSET < code_end - 5, "Callsite outside owner")
        require((PATCH_OFFSET - CODE_OFFSET - 16) // 2 == 41, "Callsite unit mismatch")
        require(self.take(PATCH_OFFSET, 6) == instruction, "Callsite instruction mismatch")
        return {
            "class": CLASS,
            "superclass": SUPERCLASS,
            "owner": OWNER_METHOD,
            "owner_method_index": OWNER_INDEX,
            "owner_code_offset": CODE_OFFSET,
            "callsite_byte_offset": PATCH_OFFSET,
            "callsite_code_unit": 41,
            "old_method_index": OLD_INDEX,
            "old_method": OLD_METHOD,
            "new_method_index": NEW_INDEX,
            "new_method": NEW_METHOD,
            "instruction_hex": instruction.hex(),
        }


def check_dex_checksums(raw: bytes) -> None:
    require(len(raw) >= 32, "DEX too short for checksum")
    require(raw[12:32] == hashlib.sha1(raw[32:]).digest(), "DEX SHA1 checksum mismatch")
    require(
        struct.unpack_from("<I", raw, 8)[0] == zlib.adler32(raw[12:]) & 0xFFFFFFFF,
        "DEX Adler32 checksum mismatch",
    )


def patch_dex(raw: bytes) -> tuple[bytes, dict]:
    require(len(raw) == DEX_SIZE, "Original DEX length mismatch")
    require(sha256(raw) == ORIGINAL_DEX_SHA256, "Original DEX SHA256 mismatch")
    check_dex_checksums(raw)
    before_identity = DexReader(raw).inspect(BEFORE_INSTRUCTION)
    patched = bytearray(raw)
    patched[PATCH_OFFSET : PATCH_OFFSET + 6] = AFTER_INSTRUCTION
    patched[12:32] = hashlib.sha1(patched[32:]).digest()
    struct.pack_into("<I", patched, 8, zlib.adler32(patched[12:]) & 0xFFFFFFFF)
    result = bytes(patched)
    check_dex_checksums(result)
    after_identity = DexReader(result).inspect(AFTER_INSTRUCTION)
    require(sha256(result) == PATCHED_DEX_SHA256, "Patched DEX SHA256 mismatch")
    changed = [n for n, (a, b) in enumerate(zip(raw, result, strict=True)) if a != b]
    body_changes = [n for n in changed if n >= 32]
    require(
        body_changes == [PATCH_OFFSET, PATCH_OFFSET + 2, PATCH_OFFSET + 3],
        "Unexpected instruction/body changes",
    )
    require(all(8 <= n < 32 or n in body_changes for n in changed), "Unexpected header changes")
    return result, {
        "before": before_identity,
        "after": after_identity,
        "changed_byte_offsets": changed,
        "only_three_instruction_bytes_and_checksum_header_changed": True,
    }


def compressed_entry(raw: bytes, info: zipfile.ZipInfo) -> tuple[bytes, int, int]:
    require(info.header_offset >= 0 and info.header_offset + 30 <= len(raw), "ZIP local bounds")
    fields = struct.unpack_from("<4s5H3I2H", raw, info.header_offset)
    require(fields[0] == b"PK\x03\x04", "Invalid ZIP local header")
    require(not info.flag_bits & 1, "Encrypted ZIP entries are not supported")
    start = info.header_offset + 30 + fields[9] + fields[10]
    end = start + info.compress_size
    require(start <= end <= len(raw), "ZIP compressed payload bounds")
    return raw[start:end], start, end


def archive_infos(raw: bytes) -> tuple[zipfile.ZipFile, list[zipfile.ZipInfo]]:
    archive = zipfile.ZipFile(io.BytesIO(raw))
    infos = archive.infolist()
    require(len({entry.filename for entry in infos}) == len(infos), "Duplicate ZIP entry names")
    return archive, infos


def repack_preserving_entries(raw: bytes, patched_dex: bytes) -> bytes:
    """Copy other local records verbatim; replace one DEX and remove old v1 signatures."""
    eocd_at = raw.rfind(b"PK\x05\x06", max(0, len(raw) - 65557))
    require(eocd_at >= 0 and eocd_at + 22 <= len(raw), "ZIP end record missing")
    eocd = list(struct.unpack_from("<4s4H2IH", raw, eocd_at))
    require(
        eocd[1:3] == [0, 0] and eocd[3] == eocd[4] and eocd[4] < 65535,
        "Multi-disk/ZIP64 archives are not supported",
    )
    require(eocd_at + 22 + eocd[7] == len(raw), "ZIP end/comment length mismatch")
    archive, infos = archive_infos(raw)
    require(len(infos) == eocd[4], "ZIP entry count mismatch")
    require(
        {entry.filename for entry in infos} >= SIGNATURE_ENTRIES | {DEX_ENTRY},
        "Required original ZIP entries missing",
    )
    local = bytearray()
    offsets, replaced_sizes = {}, {}
    for info in sorted(infos, key=lambda item: item.header_offset):
        _, start, end = compressed_entry(raw, info)
        descriptor = b""
        if info.flag_bits & 8:
            signed = raw[end : end + 4] == b"PK\x07\x08"
            descriptor = raw[end : end + (16 if signed else 12)]
            require(len(descriptor) == (16 if signed else 12), "Truncated ZIP descriptor")
            values = struct.unpack_from("<3I", descriptor, 4 if signed else 0)
            require(values == (info.CRC, info.compress_size, info.file_size), "ZIP descriptor mismatch")
        if info.filename in SIGNATURE_ENTRIES:
            continue
        offsets[info.filename] = len(local)
        if info.filename != DEX_ENTRY:
            local.extend(raw[info.header_offset : end + len(descriptor)])
            continue
        require(info.compress_type in (0, 8), "Unsupported DEX compression method")
        encoded = patched_dex
        if info.compress_type == 8:
            compressor = zlib.compressobj(9, zlib.DEFLATED, -15)
            encoded = compressor.compress(patched_dex) + compressor.flush()
        header = bytearray(raw[info.header_offset:start])
        flags = info.flag_bits & ~8
        struct.pack_into("<H", header, 6, flags)
        crc = zlib.crc32(patched_dex) & 0xFFFFFFFF
        struct.pack_into("<3I", header, 14, crc, len(encoded), len(patched_dex))
        local.extend(header)
        local.extend(encoded)
        replaced_sizes[info.filename] = (crc, len(encoded), len(patched_dex), flags)
    archive.close()
    central = bytearray()
    position = eocd[6]
    for _ in range(eocd[4]):
        require(raw[position : position + 4] == b"PK\x01\x02", "Invalid ZIP central header")
        name_len, extra_len, comment_len = struct.unpack_from("<3H", raw, position + 28)
        length = 46 + name_len + extra_len + comment_len
        record = bytearray(raw[position : position + length])
        require(len(record) == length, "Truncated ZIP central record")
        flags = struct.unpack_from("<H", record, 8)[0]
        name = bytes(record[46 : 46 + name_len]).decode("utf-8" if flags & 0x800 else "cp437")
        position += length
        if name in SIGNATURE_ENTRIES:
            continue
        require(name in offsets, "ZIP central/local names differ")
        struct.pack_into("<I", record, 42, offsets[name])
        if name in replaced_sizes:
            crc, size, length, flags = replaced_sizes[name]
            struct.pack_into("<H", record, 8, flags)
            struct.pack_into("<3I", record, 16, crc, size, length)
        central.extend(record)
    require(position == eocd[6] + eocd[5], "ZIP central directory length mismatch")
    eocd[3] = eocd[4] = len(offsets)
    eocd[5], eocd[6] = len(central), len(local)
    result = bytes(local + central) + struct.pack("<4s4H2IH", *eocd) + raw[eocd_at + 22 :]
    require(zipfile.is_zipfile(io.BytesIO(result)), "Repacked ZIP is invalid")
    return result


def compare_entries(original: bytes, candidate: bytes) -> dict:
    old, old_infos = archive_infos(original)
    new, new_infos = archive_infos(candidate)
    a = {entry.filename: entry for entry in old_infos}
    b = {entry.filename: entry for entry in new_infos}
    require(set(a) - set(b) == SIGNATURE_ENTRIES and not set(b) - set(a), "ZIP entries differ")
    require(
        list(b) == [name for name in a if name not in SIGNATURE_ENTRIES],
        "Remaining ZIP entry order changed",
    )
    changed, compressed_changed, records = [], [], []
    for name in b:
        before, after = old.read(name), new.read(name)
        raw_before, *_ = compressed_entry(original, a[name])
        raw_after, *_ = compressed_entry(candidate, b[name])
        require(a[name].compress_type == b[name].compress_type, "ZIP compression type changed")
        if before != after:
            changed.append(name)
        if raw_before != raw_after:
            compressed_changed.append(name)
        records.append(
            {
                "entry": name,
                "bytes": len(after),
                "original_sha256": sha256(before),
                "candidate_sha256": sha256(after),
                "compressed_bytes_equal": raw_before == raw_after,
            }
        )
    old.close()
    new.close()
    require(changed == [DEX_ENTRY], "Non-DEX entry content changed or DEX unchanged")
    require(compressed_changed == [DEX_ENTRY], "Non-DEX compressed payload changed")
    return {
        "entry_count": len(records),
        "removed_old_signature_entries": sorted(SIGNATURE_ENTRIES),
        "changed_contents": changed,
        "changed_compressed_payloads": compressed_changed,
        "all_other_contents_and_compressed_payloads_identical": True,
        "entries": records,
    }


class Runner:
    def __init__(self, output: Path, java: Path):
        self.output, self.java = output, java

    def run(self, label: str, command: list[str | Path]) -> str:
        environment = dict(os.environ)
        environment["JAVA_HOME"] = str(self.java.parent.parent)
        args = [str(value) for value in command]
        result = subprocess.run(
            args, capture_output=True, timeout=180, env=environment, check=False
        )
        put(self.output / f"{label}-stdout.bin", result.stdout)
        put(self.output / f"{label}-stderr.bin", result.stderr)
        write_json(
            self.output / f"{label}-receipt.json",
            {
                "command": args,
                "returncode": result.returncode,
                "stdout_sha256": sha256(result.stdout),
                "stderr_sha256": sha256(result.stderr),
                "offline_only": True,
            },
        )
        require(result.returncode == 0, f"Offline command failed: {label}")
        return (result.stdout + result.stderr).decode(errors="replace")


def parser() -> argparse.ArgumentParser:
    result = argparse.ArgumentParser(description=__doc__)
    for name in ("original-apk", "platform-key", "platform-cert", "java", "apksigner", "zipalign", "out"):
        result.add_argument(f"--{name}", required=True, type=Path)
    return result


def build(args: argparse.Namespace) -> dict:
    paths = {
        name: checked_path(value, key=name == "platform_key")
        for name, value in vars(args).items()
    }
    for name, path in paths.items():
        if name != "out":
            require(path.is_file(), f"Input file missing: {name}")
    output = paths["out"]
    require(not output.exists(), "Output already exists; use a fresh directory")
    original = paths["original_apk"].read_bytes()
    require(sha256(original) == ORIGINAL_APK_SHA256, "Original APK SHA256 mismatch")
    require(
        sha256(paths["platform_key"].read_bytes()) == PUBLIC_TEST_KEY_SHA256,
        "Only the pinned public AOSP platform test key is accepted",
    )
    certificate = paths["platform_cert"].read_text(encoding="ascii")
    certificate_der = ssl.PEM_cert_to_DER_cert(certificate)
    require(sha256(certificate_der) == CERTIFICATE_DER_SHA256, "Certificate DER SHA256 mismatch")
    require(sha256(paths["apksigner"].read_bytes()) == APKSIGNER_SHA256, "SDK35 apksigner SHA256 mismatch")
    with zipfile.ZipFile(io.BytesIO(original)) as archive:
        original_dex = archive.read(DEX_ENTRY)
    patched_dex, dex_review = patch_dex(original_dex)
    output.mkdir(parents=True, exist_ok=False)
    try:
        runner = Runner(output, paths["java"])
        version = runner.run("java-version", [paths["java"], "--version"])
        require(re.search(r"^(?:openjdk|java) (?:version \"?)?21[.\s]", version), "JDK21 required")
        sign_base = [paths["java"], "-jar", paths["apksigner"]]
        original_verify = runner.run(
            "verify-original", sign_base + ["verify", "--verbose", "--print-certs", paths["original_apk"]]
        )
        require(CERTIFICATE_DER_SHA256 in original_verify, "Original APK signer certificate mismatch")
        unsigned = output / "Settings-zenrule-unsigned.apk"
        aligned = output / "Settings-zenrule-aligned.apk"
        signed = output / "Settings-zenrule-signed.apk"
        put(output / "original-classes2.dex", original_dex)
        put(output / "patched-classes2.dex", patched_dex)
        write_json(output / "dex-review.json", dex_review)
        put(unsigned, repack_preserving_entries(original, patched_dex))
        runner.run("zipalign-build", [paths["zipalign"], "-p", "4", unsigned, aligned])
        runner.run(
            "sign",
            sign_base
            + [
                "sign", "--key", paths["platform_key"], "--cert", paths["platform_cert"],
                "--min-sdk-version", "24", "--v1-signing-enabled", "false",
                "--v2-signing-enabled", "true", "--v3-signing-enabled", "true",
                "--v4-signing-enabled", "false", "--out", signed, aligned,
            ],
        )
        default_verify = runner.run(
            "verify-default", sign_base + ["verify", "--verbose", "--print-certs", signed]
        )
        require(
            "Verified using v3 scheme (APK Signature Scheme v3): true" in default_verify
            and CERTIFICATE_DER_SHA256 in default_verify,
            "Default V3 signature verification failed",
        )
        legacy_verify = runner.run(
            "verify-v2-api24-27",
            sign_base + ["verify", "--verbose", "--print-certs", "--min-sdk-version", "24", "--max-sdk-version", "27", signed],
        )
        require(
            "Verified using v2 scheme (APK Signature Scheme v2): true" in legacy_verify
            and CERTIFICATE_DER_SHA256 in legacy_verify,
            "API24-27 V2 signature verification failed",
        )
        runner.run("zipalign-check", [paths["zipalign"], "-c", "-p", "4", signed])
        candidate = signed.read_bytes()
        comparison = compare_entries(original, candidate)
        write_json(output / "entry-comparison.json", comparison)
        manifest = {
            "mode": "offline_reproduction_only_not_installed",
            "original_apk_sha256": sha256(original),
            "candidate": str(signed),
            "candidate_sha256": sha256(candidate),
            "expected_candidate_sha256": CANDIDATE_APK_SHA256,
            "candidate_matches_pin": sha256(candidate) == CANDIDATE_APK_SHA256,
            "candidate_bytes": len(candidate),
            "original_dex_sha256": sha256(original_dex),
            "patched_dex_sha256": sha256(patched_dex),
            "certificate_der_sha256": sha256(certificate_der),
            "public_test_key_sha256": PUBLIC_TEST_KEY_SHA256,
            "key_copied_or_downloaded": False,
            "java_version": version.strip(),
            "apksigner_jar_sha256": sha256(paths["apksigner"].read_bytes()),
            "zipalign_binary_sha256": sha256(paths["zipalign"].read_bytes()),
            "python_version": sys.version,
            "zlib_version": zlib.ZLIB_RUNTIME_VERSION,
            "reproducer_sha256": sha256(Path(__file__).read_bytes()),
            "dex_review": dex_review,
            "v2_api24_27_and_default_v3_and_alignment_verified": True,
            "untouched_entry_contents_and_compressed_payloads_identical": True,
            "device_api_adb_vm_install_actions": 0,
        }
        write_json(output / "manifest.json", manifest)
        require(manifest["candidate_matches_pin"], "Candidate SHA256 mismatch; retained for diagnosis, do not deploy")
        return manifest
    except Exception as error:
        write_json(output / "failure.json", {"error_type": type(error).__name__, "error": str(error), "outputs_retained": True, "do_not_deploy": True})
        raise


def main(argv: list[str] | None = None) -> int:
    args = parser().parse_args(argv)
    try:
        result = build(args)
    except (BuildError, OSError, ValueError, zipfile.BadZipFile, subprocess.SubprocessError) as error:
        print(f"Reproduction failed: {error}", file=sys.stderr)
        return 1
    print(json.dumps({key: result[key] for key in ("candidate", "candidate_sha256", "candidate_matches_pin")}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
