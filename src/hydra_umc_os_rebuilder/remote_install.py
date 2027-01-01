# =============================================================================
# HYDRA-UMC-OS-REBUILDER - What a remote build installs and builds from: remote_install.py
# Copyright (C) 2026 JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
# GPL-3.0-or-later - see LICENSE
# =============================================================================
"""A remote build runs, as root, the rebuilder on another machine. Two things used to float:

  * the rebuilder itself was installed from the tip of `main`, so the remote ran a different
    version from the one the operator was using;
  * the remote discovered the ecosystem plan again instead of using the one the operator had
    reviewed, so "the exact same project set the user already reviewed" was not true there.

`remote_install_spec` pins the rebuilder to the release tag of the version that is running (or to
a reference the operator names), and the GUI sends the frozen profile to the remote and builds
from it (`profile-build`), so the remote installs exactly the commits that were reviewed.
"""
from __future__ import annotations

import hashlib
import os
from pathlib import Path
import re
import shlex

REPO_URL = "https://github.com/JuanenRac/HYDRA-UMC-OS-REBUILDER.git"
REF_ENV = "HYDRA_UMC_REBUILDER_REMOTE_REF"
_VERSION = re.compile(r"^\d+\.\d+\.\d+(?:\.\d+)?$")
_REF = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]{0,99}$")


class RemoteInstallError(ValueError):
    """The reference for the remote install is not usable."""


def remote_ref(version: str, override: str | None = None) -> str:
    """The git reference the remote installs: `override` (or the environment variable) when given,
    otherwise the tag `v<version>` of the running release. A development build with no real version
    has no tag to pin to and is refused rather than falling back to `main`."""
    wanted = (override if override is not None else os.environ.get(REF_ENV, "")).strip()
    if wanted:
        if not _REF.fullmatch(wanted) or ".." in wanted:
            raise RemoteInstallError(f"{wanted!r} is not a valid git reference")
        return wanted
    if not _VERSION.fullmatch(version):
        raise RemoteInstallError(
            f"this copy ({version}) has no release version to pin the remote install to; set {REF_ENV} to a tag or commit"
        )
    return f"v{version}"


def remote_install_requirement(version: str, override: str | None = None) -> str:
    """The pip requirement for the rebuilder on the remote host, pinned to a reference."""
    return f"hydra-umc-os-rebuilder @ git+{REPO_URL}@{remote_ref(version, override)}"


_STALE_NAME = re.compile(r"^hydra-umc-os-rebuilder-build\.[A-Za-z0-9]{1,32}$")


def stale_work_dirs(listing: str, work_base: str) -> list[str]:
    """The old work folders of this tool named by the listing of `find`, and nothing else.

    The listing is split by lines, so a folder somebody made on purpose with a line break in its name would come back as two entries, and the second
    one could be a name that `rm -rf` reads against the working directory of the session. Only an entry that is exactly `work_base` followed by a
    name that `mktemp` makes for this tool is returned; everything else is dropped.
    """
    base = work_base.rstrip("/")
    found: list[str] = []
    for line in listing.splitlines():
        directory, _, name = line.rpartition("/")
        if directory == base and _STALE_NAME.match(name):
            found.append(line)
    return found


# Removes one work folder of a remote build, as root. A build that was killed leaves the /dev, /proc and /sys of the host mounted under its
# folder: a plain `rm -rf` walks into them and deletes the device nodes of the machine. So the folder is removed only when no process uses it
# and nothing is mounted under it any more, and `rm` never crosses into another file system.
_CLEANUP_SCRIPT = r"""
set -u
d=$1
table=${2:-/proc/self/mountinfo}
case "$d" in */hydra-umc-os-rebuilder-build.*) ;; *) echo "CLEANUP=REFUSED $d is not a work folder of this tool"; exit 2 ;; esac
[ -d "$d" ] || exit 0
d=$(cd "$d" && pwd -P) || exit 2
command -v pgrep >/dev/null 2>&1 || { echo "CLEANUP=KEPT $d: pgrep is missing, so a running build cannot be ruled out"; exit 4; }
if pgrep -f -- "$d/" >/dev/null 2>&1; then echo "CLEANUP=KEPT $d: a build is still using it"; exit 4; fi
[ -r "$table" ] || { echo "CLEANUP=KEPT $d: the mount table cannot be read"; exit 3; }
mounted() { awk -v d="$d/" 'index($5, d) == 1 { print $5 }' "$table"; }
for m in $(mounted | sort -r); do umount "$m"; done
if [ -n "$(mounted)" ]; then echo "CLEANUP=KEPT $d: something is still mounted under it; restart that machine and remove it then"; exit 3; fi
for l in $(losetup -a 2>/dev/null | grep -F "($d/" | cut -d: -f1); do losetup -d "$l"; done
rm -rf --one-file-system -- "$d"
"""


def cleanup_command(path: str) -> str:
    """The command that removes the work folder `path` on the remote host; it says `CLEANUP=...` when it keeps it."""
    return f"sudo -n sh -c {shlex.quote(_CLEANUP_SCRIPT)} sh {shlex.quote(path)}"


class RemoteDownloadError(RuntimeError):
    """The finished image could not be brought from the remote host whole. What was here before is untouched, and the remote folder is kept."""


def download_image(sftp, remote_image: str, local_image: Path) -> None:
    """The image with its `.sha256` and `.manifest.json`: each arrives as `.part`, the image is checked against the checksum, and only then do they take
    their names."""
    names = (("", local_image), (".sha256", local_image.with_name(local_image.name + ".sha256")), (".manifest.json", local_image.with_name(local_image.name + ".manifest.json")))
    parts = {suffix: path.with_name(path.name + ".part") for suffix, path in names}
    local_image.parent.mkdir(parents=True, exist_ok=True)
    try:
        for suffix, part in parts.items():
            sftp.get(remote_image + suffix, str(part))
            if suffix in ("", ".manifest.json"):
                os.chmod(part, 0o600)  # the image may carry the first-boot secrets
        expected = parts[".sha256"].read_text(encoding="utf-8").split()
        digest = hashlib.sha256()
        with parts[""].open("rb") as handle:
            while chunk := handle.read(1 << 20):
                digest.update(chunk)
        if not expected or expected[0].lower() != digest.hexdigest():
            raise RemoteDownloadError("the downloaded image does not match its SHA-256")
        # the checksum names the file as it was called over there
        parts[".sha256"].write_text(f"{digest.hexdigest()}  {local_image.name}\n", encoding="utf-8")
        for suffix, path in names:
            os.replace(parts[suffix], path)
    finally:
        for part in parts.values():
            part.unlink(missing_ok=True)
