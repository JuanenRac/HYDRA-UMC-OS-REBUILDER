<!-- =============================================================================
HYDRA-UMC-OS-REBUILDER - Builds a ready-to-flash CM5 image
Copyright (C) JuanenRac (Electro Hobby 3D) <electrohobby3d@gmail.com>
GPL-3.0-or-later - see LICENSE
============================================================================= -->

<p align="center">
  <img src="images/HYDRA_UMC_BANNER.svg" alt="HYDRA-UMC-OS-REBUILDER banner" width="100%">
</p>

# 📀 HYDRA-UMC-OS-REBUILDER

<p align="center"><a href="README.md">🇺🇸 English</a> | <a href="README_spa.md">🇪🇸 Español</a> | 🇫🇷 <b>Français</b> | <a href="README_ita.md">🇮🇹 Italiano</a> | <a href="README_deu.md">🇩🇪 Deutsch</a> | <a href="README_zho.md">🇨🇳 简体中文</a> | <a href="README_jpn.md">🇯🇵 日本語</a> | <a href="README_por.md">🇵🇹 Português</a></p>

### 📀 Construire une Image CM5 Prête à Graver et Totalement à Jour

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

> **État de la sûreté et de la cybersécurité :** cet écosystème n'est pas un système de sécurité certifié. Il n'existe pas encore de chaîne d'E-STOP matérielle, ni de limites ou de verrouillages imposés par le firmware; des commandes de mouvement n'ont déplacé de vraies machines que sur une imprimante 3D et une machine de placement (pick and place), pas sur une CNC ni un laser, et aucun arrêt ici n'est une fonction de sécurité ; les images de firmware sont contrôlées par CRC-32 et une signature Ed25519, et une compilation de version refuse les clés de développement publiées (les chargeurs d'URTC derrière le relais n'utilisent plus de clé partagée : la carte principale vérifie un enregistrement Ed25519 contre une table de clés publiques, et une carte d'extension n'installe une image que si la carte principale lui a confirmé cette image exacte) ; TLS et TLS mutuel sont optionnels et désactivés par défaut ; aucune carte propre n'a encore été assemblée ni testée. Lisez la [base de sécurité](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/SECURITY_BASELINE.md) et le [modèle de menaces](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/THREAT_MODEL.md) avant de vous fier à une affirmation d'ici pour la sécurité d'une personne.

---

## 📋 En un coup d'œil

| | |
|---|---|
| Version | `0.4.2` |
| Maturité | Fonctionnel |
| Tests | 486 (`python -m pytest -q tests`) |
| Technologie | Python 3.10+ / PySide6 / QML / Raspberry Pi OS / GitHub raw content |
| Cible | Le PC de la personne qui l'utilise |
| Sur matériel réel | Simulé seulement : testé avec des émulateurs, des doubles de test ou des simulateurs ; aucune exécution sur du matériel réel n'est consignée pour cette version |

**Aller à :** [Présentation](#-présentation) · [Architecture](#-architecture) · [Sécurité et protection](#-sécurité-et-protection) · [Démarrage rapide](#-démarrage-rapide) · [Tests](#-tests) · [Structure du dépôt](#-structure-du-dépôt) · [Projets liés](#-projets-liés)

## 🚦 État du projet

Chaque ligne est une partie de ce dépôt et le feu dit où elle en est aujourd'hui. Elle est écrite d'après ce que le dépôt peut montrer (tests, compilations, exécutions), pas d'après ce qui est prévu.

🟢 Fait et vérifié · 🟡 Fonctionne, avec des limites connues · 🟠 À moitié fait ou pas encore vérifié · 🔴 Pas fait ou ne fonctionne pas

| Domaine | État | Ce que cela veut dire ici |
|---|---|---|
| Logiciel | 🟡 | Fonctionne pour son usage principal ; la vérification d'honnêteté de ce README liste ce qui manque encore |
| Tests | 🟢 | 486 tests automatiques, exécutés à chaque modification |
| Matériel réel | 🟠 | Simulé seulement : testé avec des émulateurs, des doubles de test ou des simulateurs ; aucune exécution sur du matériel réel n'est consignée pour cette version |
| Déploiement | 🟠 | Publié comme release ; l'installation sur une machine propre est documentée mais non consignée |
| Documentation | 🟢 | README en huit langues, vérifié par rapport au manifeste à chaque modification |

## 🎯 Présentation

HYDRA-UMC-OS-REBUILDER est un outil de bureau Windows/Linux - interface
graphique par défaut, CLI complète avec `--cli` - qui répond à la question
que tout déploiement réel de CM5 finit par se poser : **« construis-moi
une image fraîche de carte SD/eMMC, avec la version réelle la plus récente
de chaque projet de l'écosystème déjà installée, et laisse-moi configurer
le Wi-Fi/utilisateur/hostname/SSH avant de l'écrire. »**

**Ce que contient l'image :** les copies des projets sous `/opt/hydra-umc/<nom>` aux versions prévues et ce que la compilation propre à chaque projet y a produit. Elle ne crée ni utilisateurs de service ni unités systemd et ne prépare pas `/etc/hydra-umc` ; aucun service ne démarre donc tout seul au premier démarrage, et les scripts de provisionnement de HYDRA-UMC-OS doivent toujours être exécutés sur la carte.

Il fait trois choses réelles :

1. **Interroge GitHub.** Chaque dépôt de l'écosystème HYDRA-UMC/URTC dont
   le propre `hydra-umc.project.json` déclare
   `"deployment_target": "cm5"` est découvert dynamiquement (jamais une
   liste fixe) et sa version publiée actuelle est lue - en dépendant de
   `hydra-umc-updater` comme véritable bibliothèque pour cela, pas d'une
   seconde implémentation qui pourrait dériver silencieusement de son
   propre code de découverte.
2. **Construit une image réelle.** Télécharge une image de base Raspberry
   Pi OS fixée et vérifiée par somme de contrôle, la monte en loop, et
   installe/met à jour chaque projet découvert en exécutant **le
   `build.sh` propre à ce projet** dans le chroot de l'image - sans jamais
   réimplémenter les étapes de construction d'aucun projet.
3. **Écrit une configuration réelle de premier démarrage.** Hostname, un
   nouvel utilisateur avec un mot de passe réellement haché par
   `passlib`, Wi-Fi, fuseau horaire, disposition du clavier et SSH - le
   même mécanisme `firstrun.sh` réel que celui utilisé par l'écran « OS
   Customisation » de Raspberry Pi Imager sur une image Raspberry Pi OS
   (Trixie et ultérieur), de sorte que la carte SD résultante se
   comporte exactement comme celle que Raspberry Pi Imager lui-même
   aurait produite. Voir
   [docs/FIRST_BOOT_CONFIG.md](docs/FIRST_BOOT_CONFIG.md).
4. **Analyse sa propre sortie avant de la publier.** Avant que l'image
   construite ne soit déplacée vers son chemin final, le rootfs monté est
   vérifié à la recherche d'un vrai mot de passe Wi-Fi laissé dans
   `wpa_supplicant.conf`/un profil de connexion NetworkManager, d'une
   vraie clé SSH privée, d'un historique shell non vide, ou d'un fichier
   `.env` égaré - toute découverte réelle bloque entièrement la
   publication, de la même façon qu'un échec de nettoyage le fait déjà.
   La vérification de somme de contrôle ne couvrait que l'ENTRÉE (l'image
   de base) ; ceci est le premier contrôle sur ce que la construction
   elle-même laisse dans la SORTIE.

