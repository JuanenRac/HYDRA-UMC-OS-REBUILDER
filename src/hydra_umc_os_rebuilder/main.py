# =============================================================================
# HYDRA-UMC-OS-REBUILDER - CLI entry point: main.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
#
# No arguments launches the windowed GUI (qt_gui.py, PySide6/QML) - the
# default way this tool runs, matching HYDRA-UMC-UPDATER's own run.bat/.sh
# convention. `--cli <command>` runs headless, safe over SSH with no
# display and no Qt runtime installed, for scripting or a first pass on a
# machine that never gets the `gui` extra installed at all.
# =============================================================================
from __future__ import annotations

import argparse
from dataclasses import replace
import json
import os
import signal
import sys
import threading
from pathlib import Path
from typing import TYPE_CHECKING

from . import __version__, build_config, extra_commands, platforms
from .corpus_delivery import CORPUS_PUBKEY_ENV
from .ecosystem_plan import _fetch_commit_sha, fetch_ecosystem_plan, plan_summary_lines
from .firstboot_config import FirstBootConfig, WifiConfig, build_boot_partition_patch, write_boot_files
from .image_builder import DEFAULT_PROJECT_TIMEOUT_SECONDS

if TYPE_CHECKING:
    from .image_builder import BaseImageSource
from .profile_manifest import (
    ProfileManifestError,
    diff_profile,
    freeze_profile,
    load_profile_manifest,
    manifest_to_ecosystem_plan,
    parse_profile_manifest,
    record_build_result,
    refreeze_selected,
    save_profile_manifest,
    set_required_resources,
)


def _cmd_status(args: argparse.Namespace) -> int:
    plan = fetch_ecosystem_plan(owner=args.owner)
    if args.json:
        # Real, scripting-friendly shape - every field EcosystemPlanEntry
        # actually carries, plus the same discovery_errors the human-
        # readable path only ever prints inline (plan_summary_lines()
        # folds a discovery error into its own output line, easy to miss
        # in a script; here it's its own real, always-present array,
        # empty when nothing went wrong).
        payload = {
            "projects": [
                {"name": e.name, "version": e.version, "role": e.role, "stack": e.stack, "git_url": e.git_url, "branch": e.branch}
                for e in plan.entries
            ],
            "discovery_errors": list(plan.discovery_errors),
            "total": len(plan),
        }
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return 0
    for line in plan_summary_lines(plan):
        print(line)
    print(f"TOTAL={len(plan)}")
    return 0


def firstboot_from_args(args: argparse.Namespace, *, always: bool = False) -> FirstBootConfig | None:
    """The first-boot configuration of the three commands that take one; None when no option of it was given."""
    wifi = None
    if args.wifi_ssid:
        wifi = WifiConfig(ssid=args.wifi_ssid, psk=args.wifi_password or "", country=args.wifi_country or "", hidden=args.wifi_hidden,
                          open=getattr(args, "wifi_open", False))
    installers = tuple(getattr(args, "run_installer", None) or ())
    if not always and not any([args.hostname, args.username, args.password, wifi, args.timezone, args.keyboard, args.locale, args.no_ssh, args.ssh_key, installers]):
        return None
    return FirstBootConfig(
        hostname=args.hostname,
        username=args.username,
        password=args.password,
        enable_ssh=not args.no_ssh,
        ssh_authorized_key=args.ssh_key,
        wifi=wifi,
        timezone=args.timezone,
        keyboard_layout=args.keyboard,
        locale=args.locale,
        acknowledge_no_remote_access=args.acknowledge_no_remote_access,
        run_installers=installers,
    )


def _cmd_config(args: argparse.Namespace) -> int:
    config = firstboot_from_args(args, always=True)
    assert config is not None  # always=True builds one
    patch = build_boot_partition_patch(config)
    out_dir = Path(args.out)
    script_path = write_boot_files(patch, out_dir)
    print(f"CONFIG_WRITTEN out={out_dir} firstrun={script_path.name}")
    return 0


UNSIGNED_BUILD_REFUSED = (
    "an image is built from a signed profile: its components are not checked against any signature when they are planned from the repositories. "
    "Freeze a profile, sign it (profile-freeze, profile-sign) and use profile-build; for a bench build on purpose give --allow-unsigned "
    "(or set HYDRA_UMC_OS_REBUILDER_ALLOW_UNSIGNED=1)"
)


