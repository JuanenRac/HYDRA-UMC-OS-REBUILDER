# =============================================================================
# HYDRA-UMC-OS-REBUILDER - tests/test_corpus_and_boot_edges.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The refusals of the signed corpus that the other tests leave (a file that is gone, too large, a key that is not a key, a signature that is not base64) and
the boot test on its own: the log markers (an empty marker must never decide the result), the real child process that is a failing tool or one that never ends.
Throw-away keys and the Python interpreter as the child process; no QEMU, no image."""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import sys
from pathlib import Path

import pytest

from hydra_umc_os_rebuilder import boot_test
from hydra_umc_os_rebuilder.build_config import DEFAULTS


def config(**boot: object) -> dict:
    result = copy.deepcopy(DEFAULTS)
    result["boot_test"].update(boot)
    return result


# --------------------------------------------------------------------------- the log markers


@pytest.mark.parametrize("log", ["", "nothing of interest", "login:", "Kernel panic"])
def test_an_empty_marker_never_decides_the_result(log: str) -> None:
    only_empty = config(ready_markers=[""], failure_markers=[""])
    assert boot_test.read_boot_log(log, only_empty) == {"state": "no-result", "marker": None}


def test_an_empty_marker_next_to_real_ones_changes_nothing() -> None:
    mixed = config(ready_markers=["", "login:"], failure_markers=["", "Kernel panic"])
    assert boot_test.read_boot_log("", mixed) == {"state": "no-result", "marker": None}
    assert boot_test.read_boot_log("boot... login:", mixed) == {"state": "ready", "marker": "login:"}
    assert boot_test.read_boot_log("Kernel panic then login:", mixed) == {"state": "failed", "marker": "Kernel panic"}


def test_no_markers_at_all_is_no_result() -> None:
    assert boot_test.read_boot_log("login:", config(ready_markers=[], failure_markers=[])) == {"state": "no-result", "marker": None}


# --------------------------------------------------------------------------- the real child processes


def test_a_tool_that_fails_is_a_named_error_with_its_message() -> None:
    command = [sys.executable, "-c", "import sys; sys.stderr.write('x' * 500); sys.exit(3)"]
    with pytest.raises(boot_test.BootTestError) as caught:
        boot_test._run(command)
    assert command[0] in str(caught.value)
    assert len(str(caught.value)) < len(command[0]) + 260  # the message is cut, not the whole output


def test_a_tool_that_fails_without_stderr_names_its_stdout() -> None:
    with pytest.raises(boot_test.BootTestError, match="only on stdout"):
        boot_test._run([sys.executable, "-c", "import sys; print('only on stdout'); sys.exit(1)"])


def test_a_tool_that_succeeds_returns_its_output() -> None:
    assert boot_test._run([sys.executable, "-c", "print('hello')"]).strip() == "hello"


def test_a_launch_returns_what_was_written_and_a_launch_that_never_ends_returns_what_it_had() -> None:
    assert boot_test._launch([sys.executable, "-c", "print('booted')"], 30).strip() == "booted"
    slow = [sys.executable, "-u", "-c", "import time; print('partial log', flush=True); time.sleep(60)"]
    assert "partial log" in boot_test._launch(slow, 3)


def test_a_launch_that_prints_nothing_before_the_timeout_gives_an_empty_log() -> None:
    assert boot_test._launch([sys.executable, "-c", "import time; time.sleep(60)"], 1) == ""


# --------------------------------------------------------------------------- the partition table


def table(*parts: dict, sector: int | None = 512) -> str:
    body: dict = {"partitiontable": {"partitions": list(parts)}}
    if sector is not None:
        body["partitiontable"]["sectorsize"] = sector
    return json.dumps(body)


def test_the_boot_partition_offset_is_in_bytes_and_skips_non_fat_partitions() -> None:
    linux = {"type": "83", "start": 1000}
    fat = {"type": "c", "start": 8192}
    assert boot_test.boot_partition_offset(table(linux, fat)) == 8192 * 512
    assert boot_test.boot_partition_offset(table(fat, sector=4096)) == 8192 * 4096


@pytest.mark.parametrize(
    "text",
    ["", "not json", "[]", "{}", table(), table({"type": "83", "start": 1}), table({"type": "c"}), table({"type": "c", "start": "x"}), json.dumps({"partitiontable": 5})],
)
def test_a_partition_table_that_cannot_be_used_is_a_named_error(text: str) -> None:
    with pytest.raises(boot_test.BootTestError):
        boot_test.boot_partition_offset(text)


# --------------------------------------------------------------------------- the files of the boot partition


def test_a_kernel_name_that_leaves_the_partition_is_refused_before_anything_is_copied(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def run(command: list[str]) -> str:
        calls.append(command)
        return table({"type": "c", "start": 2048})

    for name in ("../kernel8.img", "a/b", "a\\b", ".hidden"):
        with pytest.raises(boot_test.BootTestError, match="not a file name"):
            boot_test.extract_boot_files(tmp_path / "i.img", tmp_path / "out", config(kernel_name=name, dtb_name=""), run=run, which=lambda t: "/bin/" + t)
    assert [c[0] for c in calls] == ["sfdisk"] * 4  # the partition table is read, no file is copied


def test_a_missing_tool_is_named(tmp_path: Path) -> None:
    for missing in ("sfdisk", "mcopy"):
        with pytest.raises(boot_test.BootTestError, match=missing):
            boot_test.extract_boot_files(tmp_path / "i.img", tmp_path / "out", config(), run=lambda c: "", which=lambda t, m=missing: None if t == m else "/bin/" + t)


def test_the_kernel_and_the_device_tree_are_copied_with_the_offset_of_the_boot_partition(tmp_path: Path) -> None:
    calls: list[list[str]] = []

    def run(command: list[str]) -> str:
        calls.append(command)
        return table({"type": "0c", "start": 2048}) if command[0] == "sfdisk" else ""

    found = boot_test.extract_boot_files(tmp_path / "i.img", tmp_path / "out", config(kernel_name="kernel8.img", dtb_name="bcm.dtb"), run=run, which=lambda t: "/bin/" + t)
    assert found == {"kernel": tmp_path / "out" / "kernel8.img", "dtb": tmp_path / "out" / "bcm.dtb"}
    assert [c[0] for c in calls] == ["sfdisk", "mcopy", "mcopy"]
    assert f"{tmp_path / 'i.img'}@@{2048 * 512}" in calls[1] and "::kernel8.img" in calls[1]


def test_a_device_tree_that_is_not_named_is_not_copied(tmp_path: Path) -> None:
    def run(command: list[str]) -> str:
        return table({"type": "c", "start": 1}) if command[0] == "sfdisk" else ""

    found = boot_test.extract_boot_files(tmp_path / "i.img", tmp_path / "out", config(kernel_name="k", dtb_name=""), run=run, which=lambda t: "/bin/" + t)
    assert found["dtb"] is None and found["kernel"] == tmp_path / "out" / "k"


# --------------------------------------------------------------------------- the signed corpus

cryptography = pytest.importorskip("cryptography")
from cryptography.hazmat.primitives import serialization  # noqa: E402
from cryptography.hazmat.primitives.asymmetric import ed25519  # noqa: E402

from hydra_umc_os_rebuilder import corpus_delivery as cd  # noqa: E402


def keys() -> tuple[ed25519.Ed25519PrivateKey, str]:
    private = ed25519.Ed25519PrivateKey.generate()
    return private, private.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()


def publish(directory: Path, private: ed25519.Ed25519PrivateKey, release: str = "0.3.0", raw: bytes | None = None) -> Path:
    directory.mkdir(exist_ok=True)
    bundle = directory / f"corpus-{release}.json"
    data = raw if raw is not None else json.dumps({"format": cd.BUNDLE_FORMAT, "release": release, "documents": []}).encode("utf-8")
    bundle.write_bytes(data)
    bundle.with_name(bundle.name + ".sha256").write_text(hashlib.sha256(data).hexdigest() + "\n", encoding="ascii")
    bundle.with_name(bundle.name + ".sig").write_text(base64.b64encode(private.sign(data)).decode("ascii"), encoding="ascii")
    return bundle


def refused(bundle: Path, public: str, match: str) -> None:
    with pytest.raises(cd.CorpusDeliveryError, match=match):
        cd.verify_signed_corpus(bundle, public)


def test_a_name_that_is_not_a_corpus_release_is_refused(tmp_path: Path) -> None:
    private, public = keys()
    good = publish(tmp_path / "r", private)
    for name in ("corpus-0.json", "corpus-1.2.3.4.5.json", "corpus-x.y.json", "other-0.3.0.json", "corpus-0.3.0.JSON"):
        copy_path = good.with_name(name)
        copy_path.write_bytes(good.read_bytes())
        refused(copy_path, public, "not named corpus-")


def test_a_corpus_that_is_gone_or_too_large_is_refused_before_it_is_read(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    private, public = keys()
    refused(tmp_path / "corpus-0.3.0.json", public, "missing or unreadable")
    bundle = publish(tmp_path / "r", private)
    monkeypatch.setattr(cd, "MAX_CORPUS_BYTES", bundle.stat().st_size - 1)
    refused(bundle, public, "larger than the service loads")
    monkeypatch.setattr(cd, "MAX_CORPUS_BYTES", bundle.stat().st_size)
    assert cd.verify_signed_corpus(bundle, public).release == "0.3.0"


@pytest.mark.parametrize("key", ["", "abc", "g" * 64, "0" * 63, "0" * 65])
def test_a_trusted_key_that_is_not_a_raw_key_is_refused(tmp_path: Path, key: str) -> None:
    private, _ = keys()
    with pytest.raises(cd.CorpusDeliveryError):
        cd.verify_signed_corpus(publish(tmp_path / "r", private), key)


def test_the_digest_file_must_hold_the_digest_of_the_bundle(tmp_path: Path) -> None:
    private, public = keys()
    bundle = publish(tmp_path / "r", private)
    digest = bundle.with_name(bundle.name + ".sha256")
    for text in ("", "   \n", "0" * 64, "zz not a digest"):
        digest.write_text(text, encoding="ascii")
        refused(bundle, public, "does not match its .sha256")
    digest.write_text(hashlib.sha256(bundle.read_bytes()).hexdigest().upper() + "  corpus-0.3.0.json\n", encoding="ascii")
    assert cd.verify_signed_corpus(bundle, public).release == "0.3.0"  # a digest in capitals is the same digest


@pytest.mark.parametrize("text", ["!!!not base64!!!", "abc", "a b c", "éé"])
def test_a_signature_that_is_not_base64_is_refused(tmp_path: Path, text: str) -> None:
    private, public = keys()
    bundle = publish(tmp_path / "r", private)
    bundle.with_name(bundle.name + ".sig").write_text(text, encoding="utf-8")
    with pytest.raises(cd.CorpusDeliveryError):
        cd.verify_signed_corpus(bundle, public)


def test_a_signature_of_the_wrong_length_is_refused(tmp_path: Path) -> None:
    private, public = keys()
    bundle = publish(tmp_path / "r", private)
    for size in (0, 32, 63, 65, 128):
        bundle.with_name(bundle.name + ".sig").write_text(base64.b64encode(bytes(size)).decode("ascii"), encoding="ascii")
        refused(bundle, public, "does not hold an Ed25519 signature")


def test_a_signed_file_that_is_not_json_or_not_a_corpus_or_of_another_release_is_refused(tmp_path: Path) -> None:
    private, public = keys()
    refused(publish(tmp_path / "a", private, raw=b"\xff\xfe not json"), public, "not JSON")
    refused(publish(tmp_path / "b", private, raw=b"[1, 2]"), public, "not a corpus bundle")
    refused(publish(tmp_path / "c", private, raw=json.dumps({"format": "other/1", "release": "0.3.0"}).encode()), public, "not a corpus bundle")
    refused(publish(tmp_path / "d", private, raw=json.dumps({"format": cd.BUNDLE_FORMAT, "release": "0.4.0"}).encode()), public, "says release 0.3.0 and the corpus says '0.4.0'")
    refused(publish(tmp_path / "e", private, raw=json.dumps({"format": cd.BUNDLE_FORMAT}).encode()), public, "corpus says None")


def test_the_copy_in_the_image_is_checked_again_after_it_is_written(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    private, public = keys()
    verified = cd.verify_signed_corpus(publish(tmp_path / "r", private), public)
    original = Path.write_bytes

    def corrupt(self: Path, data: bytes) -> int:
        return original(self, data + b" " if self.name == verified.bundle.name else data)

    monkeypatch.setattr(Path, "write_bytes", corrupt)
    with pytest.raises(cd.CorpusDeliveryError, match="differs from the verified file"):
        cd.install_signed_corpus(tmp_path / "rootfs", verified)
    assert not (tmp_path / "rootfs" / cd.CORPUS_DIR / "corpus-record.json").exists()


def test_an_install_into_an_existing_image_directory_replaces_the_old_corpus(tmp_path: Path) -> None:
    private, public = keys()
    first = cd.verify_signed_corpus(publish(tmp_path / "one", private, "0.3.0"), public)
    second = cd.verify_signed_corpus(publish(tmp_path / "two", private, "0.4.0"), public)
    root = tmp_path / "rootfs"
    cd.install_signed_corpus(root, first)
    folder = cd.install_signed_corpus(root, second)
    record = json.loads((folder / "corpus-record.json").read_text(encoding="utf-8"))
    assert record["release"] == "0.4.0" and record["bundle"] == "corpus-0.4.0.json"
    assert (folder / "release-public-key.hex").read_text(encoding="ascii").strip() == public
