# Changelog

## [Unreleased]

- The README files in the eight languages state the current number of automated tests, 520.
- The signed build (`profile-build`) takes the same platform, options-file and corpus options as `build-image`.
- The window has a field for the extra space of the image and shows the fingerprint field with password authentication too.
- A frozen profile records the platform and the base image (`profile-freeze` takes the platform options); the signature covers them and `profile-build` stops when an option says otherwise.
- An installer that fails on the first boot is also tried again on each later boot, until it succeeds.
- The build checks that the extra space asked for the image fits in the work folder before downloading.
- A public image is refused when it holds SSH host keys, a machine identifier or files with credentials (`.netrc`, `.git-credentials`, `.npmrc` with a token, the GitHub CLI hosts file).
- The window no longer fills in an address and an account of a particular machine for a remote build.
- The first boot writes what each step did to `hydra-firstboot.log` on the boot partition and tries a failing installer three times.

### Fixed

- **An output that exists or is a device is never written** unless `--overwrite` is given for a file; the image takes its place with a rename.
- **The build scripts get a `/dev` without the disks of the machine,** and an environment without passwords or tokens.
- **A remote image is downloaded with its checksum and manifest,** checked before it replaces anything; after a failed download it stays on the remote host.
- **A Wi-Fi password that cannot work is refused;** a network without password is chosen with `--wifi-open`.
- **`--run-installer` alone is applied,** and the window and the command line write `cmdline-append.txt` together with `firstrun.sh`, readable by their owner only.
- **Replacing the golden image never writes over the one in use,** and a cut leaves one that verifies.
- **On Linux the file chosen in a dialog keeps its leading slash.**

## [0.4.3] - Window builds work and the remote clean-up is safe

### Fixed

- **The remote clean-up can no longer delete the devices of the machine:** a work folder is removed only when no build uses it, after unmounting what is under it, and never across file systems. A build that is terminated, or loses its session, unmounts the image. Tried with stand-in commands only.
- **The local build from the window keeps the SDK commit:** every project that uses the SDK stopped the build.
- **The remote build from the window no longer always ends blocked:** it now says to the remote host that this is an unsigned bench build, as the window already requires on this computer.

- Window: the public image option wraps instead of pushing the Build Image column past its edge, and the host key fingerprint hint is shown above its field instead of being cut inside it. A test loads the window in the eight languages and fails when something leaves its column or a label is cut.

- READMEs: the safety note says which real machines motion commands have moved (a 3D printer and a pick and place machine, not a CNC or a laser).

### Changed

- The README screenshots are taken again with the current interface.
- The screenshot of the README is taken again from the current window.

## [0.4.2] - Malformed golden record is refused cleanly

### Changed

- The lock of the shared tools records the current text of `tools/status_lights.py` and `tools/universal_readme_check.py`.
- The name and e-mail of the author are now in the file headers.

### Fixed

- **A golden record that is valid JSON of another shape is a refusal, not a traceback:** a `golden.json` holding a list or a number ended `verify` and a replacing `register` with an `AttributeError`; it is now refused as "not a golden image file". Tests for the unreadable, misshapen and wrong-format record and for a record that names an empty, nested, outside or missing image file.

- **The shared project tool is refreshed:** `doctor` counts a CHANGELOG note written right under the version heading, and the ecosystem release check reports a clear problem when `repositories` is not a list.
- **The README is regenerated from its source:** the iOS app is listed as SwiftUI in the related repositories, in the eight languages.

## [0.4.1] - Hardening and fixes

- **The shared tool lock no longer names the removed workflow:** `tools/shared_tools.lock.json` drops `dashboard-dispatch.yml`, which is not part of the repository any more.

- **No workflow runs on a timer any more:** the scheduled triggers (and the notice sent to the central dashboard, where there was one) are removed, so GitHub Actions only works on the software of this repository when it changes or when a person starts it.

- **A build asks for a signed profile by default:** `profile-build` verifies the signature of its profile against the trusted key unless the bench mode is switched on on purpose, and `build-image` and the build window (the plan of the repositories, which no signature covers) refuse to start. The bench mode is `--allow-unsigned` or `HYDRA_UMC_OS_REBUILDER_ALLOW_UNSIGNED=1`, off by default; the refusal is written in the eight languages. Tests for the refusal and for both ways of turning the bench mode on.

- **A build says clearly that what goes into the image is not signed:** the components are cloned at a commit hash and no signature is checked, so the build now starts with that warning (in the eight languages in the window). A profile built with `--require-signed` does not show it. Requiring signatures is not on yet.

- **The READMEs state the measured test count:** the badge, the test section and the status table said 391 tests in the eight languages; the count measured by the runners is 486.

- **A boot log is no longer judged by an empty marker, a damaged cache entry is a miss and a damaged release manifest is a refusal:** an empty string in `boot_test.ready_markers` or `boot_test.failure_markers` matched the first byte of any log, so every boot, even a silent one, was reported as ready (or failed); empty markers are now ignored. An entry of the artifact cache that held valid JSON of another shape (a list, a number) ended the lookup, the listing and the pruning with a traceback; it is now a miss and the entry is removed. A release manifest that was valid JSON but not an object, and a release image that was gone, ended `release-verify` with a traceback; both are now refusals that name the cause.
- **More tests for the signed delta, the signed corpus, the boot test and the cache:** every record of a signed delta that points outside the base or its data, has a block of an impossible length, a swapped payload or a wrong target is refused and leaves no output; the signed corpus is checked for a missing or oversized file, a key that is not a key, a digest or signature that does not hold, a file that is not a corpus of that release and a copy that differs after it is written; the boot test is run against real child processes (a tool that fails, one that never ends) and every damaged partition table; the cache and the release channel are checked with files of the wrong shape. The coverage floor of the simulation workflow goes from 75 to 81, below the 82 % measured on main.

## [0.4.0] - A release is only called verified when its manifest is signed

- **A release is only called verified when its manifest is signed:** `release-verify` answers `RELEASE_CONSISTENT` when the image only agrees with the manifest next to it; `require_signed_tag` without a signed manifest is refused, because a signed tag says nothing about the image.
- **The SDK goes into an image at one commit:** the plan resolves the commit of HYDRA-UMC-SDK with those of the projects, and a build that would clone its default branch is refused (`HYDRA_UMC_REBUILDER_ALLOW_UNPINNED_SDK=1` does it on purpose). Tests.
- **The partitions of the base image are an option, not a fixed pair (`platform.partitions` of the configuration, `PartitionLayout` of `image_builder.py`):** `build-image` always grew, checked and mounted partition 2 as the root and partition 1 as the boot partition, which is right for Raspberry Pi OS and wrong for an image of another platform. `platform.partitions` (`{"boot": 1, "root": 2}` by default, so the images of today do not change) names the root partition and the boot partition, and `boot` 0 means an image with no boot partition: only the root is mounted and a first-boot configuration, which is written on the boot partition, is refused with a clear message. The option is checked when the configuration is read (whole numbers, root from 1, boot another one or 0). Made in simulation with fake commands; no image of another platform was built. Tests: the layout, the growth of partition 3, the wait for its node, the refusal of a first-boot configuration, the mounts of a layout with no boot partition and the bad values of the option.

## [0.3.9]

- **A signed profile is built from the bytes that were verified, and a private key is read only from a file that is the owner's alone:** `profile-build --require-signed` parsed the manifest from the file a second time after the signature had been checked, so a file changed in between would have been built; the check now hands back the verified bytes and the build parses those. The golden-image, delta and release checks read their record once for the same reason. `--key-file` of `profile-sign`, `release-sign`, `golden-register` and `delta-create` no longer accepts the 64 hexadecimal characters as text (they would show in the process list and in the shell history) and, on Linux, refuses a key file that other accounts can read. Tests for the refusals and for the verified bytes.

- **A profile file is checked for the name of each project, the SDK commit and the required resources before anything is cloned:** `from_json` refuses a project name that is not a plain name (`../../..` would have made the clone land outside the mounted image), an SDK commit that is not a full 40-character hash (a branch name or an option would have gone to `git checkout`) and a required resource that is an absolute path or climbs with `..`.

