# =============================================================================
# HYDRA-UMC-OS-REBUILDER - Image build pipeline: image_builder.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
#
# Builds a ready-to-flash Raspberry Pi OS CM5 image: download the official
# base image, loop-mount its two real partitions, install/update every
# `deployment_target: "cm5"` ecosystem project into the rootfs by running
# each one's OWN existing build.sh (never a reimplementation of npm/cargo/
# go/pip build steps here - the same "delegate to each project's own build
# script" principle HYDRA-UMC-UPDATER's own install.py already documents),
# write the first-boot config (firstboot_config.py) onto the boot partition,
# unmount and promote the raw image (it is not compressed).
#
# HONEST PLATFORM BOUNDARY: loop-mounting a raw .img and chrooting into an
# aarch64 rootfs needs a real Linux host with root (losetup/mount/chroot are
# not meaningfully emulable on Windows, and qemu-user-static's binfmt
# registration for a foreign-arch chroot needs the same; on a host that is not
# aarch64 the check also requires that registration to exist). This module always
# checks that boundary FIRST and returns a real, honest BuildResult
# explaining exactly what's missing rather than silently no-op'ing or
# pretending to have built something - the same discipline this ecosystem's
# own CI already applies to Flutter/Android/firmware steps that only run on
# a host that actually has the right toolchain.
# =============================================================================
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import shutil
import subprocess
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

from .corpus_delivery import CorpusDeliveryError, install_signed_corpus, verify_signed_corpus
from .ecosystem_plan import EcosystemPlan
from .firstboot_config import BootPartitionPatch, FirstBootConfig, FirstBootConfigError, build_boot_partition_patch


class ImageBuildError(RuntimeError):
    """A real, specific reason the build could not proceed."""


@dataclass(frozen=True)
class BaseImageSource:
    """One real, known-good Raspberry Pi OS release this tool can build
    from. Never a guessed/latest-floating URL - each entry is a specific
    release this tool has actually been pointed at, with its own real
    published sha256 (from downloads.raspberrypi.com's own .sha256 file)
    so a corrupted or tampered download is caught before it's ever written
    to a real SD card / eMMC."""

    label: str
    url: str
    sha256: str


# Raspberry Pi OS Lite, 64-bit (arm64) - the real base this ecosystem's own
# HYDRA-UMC-OS builds on top of (see that repo's own README). Kept as a
# short, explicit list (not an auto-scraped "latest") so a build is always
# reproducible against a base the operator can see and pin.
#
# `sha256` pins the digest of the exact download, so a build is reproducible
# even if Raspberry Pi re-publishes the same URL: the download is checked
# against this value, never against a digest taken from the same server.
# An entry whose `sha256` is empty (used by tests and by a base image the
# operator adds) falls back to the publisher's `<url>.sha256` sidecar, which
# proves the transfer was intact but not who published the file.
KNOWN_BASE_IMAGES: tuple[BaseImageSource, ...] = (
    BaseImageSource(
        label="Raspberry Pi OS Lite (64-bit, Debian trixie)",
        url="https://downloads.raspberrypi.com/raspios_lite_arm64/images/raspios_lite_arm64-2026-10-06/2026-10-06-raspios-trixie-arm64-lite.img.xz",
        sha256="483db18a48da399b5b7022ffae9a07bc6d99daab30e593aedac09b69ff422843",
    ),
)


@dataclass(frozen=True)
class PlatformCheck:
    ok: bool
    reason: str = ""


def check_build_platform() -> PlatformCheck:
    """The real, honest gate every build must pass first. Checked in order
    of how likely each is to be the actual blocker, so the FIRST reason
    reported is the most actionable one."""
    if platform.system() != "Linux":
        return PlatformCheck(
            False,
            f"image building needs a real Linux host (loop-mount + chroot) - this is running on {platform.system()}. "
            "Use WSL2 (with --privileged / a real loop device backend) or a Linux CI runner instead.",
        )
    if os.geteuid() != 0:  # only reached on Linux - os.geteuid() does not exist on Windows
        return PlatformCheck(False, "image building needs root (losetup/mount/chroot all require it) - re-run with sudo.")
    for tool in ("losetup", "mount", "umount", "chroot", "xz"):
        if shutil.which(tool) is None:
            return PlatformCheck(False, f"required tool not found on PATH: {tool}")
    # The image is aarch64: on any other CPU the chroot only works through user-mode emulation
    # registered with the kernel (binfmt_misc), and without it the first command inside the
    # image fails with "Exec format error" after the whole image was downloaded and mounted.
    if platform.machine().lower() not in ("aarch64", "arm64") and not Path("/proc/sys/fs/binfmt_misc/qemu-aarch64").exists():
        return PlatformCheck(
            False,
            f"this host is {platform.machine()} and cannot run an aarch64 image: install qemu-user-static and binfmt-support "
            "(so /proc/sys/fs/binfmt_misc/qemu-aarch64 exists), or build on an aarch64 host.",
        )
    return PlatformCheck(True)


def check_build_preflight(
    *, source: "BaseImageSource", plan: "EcosystemPlan", work_dir: Path, grow_mb: int = 0, compress: bool = False
) -> PlatformCheck:
    """What must be true before anything is downloaded: the plan has projects to install, the host has the tools the
    steps after the download call (git for the clones; parted, e2fsck and resize2fs when the image is grown; xz when the
    result is compressed) and, when the base image is not already in the work folder, the folder has room for it.
    Returns the first reason found."""
    if len(plan) == 0:
        return PlatformCheck(False, "the ecosystem plan has no projects: nothing would be installed, so nothing is downloaded")
    needed = ["git"]
    if grow_mb > 0:
        needed.extend(["parted", "e2fsck", "resize2fs"])
    if compress:
        needed.append("xz")
    for tool in needed:
        if shutil.which(tool) is None:
            return PlatformCheck(False, f"required tool not found on PATH: {tool}")
    if grow_mb > 0:
        # the new space is a hole at first, but the installation fills it
        try:
            _require_free_space(work_dir, grow_mb * 1024 * 1024, f"the {grow_mb} MiB added to the image")
        except ImageBuildError as exc:
            return PlatformCheck(False, str(exc))
    cached = work_dir / Path(source.url).name
    if not cached.is_file():
        download_size = _remote_content_length(source.url)
        if download_size is not None:
            try:
                _require_free_space(work_dir, download_size, f"downloading {source.label}")
            except ImageBuildError as exc:
                return PlatformCheck(False, str(exc))
    return PlatformCheck(True)


@dataclass
class BuildProgress:
    phase: str
    detail: str = ""


@dataclass
class BuildResult:
    ok: bool
    output_path: Path | None = None
    error: str | None = None
    platform_check: PlatformCheck | None = None
    # "name@version#sha256:<hash>" per installed project - the hash
    # is _hash_directory_tree()'s own real content hash of that project's
    # real installed directory, not merely a repeat of the version string
    # already checked by _install_one_project. See that function's own
    # docstring for exactly what is and is not covered.
    installed: tuple[str, ...] = field(default_factory=tuple)
    # every real secret-shaped path this build found still sitting in
    # the mounted rootfs before it was ever considered for promotion -
    # empty on a clean build. Kept even when `ok` is True (an empty tuple)
    # so a caller can tell "scanned and clean" from "never scanned" if
    # this field is ever made optional later.
    secret_findings: tuple[str, ...] = field(default_factory=tuple)


_SHA256_HEX_RE = re.compile(r"\b([0-9a-fA-F]{64})\b")


def fetch_reference_sha256(image_url: str, *, timeout: float = 15) -> str:
    """Fetches and parses the real `<image_url>.sha256` sidecar Raspberry
    Pi's own downloads server publishes next to every image - real,
    verified live against the actual server (`sha256sum`-style output:
    a bare 64-hex-char digest, usually followed by the filename). Never
    invents a digest: raises a real, specific `ImageBuildError` if the
    sidecar can't be fetched or doesn't contain a real-looking hash,
    rather than returning an empty string a caller might mistake for
    "verification not needed"."""
    sidecar_url = image_url + ".sha256"
    try:
        with urllib.request.urlopen(sidecar_url, timeout=timeout) as response:
            text = response.read().decode("utf-8", errors="replace")
    except (urllib.error.URLError, OSError) as exc:
        raise ImageBuildError(f"could not fetch the real checksum sidecar {sidecar_url}: {exc}") from exc
    match = _SHA256_HEX_RE.search(text)
    if not match:
        raise ImageBuildError(f"checksum sidecar {sidecar_url} did not contain a real 64-hex-character SHA-256 digest: {text!r}")
    return match.group(1).lower()


