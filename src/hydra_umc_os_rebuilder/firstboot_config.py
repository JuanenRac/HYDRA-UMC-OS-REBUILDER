# =============================================================================
# HYDRA-UMC-OS-REBUILDER - First-boot provisioning: firstboot_config.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
#
# Reproduces the real mechanism Raspberry Pi Imager itself uses for its own
# "OS Customisation" screen on a Raspberry Pi OS (Trixie-and-later) image:
# a `firstrun.sh` shell script dropped on the boot partition, invoked once by
# the kernel command line (`systemd.run=`) before the normal boot continues,
# which configures the system with `raspi-config nonint` (the same stable,
# public, non-interactive interface `raspi-config` itself has offered for
# years) and then deletes itself and reboots into the fully configured
# system. This is deliberately NOT a from-scratch reimplementation of
# network/user config (no hand-written wpa_supplicant.conf, no NetworkManager
# keyfile) - `raspi-config nonint` already IS the real, stable interface
# every official Raspberry Pi tool uses for this, so reproducing ITS
# behaviour is more honest than inventing a parallel path that could drift
# from what a real device actually does on boot.
#
# This module only builds the plain-text files this mechanism needs
# (`firstrun.sh` and the `cmdline.txt` patch) - it never touches a real
# image itself; see image_builder.py for where these get written onto a
# real boot partition.
# =============================================================================
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path


class FirstBootConfigError(ValueError):
    """The requested first-boot configuration is not safe/valid to apply."""


_HOSTNAME_RE = re.compile(r"^[a-zA-Z0-9]([a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?$")
_USERNAME_RE = re.compile(r"^[a-z_][a-z0-9_-]{0,31}$")
# Real, documented raspi-config nonint two-letter Wi-Fi regulatory domain
# codes are ISO 3166-1 alpha-2 - this only checks the SHAPE (2 uppercase
# letters), never a fixed country list, since that list changes over time
# and is not this tool's own concern to keep in sync.
_COUNTRY_RE = re.compile(r"^[A-Z]{2}$")


@dataclass(frozen=True)
class WifiConfig:
    ssid: str
    psk: str  # WPA2 passphrase, plaintext in - hashed/quoted only at script-generation time
    country: str = ""  # no default: the regulatory domain of the radio must be chosen by whoever builds the image
    hidden: bool = False
    open: bool = False  # a network without password, chosen on purpose


# a WPA passphrase (8 to 63 printable ASCII characters) or the key itself (64 hexadecimal characters)
_PASSPHRASE_RE = re.compile(r"[ -~]{8,63}|[0-9a-fA-F]{64}")


@dataclass(frozen=True)
class FirstBootConfig:
    """Everything the operator can set before writing the image - the same
    real fields Raspberry Pi Imager's own "OS Customisation" dialog offers."""

    hostname: str | None = None
    username: str | None = None
    password: str | None = None  # plaintext in - hashed at script-generation time, never stored/logged as-is
    enable_ssh: bool = True
    ssh_authorized_key: str | None = None
    wifi: WifiConfig | None = None
    timezone: str | None = None  # IANA name, e.g. "Europe/Madrid" - passed through verbatim, not validated against a fixed list
    keyboard_layout: str | None = None  # e.g. "us", "es" - same reasoning as timezone
    locale: str | None = None  # e.g. "en_US.UTF-8"
    # D04 (recovery procedure): explicit, opt-in override for the one
    # real lockout shape this module can actually detect on its own - see
    # the check in _validate() below. Left False by default so the tool
    # refuses that config, rather than silently building an image nobody
    # can get into, remotely or physically.
    acknowledge_no_remote_access: bool = False
    # Names of installers of HYDRA-UMC-OS (`install_server.sh`, ...) that the first boot runs with `--apply` from the links of the image. Empty by default: the image
    # then holds checkouts and nothing is installed or enabled until an operator chooses to. Whether a first boot should install by default is the owner's decision.
    run_installers: tuple[str, ...] = ()


_INSTALLER_NAME_RE = re.compile(r"^install_[a-z0-9_]+\.sh$")
INSTALLER_DIRECTORY = "/opt/hydra-umc/src/HYDRA-UMC-OS/provisioning"


