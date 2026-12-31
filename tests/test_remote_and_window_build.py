# =============================================================================
# HYDRA-UMC-OS-REBUILDER - tests/test_remote_and_window_build.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""The clean-up of a remote work folder (with stand-ins for pgrep, umount and losetup: nothing is mounted) and the plan the
window hands to a build."""
from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest

from hydra_umc_os_rebuilder.remote_install import _CLEANUP_SCRIPT, cleanup_command

SH = shutil.which("sh") or shutil.which("bash")


def _stub(folder: Path, name: str, body: str) -> None:
    path = folder / name
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8", newline="\n")
    path.chmod(0o755)


def _clean(tmp_path: Path, *, busy: bool = False, umount_works: bool = True, name: str = "hydra-umc-os-rebuilder-build.AbC123"):
    work = tmp_path / name
    (work / "work" / "mnt" / "rootfs" / "dev").mkdir(parents=True)
    stubs = tmp_path / "bin"
    stubs.mkdir()
    table = tmp_path / "mountinfo"
    _stub(stubs, "pgrep", f"exit {0 if busy else 1}")
    _stub(stubs, "losetup", "exit 0")
    _stub(stubs, "umount", f'grep -v -F " $1 " "{table.as_posix()}" > "{table.as_posix()}.new"; mv "{table.as_posix()}.new" "{table.as_posix()}"' if umount_works else "exit 32")
    real = subprocess.run([str(SH), "-c", 'cd "$1" && pwd -P', "sh", work.as_posix()], capture_output=True, text=True, check=True).stdout.strip()
    table.write_text(f"1 1 0:1 / {real}/work/mnt/rootfs/dev rw - devtmpfs dev rw\n", encoding="utf-8", newline="\n")
    environment = dict(os.environ, PATH=str(stubs) + os.pathsep + os.environ["PATH"])
    done = subprocess.run([str(SH), "-c", _CLEANUP_SCRIPT, "sh", work.as_posix(), table.as_posix()], capture_output=True, text=True, env=environment, check=False)
    return work, table, done


@pytest.mark.skipif(SH is None, reason="no shell")
def test_a_folder_is_removed_after_what_is_mounted_under_it_is_released(tmp_path: Path) -> None:
    work, table, done = _clean(tmp_path)
    assert done.returncode == 0, done.stdout + done.stderr
    assert not work.exists() and table.read_text(encoding="utf-8") == ""


@pytest.mark.skipif(SH is None, reason="no shell")
@pytest.mark.parametrize(("options", "said"), [({"umount_works": False}, "still mounted"), ({"busy": True}, "still using it")])
def test_a_folder_that_is_mounted_or_in_use_is_kept(tmp_path: Path, options: dict, said: str) -> None:
    work, _, done = _clean(tmp_path, **options)
    assert done.returncode != 0 and said in done.stdout
    assert (work / "work" / "mnt" / "rootfs" / "dev").is_dir()


@pytest.mark.skipif(SH is None, reason="no shell")
def test_a_folder_that_is_not_one_of_the_tool_is_refused(tmp_path: Path) -> None:
    work, _, done = _clean(tmp_path, name="somewhere")
    assert done.returncode == 2 and work.is_dir()


def test_the_command_never_is_a_bare_removal() -> None:
    command = cleanup_command("/var/tmp/hydra-umc-os-rebuilder-build.x")
    assert command.startswith("sudo -n sh -c ") and "--one-file-system" in command


def test_the_window_hands_the_reviewed_sdk_commit_to_every_build() -> None:
    qt_gui = pytest.importorskip("hydra_umc_os_rebuilder.qt_gui")

    class Window:
        _projects = ()
        _discoveryErrors = ()
        _sdkCommitSha = "a" * 40

    assert qt_gui.RebuilderBridge._reviewed_plan(Window()).sdk_commit_sha == "a" * 40