- **The removal of old work folders on a remote build host takes only folders this tool made:** the listing of old folders is limited to the account that builds and every entry must be exactly the work directory plus a name of the form that `mktemp` gives this tool, so a folder with a line break in its name can no longer make `sudo rm -rf` reach a path relative to the session. `tests/test_chroot_and_remote.py` covers it.
- **A partition that does not appear or does not mount is a failed build, not an exception:** `build_image` called `_wait_for_partitions` and the two `mount` commands outside any guard, so a loop device whose partitions never showed up, or a boot or root partition that would not mount, raised out of the function (the command line ended with a traceback instead of `BUILD_FAILED`); it now returns the usual failed result (`the image could not be mounted: ...`), never promotes the image, and unmounts only what it really mounted before it releases the loop device. Found by the new simulation bench.
- **Simulation bench of the image build:** `tests/test_simulation_faults.py` runs the real `build_image` over a twin of the Linux host (loop devices, mounts, `git`, `chroot`) that makes each single step fail, once with an exit status and once with a time-out, from the download to the release of the loop device: the build always returns a result, names the failure, never puts a half-built image at the output path, leaves no mount, no loop device and no half-downloaded file (except what the failing release itself was to free, and then it says so), and a build started again from a fresh base image gives the same content hashes as one that never failed. The workflow `simulation.yml` runs it, `docs/SIMULATION.md` lists every scenario of the bench and the physical tests that are still pending, and the evidence of the manifest is now `simulator`.


- Build version synchronized with `hydra-umc.project.json` and the repository-native version source.

## [0.3.8]

- **`build-image --platform` chooses the base image by platform:** `cm5` (the default) keeps the known Raspberry Pi OS image and adds no command; `jetson` and the generic `rk3588` take the base image from `--base-image-url` with a required `--base-image-sha256` (no checksum is fetched from the place the image comes from), and the packages and units of the platform, with `platform.extra_packages` and `platform.extra_units`, are installed in the chroot after the projects, stopping at the first command that fails so the image is never promoted. Tested with the builder and the downloads doubled; the partition layout is still that of a Raspberry Pi image, and no image was built for a Jetson or an RK3588.

- **The image is planned for a platform: `cm5`, `jetson` or a generic `rk3588` (`platform.name`, `src/hydra_umc_os_rebuilder/platforms.py`, `build-plan --platform`):** each platform names the base image, the extra packages and the units, and the backends that can build it (the same table as `config/platforms` of HYDRA-UMC-OS, which a test compares when the two repositories are side by side). `cm5` is the default and adds nothing, so the pi-gen stage and the images of today are unchanged; `jetson` plans `nvidia-jetpack` and `nvpmodel.service` over the root file system of the JetPack in use; `rk3588` is generic and names no board. `platform.extra_packages` and `platform.extra_units` add to any platform and reach the pi-gen stage as `00-packages` and a unit script; pi-gen is refused for a platform that is not a Raspberry Pi. The plan runs nothing; no image was built for a Jetson or an RK3588, and the chroot build itself still takes the base image it is given.
- **The SDK pin and the shared tools are up to date:** the SDK dependency names the newest release tag, and the shared tools are the canonical copies again.

All notable changes to this project are documented here.

- **A signed documentation corpus can go into an image (`build-image --corpus-bundle FILE --corpus-public-key KEY`, off unless given):** the corpus built in CI by HYDRA-UMC-DEV-SERVER and signed with the release key (`corpus-<release>.json` with its `.sha256` and `.sig`) is checked against the trusted public key before anything is downloaded or mounted; an unsigned, altered, foreign-signed, mis-named or non-corpus file, or a corpus given without a key, stops the build, and a good one is copied to `/opt/hydra-umc/docs-qa/corpus/` with a record and the public key so the service checks the same signature on the device. The image holds no private key. `tests/test_corpus_delivery.py` (10 tests, throw-away keys) covers each refusal and the copy.

- **A signed delta between two images (`delta-create`, `delta-apply`):** `delta-create --base OLD --target NEW --store DIR --key-file KEY [--block-size N]` writes `delta.json` (the size and SHA-256 of both images and the list of blocks), `delta.bin` (only the blocks that changed) and `delta.json.sig`, an Ed25519 signature under a domain of its own, so a release or a golden-image signature never passes as a delta one. `delta-apply --base OLD --store DIR --output NEW --trusted-key K` checks the signature, the hash of the base and of the data, rebuilds the image block by block and replaces the output only when the SHA-256 of the result matches the target; a wrong base, another key, a changed record or changed data is refused and leaves no partial file. 6 new tests, one of them through the command line.

- **More tests of the command line, the language choice, the host key store and the boot test, and a simulation bench with a coverage floor:** `tests/test_cli_commands.py` (35 tests) runs every command through `main()` with the build itself replaced by a recorder: the first-boot files, the image build and the options it hands to the builder, the profile freeze, diff, update and resources, the signing round trip (a changed manifest is refused), `profile-build` signed and unsigned (a signed file is never rewritten), the release manifest, signature and verification, the golden image (a replacement only on request, a tampered image refused), the cache and the boot test. `tests/test_language_hostkeys_boot_edges.py` (41 tests) covers how the language of the window is chosen and saved, the pinned host keys (a changed key is refused, a refused key is never pinned, a seeded set of random keys) and the boot test with a launcher that prints a serial log. The new workflow "Simulation bench" runs the pipeline scenarios on their own and a job measures the coverage with a floor that must not go down.

- **A saved-language file that holds a list or a number no longer stops the window from opening:** it is read as no saved choice, like a file that is not JSON.

- Build version synchronized with `hydra-umc.project.json` and the repository-native version source.