def _validate(config: FirstBootConfig) -> None:
    for name in config.run_installers:
        if not _INSTALLER_NAME_RE.fullmatch(name):
            raise FirstBootConfigError(f"invalid installer name: {name!r}")
    if config.hostname is not None and not _HOSTNAME_RE.fullmatch(config.hostname):
        raise FirstBootConfigError(f"invalid hostname: {config.hostname!r}")
    if config.username is not None and not _USERNAME_RE.fullmatch(config.username):
        raise FirstBootConfigError(f"invalid username: {config.username!r}")
    # `is None` alone let an EMPTY string ("") through as if it
    # were a real password - build_firstrun_script()'s own user-creation
    # block (below, and the ssh_authorized_key check right after this
    # one) gates on the truthy `if config.username and config.password:`,
    # under which an empty string is just as falsy as None. A username
    # set with password="" must not pass validation: its entire
    # user/SSH-key setup would be silently dropped from the generated
    # script at build time - the operator believing an account (however
    # weakly protected) was configured when none was created at all.
    if config.username is not None and not config.password:
        raise FirstBootConfigError("a username was set without a real (non-empty) password")
    if config.ssh_authorized_key and not (config.username and config.password):
        # Real bug this check exists to prevent, not a style preference:
        # build_firstrun_script()'s own ssh_authorized_key block only ever
        # runs INSIDE the `if config.username and config.password:` branch
        # below - a key set without both would be silently dropped from
        # the generated script with no error and no trace, leaving the
        # operator believing key-based login was configured when it never
        # was (D04's own "recovery procedure" concern, one step earlier
        # than the network-access check below).
        raise FirstBootConfigError(
            "ssh_authorized_key requires both username and password to be set - it is only ever installed for "
            "the newly-configured account and would otherwise be silently dropped from the generated script"
        )
    if config.wifi is not None:
        if not config.wifi.ssid:
            raise FirstBootConfigError("wifi.ssid cannot be empty")
        if not config.wifi.country:
            raise FirstBootConfigError("the Wi-Fi country code is required (two letters, for example ES): there is no default, because it sets the radio rules of the country where the machine will be")
        if not _COUNTRY_RE.fullmatch(config.wifi.country):
            raise FirstBootConfigError(f"invalid Wi-Fi country code: {config.wifi.country!r}")
        if config.wifi.open and config.wifi.psk:
            raise FirstBootConfigError("an open Wi-Fi network was asked for and a password was given: use one of the two")
        if not config.wifi.open and not _PASSPHRASE_RE.fullmatch(config.wifi.psk):
            # the password is not repeated: this text ends in logs
            raise FirstBootConfigError("the Wi-Fi password must have 8 to 63 characters (or be 64 hexadecimal characters); for a network without password use --wifi-open")
    if not config.enable_ssh and config.username is None and not config.acknowledge_no_remote_access:
        # "cambiar identidad o acceso remoto debe preservar un
        # procedimiento de recuperacion; no dejar al operador fuera del
        # equipo durante la instalacion." The official Raspberry Pi OS
        # base images this tool builds from (see image_builder.py's
        # KNOWN_BASE_IMAGES) ship with NO default account on Trixie and
        # later - if SSH is also explicitly disabled and no account is
        # being configured here either, the resulting unit has no login
        # path at all, remote or physical. A config that only leaves
        # things as the base image shipped them (SSH left at its default
        # enabled, or an account being configured) never trips this.
        raise FirstBootConfigError(
            "SSH is disabled and no account is being configured - on this tool's own official base images "
            "(no default user) that would leave the unit with no login path at all, remote or local. Set "
            "acknowledge_no_remote_access=True only when another way in is certain (an existing account on "
            "the base image, or planned physical re-provisioning)."
        )


# 5000 rounds is the glibc default from the year 2000 - cheap for anyone who gets
# hold of the hash (a copy of the image, /etc/shadow). 500000 is within the range
# glibc's crypt() accepts (1000..999999999), costs a fraction of a second to check
# a login on the CM5, and leaves the "$6$" format `chpasswd -e` expects. The
# device's own preferred hash is yescrypt ("$y$"), but nothing portable produces
# it from Python on Windows, so a stronger SHA-512-crypt is what this tool can
# write on every platform it runs on.
SHA512_CRYPT_ROUNDS = 500_000