# Real, deliberately generous margin added on top of the exact byte count
# a step needs, for the filesystem metadata / rounding / the few small
# files this pipeline itself also writes into the same work_dir - not a
# guess at the download or image size themselves, which are always real
# measured numbers (Content-Length, or xz's own uncompressed-size field).
_DISK_HEADROOM_BYTES = 256 * 1024 * 1024


def _require_free_space(path: Path, required_bytes: int, purpose: str) -> None:
    """Real pre-flight check, not a guess: raises a clear `ImageBuildError`
    naming exactly how much space `purpose` needs vs. how much `path`
    actually has free, before the step that needs it is attempted.

    Found by a real live failure this session: a remote CM5 build ran out
    of disk mid-decompression (`xz: ... Write error: No space left on
    device`), which only surfaced as a bare `CalledProcessError` deep in a
    traceback - accurate, but useless for knowing what to actually do
    about it. This turns that same real condition into an actionable
    message, checked BEFORE the slow step (a multi-minute download, or a
    multi-GB decompression) is attempted, not after it fails partway."""
    path.mkdir(parents=True, exist_ok=True)
    free = shutil.disk_usage(path).free
    needed = required_bytes + _DISK_HEADROOM_BYTES
    if free < needed:
        def _human(n: int) -> str:
            return f"{n / (1024 ** 3):.2f} GB"
        raise ImageBuildError(
            f"not enough free disk space in {path} for {purpose}: "
            f"{_human(free)} available, {_human(needed)} needed "
            f"(real {_human(required_bytes)} for {purpose} + {_human(_DISK_HEADROOM_BYTES)} safety margin). "
            "Free up space on this host (or point --work-dir at a larger disk) before retrying."
        )


def _remote_content_length(url: str, *, timeout: float = 15) -> int | None:
    """Real, best-effort size of `url` via a HEAD request. Returns None
    (never a guess) when the server doesn't report one - callers must
    treat that as "unknown", not "zero"."""
    request = urllib.request.Request(url, method="HEAD")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            length = response.headers.get("Content-Length")
    except (urllib.error.URLError, OSError):
        return None
    if length is None or not length.isdigit():
        return None
    return int(length)


def _xz_uncompressed_size(path: Path) -> int | None:
    """Real uncompressed size read straight from the .xz container's own
    index (`xz --robot --list`), not an estimated compression-ratio
    multiplier - Raspberry Pi OS images compress at wildly different
    ratios release to release, so a guessed multiplier would be exactly
    the kind of invented number this ecosystem's own conventions rule
    out. Returns None (never a guess) if `xz` can't report it."""
    try:
        result = subprocess.run(
            ["xz", "--robot", "--list", str(path)],
            capture_output=True, text=True, check=True,
        )
    except (subprocess.CalledProcessError, OSError):
        return None
    for line in result.stdout.splitlines():
        fields = line.split("\t")
        if fields and fields[0] == "totals" and len(fields) > 4 and fields[4].isdigit():
            return int(fields[4])
    return None


def _file_sha256(path: Path, chunk_size: int = 1 << 20) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(chunk_size), b""):
            digest.update(chunk)
    return digest.hexdigest()


def fetch_base_image(source: BaseImageSource, dest_dir: Path, *, chunk_size: int = 1 << 20) -> Path:
    """Real download with a real streaming sha256 check - never trusts
    Content-Length alone, and never leaves a partially-written file at the
    final path (downloads to a `.part` sibling, renamed only after the
    hash matches).

    Also a real pre-flight disk-space check: HEAD's `source.url` for its
    real Content-Length and refuses to start a multi-GB download `dest_dir`
    genuinely doesn't have room for, rather than failing partway through
    (see `_require_free_space`'s own docstring for the real incident this
    was found from).

    Real bug fixed here, found while auditing the code: `source.sha256`
    being the empty string (the real, intentional value every entry in
    `KNOWN_BASE_IMAGES` carries - see that list's own comment) made the
    old `if source.sha256 and actual != source.sha256` check silently
    skip verification on every single real build, exactly backwards from
    what its own docstring promised. An empty `source.sha256` now means
    "fetch the real expected digest from the publisher's own sidecar",
    never "skip verification" - `fetch_base_image()` always ends up
    checking against a real digest, either the one pinned on `source`
    or the one it just fetched."""
    expected = source.sha256 or fetch_reference_sha256(source.url)
    dest_dir.mkdir(parents=True, exist_ok=True)
    cached = dest_dir / Path(source.url).name
    if cached.is_file() and _file_sha256(cached) == expected:
        # A download kept by an earlier build that still has the expected
        # digest: nothing to fetch again.
        return cached
    content_length = _remote_content_length(source.url)
    if content_length is not None:
        _require_free_space(dest_dir, content_length, f"downloading {source.label}")
    dest_path = dest_dir / Path(source.url).name
    part_path = dest_path.with_suffix(dest_path.suffix + ".part")
    digest = hashlib.sha256()
    with urllib.request.urlopen(source.url, timeout=30) as response, open(part_path, "wb") as out:
        while True:
            chunk = response.read(chunk_size)
            if not chunk:
                break
            digest.update(chunk)
            out.write(chunk)
    actual = digest.hexdigest()
    if actual != expected:
        part_path.unlink(missing_ok=True)
        raise ImageBuildError(f"downloaded image checksum mismatch: expected {expected}, got {actual}")
    part_path.replace(dest_path)
    return dest_path


# Real, honest default: generous enough for a real `pip install`/`npm
# install`/`cargo build` a project's own build.sh might run chrooted into
# the target rootfs (no network/CPU speed guarantee on every real host this
# tool could run against), but finite - a single hung/misbehaving
# submodule (a stalled `git clone`, a chroot build.sh stuck on an
# interactive prompt it should never emit) could otherwise hang an
# entire image build forever, indistinguishable from real progress until
# the operator gave up waiting. `None` (via `--project-timeout-seconds 0`
# at the CLI) still opts into an unlimited run for a
# project known to need longer.
DEFAULT_PROJECT_TIMEOUT_SECONDS: float = 1800.0


def compress_image(raw_image: Path, *, run=None) -> Path:
    """Compress a finished image with `xz -T0` (all cores) into `<image>.xz` and return that path; the raw file is
    removed by xz once the compressed one is complete, so a failure leaves the raw image where it was."""
    (run or _run)("xz", "-T0", "-f", str(raw_image))
    return raw_image.with_name(raw_image.name + ".xz")


def write_image_sidecars(
    output_path: Path,
    installed: tuple[str, ...],
    *,
    base_image: BaseImageSource,
    uncompressed_sha256: str | None = None,
) -> tuple[Path, Path]:
    """Write `<image>.sha256` (the `sha256sum` format, so `sha256sum -c` checks the image) and `<image>.manifest.json`
    (what is in the image: the base image, the installed projects with the content hash of each, and the builder version)
    next to a finished image. For a compressed image `uncompressed_sha256` is the hash of the raw image inside it.
    Returns the two paths."""
    from . import __version__

    digest = _file_sha256(output_path)
    checksum_path = output_path.with_name(output_path.name + ".sha256")
    checksum_path.write_text(f"{digest}  {output_path.name}" + chr(10), encoding="utf-8")
    projects = []
    for item in installed:
        name_version, _, content_hash = item.partition("#sha256:")
        name, _, version_text = name_version.partition("@")
        projects.append({"name": name, "version": version_text, "content_sha256": content_hash})
    manifest = {
        "image": output_path.name,
        "image_sha256": digest,
        "image_size_bytes": output_path.stat().st_size,
        "base_image": {"label": base_image.label, "url": base_image.url, "sha256": base_image.sha256},
        "projects": projects,
        "builder_version": __version__,
    }
    if uncompressed_sha256:
        manifest["image_uncompressed_sha256"] = uncompressed_sha256
    manifest_path = output_path.with_name(output_path.name + ".manifest.json")
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + chr(10), encoding="utf-8")
    return checksum_path, manifest_path


