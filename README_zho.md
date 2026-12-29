<!-- =============================================================================
HYDRA-UMC-OS-REBUILDER - Builds a ready-to-flash CM5 image
Copyright (C) JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
GPL-3.0-or-later - see LICENSE
============================================================================= -->

<p align="center">
  <img src="images/HYDRA_UMC_BANNER.svg" alt="HYDRA-UMC-OS-REBUILDER banner" width="100%">
</p>

# 📀 HYDRA-UMC-OS-REBUILDER

<p align="center"><a href="README.md">🇺🇸 English</a> | <a href="README_spa.md">🇪🇸 Español</a> | <a href="README_fra.md">🇫🇷 Français</a> | <a href="README_ita.md">🇮🇹 Italiano</a> | <a href="README_deu.md">🇩🇪 Deutsch</a> | 🇨🇳 <b>简体中文</b> | <a href="README_jpn.md">🇯🇵 日本語</a> | <a href="README_por.md">🇵🇹 Português</a></p>

### 📀 构建一份即刻可烧录、完全最新的 CM5 镜像

<p align="center">
  <img src="https://img.shields.io/badge/License-GPL%203.0--or--later-blue.svg" alt="GPL 3.0 or later">
  <img src="https://img.shields.io/badge/Language-Python%203.10%2B-blue.svg" alt="Language">
  <img src="https://img.shields.io/badge/Desktop-PySide6%20%7C%20Qt%20Quick-367BF5.svg" alt="Desktop">
  <img src="https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-lightgrey.svg" alt="Platform">
  <img src="https://img.shields.io/badge/Tests-486%20passing-2ea44f.svg" alt="Tests">
  <img src="https://img.shields.io/badge/Version-0.4.2-0f6cbd.svg" alt="Version">
  <img src="https://img.shields.io/badge/Maturity-functional-0F6CBD.svg" alt="Maturity">
</p>

---

> **安全与安防现状:**本生态系统不是经认证的安全系统。目前尚无硬件 E-STOP 通路,没有由固件强制执行的限位或联锁;运动指令仅在一台 3D 打印机和一台贴片机上驱动过真实机器(未在 CNC 或激光机上),这里的任何停止都不是安全功能;固件映像使用 CRC-32 和 Ed25519 签名校验,发布构建会拒绝已公开的开发密钥(中继之后的 URTC 引导程序不再使用共享密钥:主板用公钥表校验 Ed25519 记录,扩展板只有在主板确认了该确切映像之后才会安装它);TLS 与双向 TLS 均为可选项,默认关闭;自制电路板尚未组装或测试。在依赖此处任何说法来保障人身安全之前,请先阅读[安全基线](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/SECURITY_BASELINE.md)和[威胁模型](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/THREAT_MODEL.md)。

---

## 📋 速览

| | |
|---|---|
| 版本 | `0.4.2` |
| 成熟度 | 可用 |
| 测试 | 486 (`python -m pytest -q tests`) |
| 技术栈 | Python 3.10+ / PySide6 / QML / Raspberry Pi OS / GitHub raw content |
| 目标 | 使用者的电脑 |
| 真实硬件 | 仅模拟：使用模拟器、替身或仿真测试；此版本没有在真实硬件上运行的记录 |

