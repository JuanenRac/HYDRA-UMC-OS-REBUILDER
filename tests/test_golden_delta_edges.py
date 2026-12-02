# =============================================================================
# HYDRA-UMC-OS-REBUILDER - tests/test_golden_delta_edges.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""A delta that is signed and still wrong: every record that points outside the base or its data, a block of a length it cannot have, a payload that was
swapped, and the refusals of `create`. The record is forged with a throw-away key made by each test, so the signature always holds and only the content is at fault."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import pytest

pytest.importorskip("cryptography")

from hydra_umc_os_rebuilder import golden_delta, profile_signing  # noqa: E402
from hydra_umc_os_rebuilder.golden_delta import DeltaError  # noqa: E402
from hydra_umc_os_rebuilder.profile_signing import _ed25519, _read_private_key  # noqa: E402

BLOCK = 512


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


class Forge:
    """Builds `delta.json`, `delta.bin` and the signature of a delta whose content the test chooses."""

    def __init__(self, tmp_path: Path) -> None:
        self.private, self.public_file = tmp_path / "k", tmp_path / "k.pub"
        self.public = profile_signing.generate_keypair(self.private, self.public_file)
        self.base_bytes = bytes(range(256)) * 6  # 1536 bytes: three blocks of 512
        self.base = tmp_path / "base.img"
        self.base.write_bytes(self.base_bytes)
        self.store = tmp_path / "delta"
        self.out = tmp_path / "out.img"

    def write(self, blocks: list[list[Any]], literal: bytes = b"", *, target: Any = None, **changes: Any) -> Path:
        self.store.mkdir(exist_ok=True)
        (self.store / "delta.bin").write_bytes(literal)
        data: dict[str, Any] = {
            "format": golden_delta.FORMAT,
            "block_size": BLOCK,
            "base": {"size": len(self.base_bytes), "sha256": sha(self.base_bytes)},
            "target": target if isinstance(target, dict) else {"size": len(target or b""), "sha256": sha(target or b"")},
            "data": {"size": len(literal), "sha256": sha(literal)},
            "blocks": blocks,
        }
        data.update(changes)
        return self.sign(json.dumps(data, sort_keys=True).encode("utf-8"))

    def sign(self, raw: bytes) -> Path:
        self.store.mkdir(exist_ok=True)
        record = self.store / "delta.json"
        record.write_bytes(raw)
        ed25519, _ = _ed25519()
        key = ed25519.Ed25519PrivateKey.from_private_bytes(_read_private_key(str(self.private)))
        (self.store / "delta.json.sig").write_text(key.sign(golden_delta._message(record)).hex() + "\n", encoding="utf-8")
        return record

    def apply(self) -> dict[str, Any]:
        return golden_delta.apply(self.base, self.store, self.public, self.out)

    def refused(self, match: str) -> None:
        with pytest.raises(DeltaError, match=match):
            self.apply()
        assert not self.out.exists()
        assert not self.out.with_name(self.out.name + ".partial").exists()


@pytest.fixture()
def forge(tmp_path: Path) -> Forge:
    return Forge(tmp_path)


def test_a_forged_record_that_is_correct_applies(forge: Forge) -> None:
    target = forge.base_bytes[:BLOCK] + b"tail"
    forge.write([["c", 0, BLOCK], ["l", 0, 4]], b"tail", target=target)
    assert forge.apply()["size"] == len(target)
    assert forge.out.read_bytes() == target


def test_the_store_must_hold_the_record_and_its_signature(forge: Forge) -> None:
    forge.store.mkdir()
    forge.refused("does not hold")
    forge.write([])
    (forge.store / "delta.json.sig").unlink()
    forge.refused("does not hold")


def test_a_signature_that_is_not_hexadecimal_is_a_refusal_not_a_crash(forge: Forge) -> None:
    forge.write([])
    (forge.store / "delta.json.sig").write_text("not hex at all", encoding="utf-8")
    forge.refused("signature")


def test_a_signed_record_that_is_not_json_or_not_this_format_is_refused(forge: Forge) -> None:
    forge.sign(b"{ not json")
    forge.refused("cannot read")
    forge.sign(b"\xff\xfe\x00")
    forge.refused("cannot read")
    forge.sign(b"[1, 2, 3]")
    forge.refused("is not a")
    forge.sign(json.dumps({"format": "something-else/9"}).encode("utf-8"))
    forge.refused("is not a")


def test_a_base_that_is_missing_or_not_a_file_is_refused(forge: Forge, tmp_path: Path) -> None:
    forge.write([])
    forge.base.unlink()
    forge.refused("not a file")
    forge.base.mkdir()
    forge.refused("not a file")


def test_a_payload_that_was_swapped_or_cut_is_refused(forge: Forge) -> None:
    forge.write([["l", 0, 4]], b"tail", target=b"tail")
    (forge.store / "delta.bin").write_bytes(b"evil")
    forge.refused("delta.bin")
    (forge.store / "delta.bin").write_bytes(b"ta")
    forge.refused("delta.bin")
    (forge.store / "delta.bin").unlink()
    forge.refused("delta.bin")