def hash_password(plaintext: str) -> str:
    """Real SHA-512-crypt hash (the `$6$...` format `chpasswd -e` expects),
    the same algorithm glibc's own `crypt()` uses on the real device - never
    invented, and never a weaker/faster hash a password deserves less than.
    Uses `passlib` (a real, audited, pure-Python implementation) rather than
    the stdlib `crypt` module: `crypt` only ever wraps the HOST's own libc
    call, so it is Unix-only (unavailable on this tool's own Windows build)
    and was removed outright in Python 3.13 - passlib produces the
    byte-identical real format on every platform this tool runs on."""
    try:
        from passlib.hash import sha512_crypt
    except ImportError as exc:  # pragma: no cover - exercised via a monkeypatched import failure in tests
        raise FirstBootConfigError(
            "password hashing needs the 'passlib' package - install this project with its default dependencies (pip install -e .)"
        ) from exc
    return sha512_crypt.using(rounds=SHA512_CRYPT_ROUNDS).hash(plaintext)


def _sh_quote(value: str) -> str:
    """POSIX single-quote escaping - every value this module ever embeds in
    the generated shell script goes through this, including ones already
    validated above, so a future field added without validation still can't
    break out of its own quotes."""
    return "'" + value.replace("'", "'\\''") + "'"


PENDING_INSTALLERS = "/var/lib/hydra-umc/firstboot-pending"
RETRY_SCRIPT = "/usr/local/sbin/hydra-firstboot-retry"
RETRY_UNIT = "/etc/systemd/system/hydra-firstboot-retry.service"


def _retry_on_next_boot() -> list[str]:
    """The installers that failed three times stay in a list, and a unit tries them again on each boot until the list is empty."""
    return [
        'if [ -s "$PENDING" ]; then',
        f"cat > {RETRY_SCRIPT} <<'RETRY'",
        "#!/bin/bash",
        "BOOT=/boot/firmware; [ -d \"$BOOT\" ] || BOOT=/boot",
        'LOG="$BOOT/hydra-firstboot.log"',
        f"PENDING={PENDING_INSTALLERS}",
        ': > "$PENDING.new"',
        "while read -r name; do",
        f'  {INSTALLER_DIRECTORY}/"$name" --apply </dev/null; status=$?',
        '  if [ "$status" -eq 0 ]; then echo "ok $name (on a later boot)" >> "$LOG"; else echo "FAILED($status) $name (on a later boot)" >> "$LOG"; echo "$name" >> "$PENDING.new"; fi',
        'done < "$PENDING"',
        'mv "$PENDING.new" "$PENDING"',
        '[ -s "$PENDING" ] || { rm -f "$PENDING"; systemctl disable hydra-firstboot-retry.service; }',
        "exit 0",
        "RETRY",
        f"chmod 755 {RETRY_SCRIPT}",
        f"cat > {RETRY_UNIT} <<'UNIT'",
        "[Unit]",
        "Description=HYDRA-UMC installers that failed on the first boot",
        "Wants=network-online.target",
        "After=network-online.target",
        f"ConditionPathExists={PENDING_INSTALLERS}",
        "",
        "[Service]",
        "Type=oneshot",
        f"ExecStart={RETRY_SCRIPT}",
        "",
        "[Install]",
        "WantedBy=multi-user.target",
        "UNIT",
        "systemctl enable hydra-firstboot-retry.service; note $? retry-on-next-boot",
        "fi",
    ]