def _cmd_build_image(args: argparse.Namespace) -> int:
    from .image_builder import build_image, check_build_platform
    from . import profile_signing

    if not profile_signing.unsigned_allowed(getattr(args, "allow_unsigned", False)):
        print(f"BUILD_BLOCKED reason={UNSIGNED_BUILD_REFUSED}", file=sys.stderr)
        return 1

    check = check_build_platform()
    if not check.ok:
        print(f"BUILD_BLOCKED reason={check.reason}", file=sys.stderr)
        return 1

    try:
        source, platform_commands = _platform_base(args)
        layout = _partition_layout(args)
    except (build_config.BuildConfigError, platforms.PlatformError) as error:
        print(f"BUILD_BLOCKED reason={error}", file=sys.stderr)
        return 1
    plan = fetch_ecosystem_plan(owner=args.owner)

    # Real first-boot config, threaded into the actual build - same flags
    # as the standalone `config` subcommand above. Passing `firstboot=None`
    # always would leave the `config` subcommand writing a firstrun.sh to a
    # directory disconnected from the actual image
    # build, so a real build would never carry the hostname/user/Wi-Fi the
    # operator configured. `--hostname`/`--username`/... are all optional
    # (matching `config`'s own behavior) - omit every one and this stays
    # `firstboot=None`, an image with no first-boot customisation at all.
    firstboot = firstboot_from_args(args)

    def progress(update) -> None:
        print(f"[{update.phase}] {update.detail}")

    result = build_image(
        source=source,
        plan=plan,
        firstboot=firstboot,
        work_dir=Path(args.work_dir),
        output_path=Path(args.out),
        progress=progress,
        project_timeout_seconds=args.project_timeout_seconds or None,
        grow_mb=args.grow_mb,
        public_image=args.public_image,
        compress=args.compress,
        overwrite=args.overwrite,
        corpus_bundle=Path(args.corpus_bundle) if args.corpus_bundle else None,
        corpus_public_key=args.corpus_public_key or os.environ.get(CORPUS_PUBKEY_ENV) or None,
        platform_commands=platform_commands,
        layout=layout,
    )
    if not result.ok:
        print(f"BUILD_FAILED error={result.error}", file=sys.stderr)
        return 1
    print(f"BUILD_OK output={result.output_path} installed={','.join(result.installed)}")
    return 0


def _partition_layout(args: argparse.Namespace):
    """The partitions of the base image that hold the boot files and the root file system (`platform.partitions` of the configuration; Raspberry Pi OS is boot 1, root 2)."""
    from .image_builder import PartitionLayout

    config = build_config.load_config(getattr(args, "config", None))
    build_config.check_platform(config)
    return PartitionLayout(boot=config["platform"]["partitions"]["boot"], root=config["platform"]["partitions"]["root"])


def _platform_base(args: argparse.Namespace) -> tuple[BaseImageSource, tuple[tuple[str, ...], ...]]:
    """The base image and the commands of the platform of a build. `cm5` (the default) is the Raspberry Pi OS image this tool has always built from, with no command added; any other platform
    needs the base image to be given with its SHA-256 (there is no list of known images for it, and no checksum is ever fetched from the same place as the image), and its packages and units
    are installed in the chroot after the projects."""
    from .image_builder import KNOWN_BASE_IMAGES, BaseImageSource

    config = build_config.load_config(getattr(args, "config", None))
    if getattr(args, "platform", None):
        config["platform"] = {**config["platform"], "name": args.platform}
    build_config.check_platform(config)
    declaration = platforms.selected(config)
    url, digest = getattr(args, "base_image_url", None), getattr(args, "base_image_sha256", None)
    if declaration["platform"] == platforms.DEFAULT_PLATFORM and not url:
        return KNOWN_BASE_IMAGES[0], tuple(tuple(c) for c in platforms.platform_plan(config)["commands"])
    if not url or not digest or len(digest) != 64 or any(ch not in "0123456789abcdef" for ch in digest):
        raise platforms.PlatformError(f"the platform {declaration['platform']} needs --base-image-url and --base-image-sha256 (64 lower-case hexadecimal characters): " + declaration["base_image"]["source"])
    return BaseImageSource(label=declaration["label"], url=url, sha256=digest), tuple(tuple(c) for c in platforms.platform_plan(config)["commands"])