```
$ hydra-umc-os-rebuilder --cli status
HYDRA-UMC-SERVER 0.4.8 (api/node)
HYDRA-UMC-VISION-STREAMER 0.0.3 (service/python)
HYDRA-UMC-GATEWAY-INDUSTRIAL 0.0.3 (api/node)
...
TOTAL=27

$ hydra-umc-os-rebuilder --cli config --out ./boot \
    --hostname hydra-umc-cm5 --username hydra-umc --password 'a-changer' \
    --wifi-ssid MonReseau --wifi-password 'mdp-wifi' --wifi-country FR
CONFIG_WRITTEN out=boot firstrun=firstrun.sh
```

Lancé sans argument, il ouvre la même information dans une interface de
bureau Qt Quick - réutilisant le même langage visuel que
HYDRA-UMC-UPDATER (même palette sombre, typographie et jeu de
composants) sur trois onglets : État de l'Écosystème, Créer l'Image et
Configuration du Premier Démarrage.

## 🧩 Rôle dans HYDRA-UMC

**HYDRA-UMC-OS-REBUILDER** construit une image CM5 neuve avec la version actuelle de chaque projet de l'écosystème déjà dessus, et écrit les réglages du premier démarrage (Wi-Fi, utilisateur, nom d'hôte, SSH) avant de flasher l'image. La couche plateforme que porte cette image est décrite par `HYDRA-UMC-OS`. L'image qu'il construit est celle du banc pilote CM5 ; une image pour la plateforme visée NVIDIA Jetson Orin NX 16 Go n'est pas encore définie et rien n'a été construit pour elle.

## 🏛️ Architecture

<p align="center">
  <img src="images/architecture.svg" alt="HYDRA-UMC-OS-REBUILDER architecture" width="100%">
</p>

### ARCHITECTURE ET DÉCISIONS DE CONCEPTION

- **Clé SSH de la machine épinglée à la première utilisation et plus de pays Wi-Fi par défaut.** Une construction distante refuse une machine dont elle n'a pas épinglé la clé et affiche l'empreinte SHA-256 de la clé ; saisissez cette empreinte (vérifiée sur la machine elle-même) et la clé est épinglée : ensuite seule cette clé est acceptée et une autre est refusée comme clé modifiée. Le code pays Wi-Fi de l'image n'a plus de valeur par défaut (`--wifi-country` / le champ pays est obligatoire avec un réseau Wi-Fi), car il fixe les règles radio du pays où se trouvera la machine.
- **L'image a la disposition qu'attendent les installateurs et dit ce qui peut être déployé.** Chaque projet que la construction installe reçoit aussi un lien relatif `/opt/hydra-umc/src/<NOM>` (le nom du dépôt en capitales) vers sa copie, si bien que `/opt/hydra-umc/src/HYDRA-UMC-OS/provisioning/install_<x>.sh --apply` trouve à côté de lui tous les projets de l'image, et `/opt/hydra-umc/deploy-plan.json` liste, d'après la table des installateurs du HYDRA-UMC-OS de l'image, quel projet a un installateur conforme au contrat de déploiement (installateur, unité, commande à lancer) et pourquoi les autres n'en ont pas. L'image ne contient toujours que des copies : la construction ne crée ni compte ni unité et n'active rien.
- **`ecosystem_plan.py` ne réimplémente jamais la découverte GitHub.** Il
  dépend de `hydra-umc-updater` comme véritable paquet Python
  (`hydra_umc_updater.github_client.discover_remote_projects()`) plutôt
  que d'une seconde copie de sa logique de validation de manifeste/
  réessai/backoff - une correction ou amélioration faite là-bas profite
  automatiquement à cet outil.
