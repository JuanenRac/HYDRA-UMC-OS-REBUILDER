# CLI Reference

`hydra-umc-os-rebuilder --cli <command>` runs headless - no display, no Qt
runtime required (the `gui` extra can stay uninstalled entirely for a
CLI-only checkout). Every command prints plain, greppable `KEY=value`
summary lines; nothing here is translated (see `i18n.py`'s own header for
why).

## `status`

Prints the real, current GitHub version of every `deployment_target: "cm5"`
project in the HYDRA-UMC/URTC ecosystem - never a fixed list, discovered the
same way `hydra-umc-updater` itself discovers the whole ecosystem (a real
GitHub repository scan, keeping only repositories whose own
`hydra-umc.project.json` opts into `ecosystem: "HYDRA-UMC"`).

```
hydra-umc-os-rebuilder --cli status
hydra-umc-os-rebuilder --cli --owner SomeoneElse status
```

Output:

```
HYDRA-UMC-SERVER 0.4.8 (api/node)
HYDRA-UMC-VISION-STREAMER 0.0.3 (service/python)
...
TOTAL=27
```

## `config`

Writes a real `firstrun.sh` (and a `cmdline-append.txt` sidecar with the
exact token that needs appending to the image's own `cmdline.txt`) into
`--out` - the same real mechanism Raspberry Pi Imager's own "OS
Customisation" screen uses on a Raspberry Pi OS (Trixie+) image. See
[FIRST_BOOT_CONFIG.md](FIRST_BOOT_CONFIG.md) for exactly what this script
does and why.

```
export HYDRA_UMC_FIRSTBOOT_PASSWORD='change-me'
export HYDRA_UMC_FIRSTBOOT_WIFI_PASSWORD='wifi-pass'
hydra-umc-os-rebuilder --cli config --out ./boot \
  --hostname hydra-umc-cm5 --username hydra_umc \
  --wifi-ssid MyNetwork --wifi-country ES \
  --timezone Europe/Madrid --keyboard es
```

The two passwords come from those variables or, with `--secrets-stdin`, from a JSON object on standard input. `--password` and `--wifi-password` on the command line are refused (a command line is visible to every user of the machine) unless the options file sets `secrets.allow_password_argument` to `true`.

Only `--out` is required. A Wi-Fi network needs a password of 8 to 63 characters (or 64 hexadecimal characters), or `--wifi-open` for a network without one. Two files are written, `firstrun.sh` and `cmdline-append.txt`, readable by their owner only; the text of the second goes at the end of the line of `cmdline.txt`. Every other field is optional and independently
skipped when absent (no hostname change, no user created, no Wi-Fi
configured, SSH enabled by default unless `--no-ssh` is given).

**Recovery-procedure guard:** `--no-ssh` without `--username` is refused
(`FirstBootConfigError`) - on this tool's own official base images (no
default user on Trixie and later) that combination leaves the unit
with no login path at all, remote or physical. Pass
`--acknowledge-no-remote-access` to opt in when another way in is
certain. A `--ssh-key` given without both `--username` and `--password`
is refused outright (no acknowledgment override) - it would otherwise be
silently dropped from the generated script, since `firstboot_config.py`
only ever installs a key for the account it is itself creating.

## `build-image`

Builds a complete, ready-to-flash `.img`: downloads the pinned base
Raspberry Pi OS release, loop-mounts it, installs/updates every discovered
CM5 project by running **that project's own `build.sh`** inside the image's
own chroot, and writes the output file.

```
hydra-umc-os-rebuilder --cli build-image --out hydra-umc-cm5.img --work-dir ./work
```

**This command only runs on Linux, as root, with `losetup`/`mount`/
`chroot`/`xz` available** - loop-mounting a raw image and chrooting into it
cannot be meaningfully emulated on Windows. Run it from a real Linux
machine, or WSL2 configured for real loop-device access. On any other
platform this command exits with `BUILD_BLOCKED reason=...` explaining
exactly what is missing, rather than silently doing nothing.

Accepts the same optional `--hostname`/`--username`/`--password`/
`--no-ssh`/`--acknowledge-no-remote-access`/`--ssh-key`/`--wifi-*`/
`--timezone`/`--keyboard`/`--locale` flags as `config` above, threaded
straight into the real build.

`--out` is never a device and never replaces an existing file unless `--overwrite` is given. The build scripts inside the image get their own `/dev` (no disk of the machine) and only `PATH`, the language, the terminal, the time zone and the proxy variables of the environment. An image with a first-boot configuration is readable by its owner only (the person who ran `sudo`).