def build_firstrun_script(config: FirstBootConfig) -> str:
    """Real `firstrun.sh` content, structured the same way Raspberry Pi
    Imager's own generated script is: a flat, `set +e` sequence of
    `raspi-config nonint` calls (never failing the whole script over one
    optional field), a real SHA-512-crypt user/password swap on the
    image's own pre-existing first user (uid 1000 - true on every official
    Raspberry Pi OS image), ending by deleting itself and restoring
    `cmdline.txt` before the normal boot continues."""
    _validate(config)
    lines = [
        "#!/bin/bash",
        "set +e",
        "",
        "# Every step and its result, on the boot partition: the one part of the card another computer can read. No value is written, only names and results.",
        "BOOT=/boot/firmware; [ -d \"$BOOT\" ] || BOOT=/boot",
        "LOG=\"$BOOT/hydra-firstboot.log\"; FAILED=0",
        'note() { if [ "$1" -eq 0 ]; then echo "ok $2" >> "$LOG"; else echo "FAILED($1) $2" >> "$LOG"; FAILED=1; fi; }',
        "",
    ]

    if config.hostname:
        lines.append(f"raspi-config nonint do_hostname {_sh_quote(config.hostname)}; note $? hostname")
    if config.locale:
        lines.append(f"raspi-config nonint do_change_locale {_sh_quote(config.locale)}; note $? locale")
    if config.keyboard_layout:
        lines.append(f"raspi-config nonint do_configure_keyboard {_sh_quote(config.keyboard_layout)}; note $? keyboard")
    if config.timezone:
        lines.append(f"raspi-config nonint do_change_timezone {_sh_quote(config.timezone)}; note $? timezone")
    if config.enable_ssh:
        # raspi-config's own inverted boolean convention for do_ssh: 0 means
        # enable/yes, 1 means disable/no - a well-known, deliberate quirk of
        # its own nonint interface, not a bug in this generator.
        lines.append("raspi-config nonint do_ssh 0; note $? ssh")
    if config.wifi is not None:
        lines.append(f"raspi-config nonint do_wifi_country {_sh_quote(config.wifi.country)}; note $? wifi-country")
        hidden_flag = "1" if config.wifi.hidden else "0"
        lines.append(
            f"raspi-config nonint do_wifi_ssid_passphrase {_sh_quote(config.wifi.ssid)} "
            f"{_sh_quote(config.wifi.psk)} {hidden_flag} 1; note $? wifi"
        )

    if config.username and config.password:
        hashed = hash_password(config.password)
        lines += [
            "",
            "# Real rename of the image's own pre-existing first user (uid 1000,",
            "# always present on an official Raspberry Pi OS image) to the",
            "# operator's chosen name/password - the same real mechanism",
            "# userconf-pi (Raspberry Pi Imager's own helper package) uses when",
            "# present, falling back to a direct chpasswd -e on the existing",
            "# account when it is not (an older base image).",
            "FIRSTUSER=$(getent passwd 1000 | cut -d: -f1)",
            "FIRSTUSERHOME=$(getent passwd 1000 | cut -d: -f6)",
            "if [ -f /usr/lib/userconf-pi/userconf ]; then",
            f"    /usr/lib/userconf-pi/userconf {_sh_quote(config.username)} {_sh_quote(hashed)}",
            "else",
            # Real bug caught via a live smoke test, not by inspection: the
            # hash is embedded here as its own single-quoted word,
            # concatenated onto the double-quoted "$FIRSTUSER:" prefix by
            # bare juxtaposition (valid bash string concatenation, no `+`
            # needed) - NEVER interpolated directly inside the double-
            # quoted string. A SHA-512-crypt hash always contains literal
            # `$` field separators ($6$salt$hash) - inside double quotes
            # those are real bash variable expansions (`$6` is positional
            # parameter 6, empty here), silently truncating the hash to
            # nothing and writing an EMPTY password. Single-quoting (like
            # every other value in this file already does) is what
            # actually keeps `$` literal.
            f"    echo \"$FIRSTUSER:\"{_sh_quote(hashed)} | chpasswd -e",
            f"    if [ \"$FIRSTUSER\" != {_sh_quote(config.username)} ]; then",
            f"        usermod -l {_sh_quote(config.username)} \"$FIRSTUSER\"",
            f"        usermod -m -d \"/home/{config.username}\" {_sh_quote(config.username)}",
            f"        groupmod -n {_sh_quote(config.username)} \"$FIRSTUSER\"",
            "    fi",
            "fi",
            f"id -u {_sh_quote(config.username)} >/dev/null 2>&1; note $? account",
        ]
        if config.ssh_authorized_key:
            lines += [
                "",
                f"install -d -m 700 -o {_sh_quote(config.username)} -g {_sh_quote(config.username)} \"/home/{config.username}/.ssh\"",
                f"echo {_sh_quote(config.ssh_authorized_key)} >> \"/home/{config.username}/.ssh/authorized_keys\"",
                f"chmod 600 \"/home/{config.username}/.ssh/authorized_keys\"",
                f"chown {_sh_quote(config.username)}:{_sh_quote(config.username)} \"/home/{config.username}/.ssh/authorized_keys\"",
                "note $? ssh-key",
            ]

    if config.run_installers:
        lines += [
            "",
            "# Installers of HYDRA-UMC-OS the operator asked to run on the first boot: each is tried up to three times, and one failing does not stop the next.",
            "run_installer() {",
            "  local name=$1 try status=1",
            "  for try in 1 2 3; do",
            f"    {INSTALLER_DIRECTORY}/$name --apply; status=$?",
            '    [ "$status" -eq 0 ] && break',
            '    echo "installer $name failed (try $try of 3)" >&2',
            "    sleep 20",
            "  done",
            '  note "$status" "$name"',
            '  [ "$status" -eq 0 ] || echo "$name" >> "$PENDING"',
            "}",
            f"PENDING={PENDING_INSTALLERS}",
            'mkdir -p "$(dirname "$PENDING")"; rm -f "$PENDING"',
        ]
        for name in config.run_installers:
            lines.append(f"run_installer {name}")
        lines += _retry_on_next_boot()

    lines += [
        "",
        'if [ "$FAILED" -eq 0 ]; then echo "first boot: every step done" >> "$LOG"; else echo "first boot: some steps FAILED, see the lines above" >> "$LOG"; fi',
        "rm -f /boot/firmware/firstrun.sh /boot/firstrun.sh",
        "sed -i 's| systemd.run=[^ ]*||' /boot/firmware/cmdline.txt /boot/cmdline.txt 2>/dev/null",
        "sed -i 's| systemd.run_success_action=[^ ]*||' /boot/firmware/cmdline.txt /boot/cmdline.txt 2>/dev/null",
        "sed -i 's| systemd.unit=kernel-command-line.target||' /boot/firmware/cmdline.txt /boot/cmdline.txt 2>/dev/null",
        "exit 0",
        "",
    ]
    return "\n".join(lines)