- **`image_builder.py` ne réimplémente jamais la construction d'un
  projet.** Chaque projet de l'écosystème est cloné à sa propre version
  réelle fixée et construit en exécutant SON PROPRE `build.sh`, en chroot
  dans le rootfs cible - le même principe « déléguer au script de
  construction propre à chaque projet » déjà documenté par le
  `install.py` propre à `hydra-umc-updater`.
- **La limite de plateforme Linux/root est toujours vérifiée en
  premier.** `check_build_platform()` est la toute première chose que
  fait `build_image()` - une construction qui échoue silencieusement sur
  un hôte non pris en charge (Windows, un utilisateur Linux sans root, un
  `losetup`/`chroot` manquant) serait pire qu'une qui refuse de démarrer
  avec une raison claire.
- **`firstboot_config.py` est un générateur pur, sans effet de bord.** Il
  ne produit que du contenu de fichier en texte brut (une chaîne
  `firstrun.sh`, une chaîne de correctif `cmdline.txt`) - il ne touche
  jamais une image ou un système de fichiers réel, ce qui le rend
  trivialement testable sans root ni image réelle. `image_builder.py` est
  seul responsable d'écrire réellement ce contenu sur une partition boot
  réelle.
- **Une configuration de premier démarrage qui enfermerait l'opérateur dehors est refusée, pas construite.** Désactiver SSH sans configurer de compte laisserait les propres images de base officielles de cet outil (aucun utilisateur par défaut depuis Trixie) sans aucun moyen de connexion - refusé sauf si `acknowledge_no_remote_access=True` l'accepte explicitement. `describe_recovery_procedure()` indique la vraie procédure de récupération pour tout ce que la configuration laisse ouvert.
- **Les mots de passe ne voyagent plus comme arguments.** `--password` et `--wifi-password` fonctionnent toujours, mais une ligne de commande est visible de tout utilisateur de la machine et `sudo` l'écrit dans le journal d'authentification ; la CLI les lit donc aussi dans `HYDRA_UMC_FIRSTBOOT_PASSWORD` / `HYDRA_UMC_FIRSTBOOT_WIFI_PASSWORD` ou, avec `--secrets-stdin`, depuis un objet JSON (`{"password": "...", "wifiPassword": "..."}`) sur l'entrée standard. Le build distant (SSH) de l'interface les envoie ainsi et ne les met plus dans la commande exécutée.
- **Le chroot est complet et la compilation distante est épinglée.** La compilation monte `/proc`, `/sys`, `/dev` et `/dev/pts` dans l'image et lui donne la résolution de noms de l'hôte pendant que les projets se construisent (le `resolv.conf` propre à l'image est remis ensuite), si bien que `pip`, `npm` et `go` atteignent le réseau depuis le chroot. Une compilation distante par SSH installe cet outil depuis l'étiquette de la version en cours (`HYDRA_UMC_REBUILDER_REMOTE_REF` en désigne une autre étiquette ou un commit) et construit depuis le profil figé du plan examiné (`profile-build`) au lieu de redécouvrir l'écosystème sur l'hôte distant. Rien de cela n'a encore tourné sur un hôte Linux réel avec root.
- **Un profil figé est une vraie recette persistée, jamais re-téléchargée.** `freeze_profile()`/`profile-build` de `profile_manifest.py` épinglent chaque projet sur le SHA exact du commit avec lequel il a été testé - un build ultérieur ne substitue jamais silencieusement ce que GitHub appelle actuellement « latest ». `diff_profile()` compare un profil figé à l'écosystème réel projet par projet (pas comme un simple booléen), car les numéros de version de cet écosystème sont un compteur kilométrique en base 10 sans sens sémantique et ne peuvent jamais être, à eux seuls, un signal honnête de compatibilité.
- **Hachage de mot de passe SHA-512-crypt réel, pas le module `crypt` de
  la stdlib.** `crypt` ne fait qu'envelopper l'appel libc de *l'hôte*
  lui-même (Unix uniquement, et purement supprimé dans Python 3.13) -
  `passlib` produit le même format réel `$6$...` octet pour octet
  qu'attend `chpasswd -e`, sur toute plateforme où tourne cet outil, y
  compris Windows. Le hachage utilise 500000 tours, et non les 5000 par défaut de glibc, qui datent de l'an 2000, si bien qu'attaquer une copie de l'image ou de `/etc/shadow` coûte beaucoup plus cher ; le yescrypt (`$y$`) que préfère l'appareil lui-même ne peut pas être produit de façon portable depuis Python sous Windows.

## 🖼️ Captures d'écran

Capturées sur un banc d'essai avec des données d'exemple fictives et sans installation réelle derrière.

<p align="center">
  <img src="images/screenshots/overview.png" alt="La fenêtre" width="100%">
</p>

<p align="center"><em>La fenêtre : les projets de la CM5 trouvés pour l'image avec leur version, leur rôle et leur pile, les options de construction et le journal.</em></p>

## 🔒 Sécurité et protection

`--public-image` (sur `build-image` et `profile-build`, et la case **Image publique** de la fenêtre de construction ; décochée par défaut) refuse toute configuration du premier démarrage et recherche aussi des identifiants dans la partition de démarrage (`firstrun.sh`, `wpa_supplicant.conf`, `userconf*`, `custom.toml`, `user-data`, `network-config`) et dans `/opt/hydra-umc` (fichiers `.env` et dossiers de données contenant des fichiers) ; tout résultat empêche de promouvoir l'image. Il n'a pas été essayé sur une image réelle, car cela demande Linux.

## 🚀 Démarrage rapide

Nécessite Python 3.10 ou plus récent.

```bash
./build.sh             # Linux, macOS (build.bat on Windows)
./run.sh               # windowed GUI
./run.sh --cli status  # latest real version of every project
```

## 🧪 Tests

486 tests automatiques s'exécutent avec `python -m pytest -q tests`. Ils n'ont besoin ni de matériel ni de rien en dehors de cette machine.

La CI exécute `HYDRA_UMC_CI=1 python tools/ci_validate.py`, qui vérifie le manifeste, les documents, les huit README et les images.

## 🏗️ Compilation et publication

```bash
chmod +x build.sh   # une seule fois
./build.sh          # crée .venv, pip install -e ".[dev,gui]", vérifie la compilation, exécute pytest
./run.sh                                # GUI en fenêtre (par défaut)
./run.sh --cli status                   # version GitHub réelle la plus récente de chaque projet de l'écosystème
./run.sh --cli config --out ./boot ...  # écrit la configuration de premier démarrage (voir docs/CLI_REFERENCE.md pour chaque option)
./run.sh --cli build-image --out FILE   # construit un .img prêt à graver (Linux/root uniquement)
```

Sous Windows : `build.bat`, puis `run.bat` (GUI) / `run.bat --cli status` /
`run.bat --cli config ...`. `build-image` nécessite quand même un
véritable hôte Linux avec root - voir
[docs/CLI_REFERENCE.md](docs/CLI_REFERENCE.md).

**Dépannage**

- `--cli build-image` se termine avec `BUILD_BLOCKED reason=...` : lisez
  la raison - elle nomme précisément l'élément manquant (pas Linux, pas
  root, ou un outil spécifique manquant sur le `PATH`) plutôt qu'un échec
  générique.