@pytest.mark.parametrize("block", [0, 1, 511, 16 * 1024 * 1024 + 1])
def test_a_block_size_outside_the_range_is_refused(forge: Forge, block: int) -> None:
    forge.write([], block_size=block)
    forge.refused("block size")


@pytest.mark.parametrize("length", [0, -5, BLOCK + 1])
def test_a_block_with_an_impossible_length_is_refused(forge: Forge, length: int) -> None:
    forge.write([["l", 0, length]], b"x" * 600, target=b"x" * 600)
    forge.refused("length outside")


@pytest.mark.parametrize("where", [-1, 3, 99])
def test_a_copy_that_points_outside_the_base_is_refused(forge: Forge, where: int) -> None:
    forge.write([["c", where, BLOCK]], target=b"")
    forge.refused("outside the base")


@pytest.mark.parametrize("where, length", [(-1, 4), (2, 4), (4, 1)])
def test_a_literal_that_points_outside_its_data_is_refused(forge: Forge, where: int, length: int) -> None:
    forge.write([["l", where, length]], b"abcd", target=b"abcd")
    forge.refused("outside its data")


def test_an_unknown_kind_of_block_is_named(forge: Forge) -> None:
    forge.write([["z", 0, 4]], b"abcd", target=b"abcd")
    forge.refused("unknown block kind 'z'")


def test_copies_that_do_not_add_up_to_the_announced_target_are_refused(forge: Forge) -> None:
    forge.write([["c", 2, BLOCK], ["c", 2, BLOCK]], target=b"")
    forge.refused("target hash")


def test_a_short_read_is_reported_when_the_base_ends_inside_the_block(forge: Forge, tmp_path: Path) -> None:
    # a base whose last block is partial: a copy of the full block length reads fewer bytes than the record says
    forge.base_bytes = forge.base_bytes + b"\x01" * 100
    forge.base.write_bytes(forge.base_bytes)
    forge.write([["c", 3, BLOCK]], target=b"")
    forge.refused("shorter than the record says")


def test_a_rebuilt_image_that_is_not_the_announced_target_is_refused_and_leaves_the_old_output(forge: Forge) -> None:
    forge.out.write_bytes(b"previous image")
    forge.write([["l", 0, 4]], b"abcd", target=b"abce")
    with pytest.raises(DeltaError, match="target hash"):
        forge.apply()
    assert forge.out.read_bytes() == b"previous image"
    assert not forge.out.with_name(forge.out.name + ".partial").exists()
    # the right hash with the wrong size is refused too
    forge.write([["l", 0, 4]], b"abcd", target={"size": 5, "sha256": sha(b"abcd")})
    with pytest.raises(DeltaError, match="target hash"):
        forge.apply()


def test_create_refuses_what_is_not_an_image_and_a_block_size_out_of_range(tmp_path: Path) -> None:
    keys = profile_signing.generate_keypair(tmp_path / "k", tmp_path / "k.pub")
    assert keys
    image = tmp_path / "a.img"
    image.write_bytes(b"x" * 1024)
    store = tmp_path / "delta"
    with pytest.raises(DeltaError, match="base image"):
        golden_delta.create(tmp_path / "missing.img", image, store, str(tmp_path / "k"))
    with pytest.raises(DeltaError, match="target image"):
        golden_delta.create(image, tmp_path, store, str(tmp_path / "k"))
    for size in (0, 511, 16 * 1024 * 1024 + 1):
        with pytest.raises(DeltaError, match="block size"):
            golden_delta.create(image, image, store, str(tmp_path / "k"), block_size=size)
    assert not store.exists()


def test_a_bad_private_key_stops_create_before_anything_is_written(tmp_path: Path) -> None:
    image = tmp_path / "a.img"
    image.write_bytes(b"x" * 1024)
    store = tmp_path / "delta"
    with pytest.raises(profile_signing.ProfileSigningError):
        golden_delta.create(image, image, store, str(tmp_path / "no-such-key"))
    assert not store.exists()


def test_the_same_image_gives_a_delta_that_copies_everything_and_carries_no_data(tmp_path: Path) -> None:
    keys = profile_signing.generate_keypair(tmp_path / "k", tmp_path / "k.pub")
    image = tmp_path / "a.img"
    image.write_bytes(bytes(range(256)) * 10)
    store = tmp_path / "delta"
    golden_delta.create(image, image, store, str(tmp_path / "k"), block_size=BLOCK)
    assert (store / "delta.bin").stat().st_size == 0
    record = json.loads((store / "delta.json").read_text(encoding="utf-8"))
    assert [op[0] for op in record["blocks"]] == ["c"] * len(record["blocks"])
    out = tmp_path / "out.img"
    golden_delta.apply(image, store, keys, out)
    assert out.read_bytes() == image.read_bytes()