def _apply_profile_target(args: argparse.Namespace, manifest) -> None:
    """The platform and the base image recorded in the profile are the ones built: an option that says otherwise stops the build."""
    from .image_builder import KNOWN_BASE_IMAGES

    for name in ("platform", "base_image_url", "base_image_sha256"):
        recorded, given = getattr(manifest, name), getattr(args, name, None)
        if recorded and given and given != recorded:
            raise platforms.PlatformError(f"--{name.replace('_', '-')} differs from what the profile {manifest.profile_name} records: freeze another profile to change it")
        if recorded:
            setattr(args, name, recorded)
    known = KNOWN_BASE_IMAGES[0]
    if manifest.platform == platforms.DEFAULT_PLATFORM and (manifest.base_image_url, manifest.base_image_sha256) == (known.url, known.sha256):
        args.base_image_url = args.base_image_sha256 = None


def _cmd_profile_freeze(args: argparse.Namespace) -> int:
    try:
        source, _commands = _platform_base(args)
        config = build_config.load_config(getattr(args, "config", None))
    except (build_config.BuildConfigError, platforms.PlatformError) as error:
        print(f"PROFILE_FREEZE_FAILED error={error}", file=sys.stderr)
        return 1
    plan = fetch_ecosystem_plan(owner=args.owner)
    try:
        sdk_sha = _fetch_commit_sha(args.owner, "HYDRA-UMC-SDK", "main", token=None)
    except Exception:  # rate limit or network failure: freezing must still work
        sdk_sha = None
    if sdk_sha is None:
        print("WARNING: could not resolve the SDK commit; images built from this profile will use the SDK default branch", file=sys.stderr)
    manifest = freeze_profile(replace(plan, sdk_commit_sha=sdk_sha), profile_name=args.name)
    manifest = replace(manifest, platform=getattr(args, "platform", None) or config["platform"]["name"], base_image_url=source.url, base_image_sha256=source.sha256)
    save_profile_manifest(manifest, Path(args.out))
    print(f"PROFILE_FROZEN name={manifest.profile_name} out={args.out} projects={len(manifest)}")
    return 0


def _cmd_profile_diff(args: argparse.Namespace) -> int:
    manifest = load_profile_manifest(Path(args.manifest))
    live = fetch_ecosystem_plan(owner=args.owner)
    diff = diff_profile(manifest, live)
    if not diff.has_changes():
        print(f"PROFILE_UNCHANGED name={manifest.profile_name}")
        return 0
    for finding in diff.entries:
        print(f"{finding.kind.upper()} {finding.name}: {finding.detail}")
    print(f"TOTAL_CHANGES={len(diff)}")
    return 0


def _cmd_profile_update(args: argparse.Namespace) -> int:
    manifest = load_profile_manifest(Path(args.manifest))
    live = fetch_ecosystem_plan(owner=args.owner)
    refrozen = refreeze_selected(manifest, live, set(args.project))
    out_path = Path(args.out) if args.out else Path(args.manifest)
    save_profile_manifest(refrozen, out_path)
    print(f"PROFILE_UPDATED name={refrozen.profile_name} out={out_path} updated={','.join(args.project)}")
    return 0


def _cmd_profile_set_required_resources(args: argparse.Namespace) -> int:
    manifest_path = Path(args.manifest)
    manifest = load_profile_manifest(manifest_path)
    try:
        updated = set_required_resources(manifest, args.project, tuple(args.resource))
    except ProfileManifestError as exc:
        print(f"PROFILE_RESOURCES_FAILED error={exc}", file=sys.stderr)
        return 1
    save_profile_manifest(updated, manifest_path)
    print(f"PROFILE_RESOURCES_SET name={updated.profile_name} project={args.project} resources={len(args.resource)}")
    return 0


def _check_profile_signature(args: argparse.Namespace, manifest_path: Path) -> bytes | None:
    """The bytes that were verified; None when no signature was asked for. Raises when one was asked for and fails."""
    from . import profile_signing

    if not profile_signing.signed_build_needed(args.require_signed, getattr(args, "allow_unsigned", False)):
        return None
    trusted = args.trusted_key or os.environ.get(profile_signing.TRUSTED_KEY_ENV, "")
    if not trusted:
        raise profile_signing.ProfileSigningError(
            f"a signed profile was asked for but no trusted public key was given (--trusted-key or {profile_signing.TRUSTED_KEY_ENV})"
        )
    return profile_signing.verify_manifest(manifest_path, trusted)