- `--cli config` lève une erreur de validation : le hostname/nom
  d'utilisateur/code pays Wi-Fi donné ne correspond pas à la forme réelle
  et stricte exigée par ces champs - voir la validation propre de
  `firstboot_config.py`.
- `--cli config`/`build-image` refuse avec « no login path at all » : SSH a été désactivé sans configurer de compte - configurez-en un, ou passez `acknowledge_no_remote_access=True` (GUI/API) si un autre accès est sûr. Voir `describe_recovery_procedure()`.
- `profile-build` refuse un projet avec « no real, resolved commit SHA » : le manifeste figé date d'avant qu'un dépôt soit renommé ou rendu privé - refigez plutôt le profil (`profile-freeze`) par rapport à l'écosystème réel actuel.
- `profile-build` refuse avec « missing N required resource(s) » : un projet curé avec `profile-set-required-resources` a exécuté son propre `build.sh`, mais un chemin relatif déclaré n'existe toujours pas sur le disque ensuite - un vrai build incomplet, jamais sauvé par un fichier résiduel ailleurs ; l'image n'est pas promue.
- L'onglet État de l'Écosystème de la GUI reste vide : vérifiez votre
  réseau - cet outil a besoin d'une vraie connexion à
  `github.com`/`raw.githubusercontent.com` pour `status`/la découverte,
  comme `hydra-umc-updater` lui-même.
- **Le nombre de projets continue de diminuer à chaque actualisation (par ex. 42 -> 9 -> 0), même après avoir redémarré l'application** - un vrai bug jusque-là non signalé : résoudre le vrai SHA de commit de chaque projet dépense un appel `api.github.com` PAR PROJET, sur un budget *non authentifié* de 60 requêtes PAR HEURE partagé avec tout ce que fait cet outil (et `hydra-umc-updater`) - avec plus de 50 vrais projets de l'écosystème, une seule actualisation peut l'épuiser, et c'est la fenêtre horaire de GitHub (pas l'état de cette application) qui doit se réinitialiser, ce qu'un redémarrage ne fait pas. Corrigé pour le signaler honnêtement au lieu de lister silencieusement moins de projets : le bandeau ambre sous la liste des projets indique exactement combien de projets ont été résolus avant la limite et quand la limite de GitHub se réinitialise (voir `ecosystem_plan.GitHubRateLimitedError`). Définissez la variable d'environnement `GITHUB_TOKEN` (un simple jeton d'accès personnel GitHub, aucun droit nécessaire pour les dépôts publics) avant de lancer cet outil pour porter le budget à 5000/heure - la liste des dépôts comme la résolution du SHA par projet le respectent désormais de façon cohérente.

## 📂 Structure du dépôt

<p align="center">
  <img src="images/repository-structure.svg" alt="Repository structure of HYDRA-UMC-OS-REBUILDER" width="100%">
</p>

<details>
<summary>Version texte de l'arborescence</summary>