def cmdline_run_directive(script_path: str = "/boot/firmware/firstrun.sh") -> str:
    """The exact real token Raspberry Pi Imager appends to `cmdline.txt` so
    the kernel runs `firstrun.sh` once, as a systemd unit, before the normal
    boot targets start - real syntax `systemd`'s own kernel-command-line
    parsing understands natively, not a hack."""
    return f" systemd.run={script_path} systemd.run_success_action=reboot systemd.unit=kernel-command-line.target"


def describe_recovery_procedure(config: FirstBootConfig) -> str:
    """D04's own recovery procedure, made concrete: a plain-text note for
    the OPERATOR to keep off the image itself (this module never writes
    it onto the boot partition - a recovery note about how to reach a
    unit does not belong inside that same unit). States exactly what
    login path `config` leaves open, and the real, official Raspberry Pi
    OS mechanism to recover if that path ever stops working - not an
    invented one: dropping an empty `ssh` file onto the boot partition is
    the actual documented way `raspi-config`'s own ecosystem re-enables
    SSH after the fact, the same real interface this whole module already
    builds on."""
    _validate(config)
    lines = ["HYDRA-UMC-OS-REBUILDER - first-boot recovery note", ""]
    if config.username and config.password:
        lines.append(f"- Account configured by this tool: username {config.username!r} (password set, not repeated here).")
        if config.ssh_authorized_key:
            lines.append("- SSH key-based login is also authorized for this account.")
    else:
        lines.append("- No account was configured by this tool - the base image's own existing account (if any) is unchanged.")
    if config.enable_ssh:
        lines.append("- SSH is enabled.")
    else:
        lines.append(
            "- SSH is DISABLED. Real recovery path if remote access is ever needed: mount this unit's boot "
            "partition on another machine and create an empty file named 'ssh' at its root - this is the "
            "real, official Raspberry Pi OS first-boot mechanism that re-enables SSH from that file alone, "
            "no other change required."
        )
    lines.append(
        "- Physical fallback: a display and keyboard connected directly to the unit can always log in locally "
        "with the same account this note describes, independent of the network/SSH state above."
    )
    return "\n".join(lines)


@dataclass(frozen=True)
class BootPartitionPatch:
    """What image_builder.py needs to actually write onto a real boot
    partition - kept separate from the file CONTENT above so tests can
    verify the content and the "where it goes" plan independently."""

    firstrun_sh: str
    firstrun_path: str = "firstrun.sh"
    cmdline_append: str = field(default_factory=cmdline_run_directive)


def build_boot_partition_patch(config: FirstBootConfig) -> BootPartitionPatch:
    return BootPartitionPatch(firstrun_sh=build_firstrun_script(config))


def write_boot_files(patch: BootPartitionPatch, out_dir: Path) -> Path:
    """`firstrun.sh` and the text that makes the system run it (`cmdline-append.txt`), for the command line and the window alike. Readable by their owner
    only: the script holds the Wi-Fi password in clear (on the FAT boot partition the mode has no effect)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    script = out_dir / patch.firstrun_path
    for path, content in ((script, patch.firstrun_sh), (out_dir / "cmdline-append.txt", patch.cmdline_append)):
        descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(content)
        os.chmod(path, 0o600)
    return script