**跳转：** [概述](#-概述) · [架构](#-架构) · [安全与防护](#-安全与防护) · [快速开始](#-快速开始) · [测试](#-测试) · [仓库结构](#-仓库结构) · [相关项目](#-相关项目)

## 🚦 项目状态

每一行是本仓库的一个部分，灯号表示它今天做到了哪一步。内容依据仓库能够展示的证据（测试、构建、运行），而不是计划。

🟢 已完成并验证 · 🟡 可用，有已知限制 · 🟠 部分完成或尚未验证 · 🔴 未完成或不可用

| 领域 | 状态 | 在这里的含义 |
|---|---|---|
| 软件 | 🟡 | 主要用途可用；本 README 中的诚实性检查列出了仍然缺少的内容 |
| 测试 | 🟢 | 486 项自动测试，每次变更都会运行 |
| 真实硬件 | 🟠 | 仅模拟：使用模拟器、替身或仿真测试；此版本没有在真实硬件上运行的记录 |
| 部署 | 🟠 | 已作为发布版本公开；在干净机器上安装有文档，但没有记录 |
| 文档 | 🟢 | 八种语言的 README，每次变更都会与清单核对 |

## 🎯 概述

HYDRA-UMC-OS-REBUILDER 是一款 Windows/Linux 桌面工具 - 默认为窗口化图形
界面，也可通过 `--cli` 使用完整命令行 - 它回答了每一次真实 CM5 部署最终
都会遇到的问题：**"帮我构建一张全新的 SD 卡/eMMC 镜像，预装每个生态系统
项目的最新真实版本，并让我在写入之前设置 Wi-Fi/用户/主机名/SSH。"**

**镜像包含的内容：** 按计划版本放在 `/opt/hydra-umc/<名称>` 下的各项目副本，以及每个项目自身构建在那里生成的内容。它不会创建服务用户或 systemd 单元，也不会准备 `/etc/hydra-umc`，因此首次启动时不会有任何服务自动运行；HYDRA-UMC-OS 的部署脚本仍需在开发板上运行。

它真正做三件事：

1. **查询 GitHub。** HYDRA-UMC/URTC 生态系统中每一个自身
   `hydra-umc.project.json` 声明了 `"deployment_target": "cm5"` 的仓库都
   会被动态发现（绝不是固定列表），并读取其当前发布的版本 - 依赖
   `hydra-umc-updater` 作为真实的库来完成这项工作，而不是重新实现一份可能
   悄悄偏离其发现代码的第二实现。
2. **构建真实镜像。** 下载一个固定版本、经过校验和验证的 Raspberry Pi OS
   基础镜像，以环回方式挂载，并通过在镜像的 chroot 环境中运行**该项目自身
   的 `build.sh`** 来安装/更新每个被发现的项目 - 绝不重新实现任何项目自己
   的构建步骤。
3. **写入真实的首次启动配置。** 主机名、一个使用 `passlib` 真实哈希密码
   的新用户、Wi-Fi、时区、键盘布局和 SSH - 与 Raspberry Pi Imager 自身
   "OS Customisation" 界面在 Raspberry Pi OS（Trixie 及更新版本）镜像上
   使用的完全相同的真实 `firstrun.sh` 机制，因此最终生成的 SD 卡的行为与
   Raspberry Pi Imager 本身生成的完全一致。参见
   [docs/FIRST_BOOT_CONFIG.md](docs/FIRST_BOOT_CONFIG.md)。
4. **在发布之前扫描自身的输出。** 在构建好的镜像被移动到最终路径之前，会
   检查已挂载的 rootfs 中是否留有真实的 Wi-Fi 密码（存在于
   `wpa_supplicant.conf` 或某个 NetworkManager 连接配置文件中）、真实的
   SSH 私钥、非空的 shell 历史记录，或者遗留的 `.env` 文件——任何真实的
   发现都会彻底阻止发布，就像清理失败时已经会做的那样。校验和验证过去只
   覆盖了输入（基础镜像）；这是首次对构建过程本身在输出中留下了什么进行
   检查。

```
$ hydra-umc-os-rebuilder --cli status
HYDRA-UMC-SERVER 0.4.8 (api/node)
HYDRA-UMC-VISION-STREAMER 0.0.3 (service/python)
HYDRA-UMC-GATEWAY-INDUSTRIAL 0.0.3 (api/node)
...
TOTAL=27

$ hydra-umc-os-rebuilder --cli config --out ./boot \
    --hostname hydra-umc-cm5 --username hydra-umc --password '请修改' \
    --wifi-ssid 我的网络 --wifi-password 'wifi密码' --wifi-country CN
CONFIG_WRITTEN out=boot firstrun=firstrun.sh
```

不带任何参数运行时，会在 Qt Quick 桌面界面中打开同样的信息 - 复用与
HYDRA-UMC-UPDATER 相同的视觉语言（相同的深色调色板、字体排印和组件集），
分为三个标签页：生态系统状态、构建镜像、首次启动配置。

## 🧩 在 HYDRA-UMC 中的角色

**HYDRA-UMC-OS-REBUILDER** 构建一个全新的 CM5 镜像，镜像中已包含生态系统各项目的当前版本，并在写入镜像之前写好首次启动设置（Wi-Fi、用户、主机名、SSH）。该镜像所携带的平台层由 `HYDRA-UMC-OS` 描述。它构建的镜像属于 CM5 试验台；面向目标平台 NVIDIA Jetson Orin NX 16 GB 的镜像尚未定义，也没有为其构建任何东西。

## 🏛️ 架构

<p align="center">
  <img src="images/architecture.svg" alt="HYDRA-UMC-OS-REBUILDER architecture" width="100%">
</p>

### 架构与设计决策

- **SSH 主机密钥首次使用时固定，Wi-Fi 国家代码不再有默认值。** 远程构建会拒绝一台尚未固定其密钥的机器，并显示该密钥的 SHA-256 指纹；输入该指纹（在机器本身上核对过）后密钥即被固定，此后只接受该密钥，不同的密钥会被当作已更改的密钥而拒绝。镜像的 Wi-Fi 国家代码不再有默认值（配置 Wi-Fi 网络时 `--wifi-country` / 国家字段为必填），因为它决定机器所在国家的无线电规则。
- **镜像具有安装程序所期望的布局，并说明哪些可以部署。** 构建安装的每个项目还会得到一个指向其检出的相对链接 `/opt/hydra-umc/src/<名称>`（仓库名的大写形式），因此 `/opt/hydra-umc/src/HYDRA-UMC-OS/provisioning/install_<x>.sh --apply` 能在旁边找到镜像中的所有项目；`/opt/hydra-umc/deploy-plan.json` 依据镜像中 HYDRA-UMC-OS 的安装程序表，列出哪个项目有遵循部署契约的安装程序（安装程序、单元、要运行的命令），以及其他项目没有的原因。镜像仍然只含检出：构建不创建账户或单元，也不启用任何东西。
- **`ecosystem_plan.py` 绝不重新实现 GitHub 发现逻辑。** 它依赖
  `hydra-umc-updater` 作为真实的 Python 包
  （`hydra_umc_updater.github_client.discover_remote_projects()`），而不是
  再复制一份其清单校验/重试/退避逻辑 - 该项目那边的修复或改进会自动惠及
  本工具。
- **`image_builder.py` 绝不重新实现某个项目自己的构建。** 每个生态系统
  项目都会以其自身真实固定的版本被克隆，并通过在目标 rootfs 的 chroot 中
  运行**该项目自己的** `build.sh` 来完成构建 - 与 `hydra-umc-updater` 自身
  `install.py` 已经记录的"委托给每个项目自己的构建脚本"原则相同。
- **Linux/root 平台边界始终最先检查。** `check_build_platform()` 是
  `build_image()` 做的第一件事 - 一次在不受支持的主机（Windows、非 root
  的 Linux 用户、缺少 `losetup`/`chroot`）上悄悄空转的构建，会比一个带着
  明确理由拒绝启动的构建更糟糕。
- **`firstboot_config.py` 是一个没有副作用的纯生成器。** 它只产生纯文本
  文件内容（一个 `firstrun.sh` 字符串、一个 `cmdline.txt` 补丁字符串） -
  它自身从不触碰真实的镜像或文件系统，因此无需 root 或真实镜像即可轻松
  测试。只有 `image_builder.py` 负责真正把这些内容写入真实的 boot 分区。
- **会把操作员锁在外面的首次启动配置会被拒绝，而不是被构建。** 在不配置任何账户的情况下禁用 SSH，会让本工具自己的官方基础镜像（Trixie 及之后没有默认用户）完全没有登录途径 - 除非 `acknowledge_no_remote_access=True` 明确同意，否则会被拒绝。`describe_recovery_procedure()` 会说明配置所留下的部分的真实恢复途径。
- **密码不再作为参数传递。** `--password` 和 `--wifi-password` 仍然可用,但命令行对机器上的所有用户可见,而且 `sudo` 会把它写入认证日志;因此 CLI 也会从 `HYDRA_UMC_FIRSTBOOT_PASSWORD` / `HYDRA_UMC_FIRSTBOOT_WIFI_PASSWORD` 读取,或在使用 `--secrets-stdin` 时从标准输入的一个 JSON 对象(`{"password": "...", "wifiPassword": "..."}`)读取。图形界面的远程(SSH)构建就是这样发送它们的,不再把它们放进所执行的命令中。
- **chroot 已完整，远程构建已固定。** 构建会在镜像中挂载 `/proc`、`/sys`、`/dev` 和 `/dev/pts`，并在项目构建期间提供主机的域名解析（之后会恢复镜像自己的 `resolv.conf`），因此 `pip`、`npm` 和 `go` 能从 chroot 访问网络。通过 SSH 的远程构建会从正在运行版本的发布标签安装本工具（`HYDRA_UMC_REBUILDER_REMOTE_REF` 可指定其他标签或提交），并从已审阅计划的冻结配置（`profile-build`）构建，而不是在远程主机上重新发现生态系统。以上内容尚未在带 root 的真实 Linux 主机上运行过。
- **冻结的配置是真实的、持久化的配方，绝不会重新获取。** `profile_manifest.py` 的 `freeze_profile()`/`profile-build` 把每个项目固定在测试时的确切提交 SHA 上 - 之后的构建绝不会悄悄替换为 GitHub 当前所称的“latest”。`diff_profile()` 按项目（而不是单一布尔值）把冻结的配置与实际生态系统比较。
- **真实的 SHA-512-crypt 密码哈希，而非标准库的 `crypt` 模块。** `crypt`
  只是包装了*主机自身*的 libc 调用（仅限 Unix，且已在 Python 3.13 中彻底
  移除） - `passlib` 在本工具运行的任何平台（包括 Windows）上都能生成与
  `chpasswd -e` 期望完全一致的真实 `$6$...` 格式。哈希使用 500000 轮，而不是 glibc 自 2000 年起的默认 5000 轮，因此攻击一份镜像副本或 `/etc/shadow` 的成本要高得多；设备自身偏好的 yescrypt（`$y$`）无法在 Windows 上通过 Python 以可移植的方式生成。

## 🖼️ 屏幕截图

在测试台上使用虚构的示例数据截取，背后没有真实的安装。

<p align="center">
  <img src="images/screenshots/overview.png" alt="窗口" width="100%">
</p>

<p align="center"><em>窗口：为镜像找到的 CM5 项目及其版本、角色和技术栈，构建选项和构建日志。</em></p>

## 🔒 安全与防护

`--public-image`（用于 `build-image` 和 `profile-build`，以及构建窗口中的 **公开镜像** 复选框；默认关闭）会拒绝任何首次启动配置，并扫描引导分区（`firstrun.sh`、`wpa_supplicant.conf`、`userconf*`、`custom.toml`、`user-data`、`network-config`）和 `/opt/hydra-umc`（`.env` 文件及含文件的数据文件夹）中的凭据；只要有发现，镜像就不会被提升。由于需要 Linux，尚未在真实镜像上试过。

## 🚀 快速开始

需要 Python 3.10 或更高版本。

```bash
./build.sh             # Linux, macOS (build.bat on Windows)
./run.sh               # windowed GUI
./run.sh --cli status  # latest real version of every project
```

## 🧪 测试

运行 `python -m pytest -q tests` 会执行 486 个自动测试。 不需要硬件，也不需要这台机器以外的任何东西。

CI 运行 `HYDRA_UMC_CI=1 python tools/ci_validate.py`，检查清单、文档、八个 README 和图片。

## 🏗️ 构建与发布

```bash
chmod +x build.sh   # 仅需一次
./build.sh          # 创建 .venv、pip install -e ".[dev,gui]"、检查编译、运行 pytest
./run.sh                                # 窗口化图形界面（默认）
./run.sh --cli status                   # 每个生态系统项目最新的真实 GitHub 版本
./run.sh --cli config --out ./boot ...  # 写入首次启动配置（各选项见 docs/CLI_REFERENCE.md）
./run.sh --cli build-image --out FILE   # 构建一份即刻可烧录的 .img（仅限 Linux/root）
```

在 Windows 上：先运行 `build.bat`，再运行 `run.bat`（图形界面）/
`run.bat --cli status` / `run.bat --cli config ...`。`build-image` 无论
如何都需要一台具备 root 权限的真实 Linux 主机 - 见
[docs/CLI_REFERENCE.md](docs/CLI_REFERENCE.md)。

**故障排查**

- `--cli build-image` 以 `BUILD_BLOCKED reason=...` 退出：请阅读具体原因
  - 它会准确指出缺失的部分（不是 Linux、没有 root，或 `PATH` 中缺少某个
    具体工具），而不是一个笼统的失败信息。
- `--cli config` 抛出校验错误：你给出的主机名/用户名/Wi-Fi 国家代码不符合
  这些字段所要求的真实、严格的格式 - 参见 `firstboot_config.py` 自身的
  校验逻辑。
- `--cli config`/`build-image` 以“no login path at all”拒绝：禁用了 SSH 却没有配置账户 - 要么配置一个，要么在确定有其他进入方式时传入 `acknowledge_no_remote_access=True`（GUI/API）。参见 `describe_recovery_procedure()`。
- `profile-build` 以“no real, resolved commit SHA”拒绝某个项目：冻结的清单早于某个仓库被重命名或设为私有 - 请针对当前的实际生态系统重新冻结配置（`profile-freeze`）。
- `profile-build` 以“missing N required resource(s)”拒绝：用 `profile-set-required-resources` 整理过的项目运行了自己的 `build.sh`，但声明的相对路径之后在磁盘上仍不存在 - 这是真实的不完整构建，绝不会被别处遗留的文件挽救；镜像不会被提升。
- 图形界面的"生态系统状态"标签页始终为空：请检查你的网络 - 本工具的
  `status`/发现功能需要真实连接到 `github.com`/`raw.githubusercontent.com`，
  与 `hydra-umc-updater` 本身相同。
- **重复刷新时项目数量不断减少（例如 42 -> 9 -> 0），即使重启应用也一样** - 一个此前未被报告的真实缺陷：解析每个项目的真实提交 SHA 会为每个项目消耗一次 `api.github.com` 调用，而 *未认证* 的预算是每小时 60 次请求，并与本工具（以及 `hydra-umc-updater`）的其他所有操作共用 - 有 50 多个真实的生态系统项目时，一次刷新就可能耗尽，而需要重置的是 GitHub 自己的小时窗口（不是本应用的状态），重启无法解决。已修复为如实报告，而不是悄悄列出更少的项目：项目列表下方的琥珀色横幅会准确写出在达到上限前解析了多少个项目，以及 GitHub 的限额何时重置（参见 `ecosystem_plan.GitHubRateLimitedError`）。启动本工具之前设置环境变量 `GITHUB_TOKEN`（普通的 GitHub 个人访问令牌，公开仓库不需要任何权限）即可把预算提高到每小时 5000 次 - 仓库列表和按项目解析提交 SHA 现在都一致地使用它。

## 📂 仓库结构

<p align="center">
  <img src="images/repository-structure.svg" alt="Repository structure of HYDRA-UMC-OS-REBUILDER" width="100%">
</p>

<details>
<summary>目录树的文本版本</summary>

```text
HYDRA-UMC-OS-REBUILDER/
├── src/hydra_umc_os_rebuilder/   源代码
│   ├── __init__.py               包版本
│   ├── ecosystem_plan.py         真实的 CM5 项目/版本计划，基于 hydra_umc_updater 自身的发现能力构建
│   ├── firstboot_config.py       纯粹的 firstrun.sh/cmdline.txt 生成器 - 不访问文件系统；带恢复保护机制
│   ├── profile_manifest.py       冻结的按方案版本清单：冻结/对比/有选择地更新，绝不在试验中途换成"最新版本"
│   ├── image_builder.py          真实的下载/环回挂载/chroot 安装流程，仅限 Linux/root
│   ├── i18n.py                   真实、完整的图形界面翻译（8 种语言）
│   ├── qt_gui.py                 CLI 模块之上的 Qt Quick 桥
│   ├── qml/Main.qml              主题化的桌面界面：生态系统状态 / 构建镜像 / 首次启动配置
│   ├── main.py                   分派：默认图形界面，--cli 用于 status/config/build-image
│   ├── remote_install.py         远程构建安装并构建所用的来源 (固定版本,而非 main 的最新提交)
│   ├── ssh_hostkeys.py           首次使用时信任远程构建机的 SSH 主机密钥,并固定其指纹
│   ├── build_config.py           构建选项文件,默认全部关闭
│   ├── build_backends.py         systemd-nspawn 与 pi-gen 的计划
│   ├── artifact_cache.py         按提交缓存的构建产物
│   ├── release_channel.py        签名发布与标签校验
│   ├── boot_test.py              在 QEMU 中的镜像启动测试
│   └── extra_commands.py         计划、缓存、发布、启动命令
├── config/                       选项文件示例(全部关闭)
├── tests/                        真实测试：firstboot_config、ecosystem_plan、profile_manifest、image_builder、i18n、main
├── docs/                         项目文档
├── images/                       README 横幅和截图
├── tools/                        项目工具和 CI 检查
├── .github/                      CI 工作流和 Issue 模板
├── build.sh / build.bat          venv + 可编辑安装 + 编译检查
├── run.sh / run.bat              默认图形界面 / CLI 入口
├── run-gui.vbs                   无控制台窗口的 Windows 图形启动器
├── bump_version.py               显式提升版本
├── bump_manifest_version.py      将 hydra-umc.project.json 的版本与原生版本同步（--sync）
├── CHANGELOG.md                  每个版本的变更
├── build-test.sh                 不修改内容的构建检查
├── hydra-umc.project.json        清单：版本、成熟度、系列
├── pyproject.toml                包的元数据
└── test.sh                       运行测试
```

</details>

## 🗺️ 路线图与已知限制

**当前已知限制**

- 为非树莓派基础镜像支持 cloud-init 作为替代的首次启动机制，与当前的
  `firstrun.sh` 路径并存。
- 增量镜像更新（在现有 `.img` 上打补丁而非完全重建），一旦出现超出从零
  构建的真实需求即实现。
- 独立打包的图形界面可执行文件（PyInstaller），遵循与
  HYDRA-UMC-SUITE 自身 `build_exe.bat`/`.sh` 相同的约定，实现无需
  `pip`/venv 步骤的双击安装。
- 为 `acknowledge_no_remote_access` 提供 GUI 复选框 - 目前 GUI 会如实显示 `FirstBootConfigError` 的真实消息（不崩溃，也不是静默无操作），但没有专门的控件来表示同意，只有 CLI/API 可以。
- 基于 `profile_manifest.py` 的 GUI 面板（在桌面界面中冻结/比较/更新，而不只是 CLI）。

## 🌍 语言

本 README 和仓库文档提供八种语言：英语、西班牙语、德语、法语、意大利语、日语、中文和葡萄牙语（葡萄牙）。它们同时编写，并由 CI 检查八个文件拥有相同的章节和相同的链接。

## 🔗 相关项目

本项目是同一作者（JuanenRac / Electro Hobby 3D）打造的 HYDRA-UMC 机器人生态系统的一部分。值得了解，因为某个请求实际上可能与这些项目有关，而不是这个仓库本身。

**直接相关**
- **[HYDRA-UMC-OS](https://github.com/JuanenRac/HYDRA-UMC-OS)** — 本工具真正构建其镜像的可复现 Raspberry Pi OS 产品层：只读代理、经过验证的配置/配置文件、Wi-Fi 首次接触配置。
- **[HYDRA-UMC-UPDATER](https://github.com/JuanenRac/HYDRA-UMC-UPDATER)** — 本工具作为真实库依赖以进行 GitHub 发现的姊妹生态系统运维工具 - 在已运行的机器上检测、安装并手动更新整个生态系统，而本工具则是从零构建一台全新的。
- **[HYDRA-UMC-OPS-AGENT](https://github.com/JuanenRac/HYDRA-UMC-OPS-AGENT)** — 维护事件协调器：一个低权限的边缘角色采集经过脱敏的库存/健康快照，一个控制面角色以只读方式渲染它，并请求某个 AI 提供方给出诊断建议——从不应用补丁，也从不部署任何内容。
- **[HYDRA-UMC-DEV-SERVER](https://github.com/JuanenRac/HYDRA-UMC-DEV-SERVER)** — 可复现的开发主机（Raspberry Pi 5 / CM5），保存整个生态系统的源代码，并在持久队列下运行有界的构建/测试任务；这是专用的开发角色，明确区别于运行中的 CM5。

**同样属于生态系统的项目**

*核心硬件与平台*
- **[HYDRA-UMC-SDK](https://github.com/JuanenRac/HYDRA-UMC-SDK)** — 每个桥接都据此校验自身指令的共享 JSON-Schema 契约与软件作业门限边界(并非经认证的安全功能)。
- **[HYDRA-UMC-CONNECTOR-HUB](https://github.com/JuanenRac/HYDRA-UMC-CONNECTOR-HUB)** — 面向外部机器连接器的声明式适配器清单注册与校验工具；把 SDK 自身的契约理念扩展到外部机器，而不取代工业网关类项目。

*核心后端与客户端*
- **[HYDRA-UMC](https://github.com/JuanenRac/HYDRA-UMC)** — 机器人手臂主板设计——NVIDIA Jetson Orin NX 主机 + 双核 STM32H757(CM5 保留为试验台),目标是通过 CAN-OTA/SPI-OTA 协调最多 8 条工具臂(固件处于早期阶段,尚无已组装的电路板)。
- **[HYDRA-UMC-SERVER](https://github.com/JuanenRac/HYDRA-UMC-SERVER)** — 每个控制客户端实际通信的真实无头后端（REST/WebSocket）。
- **[HYDRA-UMC-STUDIO](https://github.com/JuanenRac/HYDRA-UMC-STUDIO)** — 具备实时多机器人 3D 可视化的网页控制面板。
- **[HYDRA-UMC-SUITE](https://github.com/JuanenRac/HYDRA-UMC-SUITE)** — 可同时管理多台服务器的桌面（PySide6）集群指挥中心。
- **[HYDRA-UMC-ANDROID-CONTROL](https://github.com/JuanenRac/HYDRA-UMC-ANDROID-CONTROL)** — 带生物识别登录和配对 Wear OS 伴侣应用的原生 Android 控制应用。
- **[HYDRA-UMC-IOS-CONTROL](https://github.com/JuanenRac/HYDRA-UMC-IOS-CONTROL)** — 带实时 WebSocket 同步的 iOS/iPadOS 控制应用（SwiftUI）。
- **[HYDRA-UMC-DSI](https://github.com/JuanenRac/HYDRA-UMC-DSI)** — CM5 自身搭载的 7 英寸 DSI 触摸屏的原生触控界面。
- **[HYDRA-UMC-EDITOR-URDF](https://github.com/JuanenRac/HYDRA-UMC-EDITOR-URDF)** — 将完成的模型推送到 STUDIO 自身目录的桌面图形化 URDF 创建/编辑器。
- **[HYDRA-UMC-EDITOR-STL](https://github.com/JuanenRac/HYDRA-UMC-EDITOR-STL)** — 桌面 STL 模型编辑器，在 HYDRA-UMC-EDITOR-URDF 编辑的同一模型目录中变换/替换/移除/添加真实部件。
- **[HYDRA-UMC-BRIDGE-AMR](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-AMR)** — 通过 VDA 5050 MQTT 发布者为 AGV/AMR 车队提供的协调边界(仅针对仿真车队测试)。
- **[HYDRA-UMC-BRIDGE-CNC](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-CNC)** — 具备 GRBL 状态/控制字节访问能力的高层 CNC 单元协调器(仅针对模拟器测试)。
- **[HYDRA-UMC-BRIDGE-DROIDS](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-DROIDS)** — 面向足式/人形机器人的协调边界,带有 Boston Dynamics Spot 指令发送器(仅针对模拟器测试)。
- **[HYDRA-UMC-BRIDGE-LASER](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-LASER)** — 读取 3 路钥匙/外壳/联锁 GPIO 信号的激光单元协调器(仅针对模拟芯片测试;无法使激光器上膛或发射)。
- **[HYDRA-UMC-BRIDGE-OPENPNP](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-OPENPNP)** — 面向 OpenPnP 贴片的安全高层板流协调器。
- **[HYDRA-UMC-BRIDGE-PRINTER3D](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-PRINTER3D)** — 面向 Moonraker/Klipper 3D 打印机的安全协调边界，具备真实受控的任务命令。
- **[HYDRA-UMC-BRIDGE-ROS2](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-ROS2)** — 带有惰性导入 rclpy ROS 2 传输层的协调器(尚未在 ROS 2 环境中运行)。
- **[HYDRA-UMC-BRIDGE-UAV](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-UAV)** — 面向搭载摄像头的无人机的协调边界,带有 MAVLink 指令发送器(仅针对模拟器测试)。

*URTC 工具平台*
- **[URTC](https://github.com/JuanenRac/URTC)** — 物理 Universal Robot Tool Controller 板卡的固件，通过 CAN 总线提供 25+ 种工具配置文件。
- **[URTC-FLASHER](https://github.com/JuanenRac/URTC-FLASHER)** — 用于烧录 URTC 板卡的桌面图形工具，支持 CAN-OTA 以及完整芯片 SWD/JTAG。
- **[URTC-TESTER](https://github.com/JuanenRac/URTC-TESTER)** — 面向 URTC 板卡的桌面实时 CAN 总线诊断工具，每个工具配置文件一个面板。
- **[URTC-WEB-STUDIO](https://github.com/JuanenRac/URTC-WEB-STUDIO)** — 通过 Web Serial API 提供的浏览器版 URTC-TESTER 替代方案，无需本地安装。
- **[URTC-GATEWAY](https://github.com/JuanenRac/URTC-GATEWAY)** — URTC CAN 总线前的网关：允许的标识符列表、速率限制和会话密钥；软件已在计算机上测试，尚未在真实总线上测试。

*视觉 AI 节点（Hailo-8）*
- **[HYDRA-UMC-VISION-NODE](https://github.com/JuanenRac/HYDRA-UMC-VISION-NODE)** — Hailo-8 视觉流水线的集成中枢，具备真实的分阶段硬件就绪检查。
- **[HYDRA-UMC-DETECTION-HEF](https://github.com/JuanenRac/HYDRA-UMC-DETECTION-HEF)** — 具备 Hailo 架构/校验和安全加载验证的真实已编译模型注册表。
- **[HYDRA-UMC-VISION-STREAMER](https://github.com/JuanenRac/HYDRA-UMC-VISION-STREAMER)** — 具备真实 HailoRT 集成边界的真实 GStreamer 流水线 + MediaMTX 配置生成器。
- **[HYDRA-UMC-VISUAL-SERVOING-API](https://github.com/JuanenRac/HYDRA-UMC-VISUAL-SERVOING-API)** — 以区域状态为授权条件的 Position-Based Visual Servoing 修正律;尚无摄像头位姿估计。
- **[HYDRA-UMC-SAFETY-ZONES](https://github.com/JuanenRac/HYDRA-UMC-SAFETY-ZONES)** — 真实的区域入侵检查和急停请求，强制要求校准保持最新。

*认知 AI 节点（Hailo-10）*
- **[HYDRA-UMC-COGNITIVE-NODE](https://github.com/JuanenRac/HYDRA-UMC-COGNITIVE-NODE)** — Hailo-10 认知流水线（LLM/VLA/语音编排）的集成中枢。
- **[HYDRA-UMC-VLA-ENGINE](https://github.com/JuanenRac/HYDRA-UMC-VLA-ENGINE)** — 面向视觉-语言-行动模型的真实动作令牌编解码与轨迹生成。
- **[HYDRA-UMC-VOICE-UI](https://github.com/JuanenRac/HYDRA-UMC-VOICE-UI)** — 具备受限、需确认的 Watch 中继功能的真实语音前端（VAD + 意图解析器）。
- **[HYDRA-UMC-SEMANTIC-PLANNER](https://github.com/JuanenRac/HYDRA-UMC-SEMANTIC-PLANNER)** — 针对 MCU 错误代码的真实基于规则的任务分解与语义错误恢复。
- **[HYDRA-UMC-DOCS-QA](https://github.com/JuanenRac/HYDRA-UMC-DOCS-QA)** — 针对本生态系统自身 Markdown 文档的真实纯标准库 TF-IDF 文档搜索。
- **[HYDRA-UMC-LOCAL-TECHNICIAN](https://github.com/JuanenRac/HYDRA-UMC-LOCAL-TECHNICIAN)** — 面向生态系统自身的本地、按策略门控的 AI 维护技师——观察、诊断并提出修复建议;两个最高风险等级目前特意尚未实现。

*编排与集群*
- **[HYDRA-UMC-ORCHESTRATOR](https://github.com/JuanenRac/HYDRA-UMC-ORCHESTRATOR)** — 具备真实 gRPC/Protobuf 健康报告契约和任务状态机的集成中枢。
- **[HYDRA-UMC-JOB-DISPATCHER](https://github.com/JuanenRac/HYDRA-UMC-JOB-DISPATCHER)** — 基于真实 HTTP API、具备去重功能的真实优先级任务队列。
- **[HYDRA-UMC-NODE-HEALING](https://github.com/JuanenRac/HYDRA-UMC-NODE-HEALING)** — 基于 gRPC、具备重试/退避和身份不匹配检测的真实集群健康看门狗。
- **[HYDRA-UMC-PATH-PLANNER-3D](https://github.com/JuanenRac/HYDRA-UMC-PATH-PLANNER-3D)** — 具备真实障碍物/工作空间碰撞校验的真实基于 RRT 的 3D 路径规划器。
- **[HYDRA-UMC-SWARM-SYNC](https://github.com/JuanenRac/HYDRA-UMC-SWARM-SYNC)** — 经过属性测试以验证多单元收敛的真实 CRDT LWW-Element-Map 状态同步。

*数字孪生与仿真*
- **[HYDRA-UMC-TWIN](https://github.com/JuanenRac/HYDRA-UMC-TWIN)** — 数字孪生引擎的集成中枢，具备真实的版本兼容性同步契约。
- **[HYDRA-UMC-HIL-BRIDGE](https://github.com/JuanenRac/HYDRA-UMC-HIL-BRIDGE)** — 在仿真与真实硬件之间带有软件碰撞联锁的硬件在环路由器(未在真实硬件上测试)。
- **[HYDRA-UMC-PHYSICS-REPLICA](https://github.com/JuanenRac/HYDRA-UMC-PHYSICS-REPLICA)** — 基于真实 URDF 子集的真实正向运动学与关节限位校验。
- **[HYDRA-UMC-SYNTHETIC-DATA-GEN](https://github.com/JuanenRac/HYDRA-UMC-SYNTHETIC-DATA-GEN)** — 具备 YOLO/COCO 标注导出功能的真实程序化 2D 场景生成器。

*数据与分析*
- **[HYDRA-UMC-DATALAKE](https://github.com/JuanenRac/HYDRA-UMC-DATALAKE)** — 基于 sqlite3、具备真实摄取/查询 HTTP API 的真实时间序列存储。
- **[HYDRA-UMC-ANOMALY-DETECTOR](https://github.com/JuanenRac/HYDRA-UMC-ANOMALY-DETECTOR)** — 具备漂移监测的真实 FFT + 统计基线异常检测器。
- **[HYDRA-UMC-PRODUCTION-REPORTS](https://github.com/JuanenRac/HYDRA-UMC-PRODUCTION-REPORTS)** — 基于 DATALAKE 历史数据、具备可复现 CSV 导出的真实 OEE/可用性计算。
- **[HYDRA-UMC-TELEMETRY-COLLECTOR](https://github.com/JuanenRac/HYDRA-UMC-TELEMETRY-COLLECTOR)** — 具备序列去重的真实 CAN/WebSocket 摄取流水线，写入 DATALAKE。

*工业网关*
- **[HYDRA-UMC-GATEWAY-INDUSTRIAL](https://github.com/JuanenRac/HYDRA-UMC-GATEWAY-INDUSTRIAL)** — 转发至工业协议的集成中枢，具备真实的命令白名单/背压层。
- **[HYDRA-UMC-OPCUA-SERVER](https://github.com/JuanenRac/HYDRA-UMC-OPCUA-SERVER)** — 经过真实二进制协议客户端会话验证的真实 OPC-UA 地址空间。
- **[HYDRA-UMC-MQTT-BROKER](https://github.com/JuanenRac/HYDRA-UMC-MQTT-BROKER)** — 具备可选的按客户端认证和主题 ACL 的真实 MQTT 代理。
- **[HYDRA-UMC-MTCONNECT-ADAPTER](https://github.com/JuanenRac/HYDRA-UMC-MTCONNECT-ADAPTER)** — 具备降级模式输出的真实 MTConnect `/probe` 和 `/current` XML 端点。

*配套工具与生态系统运维*
- **[HYDRA-UMC-DASHBOARD-AI](https://github.com/JuanenRac/HYDRA-UMC-DASHBOARD-AI)** — 基于 DATALAKE/ANOMALY-DETECTOR、具备诚实统计回退机制的智能摘要与异常高亮面板。
- **[HYDRA-UMC-TOOL-CLI](https://github.com/JuanenRac/HYDRA-UMC-TOOL-CLI)** — 具备真实、稳定退出码契约的集群 CLI，是 HYDRA-UMC-SERVER 自身 API 的真实在线客户端。
- **[HYDRA-UMC-WATCH](https://github.com/JuanenRac/HYDRA-UMC-WATCH)** — 带有触觉提醒模式与配对手机语音中继的 WearOS 伴侣应用(尚未在实体手表上运行)。
- **[URTC-SMART-RACK](https://github.com/JuanenRac/URTC-SMART-RACK)** — 板卡安装机架的固件，具备真实的工具 ID 解码和 Smart Idle 预热逻辑。
- **[URTC-VISION-TOOL](https://github.com/JuanenRac/URTC-VISION-TOOL)** — 固件加上面向热成像/RGB 检测工具头的真实 Python 视觉伴侣程序。

## 📚 文档

更多阅读：

* **[docs/CLI_REFERENCE.md](docs/CLI_REFERENCE.md)** — 每个 `--cli` 子命令，附带真实示例输出。
* **[docs/FIRST_BOOT_CONFIG.md](docs/FIRST_BOOT_CONFIG.md)** — 本工具复现的真实 `firstrun.sh` 机制，以及原因。
* [生态系统的安全基线](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/SECURITY_BASELINE.md)
* [生态系统的威胁模型](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/THREAT_MODEL.md)
* [本仓库的更新日志](CHANGELOG.md)
* [本仓库的许可证](LICENSE.md)

## 🤝 参与贡献与社区

* 提交 pull request 之前，请运行 `HYDRA_UMC_CI=1 py -3 tools/ci_validate.py`（或 `HYDRA_UMC_CI=1 python3 tools/ci_validate.py`）：它必须输出 `CI_VALIDATION=PASS`。此检查不要运行 `build.sh` 或 `build.bat`；构建不是检查。
* 八个 README 由 HYDRA-UMC-DOCS 中的同一个源生成；请勿手工编辑。修改源文件，再用 `tools/make_readmes.py` 重新生成。
* 不要在 README 中声称尚未运行过的内容：属实时请写“仅模拟”或“尚未在硬件上试过”。
* 请参阅 [CONTRIBUTING.md](CONTRIBUTING.md)、[行为准则](CODE_OF_CONDUCT.md)、[SECURITY.md](SECURITY.md) 和 [SUPPORT.md](SUPPORT.md)。

## 👤 作者

**JuanenRac (Electro Hobby 3D)** · electrohobby3d@gmail.com

## 📜 许可证

GPL-3.0-or-later - [LICENSE](LICENSE).