```text
HYDRA-UMC-OS-REBUILDER/
├── src/hydra_umc_os_rebuilder/   code source
│   ├── __init__.py               Version du paquet
│   ├── ecosystem_plan.py         Plan réel projets/versions CM5, construit sur la découverte propre de hydra_umc_updater
│   ├── firstboot_config.py       Générateur pur firstrun.sh/cmdline.txt - aucun accès au système de fichiers ; protection de récupération
│   ├── profile_manifest.py       Manifestes de profil de version figés : figer/comparer/mettre à jour sélectivement, jamais "la dernière version" en cours d'essai
│   ├── image_builder.py          Pipeline réel téléchargement/montage loop/installation chroot, limité à Linux/root
│   ├── i18n.py                   Traductions réelles et complètes de la GUI (8 langues)
│   ├── qt_gui.py                 pont Qt Quick sur les modules de la CLI
│   ├── qml/Main.qml              Interface de bureau thématique : État de l'Écosystème / Créer l'Image / Configuration du Premier Démarrage
│   ├── main.py                   Répartition : GUI par défaut, --cli pour status/config/build-image
│   ├── remote_install.py         Ce qu'une compilation distante installe et compile (révision épinglée, pas la pointe de main)
│   ├── ssh_hostkeys.py           Confiance au premier usage de la clé SSH de la machine de compilation distante, avec empreinte épinglée
│   ├── build_config.py           Fichier d'options, tout éteint
│   ├── build_backends.py         Plans pour systemd-nspawn et pi-gen
│   ├── artifact_cache.py         Cache des projets par commit
│   ├── release_channel.py        Releases signées et tag signé
│   ├── boot_test.py              Test de démarrage dans QEMU
│   └── extra_commands.py         Commandes plan, cache, release, boot
├── config/                       Fichier d'options d'exemple (tout éteint)
├── tests/                        Tests réels : firstboot_config, ecosystem_plan, profile_manifest, image_builder, i18n, main
├── docs/                         documents du projet
├── images/                       Bannière et captures du README
├── tools/                        outils du projet et vérifications de la CI
├── .github/                      workflow de CI et modèles de tickets
├── build.sh / build.bat          venv + installation éditable + vérification de compilation
├── run.sh / run.bat              GUI par défaut / point d'entrée CLI
├── run-gui.vbs                   Lanceur graphique Windows sans fenêtre de console
├── bump_version.py               Incrément de version type compteur kilométrique (exécuté seulement par la commande `bump` explicite)
├── bump_manifest_version.py      Synchronise la version de hydra-umc.project.json avec la version native (--sync)
├── CHANGELOG.md                  ce qui a changé à chaque version
├── build-test.sh                 vérification de build sans modification
├── hydra-umc.project.json        manifeste : version, maturité, famille
├── pyproject.toml                métadonnées du paquet
└── test.sh                       lance les tests
```

</details>

## 🗺️ Feuille de route et limites connues

**Limites connues aujourd'hui**

- Support de cloud-init comme mécanisme alternatif de premier démarrage
  pour une image de base non-Pi, en plus du chemin actuel `firstrun.sh`.
- Mises à jour incrémentales d'image (corriger un `.img` existant au lieu
  d'une reconstruction complète) une fois qu'un vrai besoin apparaîtra
  au-delà d'une construction depuis zéro.
- Exécutable GUI autonome (PyInstaller), suivant la même convention que
  `build_exe.bat`/`.sh` de HYDRA-UMC-SUITE, pour une installation en un
  double-clic sans aucune étape `pip`/venv.