## `profile-freeze` / `profile-diff` / `profile-update` / `profile-set-required-resources` / `profile-build`

"Versions and compatibility across the set": `status` above always
answers "what is current on GitHub right now" - a live, moving target.
These five commands let a candidate combination be pinned, inspected,
curated and built from without ever silently picking up whatever
"latest" has become since it was frozen.

`profile-freeze` also records the platform and the base image (with its
SHA-256), chosen with the same `--platform`, `--config`,
`--base-image-url` and `--base-image-sha256` as `build-image`. A signed
profile covers them, and `profile-build` stops if an option differs.

```
# Pin the current live ecosystem plan into a named, persisted manifest
hydra-umc-os-rebuilder --cli profile-freeze --name cm5-production --out profiles/cm5-production.json

# Compare a previously frozen profile against the current live ecosystem,
# per project - never a single pass/fail boolean
hydra-umc-os-rebuilder --cli profile-diff --manifest profiles/cm5-production.json

# Refreeze ONLY the named project(s) - every other one stays pinned
# exactly as it was tested before, even if it also changed upstream
hydra-umc-os-rebuilder --cli profile-update --manifest profiles/cm5-production.json --project HYDRA-UMC-SERVER

# Curate the real inventory of resources (relative paths inside a
# project's own installed tree) profile-build refuses to promote an
# image without - repeatable --resource, edits the manifest in place
hydra-umc-os-rebuilder --cli profile-set-required-resources --manifest profiles/cm5-production.json --project HYDRA-UMC-STUDIO --resource dist/index.html

# Build a real .img from EXACTLY the frozen manifest's own commit SHAs -
# never re-resolves "latest" mid-build. Same real Linux/root/tool
# requirements as build-image above; folds real post-build content
# hashes back into the manifest on disk once it succeeds. Refuses to
# install (and therefore never promotes the image) if any project with
# curated required_resources is missing one of them after its own
# build.sh ran.
hydra-umc-os-rebuilder --cli profile-build --manifest profiles/cm5-production.json --out hydra-umc-cm5.img
```

`profile-diff`'s findings are per-project and typed (`UPDATED`,
`ROLE_CHANGED`, `STACK_CHANGED`, `ADDED`, `DROPPED_FROM_CM5`) rather than
a single yes/no answer - a version diff alone was never going to be an honest
compatibility signal by itself.