def extend_image_file(raw_image: Path, grow_mb: int) -> None:
    """Make the raw image `grow_mb` MiB larger (the new space is a hole in the file until something is written there).
    The official image is made to fit a small card: with the `venv`, `node_modules` and `target` folders of dozens of
    projects installed into it, the root file system would run out of room. The partition and the file system are grown by
    `grow_root_partition` once the image is attached to a loop device."""
    if grow_mb <= 0:
        raise ImageBuildError("the growth of the image must be greater than zero")
    new_size = raw_image.stat().st_size + grow_mb * 1024 * 1024
    with open(raw_image, "r+b") as handle:
        handle.truncate(new_size)


@dataclass(frozen=True)
class PartitionLayout:
    """Which partitions of the base image hold the boot files and the root file system (numbered from 1 as the partition table lists them).
    The Raspberry Pi OS image of the default platform is `boot=1, root=2`; `boot=0` is an image with no separate boot partition (the boot files
    are inside the root file system), in which case a first-boot configuration, which is written on the boot partition, cannot be carried."""

    boot: int = 1
    root: int = 2

    def __post_init__(self) -> None:
        if self.root < 1 or self.boot < 0 or self.boot == self.root:
            raise ImageBuildError(f"the partition layout is not valid (boot={self.boot}, root={self.root}): root is a partition number from 1 and boot is another one, or 0 for none")

    def numbers(self) -> tuple[int, ...]:
        """The partition numbers that must exist as device nodes before anything is mounted."""
        return (self.boot, self.root) if self.boot else (self.root,)


DEFAULT_LAYOUT = PartitionLayout()


def grow_root_partition(loop_dev: str, layout: PartitionLayout = DEFAULT_LAYOUT) -> None:
    """Grow the root partition (partition 2 of the Raspberry Pi OS image) of the attached image to the end of the (extended) file and its ext4 file
    system with it: `parted resizepart`, a forced `e2fsck` (required by `resize2fs`; exit code 1 only means that it repaired something) and `resize2fs`."""
    _run("parted", "--script", loop_dev, "resizepart", str(layout.root), "100%")
    _wait_for_partitions(loop_dev, partitions=layout.numbers())
    check = subprocess.run(["e2fsck", "-f", "-y", f"{loop_dev}p{layout.root}"], check=False, stdin=subprocess.DEVNULL)
    if check.returncode not in (0, 1):
        raise ImageBuildError(f"e2fsck of the root partition failed (exit {check.returncode}); the image was not grown")
    _run("resize2fs", f"{loop_dev}p{layout.root}")


def _wait_for_partitions(loop_device: str, *, partitions: tuple[int, ...] = (1, 2), timeout_seconds: float = 15.0, sleep=None, exists=None) -> None:
    """losetup --partscan returns before udev has created /dev/loopNp1 and p2; mounting at once
    fails now and then with "special device does not exist". Waits (bounded) for the nodes of the partitions that will be used."""
    import time

    sleep = sleep or time.sleep
    exists = exists or (lambda path: Path(path).exists())
    if shutil.which("udevadm"):
        subprocess.run(["udevadm", "settle", "--timeout=10"], check=False, stdin=subprocess.DEVNULL)
    waited = 0.0
    wanted = tuple(f"{loop_device}p{number}" for number in partitions)
    while not all(exists(path) for path in wanted):
        if waited >= timeout_seconds:
            missing = [path for path in wanted if not exists(path)]
            raise ImageBuildError(f"the partition device(s) {', '.join(missing)} did not appear after {timeout_seconds:.0f}s")
        sleep(0.2)
        waited += 0.2


def _run(*command: str, timeout: float | None = None, **kwargs) -> subprocess.CompletedProcess:
    # No step of the pipeline may wait for a person: a project's build.sh ends with a "press Enter"
    # prompt when its stdin is a terminal, which would hold the build until the timeout.
    kwargs.setdefault("stdin", subprocess.DEVNULL)
    return subprocess.run(command, check=True, timeout=timeout, **kwargs)


class ChrootEnvironment:
    """What a chrooted build needs besides the files: /proc, /sys, /dev and /dev/pts, and a working
    resolv.conf, so that `pip install`, `npm ci` or `go mod download` can resolve names and tools
    can read /proc.

    The pseudo file systems are mounted under the rootfs and unmounted in reverse order by
    `unmount()` (which reports what failed instead of raising); the /dev binds are made
    `rslave` so that unmounting them can never propagate back to the host. The host's DNS
    configuration is copied into the rootfs (preferring the real servers of systemd-resolved over
    its 127.0.0.53 stub, which does not exist inside the chroot) and the file that was there is put
    back by `unmount()`, so the image does not ship the build host's resolvers.
    """

    HOST_RESOLV_CANDIDATES = ("/run/systemd/resolve/resolv.conf", "/etc/resolv.conf")
    SAVED_SUFFIX = ".hydra-build-saved"

    def __init__(self, rootfs: Path, run=None, host_resolv: tuple[str, ...] | None = None) -> None:
        self.rootfs = rootfs
        self._run = run  # None: the module's _run, looked up at the moment of use
        self._host_resolv = host_resolv if host_resolv is not None else self.HOST_RESOLV_CANDIDATES
        self._mounted: list[Path] = []
        self._resolv_installed = False
        self._resolv_backup_kind: str | None = None  # "moved" (there was something) or "none"

    def _do(self, *command: str) -> None:
        (self._run or _run)(*command)

    def _mount(self, *command: str, target: Path) -> None:
        target.mkdir(parents=True, exist_ok=True)
        self._do("mount", *command, str(target))
        self._mounted.append(target)

    # What the chroot gets of the devices of the machine. The build scripts of every project run here as root: they get no disk.
    DEVICE_NODES = ("null", "zero", "full", "random", "urandom", "tty")

    def _mount_dev(self) -> None:
        dev = self.rootfs / "dev"
        self._mount("-t", "tmpfs", "-o", "mode=755,nosuid", "tmpfs", target=dev)
        for name in self.DEVICE_NODES:
            node = dev / name
            node.touch()
            self._do("mount", "--bind", f"/dev/{name}", str(node))
            self._mounted.append(node)
        self._mount("-t", "devpts", "-o", "newinstance,ptmxmode=0666,mode=0620", "devpts", target=dev / "pts")
        self._mount("-t", "tmpfs", "-o", "mode=1777,nosuid,nodev", "tmpfs", target=dev / "shm")
        for target, link in (("pts/ptmx", "ptmx"), ("/proc/self/fd", "fd"), ("/proc/self/fd/0", "stdin"), ("/proc/self/fd/1", "stdout"), ("/proc/self/fd/2", "stderr")):
            self._do("ln", "-sfn", target, str(dev / link))

    def mount(self) -> None:
        """Mounts everything; on a failure undoes what was done and raises ImageBuildError."""
        try:
            self._install_resolv_conf()
            self._mount("-t", "proc", "proc", target=self.rootfs / "proc")
            self._mount("-t", "sysfs", "sysfs", target=self.rootfs / "sys")
            self._mount_dev()
        except (subprocess.CalledProcessError, OSError) as exc:
            problems = self.unmount()
            detail = f" (and then: {'; '.join(problems)})" if problems else ""
            raise ImageBuildError(f"the chroot could not be prepared: {exc}{detail}") from exc

    def _install_resolv_conf(self) -> None:
        source = next((Path(c) for c in self._host_resolv if Path(c).is_file()), None)
        if source is None:
            raise ImageBuildError("the host has no resolv.conf to give the chroot name resolution")
        target = self.rootfs / "etc" / "resolv.conf"
        saved = target.with_name(target.name + self.SAVED_SUFFIX)
        target.parent.mkdir(parents=True, exist_ok=True)
        if os.path.lexists(target):
            os.replace(target, saved)  # a symlink (systemd-resolved stub) is kept as it is
            self._resolv_backup_kind = "moved"
        else:
            self._resolv_backup_kind = "none"
        shutil.copyfile(source, target)
        self._resolv_installed = True

    def _restore_resolv_conf(self) -> list[str]:
        problems: list[str] = []
        if not self._resolv_installed:
            return problems
        target = self.rootfs / "etc" / "resolv.conf"
        saved = target.with_name(target.name + self.SAVED_SUFFIX)
        try:
            target.unlink(missing_ok=True)
            if self._resolv_backup_kind == "moved" and os.path.lexists(saved):
                os.replace(saved, target)
        except OSError as exc:
            problems.append(f"resolv.conf could not be put back: {exc}")
        self._resolv_installed = False
        return problems

    def unmount(self) -> list[str]:
        """Unmounts in reverse order and restores resolv.conf; returns what failed (empty when clean)."""
        problems: list[str] = []
        while self._mounted:
            target = self._mounted.pop()
            try:
                self._do("umount", str(target))
            except (subprocess.CalledProcessError, OSError) as exc:
                problems.append(f"umount {target} failed: {exc}")
        problems.extend(self._restore_resolv_conf())
        return problems


