# =============================================================================
# HYDRA-UMC-OS-REBUILDER - tests/test_damaged_inputs_edges.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""Files that exist and hold valid JSON of the wrong shape: an entry of the artifact cache, a release manifest, an image that is gone. A damaged file is a
refusal or a cache miss, never a traceback. No network, no tools: everything is made in a temporary folder."""
from __future__ import annotations

import time
from pathlib import Path

import pytest

from hydra_umc_os_rebuilder import artifact_cache, build_config, release_channel

COMMIT = "c" * 40


def source_folder(tmp_path: Path, text: str = "one") -> Path:
    source = tmp_path / "src"
    source.mkdir(exist_ok=True)
    (source / "f.txt").write_text(text, encoding="utf-8")
    return source


# --------------------------------------------------------------------------- the artifact cache


@pytest.mark.parametrize("damage", ["[]", "5", '"text"', "null", "{not json", "", '{"tree_sha256": 5}', "{}"])
def test_a_damaged_entry_file_is_a_miss_and_the_entry_is_removed(tmp_path: Path, damage: str) -> None:
    cache = artifact_cache.ArtifactCache(tmp_path / "cache", max_gb=1)
    cache.store("P", COMMIT, source_folder(tmp_path))
    (tmp_path / "cache" / "P" / COMMIT / "entry.json").write_text(damage, encoding="utf-8")
    assert cache.lookup("P", COMMIT) is None
    assert not (tmp_path / "cache" / "P" / COMMIT).exists()


def test_the_listing_skips_entries_that_are_not_objects_or_name_no_project(tmp_path: Path) -> None:
    cache = artifact_cache.ArtifactCache(tmp_path / "cache", max_gb=1)
    cache.store("P", COMMIT, source_folder(tmp_path))
    for name, body in (("A", "[]"), ("B", '{"project": "B"}'), ("C", '{"project": 5, "commit": "x"}'), ("D", "not json")):
        entry = tmp_path / "cache" / name / ("d" * 40)
        entry.mkdir(parents=True)
        (entry / "entry.json").write_text(body, encoding="utf-8")
    assert [e["project"] for e in cache.entries()] == ["P"]
    assert cache.status()["entries"] == 1
    assert cache.prune() == []  # nothing damaged stops the pruning


def test_pruning_with_a_damaged_neighbour_still_removes_the_oldest_entry(tmp_path: Path) -> None:
    cache = artifact_cache.ArtifactCache(tmp_path / "cache", max_gb=0)
    cache.store("P", "1" * 40, source_folder(tmp_path))
    junk = tmp_path / "cache" / "J" / ("2" * 40)
    junk.mkdir(parents=True)
    (junk / "entry.json").write_text("[]", encoding="utf-8")
    time.sleep(0.01)
    cache.store("P", "3" * 40, source_folder(tmp_path, "two"))
    assert [e["commit"] for e in cache.entries()] == ["3" * 40]


def test_the_cache_refuses_names_and_commits_that_could_leave_it(tmp_path: Path) -> None:
    cache = artifact_cache.ArtifactCache(tmp_path / "cache")
    for project in ("", ".hidden", "a/b", "a\\b", "..", "a b"):
        with pytest.raises(artifact_cache.CacheError):
            cache.lookup(project, COMMIT)
    for commit in ("", "abc", "g" * 40, "A" * 40, "c" * 39, "c" * 41):
        with pytest.raises(artifact_cache.CacheError):
            cache.store("P", commit, source_folder(tmp_path))


def test_a_cache_that_is_off_misses_and_refuses_to_store(tmp_path: Path) -> None:
    off = artifact_cache.ArtifactCache(tmp_path / "cache", enabled=False)
    assert off.lookup("P", COMMIT) is None
    with pytest.raises(artifact_cache.CacheError, match="switched off"):
        off.store("P", COMMIT, source_folder(tmp_path))
    assert not (tmp_path / "cache").exists()


def test_storing_something_that_is_not_a_folder_leaves_the_old_entry_alone(tmp_path: Path) -> None:
    cache = artifact_cache.ArtifactCache(tmp_path / "cache")
    payload = cache.store("P", COMMIT, source_folder(tmp_path))
    with pytest.raises(artifact_cache.CacheError, match="not a folder"):
        cache.store("P", COMMIT, tmp_path / "missing")
    assert cache.lookup("P", COMMIT) == payload


def test_a_store_replaces_an_older_payload_of_the_same_commit(tmp_path: Path) -> None:
    cache = artifact_cache.ArtifactCache(tmp_path / "cache")
    cache.store("P", COMMIT, source_folder(tmp_path, "old"))
    payload = cache.store("P", COMMIT, source_folder(tmp_path, "new"))
    assert (payload / "f.txt").read_text(encoding="utf-8") == "new"
    assert cache.status()["entries"] == 1


def test_the_cache_is_only_built_when_switched_on_with_a_folder() -> None:
    config = build_config.load_config()
    assert artifact_cache.ArtifactCache.from_config(config) is None
    config["artifact_cache"].update(enabled=True, directory="")
    assert artifact_cache.ArtifactCache.from_config(config) is None
    config["artifact_cache"].update(directory="somewhere", max_gb=0.5)
    cache = artifact_cache.ArtifactCache.from_config(config)
    assert cache is not None and cache.max_bytes == 1 << 29


# --------------------------------------------------------------------------- the release manifest


def release(tmp_path: Path, **config_changes: object) -> tuple[Path, Path, dict]:
    config = build_config.load_config()
    config["release_channel"].update(config_changes)
    image = tmp_path / "hydra.img"
    image.write_bytes(b"image bytes")
    manifest = release_channel.make_manifest(image, "0.4.0", COMMIT, tmp_path / "release.json", config)
    return manifest, image, config


@pytest.mark.parametrize("body", ["[]", "5", "null", '"text"', "{}", '{"format": "other/1"}'])
def test_a_manifest_that_is_not_a_release_is_refused_whatever_its_shape(tmp_path: Path, body: str) -> None:
    manifest, image, config = release(tmp_path)
    manifest.write_text(body, encoding="utf-8")
    with pytest.raises(release_channel.ReleaseError, match="is not a hydra-image-release/1 file"):
        release_channel.verify_release(manifest, image, config)


@pytest.mark.parametrize("raw", [b"", b"{not json", b"\xff\xfe\x00"])
def test_a_manifest_that_cannot_be_read_is_named(tmp_path: Path, raw: bytes) -> None:
    manifest, image, config = release(tmp_path)
    manifest.write_bytes(raw)
    with pytest.raises(release_channel.ReleaseError, match="cannot read"):
        release_channel.verify_release(manifest, image, config)
    manifest.unlink()
    with pytest.raises(release_channel.ReleaseError, match="cannot read"):
        release_channel.verify_release(manifest, image, config)


def test_an_image_that_is_gone_or_not_a_file_is_a_refusal_not_a_traceback(tmp_path: Path) -> None:
    manifest, image, config = release(tmp_path)
    image.unlink()
    with pytest.raises(release_channel.ReleaseError, match="cannot read the image"):
        release_channel.verify_release(manifest, image, config)
    image.mkdir()
    with pytest.raises(release_channel.ReleaseError):
        release_channel.verify_release(manifest, image, config)


def test_an_image_that_changed_in_name_size_or_content_is_refused(tmp_path: Path) -> None:
    manifest, image, config = release(tmp_path)
    assert release_channel.verify_release(manifest, image, config)["checked"] == ["sha256"]
    same_size = tmp_path / "hydra.img"
    same_size.write_bytes(b"image bytez")
    with pytest.raises(release_channel.ReleaseError, match="does not match"):
        release_channel.verify_release(manifest, same_size, config)
    same_size.write_bytes(b"longer image bytes")
    with pytest.raises(release_channel.ReleaseError, match="does not match"):
        release_channel.verify_release(manifest, same_size, config)
    other = tmp_path / "other.img"
    other.write_bytes(b"image bytes")
    with pytest.raises(release_channel.ReleaseError, match="does not match"):
        release_channel.verify_release(manifest, other, config)


def test_a_signature_file_that_is_not_hex_or_is_missing_is_a_named_refusal(tmp_path: Path) -> None:
    pytest.importorskip("cryptography")
    from hydra_umc_os_rebuilder import profile_signing

    public = profile_signing.generate_keypair(tmp_path / "k", tmp_path / "k.pub")
    manifest, image, config = release(tmp_path, require_signed_manifest=True)
    with pytest.raises(release_channel.ReleaseError, match="has no signature file"):
        release_channel.verify_release(manifest, image, config, trusted_key=public)
    release_channel.signature_path(manifest).write_text("not hex", encoding="utf-8")
    with pytest.raises(release_channel.ReleaseError, match="does not verify"):
        release_channel.verify_release(manifest, image, config, trusted_key=public)
    release_channel.sign_release(manifest, str(tmp_path / "k"))
    assert release_channel.verify_release(manifest, image, config, trusted_key=public)["checked"] == ["sha256", "signature"]
    with pytest.raises(release_channel.ReleaseError, match="no trusted public key"):
        release_channel.verify_release(manifest, image, config)


def test_the_tag_is_checked_for_its_signature_and_for_the_commit_it_points_at(tmp_path: Path) -> None:
    import subprocess

    calls: list[list[str]] = []

    def git(answers: dict[str, tuple[int, str, str]]):
        def run(command: list[str], cwd: Path) -> "subprocess.CompletedProcess[str]":
            calls.append(command)
            code, out, err = answers[command[1]]
            return subprocess.CompletedProcess(command, code, out, err)

        return run

    release_channel.verify_tag(tmp_path, "v1", COMMIT, git({"verify-tag": (0, "", ""), "rev-list": (0, COMMIT + "\n", "")}))
    with pytest.raises(release_channel.ReleaseError, match="no valid signature: gpg said no"):
        release_channel.verify_tag(tmp_path, "v1", COMMIT, git({"verify-tag": (1, "", "gpg said no\n"), "rev-list": (0, COMMIT, "")}))
    with pytest.raises(release_channel.ReleaseError, match="no valid signature: only on stdout"):
        release_channel.verify_tag(tmp_path, "v1", COMMIT, git({"verify-tag": (1, "only on stdout\n", ""), "rev-list": (0, COMMIT, "")}))
    for rev in ((1, "", "unknown tag"), (0, "d" * 40, ""), (0, "", "")):
        with pytest.raises(release_channel.ReleaseError, match="does not point at the commit"):
            release_channel.verify_tag(tmp_path, "v1", COMMIT, git({"verify-tag": (0, "", ""), "rev-list": rev}))
    assert calls[0] == ["git", "verify-tag", "v1"] and ["git", "rev-list", "-n", "1", "v1"] in calls