def _cmd_profile_keygen(args: argparse.Namespace) -> int:
    from . import profile_signing

    try:
        public = profile_signing.generate_keypair(Path(args.private_out), Path(args.public_out))
    except (profile_signing.ProfileSigningError, OSError) as error:
        print(f"PROFILE_KEYGEN_FAILED error={error}", file=sys.stderr)
        return 1
    print(f"PROFILE_KEYGEN_OK public={public}")
    return 0


def _cmd_profile_sign(args: argparse.Namespace) -> int:
    from . import profile_signing

    try:
        target = profile_signing.sign_manifest(Path(args.manifest), args.key_file)
    except (profile_signing.ProfileSigningError, OSError) as error:
        print(f"PROFILE_SIGN_FAILED error={error}", file=sys.stderr)
        return 1
    print(f"PROFILE_SIGNED signature={target}")
    return 0


def _cmd_profile_verify(args: argparse.Namespace) -> int:
    from . import profile_signing

    trusted = args.trusted_key or os.environ.get(profile_signing.TRUSTED_KEY_ENV, "")
    try:
        profile_signing.verify_manifest(Path(args.manifest), trusted)
    except (profile_signing.ProfileSigningError, OSError) as error:
        print(f"PROFILE_VERIFY_FAILED error={error}", file=sys.stderr)
        return 1
    print("PROFILE_VERIFIED")
    return 0


def _cmd_profile_build(args: argparse.Namespace) -> int:
    from .image_builder import build_image, check_build_platform

    manifest_path = Path(args.manifest)
    try:
        signed = _check_profile_signature(args, manifest_path)
    except (ValueError, OSError) as error:
        print(f"BUILD_BLOCKED reason={error}", file=sys.stderr)
        return 1

    check = check_build_platform()
    if not check.ok:
        print(f"BUILD_BLOCKED reason={check.reason}", file=sys.stderr)
        return 1

    try:
        manifest = load_profile_manifest(manifest_path) if signed is None else parse_profile_manifest(signed, manifest_path)
    except ProfileManifestError as error:
        print(f"BUILD_BLOCKED reason={error}", file=sys.stderr)
        return 1
    plan = manifest_to_ecosystem_plan(manifest)
    try:
        _apply_profile_target(args, manifest)
        source, platform_commands = _platform_base(args)
        layout = _partition_layout(args)
    except (build_config.BuildConfigError, platforms.PlatformError) as error:
        print(f"BUILD_BLOCKED reason={error}", file=sys.stderr)
        return 1

    firstboot = firstboot_from_args(args)

    def progress(update) -> None:
        print(f"[{update.phase}] {update.detail}")

    result = build_image(
        source=source,
        plan=plan,
        firstboot=firstboot,
        work_dir=Path(args.work_dir),
        output_path=Path(args.out),
        progress=progress,
        project_timeout_seconds=args.project_timeout_seconds or None,
        grow_mb=args.grow_mb,
        public_image=args.public_image,
        compress=args.compress,
        overwrite=args.overwrite,
        signed_plan=signed is not None,
        corpus_bundle=Path(args.corpus_bundle) if args.corpus_bundle else None,
        corpus_public_key=args.corpus_public_key or os.environ.get(CORPUS_PUBKEY_ENV) or None,
        platform_commands=platform_commands,
        layout=layout,
    )
    if not result.ok:
        print(f"BUILD_FAILED error={result.error}", file=sys.stderr)
        return 1
    # D05/fold the real, post-build content hashes back into the
    # frozen manifest on disk - a rebuilt profile now carries real proof
    # of what actually landed, not just the recipe it was built from.
    built_manifest = record_build_result(manifest, result.installed)
    if signed:
        # the file stays exactly as it was signed; the hashes of this build go next to it
        recorded = manifest_path.with_name(manifest_path.stem + ".built.json")
        save_profile_manifest(built_manifest, recorded)
        print(f"PROFILE_BUILD_RECORDED path={recorded}")
    else:
        save_profile_manifest(built_manifest, manifest_path)
    print(f"BUILD_OK output={result.output_path} installed={','.join(result.installed)}")
    return 0


def _add_platform_options(command: argparse.ArgumentParser) -> None:
    """The options that choose what the image is built for: the same for build-image and profile-build."""
    command.add_argument("--config", help=f"options file (else {build_config.CONFIG_ENV}); its platform section chooses the platform")
    command.add_argument("--platform", choices=platforms.names(), help="build for this platform (default: the one of the configuration, cm5)")
    command.add_argument("--base-image-url", help="for a platform other than cm5: where the base image is (its source is described by build-plan --platform)")
    command.add_argument("--base-image-sha256", help="for a platform other than cm5: the SHA-256 of that image, 64 lower-case hexadecimal characters (required)")