UNSIGNED_PHASE = "warning-unsigned"
UNSIGNED_WARNING = (
    "WARNING: the components of this image are NOT checked against a signature. They are cloned from GitHub at the commits of the plan; "
    "whoever controls those repositories controls what runs on the device. Build from a signed profile (profile-build --require-signed) to fix what goes in."
)


def output_refusal(output_path: Path, *, compress: bool, overwrite: bool) -> str:
    """Why the finished image may not be written there, or "". A disk (`/dev/sdX`) or anything else that is not a plain file is never written, and a
    file that exists is replaced only when `overwrite` was asked for."""
    targets = [output_path, output_path.with_name(output_path.name + ".xz")] if compress else [output_path]
    for target in targets:
        if os.path.splitdrive(os.path.abspath(target))[1].replace(os.sep, "/").startswith("/dev/"):
            return f"{target} is a device: the image is written to a file, and flashed to a disk by you afterwards"
        if not os.path.lexists(target):
            continue
        if target.is_symlink() or not target.is_file():
            return f"{target} exists and is not a plain file: choose another output"
        if not overwrite:
            return f"{target} exists already: choose another output, or ask to overwrite it (--overwrite)"
    return ""


def promote_image(raw_image: Path, output_path: Path) -> None:
    """The finished image arrives under a temporary name beside the output and takes it with a rename: a cut or a full disk leaves what was there."""
    partial = output_path.with_name(output_path.name + ".partial")
    partial.unlink(missing_ok=True)
    try:
        shutil.move(str(raw_image), str(partial))
        os.replace(partial, output_path)
    finally:
        partial.unlink(missing_ok=True)


def restrict_to_owner(path: Path) -> None:
    """0600 for an image that carries the first-boot secrets. A build run with sudo gives the file to the person who asked for it, who has to read it."""
    uid, gid = os.environ.get("SUDO_UID", ""), os.environ.get("SUDO_GID", "")
    if uid.isdigit() and gid.isdigit() and hasattr(os, "chown"):
        os.chown(path, int(uid), int(gid))
    os.chmod(path, 0o600)