## [0.3.7] - **README: the platform statement:** the description says what this project serves today (the CM5 pilot bench) and that the target platform of HYDRA-UMC, an NVIDIA Jetson Orin NX 16 GB, is a design that has not been built or tested.
- The installers of HYDRA-UMC-OS are run through the links of an image tree: `tools/installer_tree_check.py` (and the manual workflow `installer-tree.yml`) lays out a tree like the one the builder makes (the OS checkout, one stub project per installer, the capit

- **The installers of HYDRA-UMC-OS are run through the links of an image tree:** `tools/installer_tree_check.py` (and the manual workflow `installer-tree.yml`) lays out a tree like the one the builder makes (the OS checkout, one stub project per installer, the capital-letter links of `link_checkout_for_installers`) and runs every `install_*.sh` through its link with bash: first the dry-run the scripts promise, then the `ROOT` and `SOURCE` lines, and fails when `$SOURCE/hydra-umc.project.json` does not resolve; the hand-written installers (no `SOURCE` project, they ask for root first) are listed as skipped and never run. Nothing is installed (no `--apply`, no root). A made tree, not an image.
- **The first boot can run installers, off by default:** `--run-installer install_X.sh` (repeatable, on `config`, `build-image` and `profile-build`) adds `/opt/hydra-umc/src/HYDRA-UMC-OS/provisioning/install_X.sh --apply` to the first-boot script, one failing installer does not stop the next; names that are not `install_<name>.sh` are refused. Without the option the image holds checkouts and installs nothing.
- **The boot test can take the kernel and the device tree out of the boot partition:** with `boot_test.extract_kernel` on (off by default; `kernel_name`, `dtb_name`), `sfdisk --json` gives the offset of the FAT boot partition and `mcopy` copies the files out without mounting anything, and QEMU is started with `-kernel` and `-dtb`; when a tool or a file is missing the result is `skipped` with the reason, never passed. 28 new tests with fake runners and a real bash for the installers.
- **The growth of the root partition is run on a real loop device (manual workflow):** `tools/grow_image_check.py` and the workflow "Grow the root partition of an image" build a small made-up image (FAT boot and ext4 root with a marker file each) and grow it with the builder's own `extend_image_file` and `grow_root_partition` (parted, e2fsck, resize2fs), then check the size of the file, that partition 2 reaches its end, that the file system is clean and has the new room free, that both marker files are intact and that a growth of zero or less is refused. It is not the image of Raspberry Pi OS itself.
- **The pi-gen backend is checked against the real pi-gen by a manual workflow:** `pigen-stage.yml` clones the official pi-gen, writes the custom stage into it with the builder's own code, copies the OS repository in as the payload and checks the shape pi-gen expects (`tools/pigen_stage_check.py`: scripts parse and are executable, the stage list names stages that exist, the earlier stages do not export an image). With `build_image` on it also runs the docker build of pi-gen and reports the size and SHA-256 of the image. Booting the image on the board is pending.

## [0.3.6] - The build test of the repository compiles only on CI or when allowed: for the stacks that compile (rust, go, android, flutter, firmware-c), tools/buildtest.py prints BUILDTEST=SKIPPED with exit status 2 on a plain PC, never a... (and 5 more changes)

- **The build test of the repository compiles only on CI or when allowed:** for the stacks that compile (`rust`, `go`, `android`, `flutter`, `firmware-c`), `tools/build_test.py` prints `BUILD_TEST=SKIPPED` with exit status 2 on a plain PC, never a pass; `ALLOW_LOCAL_BUILD=1` allows it and a CI runner always may. The `python` and `node` stacks are not locked.

- **A golden (recovery) image kept on the host and signed:** `golden-register --image F --store DIR --version V --commit SHA --key-file KEY` copies a known-good image into a store folder and writes `golden.json` (name, size, SHA-256, version, commit) with an Ed25519 signature `golden.json.sig`; `golden-verify --store DIR [--trusted-key K] [--minimum-version V]` checks the signature and the hash of the image before it may be used to recover a device. The signature has its own domain (a release or profile signature never passes as a golden one), an existing golden is replaced only with `--replace` and only by a newer version, and the private key is a file outside any repository. The device keeps no copy (there is no flash for a third slot); the updater reinstalls the full image by the normal route. 5 new tests with throw-away keys.
- **The image plan follows the default branch and checks the manifest at the commit it will install:** the plan keeps the branch discovery read each manifest from (the default branch of the repository) instead of a fixed `main`, and `fetch_ecosystem_plan` reads `hydra-umc.project.json` again at the resolved commit; a project whose version or `deployment_target` there differs from the plan (the branch moved while planning) or whose manifest cannot be read is left out of the build and reported, never built mismatched.
- **The refusal of a password argument is one fixed sentence:** the message that stops `--password` and `--wifi-password` on the command line is built only from fixed text and the names of the two environment variables, never from what was typed; a test checks the typed value does not appear.
- **A password on the command line is refused:** `--password` and `--wifi-password` stop the command with a message that points to `HYDRA_UMC_FIRSTBOOT_PASSWORD`, `HYDRA_UMC_FIRSTBOOT_WIFI_PASSWORD` and `--secrets-stdin`, unless the options file sets `secrets.allow_password_argument` (off by default). 4 new tests.
- **The README shows a screenshot of the window** (the projects found for the image, the build options and the log), taken with a made-up list of projects by `tools/capture_screenshots.py`; the list and the captions in the eight languages are in `docs/screenshots.json`.

## [0.3.5] - A build plan for systemd-nspawn and pi-gen, an artifact cache keyed by project and commit, a signed release channel for images and a boot test prepared for QEMU

- **Other ways to build, prepared and switched off:** `build-plan` shows what the build backend named in the options file would do (`chroot`, the default; `nspawn`, the `systemd-nspawn` command around an install; `pigen`, the files of a pi-gen stage that copies the checkouts) and `--write-pigen-stage DIR` writes the stage into a new folder. Nothing is run or built; it reports the tools the host lacks. All options live in one file (`config/rebuilder.example.json`, given with `--config` or `HYDRA_UMC_OS_REBUILDER_CONFIG`); unknown keys are refused.
- **An artifact cache by project and commit:** with `artifact_cache.enabled` (off by default) what an install produced is kept under `<directory>/<project>/<commit>/`, keyed only by a full 40-character commit, checked against its SHA-256 on every use, and the least recently used entries are removed beyond `max_gb`; `cache-status` and `cache-prune` show and trim it.
- **Signed image releases:** `release-manifest` writes `release.json` (image name, size, SHA-256, version, commit and tag) for a finished image and prints the `git tag -s` command to run (no tag is made), `release-sign` signs it with an Ed25519 key file kept outside the repository, and `release-verify` checks the image against the manifest, the signature and, with `require_signed_tag`, the signed tag with `git verify-tag` on the same commit. The release signature uses its own domain, so a signed profile cannot pass as a release.
- **A boot test of the image in QEMU, prepared:** `boot-test` builds the QEMU command (the image attached as a throw-away overlay, so the file is never written), reads the serial log for a ready or a failure marker and can plan the SSH command that runs the read-only runtime check of HYDRA-UMC-OS. It runs only with `boot_test.enabled` on and QEMU installed; otherwise the result is "skipped" with the reason, never "passed". 9 new tests.
- **An image the installers of HYDRA-UMC-OS can find their projects in:** every project the build installs also gets a relative link `/opt/hydra-umc/src/<NAME>` (the repository name in capitals) to its checkout, so that `/opt/hydra-umc/src/HYDRA-UMC-OS/provisioning/install_<x>.sh --apply` finds `ROOT` at `/opt/hydra-umc/src` with every project of the image next to it (before, the installers looked for `/opt/hydra-umc/HYDRA-UMC-SERVER` and the image only had `/opt/hydra-umc/hydra-umc-server`).
- **A deployment record in the image:** `/opt/hydra-umc/deploy-plan.json` (`hydra-image-deploy/1`) lists, for each project of the image, whether HYDRA-UMC-OS has an installer that follows its deployment contract (installer, target, unit and the command to run) or why it has none; it is written from the table of installers of the checkout of HYDRA-UMC-OS that is in the image. The image still holds checkouts and nothing else: no account, unit or service is made or enabled by the build.

## [0.3.4] - Signed profile manifests, compressed output, a fuller check before downloading and a public image option

- **Signed profile manifests:** `profile-keygen` creates an Ed25519 key pair, `profile-sign` writes `<manifest>.sig` (a signature over the SHA-256 of the file) and `profile-verify` checks it against a trusted public key. `profile-build --require-signed` (or `HYDRA_UMC_OS_REBUILDER_REQUIRE_SIGNED=1`; off by default) refuses a manifest whose signature does not verify, before anything else happens, and then leaves the signed file untouched, writing the hashes of the build to `<manifest>.built.json`. Needs the new `signing` extra (`cryptography`). 7 new tests.
- **Compressed output with `--compress`:** `build-image` and `profile-build` take a switch (off by default) that compresses the finished image with `xz -T0` into `<image>.xz`; the checksum file and the manifest are then written for the compressed file, and the manifest also carries the hash of the raw image inside it. Tested with a stand-in for `xz`; not yet timed on a multi-gigabyte image.
- **A fuller check before anything is downloaded:** the build refuses an empty plan, a host without `git` (and without `parted`, `e2fsck` and `resize2fs` when the image is grown, or `xz` when it is compressed), and a work folder without room for the base image, instead of discovering it after the download. 4 new tests.
- **A "Public image" box in the build window:** the box (off by default, with its text in all eight languages) turns on the public-image checks for a local build and adds `--public-image` to the command of a remote build.
- **`--public-image` for images meant to be distributed:** `build-image` and `profile-build` take a switch (off by default) that refuses a first-boot configuration (its script keeps the Wi-Fi password and the account hash in clear on the boot partition) and makes the secret scan also look at the boot partition (first-boot script, Wi-Fi, account and cloud-init seed files) and at the installed projects (`.env` files and generated `data` folders); any finding stops the image from being promoted, as the existing scan already does. Without the switch nothing changes.

## [0.3.3] - The base image pinned by its digest, a checksum file next to every image, room for the projects and the universal README

- **The notes of the project manifest no longer carry a hand-written test count:** the counts went out of date at every change; the number of tests is stated by the README, which is checked against the code.
- **README in the universal layout:** the README and its seven translations follow the layout that the four families share (22 sections in a fixed order), with an architecture picture and a repository-structure picture drawn from `docs/architecture.json` and `docs/structure.json`; the CI validator checks both pictures and the file tree.

- **The layout of the README is checked in the CI:** the validator runs `tools/universal_readme_check.py` and lists, as a warning, what differs from the universal layout of the README.
- **The base image is pinned by its SHA-256.** The download is checked against the digest recorded in the tool instead of one taken from the same server, and a download kept by an earlier build with that digest is reused instead of fetched again.
- **The shared SDK is installed first**, before the projects that import it (the rest keep their name order).
- **The pinned SDK commit of a frozen profile survives the commit lookup** (it was lost when the plan was resolved).
- **First-boot Wi-Fi:** the password is passed to `raspi-config` as plain text (it was given the country code in that position).
- **A checksum file and a content manifest next to every finished image**: `<image>.sha256` (the `sha256sum` format) and `<image>.manifest.json` (base image, projects with their versions and content hashes, builder version); documented in `docs/CLI_REFERENCE.md`.
- **Room for the projects.** `build-image --grow-mb N` and `profile-build --grow-mb N` extend the image file, grow the root partition and its file system before mounting (default 0, the size of the base image); documented in `docs/CLI_REFERENCE.md`. Tested on the commands and their order, not on a real image yet.
- **A remote build no longer fails while `pip` installs this tool on a slow host**: that step has its own 30-minute limit instead of the 30 seconds of an ordinary remote command.
- The password hashing library is required at 1.7.4 or newer (the last release, the one that works on current Python versions).
- The README in the eight languages says what the image contains and that no service starts by itself.
- CI lints the Python sources with `ruff`; the six findings it reported are fixed. 5 new tests.

## [0.3.2] - The SSH host key of a remote build machine is pinned on first use and no default Wi-Fi country

- **The SSH host key of a remote build machine is pinned on first use.** An unknown host is refused with its SHA-256 fingerprint; entering that fingerprint (new field in the remote build form, checked on the machine itself) pins the key, and from then on a different key is refused as changed whatever is entered. Nothing is accepted silently any more.
- **No default Wi-Fi country.** `--wifi-country` and the country field of the interface are required with a Wi-Fi network; the old default `US` set the radio rules of the wrong country for most installations.
- **The chroot is complete**: the build mounts `/proc`, `/sys`, `/dev` and `/dev/pts` (the `/dev` binds are `rslave`, so unmounting cannot reach the host) and gives the image the host's name resolution while the projects build, preferring the real servers of systemd-resolved over its stub; the image's own `resolv.conf` (or its absence) is put back afterwards and everything is unmounted in reverse order, before the rootfs, with any failure reported and the image not promoted. Without it `pip`, `npm` and `go` failed on name resolution. Tested with a recorder; never run on a real Linux host with root.
- **A remote build is pinned**: the rebuilder is installed on the remote host from the release tag of the version that is running (`HYDRA_UMC_REBUILDER_REMOTE_REF` names another tag or commit; a copy with no release version is refused instead of falling back to `main`), and the GUI freezes the plan the operator reviewed, sends it and builds with `profile-build`, so the remote installs exactly the commits that were reviewed.
- 10 new tests (158 in all).
- **No passwords in command lines.** The first-boot password and the Wi-Fi password can come from `HYDRA_UMC_FIRSTBOOT_PASSWORD` / `HYDRA_UMC_FIRSTBOOT_WIFI_PASSWORD` or, with `--secrets-stdin`, from one JSON object on standard input (`config`, `build-image`, `profile-build`); the flags still work and win. The remote (SSH) build of the GUI sends them on the standard input of the remote command, so they no longer appear in `ps` or in the `sudo` entry of the authentication log. Tested with a fake channel-free path; never tried against a real SSH host.
- The dependency on `hydra-umc-updater` is pinned to a release tag instead of the moving default branch, so an image is built with the same updater code every time; a test fails if the pin is dropped or points at a branch.
- Building no longer changes the version; raising it is the explicit `bump` command (`python tools/hydra_project_tool.py bump`). The build scripts only report the version they built, and CI fails if a build script runs a bump.
- The build and run scripts use the Python of the `.venv` directly instead of an activate script, and create the venv with the `py` launcher when there is one; CI fails if a script activates a venv.
- The banner follows the animated style of the ecosystem banners, with the name, the kind and the technologies of the project.
- Added `tools/hydra_project_tool.py`: the same `validate`, `test`, `version`, `status` and `bump` commands in every repository. The checks run with `HYDRA_UMC_CI=1` and fail if the version changes; only `bump` changes it.

## [0.3.1]

- Build version synchronized with `hydra-umc.project.json` and the repository-native version source.
- The licence is written as GPL-3.0-or-later in every header and in the package metadata.

## [0.3.0] - Debian trixie is the base image

- The official base image is now Raspberry Pi OS Lite 64-bit on Debian trixie (the pinned download URL and its `.sha256` sidecar check were updated); the docs and READMEs in the eight languages say trixie instead of bookworm.
- The button that copies the log is a small icon (two sheets) instead of words, and turns green for a moment when it has copied.
- Build version synchronized with `hydra-umc.project.json` and the repository-native version source.

## [0.2.9] - The pipeline stops waiting for a person, checks its host and its input first

- **No prompts:** every step of the pipeline ran with the terminal's stdin, and a project's `build.sh` ends with a "press Enter" prompt when stdin is a terminal, so a build started from a shell held each project until its 30-minute timeout. Subprocesses now get no stdin, and the project build runs with `HYDRA_UMC_CI=1`.
- **Checks before the work:** a host that is not aarch64 and has no `qemu-user-static` binfmt registration is refused up front (the first command in the image used to fail with "Exec format error" after the download), the first-boot settings are validated before anything is downloaded (an invalid hostname used to surface after the whole install), and a failed download, decompression or loop device is a failed build with a message instead of an exception, with the half-downloaded file removed. The pipeline also waits (bounded) for the partition devices that udev creates asynchronously.
- **Profiles:** updating one project in a frozen profile no longer erases the required resources curated for it; a profile file whose commit is not a full 40-character hash or whose repository URL is not under `https://github.com/JuanenRac/` is refused (a value starting with `-` would have been read by git, run as root, as an option), and the checkout is `git checkout --detach <commit> --`.
- **Remote build:** the temporary directory is removed with `sudo`, quoted, and the command is waited for (the root-owned files of a build used to stay for hours).
- **CLI:** `build-image --ssh-key` alone is a first-boot setting now instead of being ignored.
- **Docs:** the changelog describes how the version is really bumped and the test count is current (139 tests).

## [0.2.8] - Stronger first-boot password hash; Portuguese interface

- **Stronger password hash:** the first-boot user password is hashed with SHA-512-crypt at 500000 rounds (`SHA512_CRYPT_ROUNDS`) instead of the glibc default of 5000 from the year 2000, so a copy of the image or of `/etc/shadow` costs far more to attack. The output is still the `$6$...` format `chpasswd -e` expects; a test checks the rounds in the hash. The device's own preferred yescrypt (`$y$`) cannot be produced portably from Python on Windows.
- **Portuguese interface:** `pt` joins the other seven languages in `i18n.py` (86 keys, the same placeholders as English), the language menu offers `Português`, and a README_por.md joins the other seven.
- 2 new tests (132 in all). `docs/FIRST_BOOT_CONFIG.md` states the new rounds.

## [0.2.7] - Freezing survives a failed SDK lookup

- `profile-freeze` no longer fails when GitHub cannot answer the SDK commit
  lookup (rate limit or network): it freezes without the pin and warns. The
  tests no longer reach GitHub for that lookup.

## [0.2.6] - SDK pinned by the frozen profile

- **The shared SDK is now pinned by the frozen profile.** `profile-freeze`
  records the SDK's commit in the manifest (`sdk_commit_sha`) and
  `profile-build` installs exactly that commit into the image for projects
  that need it, instead of taking whatever the default branch holds at build
  time. Older manifests without the field still work and use the default
  branch; freezing warns when the SDK commit cannot be resolved.

## [0.2.5] - Bridges build into an image

- **Projects that use the shared SDK can now be built into an image.** A
  project declaring `hydra-umc-sdk` runs its tests from its own `build.sh`
  inside the chroot, where nothing had installed the SDK, so every profile
  containing a bridge failed with `No module named hydra_umc_sdk`. The
  builder now clones the SDK once into the image and adds a `.pth` file that
  puts its Python sources on the system interpreter's path before running the
  project's build. Verified with a real chroot build of two bridge projects;
  three new tests cover it. The SDK is taken at its current default branch,
  the same reference the projects' own dependency declaration uses.

## [0.2.4] - Rebuilds of one profile now hash identically

- **Reproducible content hash:** two real `profile-build` runs from the same
  frozen manifest produced different per-project hashes even though every
  source, dependency and script file was byte-identical. The only differing
  paths were the checkout's `.git` metadata (clone-time index and reflog) and
  Python bytecode caches (each `.pyc` embeds its source's modification time).
  `_hash_directory_tree()` now leaves `.git`, `__pycache__`, `*.pyc` and
  `.pytest_cache` out, so a rebuild of the same profile records the same hash.
  Hashes recorded by earlier builds included those paths and will not match
  a rebuild made with this version.
  Two new tests cover the exclusion and that real source next to ignored
  paths is still hashed.

## [0.2.3]

- Added a real, configurable per-submodule timeout (`--project-timeout-seconds`, default 30 minutes) to the image build pipeline: a project's own clone/checkout/chrooted `build.sh` step that hangs (a stalled clone, a build.sh stuck on an unexpected prompt) now fails clearly and by name instead of hanging the whole build forever. Applied consistently to both the local build path and the SSH-driven remote build station orchestration.
- Added a real, early disk-space refusal to the SSH-driven remote build station orchestration: before creating a venv or installing anything, it now fails clearly if the remote host's own chosen scratch directory reports less free space than a real, documented minimum, instead of only picking the larger of two candidates regardless of whether either has enough room.

## [0.2.2] - build_image() used to RAISE past itself on a mid-build failure instead of returning BuildResult(ok=False)

A per-project install failure (`_install_one_project()`'s own
`ImageBuildError` - a missing commit SHA, a diverged version, a missing
required resource - or a real `subprocess.CalledProcessError` from `_run()`,
e.g. a git clone failing over a flaky connection) used to propagate
straight past `build_image()` - the `finally` block's own real
umount/losetup cleanup still ran, but the function never returned the
`BuildResult` its own signature promises; it raised instead. `main.py`'s
own CLI command (`profile-build` and the direct `build-image` path) had
no `try`/`except` around this call at all, so a real mid-build failure
(or an equivalent cancellation) would have crashed the whole CLI with a
raw traceback instead of the documented `BUILD_FAILED error=...` exit-1
path - `qt_gui.py`'s own worker thread already caught this defensively,
which is what surfaced the CLI never did.

Fixed at the source: `build_image()` now catches both exception types
from its own install loop and returns `BuildResult(ok=False, error=...,
installed=<projects that finished before the stop>)`, same real
"never promote, report what genuinely finished" contract a cleanup
failure or a leaked secret already used. Real umount/losetup cleanup
still runs unconditionally either way.

3 new, real end-to-end tests exercising `build_image()` stopping
partway through an install (a validation refusal, a real subprocess
failure, and a platform-check failure) - `_run`/`subprocess.run`
monkeypatched (this dev host has no real Linux root to loop-mount/chroot
with, same honest platform boundary this module has always declared),
but this project's own pipeline logic - the stop, the cleanup, the
never-promote - is exercised for real, not merely asserted.

3 new tests (120 passed).

## [0.2.1] - an empty password silently dropped the whole user/SSH-key setup

`_validate()`'s own check (`config.password is None`) let an empty
string (`""`) through as if it were a real password - `build_firstrun_
script()`'s own user-creation block (and the `ssh_authorized_key`
check right after this one) gates on the truthy `if config.username and
config.password:`, under which `""` is exactly as falsy as `None`. A
username configured with `password=""` used to pass validation cleanly,
then have its entire user account (and any SSH key) silently dropped
from the generated firstboot script at build time - the operator
believing an account was configured when none was created at all.
Fixed: the check is now `not config.password`, catching both `None` and
`""`. 1 new regression test.

## [0.2.0] - Real bug: repeated GitHub refreshes silently listed fewer and fewer projects

Live report: clicking "refresh" on the Ecosystem Status tab repeatedly
listed FEWER projects each time (42 -> 9 -> 0), staying at 0 even after
restarting the app entirely.

Root cause: `resolve_commit_shas()` spends one `api.github.com` call PER
PROJECT to resolve a real, immutable commit SHA, on an *unauthenticated*
budget of 60 requests PER HOUR shared with the repo-listing call - with
50+ real ecosystem projects, a single refresh can exhaust the whole
budget by itself. `_fetch_commit_sha()` used to catch GitHub's own
PRIMARY rate limit exactly like a 404 ("this repo/branch doesn't
exist"), silently excluding one more project per doomed request instead
of recognizing that every REMAINING request in the same batch was
doomed too - and GitHub's own hourly window, not this app's state, is
what has to pass before it recovers, which a restart does nothing for.

Real fix:
- New `GitHubRateLimitedError`; `_fetch_commit_sha()` now distinguishes
  GitHub's real PRIMARY rate limit (via `hydra_umc_updater.github_client`'s
  new `is_primary_rate_limited()`) from an ordinary per-repo failure.
  `resolve_commit_shas()` stops immediately on the first one instead of
  burning the rest of an already-dead budget, and reports ONE clear
  error naming how many projects were actually resolved, how many are
  excluded because of it, and (via `describe_http_error()`) exactly when
  GitHub's limit resets.
- Fixed a related token-fallback inconsistency: `discover_remote_projects()`
  already fell back to the real `GITHUB_TOKEN` environment variable, but
  `resolve_commit_shas()` never did in the same call - a user relying on
  that env var got an authenticated repo listing and then a fully
  unauthenticated commit-SHA pass right after it. Both now resolve the
  same token once, in `fetch_ecosystem_plan()`.
- The GUI's `discoveryErrors`/`discoveryErrorCount`/`discoveryErrorsSummary`
  (already being collected, never exposed) are now real QML properties -
  an amber banner under the project list names exactly what went wrong
  instead of leaving a shrinking, unexplained count. New
  `lbl_discovery_errors` i18n key in all 7 languages.
- Needs `hydra-umc-updater` >= 0.3.7 (this fix's own root-cause half
  lives there) - `pip install --upgrade` this project's dependencies to
  pick it up.

Set `GITHUB_TOKEN` (a plain personal access token, no scopes needed for
public repos) before launching this tool to raise the budget to
5000/hour - see the README's own Troubleshooting section.

4 new tests (`test_ecosystem_plan.py`), 116 total, `ci_validate.py` PASS.

## [0.1.9] - a real, human-curated resource inventory per profile

This
already gave every installed project a real content hash of what
actually landed on disk, but a hash only proves "the same bytes as last
time" - it says nothing about whether a project's own `build.sh` ever
produced the resources that project actually needs in the first place.
A UI's compiled `index.html`, a service's real entry point - if
`build.sh` silently stopped producing one, the previous pipeline would
still hash whatever WAS there and promote the image, with the gap only
discovered later, on real hardware.

New `required_resources` on `ProfileManifestEntry` (and, carried
through, on `EcosystemPlanEntry` - see `manifest_to_ecosystem_plan()`):
relative paths a human curates, per profile, as genuinely required for
one project's installed tree. New `profile-set-required-resources` CLI
subcommand edits one entry's inventory in an already-frozen manifest,
leaving every other entry untouched (same "edit one, pin the rest"
pattern `profile-update` already established). New
`verify_installed_resources()` in `image_builder.py`, wired into
`_install_one_project()` right after `build.sh` runs and the tracked
checkout is restored: any declared resource missing from the real
post-build tree now raises `ImageBuildError` naming every missing path,
refusing to install an incomplete build into the image - never rescued
by a residual file elsewhere, since the check runs against the actual
freshly-cloned, freshly-built tree, not the development checkout.
Deliberately per-profile, not a global per-project list: a minimal
headless profile and a full UI-carrying one can require different
resources from the exact same project.

13 new tests (`test_profile_manifest.py`, `test_image_builder.py`,
`test_main.py`), 112 total. `docs/CLI_REFERENCE.md` + README x7 synced.

## [0.1.8] - a recovery-procedure guard, and frozen per-profile version manifests

**First-time provisioning** - `firstboot_config.py` used to let two
real lockout shapes through silently:

- `ssh_authorized_key` was only ever installed inside the
  `username`+`password` branch of the generated script - setting a key
  without both silently dropped it, with no error and no trace, leaving
  the operator believing key-based login was configured when it never
  was. Now rejected up front.
- A config that disabled SSH while also not configuring any account left
  the unit with no login path at all, remote or physical, on this tool's
  own official base images (no default user on Bookworm and later). Now
  rejected unless the new `acknowledge_no_remote_access=True` explicitly
  opts in - a config that only leaves things as the base image shipped
  them never trips this.
- New `describe_recovery_procedure()`: a real, plain-text note (never
  written onto the image itself) stating exactly what login path a given
  config leaves open, and the real, official Raspberry Pi OS recovery
  mechanism (an empty `ssh` file dropped onto the boot partition) if that
  path ever stops working.

**Versions and compatibility across the set** - new
`profile_manifest.py` and four new CLI subcommands
(`profile-freeze`/`profile-diff`/`profile-update`/`profile-build`):
`ecosystem_plan.py` already answers "what is current, right now" - a
live, always-moving answer with no way to freeze one specific tested
combination or build from it later without silently picking up whatever
moved on GitHub since. `freeze_profile()` turns one such live plan into a
named, persisted manifest (real commit SHAs, never a mutable branch
name); `profile-build` builds from EXACTLY that frozen manifest, never
re-resolving "latest" mid-trial, and folds the real post-build content
hashes back into it. `diff_profile()` compares a frozen profile against
the current live ecosystem per project - a real commit update, a role or
stack change, a project no longer targeting cm5 at all - never a single
pass/fail boolean (a version diff alone was never going to be an honest
compatibility signal). `refreeze_selected()`
updates only the named projects in a profile, leaving every other one
pinned exactly as it was tested - updating one client no longer forces
refreezing the whole set.

Verified: full pytest suite (99/99, 32 new), `tools/ci_validate.py` PASS.

## [0.1.7] - a real content hash of what actually landed in the image, not just its version string

The built image's own inventory (`BuildResult.installed`) only ever
recorded `name@version` as free text - a build that installed the right
VERSION but a corrupted/tampered/partial copy of it would report exactly
the same inventory line as a clean one, since nothing tied that claim to
what was actually on disk.

New `_hash_directory_tree()`: a real, deterministic SHA-256 over every
file's own real path and content under a project's installed directory
(sorted for determinism, so it never depends on filesystem walk order) -
now appended to every real installed-project line as
`name@version#sha256:<hash>`. A symlink is hashed by its own real target
string, never followed (never pulls arbitrary host content into the hash
and never raises on a dangling one). Not git-tree-compatible - a real,
custom hash, stated honestly rather than implied.

Verified: full pytest suite (67/67, 8 new - stability, content/path/
addition sensitivity, walk-order independence, empty-directory, real
symlink handling), `tools/ci_validate.py` PASS (incl. a 6-language
README version-string fix this surfaced).

## [0.1.6] - scan the built image's own output for a leaked secret

Input integrity (the official base image's own checksum, commit-SHA
pinning for every installed project) was already real and tested - but
nothing ever looked at what the build itself leaves behind in the
OUTPUT. A real Wi-Fi password, an SSH private key, a shell history or a
stray `.env` file left in the mounted rootfs would have shipped straight
into a publicly distributable image.

- New `scan_for_leaked_secrets()` in `image_builder.py` - a real,
  read-only scan of the mounted rootfs (never a network image
  introspection tool, just plain file reads on an already-mounted
  filesystem) for: a real `psk=` in `wpa_supplicant.conf` or a
  NetworkManager connection profile, a real PEM-format private key under
  any home directory's `.ssh/` (never flagging the matching `.pub`), a
  real non-empty `.bash_history`/`.zsh_history`, and a real `.env` file
  anywhere under a home directory. A fixed, explicit list of real secret
  shapes - never a fuzzy heuristic.
- `build_image()` now runs this scan right before unmounting (while the
  rootfs is still a real, live mount point) and refuses to promote the
  image if anything real is found - the raw image is left in `work_dir`
  for inspection, the exact same "never promote what couldn't be
  confirmed clean" policy an unmount/cleanup failure already enforces.
- 9 new real tests in `tests/test_image_builder.py` - no real loop-mount
  needed, since the function only ever reads from a plain directory
  tree. 59/59 tests pass.
- README + all 6 translations - documents this as a 4th real pipeline
  step, alongside download/build/first-boot-config.

## [0.1.5] - a normal incremental build.sh could never actually finish an install

An earlier review pass correctly found that
`_install_one_project()` ran a pinned commit's own real, INCREMENTAL,
version-bumping `build.sh` and then refused to install if the reported
version diverged from the plan - but every real `build.sh` in this
ecosystem always bumps its own version as its first real effect, on
every single invocation. That refusal-on-any-divergence check meant this
pipeline could never actually finish installing a single real project;
it only ever proved the divergence it was designed to catch.

Fixed: after `build.sh` runs (its real, un-reimplemented compile/package
steps still happen exactly as before - nothing here bypasses a
project's own npm/cargo/go/pip build), the checkout's own TRACKED files
are restored to the exact pinned commit with a plain `git checkout -- .`
- the real deployable output `build.sh` produced lands in that project's
own gitignored path (`dist/`, `node_modules/`, `target/release/`, a
compiled binary) and is completely untouched by that restore, while the
version/manifest/CHANGELOG bookkeeping the review pass specifically objected
to mutating goes back to the exact pinned state. The original
divergence check is kept as a real safety net for the one case this
restore cannot fix (a version living in a path outside git's tracking)
rather than removed.

Scope note: this closes the specific P1 finding (a normal build can now
actually complete). It does not add systemd-unit installation/enablement
for a project's declared `service` - that remains real, separate future
work, not claimed done here.

2 new regression tests (50 total): the ordinary incremental-build case
now succeeds and reports the restored, planned version; the "restore
did not actually fix it" case still refuses, exactly like that earlier fix's own
original closure criterion.

## [0.1.4] - real regression found by independent revalidation

A review pass reproduced a real gap in `_install_one_project()`
(against a real fixture project whose own `build.sh` bumps its version,
no real image/mount involved):

- the pinned commit `_install_one_project()` clones and
  checks out is still built with that project's
  real `build.sh` - this ecosystem's real, INCREMENTAL, version-bumping
  build script (the same one a human release runs), not the non-mutating
  `build-test.sh` every project also carries. Running it here can change
  the very version the pinned commit reports, silently diverging the
  image's real installed identity from the plan that was supposed to
  describe it exactly - and this was previously reported back as if it
  were the correct, trustworthy result. Fixed: the real, post-build
  version is now compared against the plan's own recorded version for
  that entry, and the build is refused outright on any divergence,
  instead of silently accepting whichever version came out.
  **Honest limit, stated explicitly:** a real, fully non-incremental
  packaging path (so this divergence could never happen in the first
  place, rather than only being caught after the fact) is real, separate
  future work not attempted here.
- 1 new regression test; the existing test that asserted the old
  divergent-version behavior as correct was rewritten into two tests (one
  for the matching-version case, one proving the divergent case is now
  refused).

## [0.1.3] - pin to a real commit, never promote an image cleanup couldn't finish

- `_install_one_project()` used to `git clone --branch <branch>` -
  a real push to that branch between planning and building silently
  changed what got installed, with no way to tell after the fact. New
  `ecosystem_plan.resolve_commit_shas()` resolves each entry's real,
  immutable HEAD commit SHA from GitHub's own REST API right after the
  plan is built; an entry whose SHA cannot be resolved is excluded from
  the build (recorded as a discovery error) rather than falling back to
  an unpinned branch. `_install_one_project()` now clones (full, not
  shallow - an arbitrary historical commit needs real reachable history)
  and explicitly checks out that real SHA, and reports the REAL final
  version read back from the rootfs's own `hydra-umc.project.json` AFTER
  `build.sh` ran, not the plan's own pre-fetch value - that build step
  bumps the version itself, this ecosystem's universal per-repo
  convention, so the plan alone was never proof of what actually ended
  up installed.
- `build_image()`'s cleanup
  (`umount`/`losetup -d`) ran with `check=False`, so a real failure there
  passed silently - the function went on to promote (move + report
  `ok=True`) an image whose own loop device or mount could still be
  active. Every real exit code/stderr is now captured; a cleanup failure
  returns `ok=False` with a real diagnostic and leaves the raw image
  un-promoted (still in `work_dir`, not moved to `output_path`) instead
  of silently shipping a possibly-still-mounted image as done.
- 7 new regression tests (48 total): resolving a real SHA via a local
  fixture GitHub API server, excluding only the entry that actually
  failed to resolve, refusing an unpinned entry, and reading back the
  real post-build version instead of the plan's stale one. `pytest
  tests/ -q`: all passing.

- **Real UI layout/sizing pass, per real user feedback**:
  - The Build Target buttons (This computer / Remote host via SSH) and
    the Remote Preset buttons (CM5 / Custom host) each now sit on one
    line inside their own visual frame, instead of stacked loose in the
    column.
  - The progress bar under Build Log is now double height, with its own
    phase-name/percentage labels doubled in size to match.
  - About, Copy and the About dialog's own Close button are now double
    width; First-Boot Config is 50% wider; Refresh from GitHub is 25%
    wider; the About dialog's Open on GitHub is 25% wider.
  - The build checkpoint list (Download/Decompress/.../Finalize) now
    shows real, descriptive, translated labels ("Download base image",
    "Write first-boot config", ...) instead of the raw, untranslated
    internal phase key (e.g. "firstboot-config") - new `checkpoint_*`
    keys added across all 7 languages in `i18n.py`.

## [0.1.2]

- **Real program icon**: the window/taskbar icon fell back to Qt's own
  generic default - `run_gui()` never called `setWindowIcon()` at all,
  even though this repo already ships the same real `images/
  HYDRA_UMC_ICON.ico`/`.svg` assets HYDRA-UMC-UPDATER's own
  `launch_qt_gui()` already uses. Wired up the same real pattern here
  (native `.ico` on Windows, SVG fallback for a fresh checkout).
  Verified with a real screenshot of the running window.
- **Column widths, real user feedback**: Ecosystem Status gave up 25%
  of its own real width (measured live at a real 1920px window: 1196px
  -> 896px) to Build Image and Build Log in equal halves (+150px each:
  340->490, 300->450) - both were feeling cramped next to how much room
  Ecosystem Status's own list was keeping. Verified with a real
  headless QML width measurement before and after, and a real
  screenshot of the running window.

## [0.1.1]

- **Fixed a real, deeper cause behind v0.1.0's own new disk-space check firing on the real CM5**: that check was correct (0.63 GB available, 2.82 GB needed), but the real reason there was no room is that the remote work directory (plain `mktemp -d`) resolves to `/tmp`, which on this real CM5 - and on a modern systemd host generally - is a **tmpfs capped at 2GB total**, smaller than a single base image's own real peak decompressed size regardless of how empty it is. Now measures real free space (`df --output=avail`) on both `/tmp` and `/var/tmp` (the POSIX-standard disk-backed counterpart) and picks whichever the actual host reports more room on, rather than assuming either.
- **Fixed the real leftover this caused**: 3 real orphaned work directories (1.3GB total) from previous remote-build attempts survived on the real CM5, because the client-side cleanup only runs if the GUI process reaches its own `finally` block - closing/crashing the whole process skips it. The remote work directory now uses a distinctive, safely-matchable name (`hydra-umc-os-rebuilder-build.*` instead of `mktemp`'s generic default) so a real sweep at the start of every remote build can safely remove only this tool's own stale leftovers (older than 2 hours) before starting, without risking any other real process's own unrelated temp files.

## [0.1.0]

- **Real pre-flight disk-space checks**, found from a real live remote-build failure against the CM5 (`xz: ... Write error: No space left on device`, surfaced only as a bare `CalledProcessError` deep in a traceback). `fetch_base_image()` now HEAD-checks the real download size before starting, and `build_image()` reads the real uncompressed size straight from the `.xz` container's own index (`xz --robot --list`, never a guessed compression-ratio multiplier) before decompressing - either check now fails fast with a clear, actionable message naming exactly how much space is available vs. needed, instead of a multi-minute download or multi-GB decompression dying partway through.
- Decompression also no longer keeps the now-redundant `.xz` around forever (dropped `-k` from the `xz` call) - a successful decompress frees that space back for the mount/install phase that follows, real headroom that matters most on a space-constrained host like the CM5 itself.
- **Real progress bar** below the Build Log, per real user feedback - one honest fraction per real build phase reached (the same 7-phase sequence the existing checkpoint list already tracks), never a smoothly-animated fake percentage.

## [0.0.9]

- **Draggable dividers between the 3 columns** (`SplitView` instead of a
  plain `RowLayout`) - real user feedback: "que se puedan mover de
  izquierda a derecha para yo elegir si el de build log lo quiero mas
  grande". A custom-styled handle (a thin cyan-on-hover bar) matches
  this window's own dark theme instead of Qt's plain default grey.
- **Fixed a real, serious hang, likely the exact "en windows me da
  fallo" report with no visible error at all.** `_start_remote_build`'s
  own worker thread did `import paramiko` and constructed its
  `SSHClient()` BEFORE the `try` block that was supposed to catch
  real failures - on a real machine where `pip install -e .[gui]` was
  run before this remote-build feature ever added `paramiko` as a
  dependency (never rerun since), the `ModuleNotFoundError` raised
  straight out of the thread with nothing catching it: no
  `_buildResult` ever fires, `buildBusy` stays `true` forever (the UI
  just looks permanently stuck), and a background thread's own
  uncaught exception does NOT go through `sys.excepthook` either -
  Python's own default `threading.excepthook` only ever prints it to a
  stderr this GUI has no console for when launched by double-click, so
  even the new v0.0.8 log file never saw it. Both are now inside the
  real `try`/`except`, and `_setup_file_logging()` also installs a real
  `threading.excepthook`, so this class of bug can never be silent
  again. Verified live: a real connection timeout now correctly
  surfaces through `_buildResult` and clears `buildBusy` instead of
  hanging (confirmed via a direct `RebuilderBridge.buildImage()` call
  against an unroutable address).

## [0.0.8]

- **Real user report: a build failed on Windows and there was no way to
  get the error text out of the window** ("no puedo seleccionar su log
  para copiar y pegartelo"). The Build Log was a `ListView` of plain
  `Text` items - not selectable, no copy, no scrollbar. Replaced with a
  `TextArea` inside a `ScrollView` (real text selection, Ctrl+C, a real
  scrollbar), plus a "Copy" button that selects and copies the whole log
  in one click. Every real build-log line (and every unhandled
  exception, including from a background thread, which Qt would
  otherwise only ever print to a console this GUI doesn't have when
  launched by double-click) now also lands in a real plain-text log
  file (`~/.hydra_umc_os_rebuilder/logs/gui_<timestamp>.log`), whose
  path is shown under the log panel - the same real file-logger
  convention this ecosystem's other desktop tools already use (e.g.
  URTC-TESTER's own `_file_logger`). Verified live: the file is created
  and receives real log lines on a real launch.

## [0.0.7]

- **Fixed a follow-up on v0.0.6's own `GameField` font change**: doubling
  the font also grew `implicitHeight` 38px -> 52px, which real user
  feedback said explicitly was NOT wanted ("no quiero que se haga más
  grande o más alto") - bigger text, same-size field. Reverted
  `implicitHeight` back to 38 while keeping the 24px font.

## [0.0.6]

- **3 real layout refinements, live user feedback on v0.0.4's own
  restructure**:
  - The window now opens maximized (`visibility: Window.Maximized`).
  - Build Target ("This computer" / "Remote host via SSH") is now a
    stacked column instead of a side-by-side row - "esta un poco fea".
  - Build Log moved into its own 3rd column, to the right of the Build
    Image controls, instead of sharing that panel - "aunque el panel
    Ecosystem Status se haga más pequeño, no hace falta una lista tan
    ancha" (Ecosystem Status is now the flexible column, willingly
    narrower to make room).
  - The build-phase checkpoint row is now a vertical list (one phase per
    row, a filled circle + label), matching HYDRA-UMC-UPDATER's own Safe
    Update panel style exactly (✓/›/blank inside the circle) - was a
    wrapped horizontal `Flow`.
  - `GameField`'s font (so both typed text and placeholder text, which
    share one font on a `TextField`) doubled from 12px/38px tall to
    24px/52px - the placeholder text specifically ("Host / IP",
    "Username", ...) read too small.
- `pyside6-qmllint`: no errors. Manually launched end-to-end again,
  confirmed via a real bounded screenshot of the running window: zero
  QML/Python runtime errors.

## [0.0.5]

- **New `--cli status --json`**, for scripting - the same real discovery
  as the human-readable table, as a real JSON object (`projects[]` with
  every `EcosystemPlanEntry` field, `discovery_errors[]`, `total`).
  New real test (`tests/test_main.py`) exercises the actual JSON shape
  against a monkeypatched plan. Verified live against the real ecosystem
  too.

## [0.0.4]

- **Layout: Build Image now sits beside the Ecosystem Status list, First-Boot
  Config is a dialog instead of a 3rd tab - real user feedback, "que lo
  podemos dejar muy similar a UPDATER".** The project list is now always
  visible (no longer hidden behind a tab); a new "First-Boot Config…"
  button next to Build Image opens the same real form in a `Dialog`
  (`saveFirstBootConfig()` unchanged) - matching UPDATER's own narrow
  right-side action panel next to its main list.
- **New: a real remote build over SSH, for the actual gap the same
  feedback named - "no me deja hacer build image en windows tampoco".**
  `check_build_platform()` correctly refuses to build on Windows (needs
  real loop-mount/chroot); there was previously no way to build FROM
  Windows at all. `RebuilderBridge._start_remote_build()` (new, paramiko)
  connects to a real Linux host over SSH, confirms it's actually Linux
  with real passwordless-sudo root (never assumed), creates a throwaway
  venv, installs this exact project fresh from its own public GitHub repo,
  runs `--cli build-image` with the same first-boot flags the local path
  uses (now threaded into a real build - see below), streams the real
  remote stdout back as a live checkpoint row + build log, and downloads
  the real resulting `.img` back over SFTP - the remote scratch dir is
  always removed after, success or failure. A "CM5 (production)" preset
  pre-fills the real host/username (never a password - authentication is
  always live user input, key or password, never hardcoded) with an
  honest warning that building there competes with the live services
  already running on it; "Custom host" is a free-form second target.
  Verified live against the real CM5: SSH connect (key auth - its sshd
  only allows publickey, confirmed live), `uname -s`, `sudo -n true`,
  venv creation, and a real `pip install` from this project's own GitHub
  HEAD all succeed. The full multi-minute build itself was deliberately
  NOT triggered against the live production CM5 in the same session that
  verified the pipeline - a real, ready action, not yet exercised
  end-to-end.
- **Fixed a real, separate bug found while verifying the above: this
  package's own `__version__` had been silently stuck reporting "0.0.1"
  since the very first release**, 2 real versions behind
  `pyproject.toml`. `bump_manifest_version.py` (this repo's declared
  single owner of its version) only ever touched `pyproject.toml` and
  `hydra-umc.project.json` - nothing kept `src/hydra_umc_os_rebuilder/
  __init__.py`'s own hardcoded literal in sync, unlike HYDRA-UMC-UPDATER's
  own `__init__.py` (mirrored by that project's separate `bump_version.py`
  step). Confirmed live: a fresh `pip install` from this project's own
  real GitHub HEAD (already at 0.0.3) still reported `--version` 0.0.1.
  `__version__` now reads back from the installed distribution's own
  metadata (`importlib.metadata.version(...)`, populated by setuptools
  straight from `pyproject.toml` at install time) instead of a second,
  hand-maintained copy - structurally impossible to drift again, rather
  than one more sync step to remember.
- **First-boot config now actually feeds into a real build, on both
  targets** - `main.py`'s `build-image` subcommand gained the same
  `--hostname`/`--wifi-ssid`/... flags `config` already had, and
  `buildImage()`'s local path now builds a real `FirstBootConfig` from
  the dialog's own fields instead of always passing `firstboot=None`.
  Previously the dialog could only ever write a standalone `firstrun.sh`
  to an arbitrary directory, disconnected from what a real build actually
  produced.
- `pytest`: 31/31 pass. `pyside6-qmllint`: no errors. Manually launched
  end-to-end twice more, including clicking through to the new First-Boot
  Config dialog: zero QML/Python runtime errors.

## [0.0.3]

- **Finished the real visual parity with HYDRA-UMC-UPDATER's own GUI that
  v0.0.1 only half-delivered.** v0.0.1's own changelog entry claimed "same
  palette, typography and component set" - true for the first two, not
  the third: `Main.qml` only ever reused the 3 shared color/font
  primitives and rendered every actual control (buttons, combos,
  checkboxes, the header, the tab bar) as bare default Qt Controls, real
  user feedback confirmed live against both windows side by side. Ported
  UPDATER's own styled component set for real - `GameButton`, `GameCombo`,
  `GameCheck`, `MetricCard`, `AboutInfoRow`, the animated header mark, the
  gradient background, a real About dialog - plus a new `GameField` (a
  styled `TextField`, which UPDATER's own form-free UI never needed but
  this repo's real hostname/Wi-Fi/output-path inputs do). Also closed a
  real, separate gap found in the same pass: the Build tab's own button
  had no `onClicked` handler at all - `RebuilderBridge.buildImage()` now
  runs the real `image_builder.build_image()` pipeline on a worker
  thread (same threading pattern as `refresh()`), rendering the real
  `download → decompress → mount → install → firstboot-config → unmount →
  finalize` phase sequence as a live checkpoint row and a real build log,
  instead of a button that did nothing. `platformOk`/`platformReason`
  (from `check_build_platform()`) now drive the tab's own status banner
  honestly instead of a single static translated string. New i18n keys
  added and verified complete in all 7 languages (`tests/test_i18n.py`).
  `pyside6-qmllint`: no errors (warning count in line with UPDATER's own
  baseline). Manually launched end-to-end 3 times: zero QML/Python
  runtime errors.

## [0.0.2]

- **Fixed a real bug found the same night on code review:
  base-image checksum verification never actually ran.**
  `KNOWN_BASE_IMAGES`'s own `sha256=""` (deliberate - meant "fetch the
  real digest from the publisher's sidecar at download time") made the
  old check (`if source.sha256 and actual != source.sha256`) silently
  skip verification on every real build, the exact opposite of what
  `fetch_base_image()`'s own docstring promised. New
  `fetch_reference_sha256()` fetches and parses the real
  `<image-url>.sha256` sidecar Raspberry Pi's own downloads server
  publishes next to every image (verified live: `sha256sum`-style output,
  a bare 64-hex-char digest) - an empty `source.sha256` now always
  resolves to a real digest before the download's own hash is checked
  against anything, never to "skip". 5 new real tests (a real local HTTP
  fixture server, not mocked at the `urllib` layer) - including one that
  reproduces the exact old bug's blind spot (empty pinned hash) and
  confirms verification now actually happens.

## [0.0.1]

- **Initial scaffold.** Real CLI (`status`/`config`/`build-image`) and a
  Qt Quick GUI (reusing HYDRA-UMC-UPDATER's own visual language - same
  palette, typography and component set) built around three real pieces:
  - `ecosystem_plan.py` - discovers every real `deployment_target: "cm5"`
    ecosystem project and its current GitHub version by depending on
    `hydra-umc-updater` as a real library, rather than a second,
    independently-drifting implementation of the same discovery/manifest-
    validation logic that project already has real test coverage for.
  - `firstboot_config.py` - generates a real `firstrun.sh`, the same
    mechanism Raspberry Pi Imager's own "OS Customisation" screen uses on
    a Raspberry Pi OS (Bookworm+) image (`raspi-config nonint` calls, a
    real `userconf-pi`-compatible user/password swap using `passlib`'s
    SHA-512-crypt). See `docs/FIRST_BOOT_CONFIG.md`.
  - `image_builder.py` - the real download/loop-mount/chroot-install/
    unmount pipeline, gated behind an honest `check_build_platform()` that
    refuses to pretend to build on anything but a real Linux host with
    root, rather than silently no-op'ing.