def _add_corpus_options(command: argparse.ArgumentParser) -> None:
    command.add_argument(
        "--corpus-bundle",
        default=None,
        help="put a signed documentation corpus in the image: corpus-<release>.json with its .sha256 and .sig next to it; the signature is verified against "
        "--corpus-public-key before anything is downloaded, and an unsigned, altered or foreign-signed corpus stops the build; off unless given",
    )
    command.add_argument(
        "--corpus-public-key",
        default=None,
        help="the public key of the release signature (64 hexadecimal characters, or a file with them); or set HYDRA_UMC_OS_REBUILDER_CORPUS_PUBKEY",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="hydra-umc-os-rebuilder", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--cli", action="store_true", help="run headless instead of launching the GUI")
    parser.add_argument("--owner", default="JuanenRac", help="GitHub account to discover ecosystem projects from")
    sub = parser.add_subparsers(dest="command")

    status_parser = sub.add_parser("status", help="print every real CM5 project's latest GitHub version")
    status_parser.add_argument("--json", action="store_true", help="machine-readable JSON instead of the human-readable summary")

    config_parser = sub.add_parser("config", help="write a real first-boot config (firstrun.sh) to a directory")
    config_parser.add_argument("--out", required=True, help="directory to write firstrun.sh into (the image's boot partition when used for real)")
    config_parser.add_argument("--hostname")
    config_parser.add_argument("--username")
    config_parser.add_argument("--password")
    config_parser.add_argument("--no-ssh", action="store_true", help="do not enable SSH (enabled by default)")
    config_parser.add_argument("--acknowledge-no-remote-access", action="store_true", help="opt into a config that disables SSH with no account configured either - see firstboot_config.py")
    config_parser.add_argument("--run-installer", action="append", default=[], metavar="install_X.sh", help="run this installer of HYDRA-UMC-OS with --apply on the first boot (repeatable; off by default, nothing is installed unless asked)")
    config_parser.add_argument("--ssh-key", help="a public key to authorize for the new user")
    config_parser.add_argument("--wifi-ssid")
    config_parser.add_argument("--wifi-password")
    config_parser.add_argument("--wifi-country", default=None, help="two-letter Wi-Fi country code (required with --wifi-ssid; there is no default)")
    config_parser.add_argument("--wifi-hidden", action="store_true")
    config_parser.add_argument("--wifi-open", action="store_true", help="the Wi-Fi network has no password (without this, a missing password is an error)")
    config_parser.add_argument("--timezone")
    config_parser.add_argument("--keyboard")
    config_parser.add_argument("--locale")

    build_parser_cmd = sub.add_parser("build-image", help="build a ready-to-flash .img (Linux/root only)")
    build_parser_cmd.add_argument(
        "--allow-unsigned",
        action="store_true",
        help="bench mode: build from the plan of the repositories, which no signature checks (or set HYDRA_UMC_OS_REBUILDER_ALLOW_UNSIGNED=1); off by default",
    )
    build_parser_cmd.add_argument("--out", required=True, help="output .img path")
    _add_platform_options(build_parser_cmd)
    build_parser_cmd.add_argument("--work-dir", default="work", help="scratch directory for the download/mount/build steps")
    # Same real first-boot flags as the `config` subcommand above - all
    # optional, all threaded straight into the actual build (see
    # _cmd_build_image's own comment for why that's new).
    build_parser_cmd.add_argument("--hostname")
    build_parser_cmd.add_argument("--username")
    build_parser_cmd.add_argument("--password")
    build_parser_cmd.add_argument("--no-ssh", action="store_true", help="do not enable SSH (enabled by default)")
    build_parser_cmd.add_argument("--acknowledge-no-remote-access", action="store_true", help="opt into a config that disables SSH with no account configured either - see firstboot_config.py")
    build_parser_cmd.add_argument("--run-installer", action="append", default=[], metavar="install_X.sh", help="run this installer of HYDRA-UMC-OS with --apply on the first boot (repeatable; off by default, nothing is installed unless asked)")
    build_parser_cmd.add_argument("--ssh-key", help="a public key to authorize for the new user")
    build_parser_cmd.add_argument("--wifi-ssid")
    build_parser_cmd.add_argument("--wifi-password")
    build_parser_cmd.add_argument("--wifi-country", default=None, help="two-letter Wi-Fi country code (required with --wifi-ssid; there is no default)")
    build_parser_cmd.add_argument("--wifi-hidden", action="store_true")
    build_parser_cmd.add_argument("--wifi-open", action="store_true", help="the Wi-Fi network has no password (without this, a missing password is an error)")
    build_parser_cmd.add_argument("--timezone")
    build_parser_cmd.add_argument("--keyboard")
    build_parser_cmd.add_argument("--locale")
    build_parser_cmd.add_argument(
        "--project-timeout-seconds",
        type=float,
        default=DEFAULT_PROJECT_TIMEOUT_SECONDS,
        help="real per-submodule timeout (clone/checkout/chrooted build.sh) in seconds - "
        f"default {DEFAULT_PROJECT_TIMEOUT_SECONDS:.0f}s; 0 means unlimited (the old, unbounded behavior)",
    )
    build_parser_cmd.add_argument(
        "--grow-mb",
        type=int,
        default=0,
        help="make the image this many MiB larger and grow its root partition and file system before the projects are installed "
        "(default 0: the size of the base image)",
    )
    build_parser_cmd.add_argument("--overwrite", action="store_true", help="replace --out when it is an existing file (a device is never written)")
    build_parser_cmd.add_argument(
        "--compress",
        action="store_true",
        help="compress the finished image with xz (<image>.xz) and write its checksum and manifest for the compressed file; off by default",
    )
    build_parser_cmd.add_argument(
        "--public-image",
        action="store_true",
        help="build an image meant to be distributed: refuse a first-boot configuration and also scan the boot partition and "
        "the installed projects (.env files, generated data) for credentials; off by default",
    )
    _add_corpus_options(build_parser_cmd)

    # freeze/diff/update/build a named, persisted, tested combination
    # of components - see profile_manifest.py's own module docstring.
    freeze_parser = sub.add_parser("profile-freeze", help="freeze the current live ecosystem plan into a named, persisted profile manifest")
    freeze_parser.add_argument("--name", required=True, help="profile name, e.g. 'cm5-production'")
    freeze_parser.add_argument("--out", required=True, help="path to write the profile manifest JSON to")
    _add_platform_options(freeze_parser)

    diff_parser = sub.add_parser("profile-diff", help="compare a frozen profile manifest against the current live ecosystem")
    diff_parser.add_argument("--manifest", required=True, help="path to an existing profile manifest JSON")

    update_parser = sub.add_parser("profile-update", help="refreeze only the named projects in a profile, leaving the rest pinned exactly as before")
    update_parser.add_argument("--manifest", required=True, help="path to an existing profile manifest JSON")
    update_parser.add_argument("--project", required=True, action="append", help="project name to update to its current live version (repeatable)")
    update_parser.add_argument("--out", help="write the updated manifest here instead of overwriting --manifest in place")

    resources_parser = sub.add_parser(
        "profile-set-required-resources",
        help="curate the real inventory of resources (relative paths) a project's own installed tree "
             "must contain for this profile - profile-build refuses to promote an image missing any of them",
    )
    resources_parser.add_argument("--manifest", required=True, help="path to an existing profile manifest JSON (edited in place)")
    resources_parser.add_argument("--project", required=True, help="project name already frozen into this manifest")
    resources_parser.add_argument(
        "--resource", required=True, action="append",
        help="relative path (POSIX-style, relative to this project's own installed root) that must exist after a real build (repeatable)",
    )

    keygen_parser = sub.add_parser("profile-keygen", help="create an Ed25519 key pair for signing profile manifests (needs the 'signing' extra)")
    keygen_parser.add_argument("--private-out", required=True, help="file to write the private key to (readable by its owner only; never commit it)")
    keygen_parser.add_argument("--public-out", required=True, help="file to write the public key to")

    sign_parser = sub.add_parser("profile-sign", help="write <manifest>.sig, an Ed25519 signature over the manifest as it is now")
    sign_parser.add_argument("--manifest", required=True, help="path to the profile manifest JSON")
    sign_parser.add_argument("--key-file", required=True, help="file holding the private key (64 hexadecimal characters)")

    verify_parser = sub.add_parser("profile-verify", help="check <manifest>.sig against a trusted public key")
    verify_parser.add_argument("--manifest", required=True, help="path to the profile manifest JSON")
    verify_parser.add_argument(
        "--trusted-key", help="the public key (64 hexadecimal characters) or a file holding it; else HYDRA_UMC_OS_REBUILDER_PROFILE_PUBKEY"
    )

    extra_commands.add_parsers(sub)

    profile_build_parser = sub.add_parser("profile-build", help="build a real .img from EXACTLY a frozen profile manifest (Linux/root only)")
    profile_build_parser.add_argument("--manifest", required=True, help="path to an existing profile manifest JSON")
    profile_build_parser.add_argument("--out", required=True, help="output .img path")
    _add_platform_options(profile_build_parser)
    _add_corpus_options(profile_build_parser)
    profile_build_parser.add_argument("--work-dir", default="work", help="scratch directory for the download/mount/build steps")
    profile_build_parser.add_argument("--hostname")
    profile_build_parser.add_argument("--username")
    profile_build_parser.add_argument("--password")
    profile_build_parser.add_argument("--no-ssh", action="store_true", help="do not enable SSH (enabled by default)")
    profile_build_parser.add_argument("--acknowledge-no-remote-access", action="store_true", help="opt into a config that disables SSH with no account configured either - see firstboot_config.py")
    profile_build_parser.add_argument("--run-installer", action="append", default=[], metavar="install_X.sh", help="run this installer of HYDRA-UMC-OS with --apply on the first boot (repeatable; off by default, nothing is installed unless asked)")
    profile_build_parser.add_argument("--ssh-key", help="a public key to authorize for the new user")
    profile_build_parser.add_argument("--wifi-ssid")
    profile_build_parser.add_argument("--wifi-password")
    profile_build_parser.add_argument("--wifi-country", default=None, help="two-letter Wi-Fi country code (required with --wifi-ssid; there is no default)")
    profile_build_parser.add_argument("--wifi-hidden", action="store_true")
    profile_build_parser.add_argument("--wifi-open", action="store_true", help="the Wi-Fi network has no password (without this, a missing password is an error)")
    profile_build_parser.add_argument("--timezone")
    profile_build_parser.add_argument("--keyboard")
    profile_build_parser.add_argument("--locale")
    profile_build_parser.add_argument(
        "--project-timeout-seconds",
        type=float,
        default=DEFAULT_PROJECT_TIMEOUT_SECONDS,
        help="real per-submodule timeout (clone/checkout/chrooted build.sh) in seconds - "
        f"default {DEFAULT_PROJECT_TIMEOUT_SECONDS:.0f}s; 0 means unlimited (the old, unbounded behavior)",
    )
    profile_build_parser.add_argument(
        "--grow-mb",
        type=int,
        default=0,
        help="make the image this many MiB larger and grow its root partition and file system before the projects are installed "
        "(default 0: the size of the base image)",
    )
    profile_build_parser.add_argument(
        "--require-signed",
        action="store_true",
        help="refuse a profile manifest whose <manifest>.sig does not verify against the trusted key "
        "(or set HYDRA_UMC_OS_REBUILDER_REQUIRE_SIGNED=1); this is already the default unless --allow-unsigned is given",
    )
    profile_build_parser.add_argument(
        "--allow-unsigned",
        action="store_true",
        help="bench mode: build from a profile that is not signed (or set HYDRA_UMC_OS_REBUILDER_ALLOW_UNSIGNED=1); off by default",
    )
    profile_build_parser.add_argument(
        "--trusted-key", help="the public key (64 hexadecimal characters) or a file holding it; else HYDRA_UMC_OS_REBUILDER_PROFILE_PUBKEY"
    )
    profile_build_parser.add_argument("--overwrite", action="store_true", help="replace --out when it is an existing file (a device is never written)")
    profile_build_parser.add_argument(
        "--compress",
        action="store_true",
        help="compress the finished image with xz (<image>.xz) and write its checksum and manifest for the compressed file; off by default",
    )
    profile_build_parser.add_argument(
        "--public-image",
        action="store_true",
        help="build an image meant to be distributed: refuse a first-boot configuration and also scan the boot partition and "
        "the installed projects (.env files, generated data) for credentials; off by default",
    )

    for secret_parser in (config_parser, build_parser_cmd, profile_build_parser):
        secret_parser.add_argument(
            "--secrets-stdin", action="store_true",
            help='read {"password": "...", "wifiPassword": "..."} from standard input (or use HYDRA_UMC_FIRSTBOOT_PASSWORD / '
            "HYDRA_UMC_FIRSTBOOT_WIFI_PASSWORD) so the secrets are never part of a command line",
        )

    return parser


# The two secrets of the first-boot configuration never have to travel as arguments of a command: a command line
# is visible to every user of the machine (`ps`) and sudo writes it to the authentication log. They can come from
# these environment variables, or as one JSON object on standard input with --secrets-stdin (the way the remote
# build sends them). An explicit --password / --wifi-password is refused unless the options file allows it.
FIRST_BOOT_VARIABLES = {"password": "HYDRA_UMC_FIRSTBOOT_PASSWORD", "wifi_password": "HYDRA_UMC_FIRSTBOOT_WIFI_PASSWORD"}


def apply_secret_sources(args: argparse.Namespace, environ: dict[str, str] | None = None, stdin=None) -> None:
    """Fills `args.password` and `args.wifi_password` from standard input and the environment when the command
    line did not give them. Raises ValueError for a standard input that is not the expected JSON object."""
    if not hasattr(args, "password"):
        return
    if getattr(args, "secrets_stdin", False):
        stream = sys.stdin if stdin is None else stdin
        try:
            data = json.loads(stream.read() or "{}")
        except ValueError as error:
            raise ValueError(f"--secrets-stdin needs a JSON object on standard input: {error}") from error
        if not isinstance(data, dict) or not all(isinstance(v, str) for v in data.values()):
            raise ValueError("--secrets-stdin needs a JSON object of strings")
        unknown = sorted(set(data) - {"password", "wifiPassword"})
        if unknown:
            raise ValueError(f"--secrets-stdin: unknown key(s): {', '.join(unknown)}")
        if data.get("password") and not args.password:
            args.password = data["password"]
        if data.get("wifiPassword") and not args.wifi_password:
            args.wifi_password = data["wifiPassword"]
    source = os.environ if environ is None else environ
    for attribute, variable in FIRST_BOOT_VARIABLES.items():
        if not getattr(args, attribute, None) and source.get(variable):
            setattr(args, attribute, source[variable])
    for variable in FIRST_BOOT_VARIABLES.values():
        source.pop(variable, None)  # read once: nothing this command starts inherits them


REFUSAL_TEXT = (
    "--password and --wifi-password on the command line are refused: a command line is visible to every user of the machine. "
    f"Use {' and '.join(FIRST_BOOT_VARIABLES.values())} or --secrets-stdin, or set secrets.allow_password_argument in the options file"
)


def refuse_secret_arguments(args: argparse.Namespace, config: dict | None = None) -> str | None:
    """The reason to refuse a command that carries a password as an argument, or None. Refused unless the options
    file sets secrets.allow_password_argument (off by default): the environment and --secrets-stdin remain."""
    given = [flag for flag, name in (("--password", "password"), ("--wifi-password", "wifi_password"))
             if getattr(args, name, None)]
    if not given:
        return None
    if config is None:
        from . import build_config

        config = build_config.load_config(getattr(args, "config", None))
    if config["secrets"]["allow_password_argument"]:
        return None
    return REFUSAL_TEXT


def _stop_cleanly(signum: int, _frame: object) -> None:
    """A termination or a closed SSH session ends the build through its `finally` blocks, which unmount the image."""
    raise SystemExit(128 + signum)


def _install_stop_handlers() -> None:
    for name in ("SIGTERM", "SIGHUP"):
        number = getattr(signal, name, None)
        if number is not None and threading.current_thread() is threading.main_thread():
            signal.signal(number, _stop_cleanly)


def main(argv: list[str] | None = None) -> int:
    _install_stop_handlers()
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        if refuse_secret_arguments(args):
            # A fixed sentence: the report is never built from the arguments the person typed.
            print(f"REFUSED: {REFUSAL_TEXT}", file=sys.stderr)
            return 2
        apply_secret_sources(args)
    except ValueError as error:
        print(f"REFUSED: {error}", file=sys.stderr)
        return 2

    if args.command is None:
        if not args.cli:
            from .qt_gui import run_gui

            return run_gui()
        parser.print_help()
        return 1

    handlers = {
        "status": _cmd_status,
        "config": _cmd_config,
        "build-image": _cmd_build_image,
        "profile-freeze": _cmd_profile_freeze,
        "profile-diff": _cmd_profile_diff,
        "profile-update": _cmd_profile_update,
        "profile-set-required-resources": _cmd_profile_set_required_resources,
        "profile-build": _cmd_profile_build,
        "profile-keygen": _cmd_profile_keygen,
        "profile-sign": _cmd_profile_sign,
        "profile-verify": _cmd_profile_verify,
    }
    if args.command in extra_commands.HANDLERS:
        return extra_commands.run(args)
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