def build_image(
    *,
    source: BaseImageSource,
    plan: EcosystemPlan,
    firstboot: FirstBootConfig | None,
    work_dir: Path,
    output_path: Path,
    progress=None,
    project_timeout_seconds: float | None = DEFAULT_PROJECT_TIMEOUT_SECONDS,
    grow_mb: int = 0,
    public_image: bool = False,
    compress: bool = False,
    corpus_bundle: Path | None = None,
    corpus_public_key: str | None = None,
    platform_commands: tuple[tuple[str, ...], ...] = (),
    layout: PartitionLayout = DEFAULT_LAYOUT,
    signed_plan: bool = False,
    overwrite: bool = False,
) -> BuildResult:
    """The real end-to-end pipeline. `progress`, if given, is called with a
    BuildProgress at each real phase transition - never a fake percentage,
    just the phase this call has actually reached.

    this function always returns a real `BuildResult`, never
    raises `ImageBuildError` past itself - a per-project install failure
    (a missing commit SHA, a diverged version, a missing required
    resource) is caught here and reported as `ok=False`, the same as a
    cleanup failure or a leaked secret already were. The real
    umount/losetup cleanup still runs unconditionally either way (see the
    `finally` block below); only promotion (moving the finished raw image
    to `output_path`) is ever skipped on a real failure.

    Each ecosystem project in `plan` is cloned at its own real pinned
    version tag/commit and built by running ITS OWN build.sh with the
    target rootfs's own real interpreter (chrooted) - this function never
    reimplements a single project's own build steps."""
    if layout.boot == 0 and firstboot is not None:
        return BuildResult(ok=False, error="this image has no boot partition (platform.partitions.boot is 0), and the first-boot configuration is written on it: build it without one")
    if public_image and firstboot is not None:
        # A first-boot script carries the Wi-Fi password and the account hash in clear on the boot partition.
        return BuildResult(
            ok=False,
            error="a public image cannot carry a first-boot configuration (firstrun.sh holds the Wi-Fi password and the account hash): build it without one",
        )
    refusal = output_refusal(output_path, compress=compress, overwrite=overwrite)
    if refusal:
        return BuildResult(ok=False, error=refusal)
    verified_corpus = None
    if corpus_bundle is not None:
        # A documentation corpus goes into the image only if the release signature verifies against the trusted public key; this runs before anything is downloaded or mounted.
        if not corpus_public_key:
            return BuildResult(ok=False, error="a documentation corpus needs the public key of the release signature (--corpus-public-key): an unchecked corpus is not put in an image")
        try:
            verified_corpus = verify_signed_corpus(corpus_bundle, corpus_public_key)
        except CorpusDeliveryError as exc:
            return BuildResult(ok=False, error=f"the documentation corpus was refused: {exc}")
    check = check_build_platform()
    if not check.ok:
        return BuildResult(ok=False, error=check.reason, platform_check=check)
    preflight = check_build_preflight(source=source, plan=plan, work_dir=work_dir, grow_mb=grow_mb, compress=compress)
    if not preflight.ok:
        return BuildResult(ok=False, error=preflight.reason, platform_check=preflight)

    def report(phase: str, detail: str = "") -> None:
        if progress is not None:
            progress(BuildProgress(phase, detail))

    if not signed_plan:
        # Said first, before an hour of work: what goes into this image is checked against a commit hash only, never against a signature.
        report(UNSIGNED_PHASE, UNSIGNED_WARNING)

    # Everything before the first mount runs inside this guard: a bad first-boot setting is found
    # BEFORE an hour of downloading and installing, and a failed download, decompression or loop
    # device is reported as a failed build instead of an exception, with no half-downloaded file left.
    try:
        if firstboot is not None:
            build_boot_partition_patch(firstboot)
        work_dir.mkdir(parents=True, exist_ok=True)
        report("download", source.label)
        image_path = fetch_base_image(source, work_dir)

        report("decompress")
        raw_image = work_dir / image_path.with_suffix("").name
        if image_path.suffix == ".xz":
            uncompressed_size = _xz_uncompressed_size(image_path)
            if uncompressed_size is not None:
                _require_free_space(work_dir, uncompressed_size, f"decompressing {image_path.name}")
            # No -k (keep the compressed source): with it, a successful
            # decompress would leave BOTH the .xz and the full raw .img
            # sitting in work_dir for the rest of the build - on a host as
            # space-constrained as the real CM5, that's the difference
            # between the mount/install phase that follows having room to
            # work and it not. Without -k, xz removes the now-redundant .xz itself once decompression
            # succeeds (never before - a failed decompress still leaves the
            # real source in place to retry from).
            _run("xz", "-d", "-f", str(image_path))
        else:
            raw_image = image_path

        mount_root = work_dir / "mnt"
        boot_mount = mount_root / "boot"
        rootfs_mount = mount_root / "rootfs"
        if layout.boot:
            boot_mount.mkdir(parents=True, exist_ok=True)
        rootfs_mount.mkdir(parents=True, exist_ok=True)

        if grow_mb > 0:
            report("grow", f"{grow_mb} MiB")
            extend_image_file(raw_image, grow_mb)

        report("mount")
        loop_dev = _run("losetup", "--find", "--show", "--partscan", str(raw_image), capture_output=True, text=True).stdout.strip()
        if grow_mb > 0:
            try:
                _wait_for_partitions(loop_dev, partitions=layout.numbers())
                grow_root_partition(loop_dev, layout)
            except BaseException:
                subprocess.run(["losetup", "-d", loop_dev], check=False)
                raise
    except (ImageBuildError, FirstBootConfigError, subprocess.CalledProcessError, subprocess.TimeoutExpired, urllib.error.URLError, OSError) as exc:
        for leftover in work_dir.glob("*.part"):
            leftover.unlink(missing_ok=True)
        return BuildResult(ok=False, error=str(exc))
    try:
        installed: list[str] = []
        install_error: str | None = None
        secret_findings: list[str] = []
        # What was really mounted: a mount that failed is not unmounted again below (that would only add a second, misleading error).
        mounted_partitions: list[tuple[str, Path]] = []
        chroot_env = ChrootEnvironment(rootfs_mount)
        try:
            _wait_for_partitions(loop_dev, partitions=layout.numbers())
            if layout.boot:
                _run("mount", f"{loop_dev}p{layout.boot}", str(boot_mount))
                mounted_partitions.append(("umount boot", boot_mount))
            _run("mount", f"{loop_dev}p{layout.root}", str(rootfs_mount))
            mounted_partitions.append(("umount rootfs", rootfs_mount))
        except (ImageBuildError, subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
            # a partition that never appears or does not mount is a failed build, reported as one, never an exception out of this function
            install_error = f"the image could not be mounted: {exc}"
        if install_error is None:
            try:
                chroot_env.mount()
            except ImageBuildError as exc:
                install_error = str(exc)
        report("install", f"{len(plan)} ecosystem project(s)")
        for entry in (plan.entries if install_error is None else ()):
            report("install", entry.name)
            # `_install_one_project` raising
            # `ImageBuildError` (a missing commit SHA, a diverged
            # version, a missing required resource - every one a REAL,
            # already-tested refusal) is caught here, not propagated past
            # this whole function: `build_image()` must return the
            # documented `BuildResult` its own signature promises, because
            # `main.py`'s own CLI command has no try/except around this
            # call, so a mid-build failure (or an equivalent cancellation
            # raised from inside `progress()`) would crash the whole CLI
            # with a raw traceback instead of the documented
            # `BUILD_FAILED error=...` exit-1 path. It is handled like a
            # cleanup failure or a leaked secret: reported as a real,
            # honest `BuildResult(ok=False, ...)`, installed(so-far)
            # preserved, the raw image never promoted - and the loop
            # stops, so the `finally` block's own umount/losetup cleanup
            # still runs.
            try:
                real_version = _install_one_project(entry, rootfs_mount, timeout_seconds=project_timeout_seconds, sdk_commit_sha=plan.sdk_commit_sha)
            except (ImageBuildError, subprocess.CalledProcessError) as exc:
                # A real, unrelated subprocess failure (git over a flaky
                # connection, chroot hitting a disk-full host) is just as
                # real a reason to stop here as one of
                # _install_one_project's own explicit refusals - `_run()`
                # itself raises `subprocess.CalledProcessError` for that
                # (`check=True`), never `ImageBuildError`.
                install_error = f"{entry.name}: {exc}"
                break
            except subprocess.TimeoutExpired as exc:
                # Real per-submodule timeout, not an unbounded hang: a
                # project's own clone/checkout/chrooted build.sh step that
                # runs past `project_timeout_seconds` is stopped and
                # reported as a clear, named failure - never a build that
                # just silently never returns, with no way for an operator
                # (local or over the SSH-driven remote build in
                # qt_gui.py's own _start_remote_build) to tell a real hang
                # apart from real, slow progress.
                install_error = f"{entry.name}: timed out after {exc.timeout:.0f}s running {' '.join(exc.cmd)!r}"
                break
            # a real content hash of what actually landed on disk,
            # not just the version string _install_one_project already
            # confirmed matches the plan - see _hash_directory_tree's own
            # docstring for exactly what this does and does not prove.
            tree_hash = _hash_directory_tree(rootfs_mount / "opt" / "hydra-umc" / entry.name.lower())
            installed.append(f"{entry.name}@{real_version}#sha256:{tree_hash}")
            try:
                link_checkout_for_installers(rootfs_mount, entry.name)
            except (ImageBuildError, OSError) as exc:
                install_error = f"{entry.name}: {exc}"
                break

        if install_error is None and platform_commands:
            report("platform", f"{len(platform_commands)} command(s) of the platform")
            for platform_command in platform_commands:
                try:
                    _run("chroot", str(rootfs_mount), "/usr/bin/env", "DEBIAN_FRONTEND=noninteractive", *platform_command, timeout=project_timeout_seconds, env=chroot_environment())
                except (subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as exc:
                    install_error = f"the platform command {' '.join(platform_command)!r}: {exc}"
                    break

        if install_error is None:
            try:
                write_deploy_record(rootfs_mount, installed)
            except (ImageBuildError, OSError) as exc:
                install_error = f"the deployment record of the image: {exc}"

        if install_error is None and verified_corpus is not None:
            report("corpus", f"corpus {verified_corpus.release}, signature verified")
            try:
                install_signed_corpus(rootfs_mount, verified_corpus)
            except (CorpusDeliveryError, OSError) as exc:
                install_error = f"the documentation corpus: {exc}"

        if install_error is None:
            if firstboot is not None:
                report("firstboot-config")
                _write_firstboot_config(build_boot_partition_patch(firstboot), boot_mount)

            report("secret-scan")
            secret_findings = scan_for_leaked_secrets(
                rootfs_mount, boot_mount=boot_mount if public_image and layout.boot else None, public_image=public_image
            )

        report("unmount")
    finally:
        # `check=False` here would let a real umount/
        # losetup failure pass silently - the function would go on to
        # promote (move + report ok=True) an image whose own loop device
        # or mount could still be active. So every real exit code and
        # stderr is captured, and a failure here stops promotion
        # entirely (see below) instead of being swallowed.
        cleanup_errors: list[str] = list(chroot_env.unmount()) if "chroot_env" in locals() else []
        for label, command in (
            *((label, ["umount", str(mount_point)]) for label, mount_point in mounted_partitions),
            ("losetup -d", ["losetup", "-d", loop_dev]),
        ):
            result = subprocess.run(command, check=False, capture_output=True, text=True)
            if result.returncode != 0:
                cleanup_errors.append(
                    f"{label} failed (exit {result.returncode}): {(result.stderr or result.stdout).strip()}"
                )

    if cleanup_errors:
        # Never promote a raw image whose mount/loop device might still
        # be active - the raw image is left in work_dir (not moved to
        # output_path) so an operator can inspect the real state instead
        # of flashing something this process itself could not confirm
        # was cleanly finished. `installed` is still reported: those
        # projects genuinely were installed before cleanup failed.
        return BuildResult(
            ok=False,
            error="image build completed but cleanup failed - the image was NOT promoted: " + "; ".join(cleanup_errors),
            installed=tuple(installed),
            secret_findings=tuple(secret_findings),
        )

    if install_error is not None:
        # same real "never promote, report what genuinely
        # finished" contract as a cleanup failure or a leaked secret -
        # the loop/mount are already known-clean at this point (the
        # `finally` block above already ran and reported no
        # cleanup_errors), only the install itself stopped partway
        # through.
        return BuildResult(
            ok=False,
            error=f"image build failed and was NOT promoted: {install_error}",
            installed=tuple(installed),
        )

    if secret_findings:
        # never promote an image with a real secret still in it -
        # left in work_dir (not moved to output_path) for the same
        # "an operator inspects the real state" reason cleanup failures
        # above already use. Scanned BEFORE unmount (rootfs_mount is
        # still a live, real mount point at that point), gated here
        # AFTER unmount succeeds, so a real finding is reported alongside
        # a clean unmount, not confused with a cleanup failure.
        return BuildResult(
            ok=False,
            error="image build completed but leaked secret(s) were found - the image was NOT promoted: "
            + "; ".join(secret_findings),
            installed=tuple(installed),
            secret_findings=tuple(secret_findings),
        )

    report("finalize", str(output_path))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    refusal = output_refusal(output_path, compress=False, overwrite=overwrite)  # an hour later: what is there now counts
    if refusal:
        return BuildResult(ok=False, error=f"the image was NOT promoted: {refusal}", installed=tuple(installed))
    if firstboot is not None:
        restrict_to_owner(raw_image)
    promote_image(raw_image, output_path)
    try:
        uncompressed_digest = None
        if compress:
            report("compress", output_path.name)
            uncompressed_digest = _file_sha256(output_path)
            output_path = compress_image(output_path)
            if firstboot is not None:
                restrict_to_owner(output_path)
        write_image_sidecars(output_path, tuple(installed), base_image=source, uncompressed_sha256=uncompressed_digest)
    except (OSError, subprocess.CalledProcessError) as exc:
        return BuildResult(
            ok=False,
            output_path=output_path,
            error=f"image built but its checksum and content manifest could not be written: {exc}",
            installed=tuple(installed),
        )

    return BuildResult(ok=True, output_path=output_path, installed=tuple(installed))


_WPA_PSK_RE = re.compile(r'\bpsk\s*=\s*"')
_NM_PSK_RE = re.compile(r"^\s*psk\s*=", re.MULTILINE)


def _real_home_directories(rootfs_mount: Path) -> list[Path]:
    """Every real home directory this scan checks - root's own plus
    whatever exists under /home. A fresh, never-provisioned image
    legitimately has neither populated, so a missing directory here is
    never itself a finding."""
    homes = [rootfs_mount / "root"]
    home_dir = rootfs_mount / "home"
    if home_dir.is_dir():
        homes.extend(entry for entry in home_dir.iterdir() if entry.is_dir())
    return homes


# Files of the boot partition that carry credentials in clear (first-boot script, Wi-Fi, account, cloud-init seed).
_BOOT_SECRET_FILES = ("firstrun.sh", "wpa_supplicant.conf", "userconf.txt", "userconf", "custom.toml", "user-data", "network-config")


# Files of a home directory that hold a token or a password of the person who wrote them.
_CREDENTIAL_FILES = (".netrc", ".git-credentials", ".config/gh/hosts.yml", ".npmrc")


def _scan_identity_and_credentials(rootfs_mount: Path) -> list[str]:
    """What must not be the same on every card made from a published image: the identity of the machine, and the credentials of whoever built it."""
    findings = [f"{key}: a private SSH host key (every card would share it)" for key in sorted((rootfs_mount / "etc" / "ssh").glob("ssh_host_*_key"))]
    machine_id = rootfs_mount / "etc" / "machine-id"
    if machine_id.is_file() and machine_id.read_text(encoding="utf-8", errors="replace").strip() not in ("", "uninitialized"):
        findings.append(f"{machine_id}: a machine identifier (every card would share it)")
    for home in _real_home_directories(rootfs_mount):
        for name in _CREDENTIAL_FILES:
            candidate = home / name
            if not candidate.is_file():
                continue
            # an .npmrc is only settings unless it carries a token or a password
            if name == ".npmrc" and not re.search(r"_auth|_password", candidate.read_text(encoding="utf-8", errors="replace")):
                continue
            findings.append(f"{candidate}: a file with credentials")
    return findings


def _scan_public_image_extras(rootfs_mount: Path, boot_mount: Path | None) -> list[str]:
    """The extra checks of an image meant to be distributed: the boot partition and the installed projects."""
    findings: list[str] = []
    if boot_mount is not None:
        for name in _BOOT_SECRET_FILES:
            candidate = boot_mount / name
            if candidate.is_file():
                findings.append(f"{candidate}: a boot-partition file that carries credentials in clear")
    projects = rootfs_mount / "opt" / "hydra-umc"
    if projects.is_dir():
        for env_file in sorted(projects.rglob(".env")):
            if env_file.is_file():
                findings.append(f"{env_file}: a real .env file in an installed project")
        for project in sorted(entry for entry in projects.iterdir() if entry.is_dir()):
            data_dir = project / "data"
            if data_dir.is_dir() and any(child.is_file() for child in data_dir.rglob("*")):
                findings.append(f"{data_dir}: generated data inside an installed project")
    return findings


def scan_for_leaked_secrets(
    rootfs_mount: Path, *, boot_mount: Path | None = None, public_image: bool = False
) -> list[str]:
    """C15 (this project's own real security gap): a real, read-only scan
    of the mounted rootfs for secret-bearing paths that must never end up
    in a publicly distributed image - the ONLY inventory/secret check
    this build pipeline had before this function was integrity-of-INPUT
    (the base image's own official checksum) - nothing ever looked at
    what the build itself left behind in the output.

    Returns a list of real, human-readable findings (an empty list is a
    real, clean result, not "not scanned"). Deliberately narrow and
    explicit - the same fixed-shapes-not-a-heuristic principle
    `knowledge/redaction.py`-style modules elsewhere in this ecosystem
    already use - never a fuzzy "looks secret enough" pattern that would
    flag or miss the wrong things.
    """
    findings: list[str] = []

    wpa_conf = rootfs_mount / "etc" / "wpa_supplicant" / "wpa_supplicant.conf"
    if wpa_conf.is_file():
        text = wpa_conf.read_text(encoding="utf-8", errors="replace")
        if _WPA_PSK_RE.search(text):
            findings.append(f"{wpa_conf}: a real Wi-Fi psk in wpa_supplicant.conf")

    nm_connections = rootfs_mount / "etc" / "NetworkManager" / "system-connections"
    if nm_connections.is_dir():
        for connection_file in sorted(nm_connections.iterdir()):
            if not connection_file.is_file():
                continue
            text = connection_file.read_text(encoding="utf-8", errors="replace")
            if _NM_PSK_RE.search(text):
                findings.append(f"{connection_file}: a real Wi-Fi psk in a NetworkManager connection profile")

    for home in _real_home_directories(rootfs_mount):
        ssh_dir = home / ".ssh"
        if ssh_dir.is_dir():
            for key_file in sorted(ssh_dir.iterdir()):
                if not key_file.is_file() or key_file.suffix == ".pub":
                    continue
                try:
                    head = key_file.read_bytes()[:64]
                except OSError:
                    continue
                if b"PRIVATE KEY" in head:
                    findings.append(f"{key_file}: a real private key")

        for history_name in (".bash_history", ".zsh_history"):
            history_file = home / history_name
            if history_file.is_file() and history_file.stat().st_size > 0:
                findings.append(f"{history_file}: a real, non-empty shell history file")

        for env_file in sorted(home.rglob(".env")):
            if env_file.is_file():
                findings.append(f"{env_file}: a real .env file")

    # An image meant to be distributed is also checked on its boot partition and in the installed projects.
    if public_image:
        findings.extend(_scan_public_image_extras(rootfs_mount, boot_mount))
        findings.extend(_scan_identity_and_credentials(rootfs_mount))

    return findings


# Byproducts that differ between two builds of byte-identical sources and
# so must not decide whether two builds match: the checkout's own git
# metadata (index and reflog carry clone-time timestamps), and Python
# bytecode caches (each .pyc embeds its source file's modification time).
# Two real builds from one frozen profile differed ONLY in these paths;
# every source file, dependency file and script was identical.
_NONDETERMINISTIC_DIRS = frozenset({".git", "__pycache__", ".pytest_cache"})


def _is_nondeterministic_artifact(relative: Path) -> bool:
    return relative.suffix == ".pyc" or any(part in _NONDETERMINISTIC_DIRS for part in relative.parts)


def _hash_directory_tree(path: Path) -> str:
    """real, output-side inventory hashing -
    found completely missing (not just untested): the built image's own
    inventory only ever recorded `name@version` as free text, with nothing
    tying that claim to what was ACTUALLY installed on disk. A build that
    installed the right version but a corrupted/tampered/partial copy of
    it would report exactly the same inventory line as a clean one.

    Deterministic content hash over every real file under `path`: each
    file's own path (relative to `path`, POSIX-separated so this is stable
    across a Linux build host regardless of directory walk order) paired
    with its own real SHA-256, sorted by path, all concatenated into one
    buffer that is itself SHA-256'd - two directory trees hash identically
    if and only if they contain the exact same real files with the exact
    same real content at the exact same real relative paths. This is a
    real, custom hash - not `git hash-object`/tree-object compatible (no
    git object database is involved here, and file mode bits are
    deliberately not part of the input - a mode-only change on an
    installed project's own build output has never been this check's real
    concern), stated honestly rather than implied.

    Git metadata, `__pycache__`/`.pyc` and `.pytest_cache` are left out of
    the hash (see `_NONDETERMINISTIC_DIRS`): they vary between otherwise
    identical builds, so counting them made every rebuild look different.

    Symlinks are hashed by their real target string (never followed) so a
    symlink pointing outside `path` can never pull arbitrary host content
    into the hash, and a broken/dangling symlink never raises.
    """
    entries: list[tuple[str, str]] = []
    for file_path in path.rglob("*"):
        if _is_nondeterministic_artifact(file_path.relative_to(path)):
            continue
        if file_path.is_symlink():
            relative = file_path.relative_to(path).as_posix()
            entries.append((relative, f"symlink:{os.readlink(file_path)}"))
        elif file_path.is_file():
            relative = file_path.relative_to(path).as_posix()
            digest = hashlib.sha256()
            with file_path.open("rb") as handle:
                for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                    digest.update(chunk)
            entries.append((relative, digest.hexdigest()))
    entries.sort(key=lambda item: item[0])
    tree_digest = hashlib.sha256()
    for relative, file_hash in entries:
        tree_digest.update(relative.encode("utf-8"))
        tree_digest.update(b"\0")
        tree_digest.update(file_hash.encode("utf-8"))
        tree_digest.update(b"\n")
    return tree_digest.hexdigest()


def verify_installed_resources(project_root: Path, required_resources: tuple[str, ...]) -> tuple[str, ...]:
    """("Verificacion del contenido distribuido fuera del checkout"):
    a real, minimal check that every resource a human curated as required
    for THIS profile (profile_manifest.set_required_resources()) actually
    exists on disk under `project_root` - a project's own build.sh runs
    fresh inside the target rootfs on every build, so a UI asset or
    runtime module it silently stopped producing is otherwise invisible
    until something tries to use it on real hardware, image already
    flashed. Returns the tuple of MISSING relative paths (empty tuple
    means every declared resource is present) - never raises itself, so
    a caller can decide how to report a real gap (see _install_one_project's
    own real ImageBuildError below).

    Deliberately just `Path.exists()` per declared relative path, nothing
    heavier: this project's own real point is catching an OMITTED resource, not
    validating its content (that's what _hash_directory_tree's own C15
    tree hash already covers, over whatever DID get installed)."""
    missing = tuple(
        resource for resource in required_resources if not (project_root / resource).exists()
    )
    return missing


_COMMIT_SHA_RE = re.compile(r"[0-9a-f]{40}")
_GIT_URL_RE = re.compile(r"https://github\.com/JuanenRac/[A-Za-z0-9._-]+(?:\.git)?")

_SDK_DISTRIBUTION = "hydra-umc-sdk"
_SDK_CHECKOUT_NAME = "hydra-umc-sdk"
_SDK_PYTHON_SRC = "clients/python/src"


def _ensure_sdk_importable(target: Path, rootfs_mount: Path, *, timeout_seconds: float | None = None, sdk_commit_sha: str | None = None) -> bool:
    """Make the shared Python SDK importable inside the image when a project needs it.

    A project that declares `hydra-umc-sdk` in its pyproject runs its tests
    from its own `build.sh` inside the chroot, where nothing installed the
    SDK: the build failed with `No module named hydra_umc_sdk` and no
    profile containing a bridge could be built. The SDK checkout is cloned
    once into the image and a `.pth` file puts its Python sources on the
    system interpreter's path. Returns True when the project needed it.
    """
    pyproject = target / "pyproject.toml"
    if not pyproject.is_file() or _SDK_DISTRIBUTION not in pyproject.read_text(encoding="utf-8", errors="replace"):
        return False
    sdk_checkout = rootfs_mount / "opt" / "hydra-umc" / _SDK_CHECKOUT_NAME
    if not sdk_checkout.is_dir():
        from .ecosystem_plan import _git_url

        if not sdk_commit_sha and os.environ.get("HYDRA_UMC_REBUILDER_ALLOW_UNPINNED_SDK", "").strip() != "1":
            raise ImageBuildError(
                "the SDK has no commit to be installed at: the image would hold whatever its default branch holds. Resolve it (or freeze a profile again); "
                "HYDRA_UMC_REBUILDER_ALLOW_UNPINNED_SDK=1 builds from the default branch on purpose."
            )
        if sdk_commit_sha:
            # Pinned by the plan or the frozen profile: a full clone so that exact commit is reachable.
            _run("git", "clone", _git_url("JuanenRac", "HYDRA-UMC-SDK"), str(sdk_checkout), timeout=timeout_seconds)
            _run("git", "-C", str(sdk_checkout), "checkout", sdk_commit_sha, timeout=timeout_seconds)
        else:
            _run("git", "clone", "--depth", "1", _git_url("JuanenRac", "HYDRA-UMC-SDK"), str(sdk_checkout), timeout=timeout_seconds)
    pth_dir = rootfs_mount / "usr" / "lib" / "python3" / "dist-packages"
    pth_dir.mkdir(parents=True, exist_ok=True)
    (pth_dir / "hydra_umc_sdk.pth").write_text(f"/opt/hydra-umc/{_SDK_CHECKOUT_NAME}/{_SDK_PYTHON_SRC}" + chr(10), encoding="utf-8")
    return True


# What a build script inside the image inherits from this computer. A list of what passes, not of what is hidden: the passwords of the first boot, the token
# of GitHub and whatever else the shell holds stay outside.
CHROOT_ENVIRONMENT = ("PATH", "LANG", "LC_ALL", "LC_CTYPE", "TERM", "TZ", "http_proxy", "https_proxy", "no_proxy", "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY")


def chroot_environment(environ=None) -> dict[str, str]:
    source = os.environ if environ is None else environ
    kept = {name: source[name] for name in CHROOT_ENVIRONMENT if name in source}
    return {**kept, "HOME": "/root", "HYDRA_UMC_CI": "1"}


def _install_one_project(entry, rootfs_mount: Path, *, timeout_seconds: float | None = None, sdk_commit_sha: str | None = None) -> str:
    """Clone `entry`'s own repository at its own real, immutable pinned
    commit and run its own `build.sh` chrooted into the target rootfs -
    the same "each project owns its own build" principle CONTRIBUTING.md
    documents. Real, not a stub: left as a direct subprocess pipeline
    (git clone, checkout, then chroot .../build.sh) rather than an
    abstraction, since there is exactly one real caller and no second
    implementation to share it with yet.

    this used to `git clone --branch <mutable branch name>` - a
    real push to that branch between planning and building silently
    changed what got installed, with no way to tell after the fact.
    `entry.commit_sha` (see ecosystem_plan.resolve_commit_shas) is now
    required and checked out explicitly - a real, reproducible source, not
    a floating pointer. A full clone (not `--depth 1`) is needed so an
    arbitrary historical commit is actually reachable to check out.

    Returns the REAL, final version this project's own manifest reports
    AFTER `build.sh` ran - never the plan's own pre-fetch value, which
    build.sh's own version-bump step (this ecosystem's universal
    per-repo convention) can make stale the instant it runs, so the plan
    alone was never proof of what actually ended up in the image.
    """
    if not entry.commit_sha:
        raise ImageBuildError(
            f"{entry.name}: no real, resolved commit SHA in the plan - refusing to clone a mutable branch name into the image"
        )
    if not _COMMIT_SHA_RE.fullmatch(entry.commit_sha):
        raise ImageBuildError(f"{entry.name}: {entry.commit_sha!r} is not a full 40-character commit hash")
    if not _GIT_URL_RE.fullmatch(entry.git_url):
        raise ImageBuildError(f"{entry.name}: {entry.git_url!r} is not an https://github.com/JuanenRac/ repository URL")
    target = rootfs_mount / "opt" / "hydra-umc" / entry.name.lower()
    _run("git", "clone", entry.git_url, str(target), timeout=timeout_seconds)
    _run("git", "-C", str(target), "checkout", "--detach", entry.commit_sha, "--", timeout=timeout_seconds)
    build_script = target / "build.sh"
    if not build_script.is_file():
        raise ImageBuildError(f"{entry.name}: no build.sh found - cannot install into the image")
    _ensure_sdk_importable(target, rootfs_mount, timeout_seconds=timeout_seconds, sdk_commit_sha=sdk_commit_sha)
    relative = build_script.relative_to(rootfs_mount)
    _run(
        "chroot", str(rootfs_mount), "/bin/bash", f"/{relative.as_posix()}",
        timeout=timeout_seconds, env=chroot_environment(),
    )
    # (P1 - closing
    # this project's own documented "real, separate future work" gap): this
    # pinned commit's own build.sh is this ecosystem's real, INCREMENTAL,
    # version-bumping build script (the same one a human release runs),
    # not a non-mutating build-test.sh - it always advances
    # hydra-umc.project.json/CHANGELOG.md/the stack's own version file as
    # its own first real effect, on every single real invocation. 
    # correctly refused to silently accept that divergence, but refusing
    # ANY divergence from a script that ALWAYS diverges meant this
    # pipeline could never actually finish installing a single real
    # project - a defensive check with no real path left to succeed
    # through.
    #
    # The real fix: run build.sh exactly as-is (nothing here reimplements
    # or bypasses a project's own npm/cargo/go/pip build steps - the real
    # deployable output, whatever build.sh actually produces, lands in
    # its own gitignored path: dist/, node_modules/, target/release/,
    # build/, a compiled binary - same "delegate to each project's own
    # build script" principle as before), then restore this checkout's
    # TRACKED files back to the exact pinned commit with a plain
    # `git checkout -- .` - the same real git working tree this class
    # already owns, not a hand-rolled per-stack list of "which files hold
    # a version number" (Python/Node/Rust/Go/Android/Flutter/C each keep
    # theirs somewhere different, and that list would only ever be as
    # complete as whoever last updated it). `checkout -- .` only ever
    # touches tracked, committed paths - it cannot delete or modify the
    # real build output next to them, since that output lives in paths
    # every one of these projects' own .gitignore already excludes.
    # A project whose real build artifact is itself a TRACKED path (none
    # of this ecosystem's real projects do this today) would have that
    # artifact reverted too - a known, honest limit of this approach, not
    # a silent gap: _read_real_installed_version below still catches the
    # only case that would actually matter for THIS check (the version
    # itself failing to revert).
    _run("git", "-C", str(target), "checkout", "--", ".", timeout=timeout_seconds)
    installed_version = _read_real_installed_version(target, entry.name)
    # Safety net: if the
    # restore above somehow left the version genuinely diverged (a
    # project keeping its version in a path its own .gitignore excludes,
    # or a real git failure the checkout call's own check=True didn't
    # already raise on), this still refuses rather than installing an
    # unplanned version - it does not fire on the ordinary case a
    # real build.sh always triggers.
    if installed_version != entry.version:
        raise ImageBuildError(
            f"{entry.name}: pinned commit {entry.commit_sha} was planned at version {entry.version!r} "
            f"but reports {installed_version!r} after build.sh ran and the tracked checkout was restored - "
            "refusing to install a diverged, unplanned version into the image"
        )
    if entry.required_resources:
        # checked against the real post-build tree, AFTER build.sh
        # ran - a resource this project's own build script was supposed
        # to produce but silently stopped producing is exactly what this
        # catches, before the image is ever promoted.
        missing = verify_installed_resources(target, entry.required_resources)
        if missing:
            raise ImageBuildError(
                f"{entry.name}: missing {len(missing)} required resource(s) declared for this profile after "
                f"build.sh ran: {', '.join(missing)} - refusing to install an incomplete build into the image"
            )
    return installed_version


#: The layout the installers of HYDRA-UMC-OS (provisioning/install_*.sh) expect: they find the project they install next to the checkout of HYDRA-UMC-OS, under its
#: own repository name in capitals. The image keeps each checkout under its lower-case name (`/opt/hydra-umc/hydra-umc-server`), which is where the installed
#: programs also live in a few cases, so the capital-letter names are links in their own folder: run an installer through
#: `/opt/hydra-umc/src/HYDRA-UMC-OS/provisioning/install_<x>.sh --apply` and its `ROOT` is `/opt/hydra-umc/src`, where every project of the image is.
CHECKOUT_LINK_DIR = "src"
DEPLOY_RECORD_NAME = "deploy-plan.json"
DEPLOY_RECORD_FORMAT = "hydra-image-deploy/1"
_CHECKOUT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def link_checkout_for_installers(rootfs_mount: Path, name: str) -> Path:
    """Make `/opt/hydra-umc/src/<NAME>` a relative link to `/opt/hydra-umc/<name in lower case>` in the image. Returns the link."""
    if not _CHECKOUT_NAME.match(name):
        raise ImageBuildError(f"{name!r} is not a name the installers can find")
    folder = rootfs_mount / "opt" / "hydra-umc" / CHECKOUT_LINK_DIR
    folder.mkdir(parents=True, exist_ok=True)
    link = folder / name
    if link.is_symlink() or link.exists():
        link.unlink()
    os.symlink(Path("..") / name.lower(), link, target_is_directory=True)
    return link


def write_deploy_record(rootfs_mount: Path, installed: list[str]) -> Path:
    """Write `/opt/hydra-umc/deploy-plan.json`: which project of the image has an installer that follows the deployment contract of HYDRA-UMC-OS, and which has none.

    The image holds checkouts, not running services: nothing is installed as a service, no account or unit is made, and no unit is enabled. The record says what an operator
    (or the first-boot step they choose to add) can do next, project by project, with the table of installers of the checkout of HYDRA-UMC-OS that is in the image; when
    HYDRA-UMC-OS is not in the profile, every project says why it cannot be deployed from the image.
    """
    base = rootfs_mount / "opt" / "hydra-umc"
    table: dict = {}
    table_file = base / "hydra-umc-os" / "provisioning" / "install_plan.json"
    try:
        loaded = json.loads(table_file.read_text(encoding="utf-8"))
        table = loaded if isinstance(loaded, dict) else {}
    except (OSError, ValueError):
        table = {}
    rows = {str(row.get("source")): row for row in table.get("installers", []) if isinstance(row, dict) and row.get("source")}
    projects = []
    for item in installed:
        name, _, rest = item.partition("@")
        version = rest.partition("#")[0]
        row = rows.get(name)
        if not table:
            projects.append({"name": name, "version": version, "deployable": False, "reason": "HYDRA-UMC-OS is not in this image, so there is no table of installers"})
        elif row is None:
            projects.append({"name": name, "version": version, "deployable": False, "reason": "no installer of HYDRA-UMC-OS installs this project as a service"})
        elif row.get("contract") != table.get("supported_contract"):
            projects.append({"name": name, "version": version, "deployable": False, "contract": row.get("contract"),
                             "reason": row.get("deploy_exempt") or "its installer does not follow the deployment contract the table supports"})
        else:
            projects.append({"name": name, "version": version, "deployable": True, "installer": row.get("script"), "contract": row.get("contract"),
                             "target": row.get("target"), "unit": row.get("unit"),
                             "command": f"sudo /opt/hydra-umc/{CHECKOUT_LINK_DIR}/HYDRA-UMC-OS/provisioning/{row.get('script')} --apply"})
    record = {"format": DEPLOY_RECORD_FORMAT, "layout": f"/opt/hydra-umc/{CHECKOUT_LINK_DIR}/<NAME>", "supported_contract": table.get("supported_contract"), "projects": projects}
    path = base / DEPLOY_RECORD_NAME
    path.write_text(json.dumps(record, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    path.chmod(0o644)
    return path


def _read_real_installed_version(target: Path, name: str) -> str:
    """The real version `target`'s own `hydra-umc.project.json` reports
    right after its `build.sh` ran - see `_install_one_project`'s own
    docstring for why the plan's pre-fetch value cannot be trusted for
    this. Falls back to a clearly-labeled placeholder (never the stale
    plan value, which a caller could otherwise mistake for a real,
    verified one) if the manifest can't be read back at all."""
    manifest_path = target / "hydra-umc.project.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        version = manifest.get("version") if isinstance(manifest, dict) else None
        if isinstance(version, str) and version:
            return version
    except (OSError, ValueError):
        pass
    return f"unknown ({name}: could not read the real post-build manifest)"


def _write_firstboot_config(patch: BootPartitionPatch, boot_mount: Path) -> None:
    script_path = boot_mount / patch.firstrun_path
    script_path.write_text(patch.firstrun_sh, encoding="utf-8", newline="\n")
    script_path.chmod(0o755)
    cmdline_path = boot_mount / "cmdline.txt"
    if cmdline_path.is_file():
        current = cmdline_path.read_text(encoding="utf-8").rstrip("\n")
        cmdline_path.write_text(current + patch.cmdline_append + "\n", encoding="utf-8")