`profile-set-required-resources` ("Verificación del contenido
distribuido fuera del checkout") is deliberately per-profile, not a
global per-project list: a minimal headless profile and a full
UI-carrying one can require different resources from the same project.
Nothing here is invented from the project's own repository - a human
curates this list once per profile, and `profile-build` checks it for
real against the actual post-build tree, catching a UI asset or runtime
module a project's own `build.sh` silently stopped producing, before an
incomplete image is ever promoted.

## Files written next to a finished image

`profile-build` takes `--platform`, `--config`, `--base-image-url`, `--base-image-sha256`, `--corpus-bundle` and `--corpus-public-key` like `build-image`; the platform is not recorded inside the signed profile.

A successful `build-image` or `profile-build` writes two files beside the image, named after it:

- `<image>.sha256`, one line in the `sha256sum` format, so `sha256sum -c <image>.sha256` checks the image after a copy or a download.
- `<image>.manifest.json`: the image name, its SHA-256 and size, the base image it was built from (label, URL and pinned SHA-256), every installed project with its version and the content hash of what landed on disk, and the version of this tool.

If the two files cannot be written the build is reported as failed, although the image itself has been moved to its place.

## Signed profile manifests

A profile manifest decides which commit of which project goes into an image, so it can be signed:

```
hydra-umc-os-rebuilder --cli profile-keygen --private-out profile.key --public-out profile.pub
hydra-umc-os-rebuilder --cli profile-sign --manifest cm5.json --key-file profile.key
hydra-umc-os-rebuilder --cli profile-verify --manifest cm5.json --trusted-key profile.pub
hydra-umc-os-rebuilder --cli profile-build --manifest cm5.json --out cm5.img --trusted-key profile.pub
```

A build verifies the signature of its profile by default. `profile-build` refuses a profile without a valid `.sig`, and `build-image` (the plan of the repositories, which no signature covers) and the build window refuse to start. The bench mode that builds anyway is off by default: `--allow-unsigned` on `profile-build` and `build-image`, or `HYDRA_UMC_OS_REBUILDER_ALLOW_UNSIGNED=1` (also the only way to open the build window). `--require-signed` stays as an explicit request and wins over the bench mode.

`<manifest>.sig` holds an Ed25519 signature over the SHA-256 of the file's bytes. Keys are 64 hexadecimal characters in a file of their own (the private key is created readable by its owner only and is never overwritten; keep it out of any repository; a private key is read only from a file, never from text on the command line, and a key file that other accounts can read is refused). `--trusted-key` takes the public key itself or a file holding it; `HYDRA_UMC_OS_REBUILDER_PROFILE_PUBKEY` is the fallback. `--require-signed` is off by default (a profile frozen on the same machine needs no signature); `HYDRA_UMC_OS_REBUILDER_REQUIRE_SIGNED=1` turns it on everywhere. A changed file, a signature by another key or a missing signature stops the build before the platform check. A signed manifest is not rewritten by the build: the hashes of what landed go to `<manifest>.built.json`. Needs `pip install 'hydra-umc-os-rebuilder[signing]'`.

## A signed documentation corpus in the image

`build-image --platform cm5|jetson|rk3588 [--config FILE] [--base-image-url URL --base-image-sha256 HEX]` chooses the base image by platform (default: the `platform.name` of the configuration, `cm5`). `cm5` builds from the known Raspberry Pi OS image exactly as before, and its `platform.extra_packages` and `platform.extra_units` (none by default) are installed in the chroot after the projects. `platform.partitions` (`{"boot": 1, "root": 2}` by default) says which partitions of the base image hold the boot files and the root file system; `boot` 0 means an image with no boot partition (only the root is mounted and a first-boot configuration is refused). Any other platform has no list of known images: the image is given with `--base-image-url` and its SHA-256 with `--base-image-sha256` (64 lower-case hexadecimal characters, required; no checksum is fetched from the place the image comes from), and the packages and units of the platform are installed in the chroot after the projects, stopping at the first command that fails (the image is then not promoted). The partition layout is still the one of a Raspberry Pi image (boot partition 1, root partition 2): a base image with another layout is not built yet, and no image was built for a Jetson or an RK3588.

`build-image --corpus-bundle corpus-<release>.json --corpus-public-key KEY` (off unless given; the key may also come from `HYDRA_UMC_OS_REBUILDER_CORPUS_PUBKEY`) puts the documentation index of a release in the image. The corpus is built in CI by HYDRA-UMC-DEV-SERVER and signed on the maintainer's machine with the release key that signs the packages and images: `corpus-<release>.json` with `corpus-<release>.json.sha256` and `corpus-<release>.json.sig` next to it (the `sha256sum` line and the base64 Ed25519 signature of the exact bytes). `KEY` is the public key of that signature, 64 hexadecimal characters or a file holding them.

Before anything is downloaded or mounted the build checks the three files against the key and stops with `BUILD_FAILED error=the documentation corpus was refused: ...` when the corpus is unsigned, altered, signed by another key, not named for its release or not a corpus bundle; a corpus given without a key is refused too (an unchecked corpus is never put in an image). A good corpus is copied to `/opt/hydra-umc/docs-qa/corpus/` with `corpus-record.json` and `release-public-key.hex`, so the service on the device checks the same signature again: `hydra-umc-docs-qa serve --bundle corpus-<release>.json --bundle-public-key release-public-key.hex`. The image holds the public key only. An image built without a corpus is unchanged, and the service then indexes local documents.

## Compressed output

`build-image --compress` and `profile-build --compress` (off by default) compress the finished image with `xz -T0` into `<image>.xz` and write the checksum file and the manifest for that compressed file; the manifest adds `image_uncompressed_sha256`, the hash of the raw image inside. `xz` must be installed on the build host; the check before the download says so if it is not.

## Checks before the download

Before the base image is fetched the build refuses: a plan with no projects, a missing `git` (and `parted`, `e2fsck` and `resize2fs` when `--grow-mb` is used, or `xz` with `--compress`), and a work folder with less free space than the base image needs.

## Images meant to be distributed

`build-image --public-image` and `profile-build --public-image` (off by default) refuse a first-boot configuration and extend the secret scan to the boot partition and to the installed projects (`.env` files, generated `data` folders). A finding stops the image from being promoted. Leave the switch off for an image personalised for your own devices. The **Public image** box of the build window (off by default) does the same for a local build and adds the switch to a remote one.

## Making room in the image

The official image is made to fit a small card, and installing the projects (virtual environments, `node_modules`, build folders) can fill its root file system. `build-image --grow-mb N` and `profile-build --grow-mb N` make the image N MiB larger before it is mounted: the file is extended, partition 2 is grown to the end (`parted resizepart`), the file system is checked (`e2fsck -f`) and grown (`resize2fs`). The default is 0, the size of the base image. The step is covered by tests that check the commands and their order; it has not been run against a real image yet.

## Build backends, artifact cache, signed releases, golden image and boot test

All of these read one options file (`config/rebuilder.example.json` lists every key; give yours with `--config` or `HYDRA_UMC_OS_REBUILDER_CONFIG`). Everything is off by default and unknown keys are refused. None of the commands writes an image, a device or a tag.

- `build-plan [--project NAME=COMMIT ...] [--write-pigen-stage DIR] [--platform cm5|jetson|rk3588]`: what `build_backend.name` (`chroot`, `nspawn` or `pigen`) would do and which tools the host lacks, and the plan of the platform (base image, packages, units, the commands written out); `--write-pigen-stage` writes the pi-gen stage files into a new folder, with the packages and units of the platform when it has any. The option `platform.name` (default `cm5`, which adds nothing, so the images of today do not change) chooses between `cm5`, `jetson` (base image of JetPack, `nvidia-jetpack`, `nvpmodel.service`) and a GENERIC `rk3588` (a Debian arm64 root file system plus the vendor kernel, device tree and boot loader that the builder supplies; no board is chosen); `platform.extra_packages` and `platform.extra_units` add to the platform. pi-gen builds Raspberry Pi images only, so another platform with `pigen` is refused. The same table is declared in HYDRA-UMC-OS (`config/platforms/*.json`). Planned in simulation: no image of `jetson` or `rk3588` was built.
- `cache-status`, `cache-prune`: the artifact cache keyed by (project, full commit); needs `artifact_cache.enabled` and a directory; entries are checked against their SHA-256 and the least recently used are removed beyond `max_gb`.
- `release-manifest --image F --version V --commit SHA --output release.json`, `release-sign --manifest release.json --key-file KEY`, `release-verify --manifest release.json --image F [--trusted-key K] [--repo DIR]`: image, SHA-256, Ed25519 signature and (with `require_signed_tag`) the signed tag. Without a signature the answer is `RELEASE_CONSISTENT`, not `RELEASE_VERIFIED`; a signed tag is accepted only together with a signed manifest. The private key stays outside any repository.
- `golden-register --image F --store DIR --version V --commit SHA --key-file KEY [--replace]`, `golden-verify --store DIR [--trusted-key K] [--minimum-version V]`: the known-good recovery image lives on the host in a store folder (image, `golden.json`, `golden.json.sig`), signed with Ed25519 under a domain of its own; replacing it needs `--replace` and a newer version; verification checks the signature and the SHA-256 of the image. The device holds no copy.
- `delta-create --base OLD --target NEW --store DIR --key-file KEY [--block-size N]`, `delta-apply --base OLD --store DIR --output NEW [--trusted-key K]`: a signed delta between two images for an A/B update. The store holds `delta.json`, `delta.bin` (only the changed blocks) and `delta.json.sig` (Ed25519 under its own domain). Applying checks the signature, the base and the data, and writes the output only if the rebuilt image has the hash of the target.
- `boot-test --image F`: boots the image in QEMU with a throw-away overlay and reads the serial log; the result is `skipped` (with the reason) when `boot_test.enabled` is off or QEMU is not installed. With `boot_test.extract_kernel` on, the kernel (`kernel_name`) and the device tree (`dtb_name`, optional) are first copied out of the boot partition with `sfdisk` and `mcopy` and given to QEMU with `-kernel` and `-dtb`.
- `config`, `build-image` and `profile-build` take `--run-installer install_X.sh` (repeatable, off by default): the first boot then runs that installer of HYDRA-UMC-OS with `--apply` from `/opt/hydra-umc/src/HYDRA-UMC-OS/provisioning/`. Without it nothing is installed on the first boot.
- `tools/installer_tree_check.py --os DIR` runs every installer of a HYDRA-UMC-OS checkout through the links of a tree laid out like an image (dry-run and the `ROOT`/`SOURCE` lines, never `--apply`) and exits 1 when one does not find its project; the hand-written installers (no `SOURCE` project) are listed as skipped and not run.
