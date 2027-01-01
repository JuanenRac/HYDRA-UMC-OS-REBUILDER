# =============================================================================
# HYDRA-UMC-OS-REBUILDER - tests/test_safer_builds.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""What a build may write and what it hands over: the output file, the environment of the build scripts, the first-boot files and their checks, the golden
image and the image fetched from a remote host. Temporary folders and stand-ins only: nothing is mounted and nothing leaves this computer."""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
from pathlib import Path

import pytest

from hydra_umc_os_rebuilder import golden_image, image_builder, main, remote_install
from hydra_umc_os_rebuilder.firstboot_config import (
    FirstBootConfig, FirstBootConfigError, WifiConfig, build_boot_partition_patch, build_firstrun_script, write_boot_files,
)

BASH = shutil.which("bash")


def test_an_existing_file_is_not_replaced_unless_asked(tmp_path: Path) -> None:
    out = tmp_path / "image.img"
    assert image_builder.output_refusal(out, compress=False, overwrite=False) == ""
    out.write_text("yesterday's image", encoding="utf-8")
    assert "--overwrite" in image_builder.output_refusal(out, compress=False, overwrite=False)
    assert image_builder.output_refusal(out, compress=False, overwrite=True) == ""
    (tmp_path / "other.img.xz").write_text("x", encoding="utf-8")
    assert "exists already" in image_builder.output_refusal(tmp_path / "other.img", compress=True, overwrite=False)


def test_a_device_or_a_folder_is_never_the_output(tmp_path: Path) -> None:
    assert "device" in image_builder.output_refusal(Path("/dev/sda"), compress=False, overwrite=True)
    assert "not a plain file" in image_builder.output_refusal(tmp_path, compress=False, overwrite=True)


def test_a_build_refuses_the_output_before_anything_is_downloaded(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    out = tmp_path / "image.img"
    out.write_text("keep me", encoding="utf-8")
    monkeypatch.setattr(image_builder, "fetch_base_image", lambda *a, **k: pytest.fail("nothing may be downloaded"))
    result = image_builder.build_image(source=image_builder.KNOWN_BASE_IMAGES[0], plan=None, firstboot=None, work_dir=tmp_path / "work", output_path=out)
    assert not result.ok and "exists already" in result.error and out.read_text(encoding="utf-8") == "keep me"


def test_a_promotion_that_fails_leaves_the_previous_image(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    raw, out = tmp_path / "raw.img", tmp_path / "out" / "image.img"
    out.parent.mkdir()
    raw.write_text("new", encoding="utf-8")
    out.write_text("old", encoding="utf-8")

    def full_disk(source, target):
        Path(target).write_text("ne", encoding="utf-8")
        raise OSError(28, "No space left on device")

    monkeypatch.setattr(image_builder.shutil, "move", full_disk)
    with pytest.raises(OSError):
        image_builder.promote_image(raw, out)
    assert out.read_text(encoding="utf-8") == "old" and [p.name for p in out.parent.iterdir()] == ["image.img"]


def test_the_build_scripts_get_no_password_and_no_token() -> None:
    environ = {"PATH": "/usr/bin", "LANG": "C.UTF-8", "https_proxy": "http://proxy:3128", "HYDRA_UMC_FIRSTBOOT_PASSWORD": "x" * 12,
               "HYDRA_UMC_FIRSTBOOT_WIFI_PASSWORD": "y" * 12, "GITHUB_TOKEN": "z" * 12, "SUDO_USER": "someone"}
    assert image_builder.chroot_environment(environ) == {"PATH": "/usr/bin", "LANG": "C.UTF-8", "https_proxy": "http://proxy:3128", "HOME": "/root", "HYDRA_UMC_CI": "1"}


def test_the_passwords_are_taken_out_of_the_environment_once_read() -> None:
    args = main.build_parser().parse_args(["config", "--out", "x"])
    environ = {"HYDRA_UMC_FIRSTBOOT_PASSWORD": "p" * 12, "HYDRA_UMC_FIRSTBOOT_WIFI_PASSWORD": "w" * 12, "PATH": "/usr/bin"}
    main.apply_secret_sources(args, environ)
    assert (args.password, args.wifi_password, environ) == ("p" * 12, "w" * 12, {"PATH": "/usr/bin"})


@pytest.mark.parametrize("password", ["", "short", "x" * 64, "eight chars\n"])
def test_a_wifi_password_that_cannot_work_is_refused(password: str) -> None:
    with pytest.raises(FirstBootConfigError) as caught:
        build_firstrun_script(FirstBootConfig(wifi=WifiConfig(ssid="shop", psk=password, country="ES")))
    assert not password or password not in str(caught.value)


def test_a_passphrase_a_raw_key_and_a_chosen_open_network_are_accepted() -> None:
    for wifi in (WifiConfig("a", "p" * 63, "ES"), WifiConfig("a", "0f" * 32, "ES"), WifiConfig("a", "", "ES", open=True)):
        assert "do_wifi_ssid_passphrase" in build_firstrun_script(FirstBootConfig(wifi=wifi))
    with pytest.raises(FirstBootConfigError):
        build_firstrun_script(FirstBootConfig(wifi=WifiConfig("a", "p" * 10, "ES", open=True)))


def test_an_installer_alone_is_a_first_boot_configuration() -> None:
    for command in (["build-image", "--out", "a.img"], ["profile-build", "--manifest", "m.json", "--out", "a.img"]):
        config = main.firstboot_from_args(main.build_parser().parse_args([*command, "--run-installer", "install_server.sh"]))
        assert config is not None and config.run_installers == ("install_server.sh",)
        assert main.firstboot_from_args(main.build_parser().parse_args(command)) is None


def test_the_signed_way_takes_the_platform_the_options_file_and_the_corpus() -> None:
    args = main.build_parser().parse_args(["profile-build", "--manifest", "m.json", "--out", "a.img", "--config", "c.json", "--base-image-url", "https://x/y.img.xz",
                                           "--base-image-sha256", "0" * 64, "--corpus-bundle", "corpus.json", "--corpus-public-key", "k"])
    assert (args.config, args.base_image_url, args.corpus_bundle, args.corpus_public_key, args.overwrite) == ("c.json", "https://x/y.img.xz", "corpus.json", "k", False)


def test_the_two_files_of_the_boot_partition_are_written_together(tmp_path: Path) -> None:
    patch = build_boot_partition_patch(FirstBootConfig(hostname="cm5"))
    script = write_boot_files(patch, tmp_path / "boot")
    assert script.read_text(encoding="utf-8") == patch.firstrun_sh
    assert (tmp_path / "boot" / "cmdline-append.txt").read_text(encoding="utf-8") == patch.cmdline_append
    if os.name == "posix":
        assert {path.stat().st_mode & 0o777 for path in (tmp_path / "boot").iterdir()} == {0o600}


@pytest.mark.skipif(BASH is None or os.name == "nt", reason="needs a POSIX shell")
def test_the_first_boot_writes_what_each_step_did_and_tries_an_installer_three_times(tmp_path: Path) -> None:
    boot, tools = tmp_path / "boot", tmp_path / "bin"
    boot.mkdir()
    tools.mkdir()
    for name, body in (("raspi-config", 'case "$2" in do_hostname) exit 0 ;; *) exit 1 ;; esac'), ("sleep", "exit 0")):
        (tools / name).write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
        (tools / name).chmod(0o755)
    script = build_firstrun_script(FirstBootConfig(hostname="cm5", timezone="Europe/Madrid", run_installers=("install_x.sh",)))
    script = script.replace("/opt/hydra-umc/src/HYDRA-UMC-OS/provisioning", str(tools)).replace("/boot/firmware", str(boot)).replace("/boot/", str(boot) + "/")
    (tools / "install_x.sh").write_text(f'#!/bin/sh\necho try >> "{tmp_path}/tries"\nexit 4\n', encoding="utf-8")
    (tools / "install_x.sh").chmod(0o755)
    subprocess.run([str(BASH), "-c", script], env={**os.environ, "PATH": f"{tools}{os.pathsep}{os.environ['PATH']}"}, capture_output=True, text=True, check=False)
    log = (boot / "hydra-firstboot.log").read_text(encoding="utf-8").splitlines()
    assert log[:3] == ["ok hostname", "FAILED(1) timezone", "FAILED(1) ssh"]
    assert "FAILED(4) install_x.sh" in log and log[-1].startswith("first boot: some steps FAILED")
    assert len((tmp_path / "tries").read_text(encoding="utf-8").split()) == 3


def _register(tmp_path: Path, name: str, content: str, version: str, private: str, **options) -> Path:
    source = tmp_path / "sources" / version
    source.mkdir(parents=True, exist_ok=True)
    (source / name).write_text(content, encoding="utf-8")
    return golden_image.register(source / name, tmp_path / "store", version, "a" * 40, private, **options)


def test_replacing_the_golden_image_never_writes_over_the_one_in_use(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    ed25519 = pytest.importorskip("cryptography.hazmat.primitives.asymmetric.ed25519")
    from cryptography.hazmat.primitives import serialization

    key = ed25519.Ed25519PrivateKey.generate()
    raw = key.private_bytes(serialization.Encoding.Raw, serialization.PrivateFormat.Raw, serialization.NoEncryption())
    private = tmp_path / "key"
    private.write_text(raw.hex(), encoding="utf-8")
    private.chmod(0o600)  # a key that others can read is refused
    public = key.public_key().public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw).hex()
    store = tmp_path / "store"
    _register(tmp_path, "cm5.img", "first", "1.0.0", str(private))

    def full_disk(source, target):
        Path(target).write_text("sec", encoding="utf-8")
        raise OSError(28, "No space left on device")

    with monkeypatch.context() as patched:
        patched.setattr(golden_image.shutil, "copyfile", full_disk)
        with pytest.raises(OSError):
            _register(tmp_path, "cm5.img", "second", "1.1.0", str(private), replace=True)
    assert golden_image.verify(store, public)["version"] == "1.0.0"
    # a cut between the swap of the record and the swap of its signature
    real = golden_image.os.replace
    swaps: list[str] = []

    def cut(source, target):
        if str(target).endswith(".sig"):
            raise KeyboardInterrupt
        swaps.append(str(target))
        real(source, target)

    with monkeypatch.context() as patched:
        patched.setattr(golden_image.os, "replace", cut)
        with pytest.raises(KeyboardInterrupt):
            _register(tmp_path, "cm5.img", "second", "1.1.0", str(private), replace=True)
    assert golden_image.verify(store, public)["version"] == "1.1.0"
    assert (store / "cm5.img").read_text(encoding="utf-8") == "first"


class _Sftp:
    def __init__(self, files: dict[str, bytes], cut: str = "") -> None:
        self.files, self.cut = files, cut

    def get(self, remote: str, local: str) -> None:
        if remote == self.cut:
            Path(local).write_bytes(self.files[remote][:2])
            raise OSError("connection lost")
        Path(local).write_bytes(self.files[remote])


def _remote(image: bytes, digest: str | None = None) -> dict[str, bytes]:
    return {"/r/output.img": image, "/r/output.img.sha256": f"{digest or hashlib.sha256(image).hexdigest()}  output.img\n".encode(), "/r/output.img.manifest.json": b"{}"}


def test_a_remote_image_arrives_with_its_checksum_and_manifest(tmp_path: Path) -> None:
    out = tmp_path / "cm5.img"
    remote_install.download_image(_Sftp(_remote(b"image bytes")), "/r/output.img", out)
    assert out.read_bytes() == b"image bytes" and out.with_name("cm5.img.manifest.json").is_file()
    assert out.with_name("cm5.img.sha256").read_text(encoding="utf-8") == f"{hashlib.sha256(b'image bytes').hexdigest()}  cm5.img\n"


@pytest.mark.parametrize("sftp", [_Sftp(_remote(b"image bytes"), cut="/r/output.img"), _Sftp(_remote(b"image bytes", digest="0" * 64))], ids=["cut", "wrong-sum"])
def test_a_download_that_is_not_whole_leaves_the_previous_image(tmp_path: Path, sftp: _Sftp) -> None:
    out = tmp_path / "cm5.img"
    out.write_bytes(b"previous")
    with pytest.raises((OSError, remote_install.RemoteDownloadError)):
        remote_install.download_image(sftp, "/r/output.img", out)
    assert out.read_bytes() == b"previous" and [p.name for p in tmp_path.iterdir()] == ["cm5.img"]


def test_the_window_turns_a_chosen_file_into_a_path_and_takes_the_extra_space() -> None:
    qt_gui = pytest.importorskip("hydra_umc_os_rebuilder.qt_gui")
    from PySide6.QtCore import QUrl

    chosen = Path.cwd().anchor + "home/u/a b.img"
    assert qt_gui.RebuilderBridge.localPath(None, QUrl.fromLocalFile(chosen)) == QUrl.fromLocalFile(chosen).toLocalFile()
    assert qt_gui.RebuilderBridge.localPath(None, QUrl("file:///home/u/a.img")).endswith("/home/u/a.img")
    assert [qt_gui.grow_mb_from_options({"growMb": value}) for value in ("4096", " 10 ", "", "-5", "1e3", None)] == [4096, 10, 0, 0, 0, 0]


def test_the_fingerprint_field_is_there_with_a_password_too() -> None:
    qml = (Path(__file__).resolve().parent.parent / "src" / "hydra_umc_os_rebuilder" / "qml" / "Main.qml").read_text(encoding="utf-8")
    key_only = qml[qml.index('visible: window.remoteAuthMethod === "key"'):qml.index("id: remotePasswordField")]
    assert "remoteFingerprintField" not in key_only and "remoteFingerprintField" in qml
    assert 'replace("file:///"' not in qml


@pytest.mark.skipif(not (os.name == "posix" and hasattr(os, "geteuid") and os.geteuid() == 0), reason="mounts for real: needs root")
def test_the_chroot_really_has_no_disk_of_the_machine(tmp_path: Path) -> None:
    rootfs = tmp_path / "rootfs"
    (rootfs / "etc").mkdir(parents=True)
    env = image_builder.ChrootEnvironment(rootfs)
    env.mount()
    try:
        inside = sorted(entry.name for entry in (rootfs / "dev").iterdir())
        assert inside == ["fd", "full", "null", "ptmx", "pts", "random", "shm", "stderr", "stdin", "stdout", "tty", "urandom", "zero"]
        with (rootfs / "dev" / "null").open("w") as handle:
            handle.write("x")
        assert len((rootfs / "dev" / "urandom").open("rb").read(8)) == 8
    finally:
        assert env.unmount() == []
    assert list((rootfs / "dev").iterdir()) == []