- Une case à cocher dans la GUI pour `acknowledge_no_remote_access` - aujourd'hui la GUI affiche honnêtement le vrai message de `FirstBootConfigError` (pas de plantage, pas d'action silencieuse) mais n'a pas de contrôle dédié pour l'accepter, seuls la CLI/l'API le font.
- Un panneau GUI au-dessus de `profile_manifest.py` (figer/comparer/mettre à jour depuis l'interface de bureau, pas seulement la CLI).

## 🌍 Langues

Ce README et les documents du dépôt existent en huit langues : anglais, espagnol, allemand, français, italien, japonais, chinois et portugais (Portugal). Ils sont écrits ensemble et la CI vérifie que les huit fichiers ont les mêmes sections et les mêmes liens.

## 🔗 Projets liés

Ce projet fait partie de l'écosystème robotique HYDRA-UMC du même auteur (JuanenRac / Electro Hobby 3D). À connaître, car une demande pourrait en réalité concerner l'un de ceux-ci plutôt que ce dépôt.

**Directement Liés**
- **[HYDRA-UMC-OS](https://github.com/JuanenRac/HYDRA-UMC-OS)** — la couche produit reproductible Raspberry Pi OS dont cet outil construit réellement une image : agent en lecture seule, configuration/profils validés, approvisionnement Wi-Fi de premier contact.
- **[HYDRA-UMC-UPDATER](https://github.com/JuanenRac/HYDRA-UMC-UPDATER)** — l'outil frère d'opérations de l'écosystème dont celui-ci dépend comme véritable bibliothèque pour la découverte GitHub - détecte, installe et met à jour manuellement tout l'écosystème sur une machine déjà en service, là où cet outil en construit une nouvelle depuis zéro.
- **[HYDRA-UMC-OPS-AGENT](https://github.com/JuanenRac/HYDRA-UMC-OPS-AGENT)** — coordinateur d'incidents de maintenance : un rôle edge à faible privilège collecte un instantané d'inventaire/santé assaini, un rôle control-plane le rend en lecture seule et demande à un fournisseur d'IA de suggérer un diagnostic - n'applique jamais de correctif ni ne déploie rien.
- **[HYDRA-UMC-DEV-SERVER](https://github.com/JuanenRac/HYDRA-UMC-DEV-SERVER)** — hôte de développement reproductible (Raspberry Pi 5 / CM5) qui héberge le code source de l'écosystème et exécute des tâches de compilation/test délimitées via une file d'attente durable ; un rôle de développement dédié, explicitement distinct d'un CM5 opérationnel.

**Également Partie de l'Écosystème**

*Noyau Matériel et Plateforme*
- **[HYDRA-UMC-SDK](https://github.com/JuanenRac/HYDRA-UMC-SDK)** — le contrat JSON-Schema partagé et la barrière logicielle de contrôle des jobs contre laquelle chaque bridge valide ses commandes (pas une fonction de sécurité certifiée).
- **[HYDRA-UMC-CONNECTOR-HUB](https://github.com/JuanenRac/HYDRA-UMC-CONNECTOR-HUB)** — registre déclaratif et validateur de manifestes d'adaptateur pour les connecteurs de machines externes ; étend la propre idée de contrat du SDK aux machines externes sans remplacer les projets de passerelle industrielle.

*Backend et Clients Principaux*
- **[HYDRA-UMC](https://github.com/JuanenRac/HYDRA-UMC)** — la conception de la carte mère du bras robotique : hôte NVIDIA Jetson Orin NX + STM32H757 double cœur (la CM5 reste le banc pilote), destinée à coordonner jusqu'à 8 bras-outils via CAN-OTA/SPI-OTA (firmware à un stade précoce ; aucune carte assemblée pour l'instant).
- **[HYDRA-UMC-SERVER](https://github.com/JuanenRac/HYDRA-UMC-SERVER)** — le véritable backend sans interface (REST/WebSocket) auquel parle réellement chaque client de contrôle.
- **[HYDRA-UMC-STUDIO](https://github.com/JuanenRac/HYDRA-UMC-STUDIO)** — tableau de bord de contrôle web avec visualisation 3D multi-robot en temps réel.
- **[HYDRA-UMC-SUITE](https://github.com/JuanenRac/HYDRA-UMC-SUITE)** — centre de commande d'essaim de bureau (PySide6) pour plusieurs serveurs à la fois.
- **[HYDRA-UMC-ANDROID-CONTROL](https://github.com/JuanenRac/HYDRA-UMC-ANDROID-CONTROL)** — application de contrôle Android native avec connexion biométrique et compagnon Wear OS jumelé.
- **[HYDRA-UMC-IOS-CONTROL](https://github.com/JuanenRac/HYDRA-UMC-IOS-CONTROL)** — application de contrôle iOS/iPadOS (SwiftUI) avec synchronisation WebSocket en temps réel.
- **[HYDRA-UMC-DSI](https://github.com/JuanenRac/HYDRA-UMC-DSI)** — interface tactile native pour l'écran DSI 7" embarqué sur la CM5 elle-même.
- **[HYDRA-UMC-EDITOR-URDF](https://github.com/JuanenRac/HYDRA-UMC-EDITOR-URDF)** — créateur/éditeur graphique de bureau d'URDF qui envoie les modèles finis vers le catalogue propre de STUDIO.
- **[HYDRA-UMC-EDITOR-STL](https://github.com/JuanenRac/HYDRA-UMC-EDITOR-STL)** — éditeur de bureau de modèles STL, transformant/remplaçant/retirant/ajoutant de vraies pièces dans le même catalogue de modèles qu'édite aussi HYDRA-UMC-EDITOR-URDF.
- **[HYDRA-UMC-BRIDGE-AMR](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-AMR)** — frontière de coordination pour les flottes AGV/AMR via un éditeur MQTT VDA 5050 (testé uniquement contre une flotte émulée).
- **[HYDRA-UMC-BRIDGE-CNC](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-CNC)** — coordinateur haut niveau pour cellules CNC avec accès au statut/octets de contrôle GRBL (testé uniquement contre un émulateur).
- **[HYDRA-UMC-BRIDGE-DROIDS](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-DROIDS)** — frontière de coordination pour droïdes à pattes/humanoïdes, avec un émetteur de commandes Boston Dynamics Spot (testé uniquement contre un émulateur).
- **[HYDRA-UMC-BRIDGE-LASER](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-LASER)** — coordinateur de cellules laser lisant 3 signaux GPIO de clé/enceinte/verrouillage (testé uniquement contre une puce simulée ; il ne peut ni armer ni tirer un laser).
- **[HYDRA-UMC-BRIDGE-OPENPNP](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-OPENPNP)** — coordinateur sûr de haut niveau du flux de cartes pour le pick-and-place OpenPnP.
- **[HYDRA-UMC-BRIDGE-PRINTER3D](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-PRINTER3D)** — limite de coordination sûre pour imprimantes 3D Moonraker/Klipper, avec des commandes de travail réellement contrôlées.
- **[HYDRA-UMC-BRIDGE-ROS2](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-ROS2)** — coordinateur avec un transport ROS 2 rclpy à importation paresseuse (pas encore exécuté contre une installation ROS 2).
- **[HYDRA-UMC-BRIDGE-UAV](https://github.com/JuanenRac/HYDRA-UMC-BRIDGE-UAV)** — frontière de coordination pour UAV équipés de caméra, avec un émetteur de commandes MAVLink (testé uniquement contre un émulateur).

*Plateforme d'Outils URTC*
- **[URTC](https://github.com/JuanenRac/URTC)** — firmware pour la carte physique Universal Robot Tool Controller, 25+ profils d'outils sur bus CAN.
- **[URTC-FLASHER](https://github.com/JuanenRac/URTC-FLASHER)** — outil de bureau avec GUI pour flasher les cartes URTC, CAN-OTA plus SWD/JTAG puce complète.
- **[URTC-TESTER](https://github.com/JuanenRac/URTC-TESTER)** — outil de bureau de diagnostic bus CAN en direct pour cartes URTC, un panneau par profil d'outil.
- **[URTC-WEB-STUDIO](https://github.com/JuanenRac/URTC-WEB-STUDIO)** — alternative dans le navigateur à URTC-TESTER via la Web Serial API, sans installation locale.
- **[URTC-GATEWAY](https://github.com/JuanenRac/URTC-GATEWAY)** — passerelle devant le bus CAN d'URTC : liste d'identifiants autorisés, limite de débit et clé de session ; logiciel testé sur ordinateur, pas encore sur un bus réel.

*Nœud Vision IA (Hailo-8)*
- **[HYDRA-UMC-VISION-NODE](https://github.com/JuanenRac/HYDRA-UMC-VISION-NODE)** — hub d'intégration pour le pipeline vision Hailo-8, avec une véritable vérification de préparation matérielle par étape.
- **[HYDRA-UMC-DETECTION-HEF](https://github.com/JuanenRac/HYDRA-UMC-DETECTION-HEF)** — registre réel de modèles compilés avec vérification sécurisée d'architecture/somme de contrôle Hailo.
- **[HYDRA-UMC-VISION-STREAMER](https://github.com/JuanenRac/HYDRA-UMC-VISION-STREAMER)** — générateur réel de pipeline GStreamer + configuration MediaMTX avec une véritable limite d'intégration HailoRT.
- **[HYDRA-UMC-VISUAL-SERVOING-API](https://github.com/JuanenRac/HYDRA-UMC-VISUAL-SERVOING-API)** — loi de correction Position-Based Visual Servoing avec autorisation conditionnée à l'état de zone ; pas encore d'estimation de pose par caméra.
- **[HYDRA-UMC-SAFETY-ZONES](https://github.com/JuanenRac/HYDRA-UMC-SAFETY-ZONES)** — véritable vérification de franchissement de zone et demande d'arrêt d'urgence, avec exigence de calibration à jour.

*Nœud Cognitif IA (Hailo-10)*
- **[HYDRA-UMC-COGNITIVE-NODE](https://github.com/JuanenRac/HYDRA-UMC-COGNITIVE-NODE)** — hub d'intégration pour le pipeline cognitif Hailo-10 (orchestration LLM/VLA/voix).
- **[HYDRA-UMC-VLA-ENGINE](https://github.com/JuanenRac/HYDRA-UMC-VLA-ENGINE)** — véritable encodage/décodage de jetons d'action et génération de trajectoire pour un modèle Vision-Language-Action.
- **[HYDRA-UMC-VOICE-UI](https://github.com/JuanenRac/HYDRA-UMC-VOICE-UI)** — véritable interface vocale (VAD + analyseur d'intention) avec un relais Watch borné et soumis à confirmation.
- **[HYDRA-UMC-SEMANTIC-PLANNER](https://github.com/JuanenRac/HYDRA-UMC-SEMANTIC-PLANNER)** — véritable décomposition de tâches basée sur des règles et récupération sémantique d'erreurs sur les codes d'erreur du MCU.
- **[HYDRA-UMC-DOCS-QA](https://github.com/JuanenRac/HYDRA-UMC-DOCS-QA)** — véritable recherche de documents TF-IDF avec seulement la stdlib sur la documentation Markdown propre de cet écosystème.
- **[HYDRA-UMC-LOCAL-TECHNICIAN](https://github.com/JuanenRac/HYDRA-UMC-LOCAL-TECHNICIAN)** — technicien de maintenance IA local et à portes de politique pour l'écosystème lui-même - observe, diagnostique et propose des corrections ; les deux niveaux de risque les plus élevés ne sont délibérément pas encore implémentés.

*Orchestration et Essaim*
- **[HYDRA-UMC-ORCHESTRATOR](https://github.com/JuanenRac/HYDRA-UMC-ORCHESTRATOR)** — hub d'intégration avec un véritable contrat de rapport de santé gRPC/Protobuf et machine à états de mission.
- **[HYDRA-UMC-JOB-DISPATCHER](https://github.com/JuanenRac/HYDRA-UMC-JOB-DISPATCHER)** — véritable file de travaux basée sur la priorité avec déduplication, sur une véritable API HTTP.
- **[HYDRA-UMC-NODE-HEALING](https://github.com/JuanenRac/HYDRA-UMC-NODE-HEALING)** — véritable surveillant de santé de flotte basé sur gRPC avec réessai/backoff et détection d'incohérence d'identité.
- **[HYDRA-UMC-PATH-PLANNER-3D](https://github.com/JuanenRac/HYDRA-UMC-PATH-PLANNER-3D)** — véritable planificateur de chemin 3D basé sur RRT avec validation réelle de collision obstacle/espace de travail.
- **[HYDRA-UMC-SWARM-SYNC](https://github.com/JuanenRac/HYDRA-UMC-SWARM-SYNC)** — véritable synchronisation d'état CRDT LWW-Element-Map, testée par propriétés pour la convergence multi-cellule.

*Jumeau Numérique et Simulation*
- **[HYDRA-UMC-TWIN](https://github.com/JuanenRac/HYDRA-UMC-TWIN)** — hub d'intégration pour le moteur de jumeau numérique, avec un véritable contrat de synchronisation de compatibilité de versions.
- **[HYDRA-UMC-HIL-BRIDGE](https://github.com/JuanenRac/HYDRA-UMC-HIL-BRIDGE)** — routeur hardware-in-the-loop avec un verrouillage logiciel de collision entre simulation et matériel réel (testé sans matériel réel).
- **[HYDRA-UMC-PHYSICS-REPLICA](https://github.com/JuanenRac/HYDRA-UMC-PHYSICS-REPLICA)** — véritable cinématique directe et validation des limites d'articulation sur un véritable sous-ensemble URDF.
- **[HYDRA-UMC-SYNTHETIC-DATA-GEN](https://github.com/JuanenRac/HYDRA-UMC-SYNTHETIC-DATA-GEN)** — véritable générateur procédural de scènes 2D avec export d'annotations YOLO/COCO.

*Données et Analytique*
- **[HYDRA-UMC-DATALAKE](https://github.com/JuanenRac/HYDRA-UMC-DATALAKE)** — véritable entrepôt de séries temporelles sur sqlite3 avec une véritable API HTTP d'ingestion/requête.
- **[HYDRA-UMC-ANOMALY-DETECTOR](https://github.com/JuanenRac/HYDRA-UMC-ANOMALY-DETECTOR)** — véritable détecteur d'anomalies par FFT + ligne de base statistique avec surveillance de dérive.
- **[HYDRA-UMC-PRODUCTION-REPORTS](https://github.com/JuanenRac/HYDRA-UMC-PRODUCTION-REPORTS)** — véritable calcul OEE/disponibilité sur l'historique DATALAKE, avec export CSV reproductible.
- **[HYDRA-UMC-TELEMETRY-COLLECTOR](https://github.com/JuanenRac/HYDRA-UMC-TELEMETRY-COLLECTOR)** — véritable pipeline d'ingestion CAN/WebSocket vers DATALAKE, avec déduplication par séquence.

*Passerelle Industrielle*
- **[HYDRA-UMC-GATEWAY-INDUSTRIAL](https://github.com/JuanenRac/HYDRA-UMC-GATEWAY-INDUSTRIAL)** — hub d'intégration relayant vers des protocoles industriels, avec une véritable couche de liste blanche de commandes/contre-pression.
- **[HYDRA-UMC-OPCUA-SERVER](https://github.com/JuanenRac/HYDRA-UMC-OPCUA-SERVER)** — véritable espace d'adressage OPC-UA, vérifié avec une véritable session client de protocole binaire.
- **[HYDRA-UMC-MQTT-BROKER](https://github.com/JuanenRac/HYDRA-UMC-MQTT-BROKER)** — véritable broker MQTT avec authentification par client optionnelle et ACL de topics.
- **[HYDRA-UMC-MTCONNECT-ADAPTER](https://github.com/JuanenRac/HYDRA-UMC-MTCONNECT-ADAPTER)** — véritables endpoints XML `/probe` et `/current` MTConnect avec sortie en mode dégradé.

*Outils Complémentaires et Opérations de l'Écosystème*
- **[HYDRA-UMC-DASHBOARD-AI](https://github.com/JuanenRac/HYDRA-UMC-DASHBOARD-AI)** — panneaux de Résumés Intelligents et de Mise en Évidence d'Anomalies sur DATALAKE/ANOMALY-DETECTOR, avec un repli statistique honnête.
- **[HYDRA-UMC-TOOL-CLI](https://github.com/JuanenRac/HYDRA-UMC-TOOL-CLI)** — CLI de flotte avec un véritable contrat de codes de sortie stable, un véritable client en direct de l'API propre de HYDRA-UMC-SERVER.
- **[HYDRA-UMC-WATCH](https://github.com/JuanenRac/HYDRA-UMC-WATCH)** — application compagnon WearOS avec des motifs d'alerte haptique et un relais vocal vers le téléphone jumelé (pas encore exécutée sur une montre physique).
- **[URTC-SMART-RACK](https://github.com/JuanenRac/URTC-SMART-RACK)** — firmware pour un rack de montage de cartes avec décodage réel d'ID d'outil et logique de préchauffage Smart Idle.
- **[URTC-VISION-TOOL](https://github.com/JuanenRac/URTC-VISION-TOOL)** — firmware plus un véritable compagnon de vision Python pour une tête d'inspection thermique/RGB.

## 📚 Documentation

Où lire la suite :

* **[docs/CLI_REFERENCE.md](docs/CLI_REFERENCE.md)** — chaque sous-commande `--cli`, avec une sortie d'exemple réelle.
* **[docs/FIRST_BOOT_CONFIG.md](docs/FIRST_BOOT_CONFIG.md)** — le mécanisme réel `firstrun.sh` reproduit par cet outil, et pourquoi.
* [Base de sécurité de l'écosystème](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/SECURITY_BASELINE.md)
* [Modèle de menaces de l'écosystème](https://github.com/JuanenRac/HYDRA-UMC-DOCS/blob/main/docs/THREAT_MODEL.md)
* [Journal des modifications de ce dépôt](CHANGELOG.md)
* [Licence de ce dépôt](LICENSE.md)

## 🤝 Contribuer et communauté

* Avant une pull request, exécutez `HYDRA_UMC_CI=1 py -3 tools/ci_validate.py` (ou `HYDRA_UMC_CI=1 python3 tools/ci_validate.py`) : il doit afficher `CI_VALIDATION=PASS`. N'exécutez pas `build.sh` ni `build.bat` pour cette vérification ; compiler n'est pas vérifier.
* Les huit README sont écrits à partir d'une source unique dans HYDRA-UMC-DOCS ; ne les modifiez pas à la main. Changez la source et réécrivez-les avec `tools/make_readmes.py`.
* N'affirmez pas dans un README ce qui n'a pas tourné : écrivez « simulé » ou « non essayé sur matériel » quand c'est la vérité.
* Voir [CONTRIBUTING.md](CONTRIBUTING.md), le [code de conduite](CODE_OF_CONDUCT.md), [SECURITY.md](SECURITY.md) et [SUPPORT.md](SUPPORT.md).

## 👤 AUTEUR

**JuanenRac (Electro Hobby 3D)** · electrohobby3d@gmail.com

## 📜 LICENCE

GPL-3.0-or-later - [LICENSE](LICENSE).
