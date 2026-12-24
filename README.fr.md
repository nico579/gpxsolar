*[English](README.md) | **Français***

# gpxsolar

### Serai-je au soleil ou à l'ombre sur ma rando ?

gpxsolar lance un rayon vers le soleil depuis **chaque point** d'une trace GPX et
le teste contre le relief **et** la végétation (LiDAR HD 0,5 m / IGN), pour une
date et une heure données. Il te dit, mètre par mètre, soleil ou ombre.

![Animation : l'ombre portée balaie le versant le long d'une randonnée à 9h, 13h et 18h — vue satellite 3D Google Earth, tracé coloré soleil/ombre](screenshots/hero.png)

> *Will I be in sun or shade on my hike?* gpxsolar ray-traces the sun against
> terrain **and** vegetation (0.5 m LiDAR) along a GPX track, for a given date
> and time — point by point, sun or shade.

**Sorties : KMZ (Google Earth), overlay MBTiles + trace KML (Locus Map / OsmAnd) et CSV.**

Script Python autonome qui prend une trace GPX, une date et une heure de départ,
puis calcule pour chaque point du parcours s'il est au soleil ou à l'ombre, en
tenant compte du relief (modèle numérique de terrain) et de la végétation
(ESA WorldCover). Il produit un KML/KMZ colorisé à ouvrir dans Google Earth et
un récapitulatif CSV.

> ⚠️ **Statut** : usage personnel diffusé. Développé et testé sur Windows 10/11.
> Linux et macOS sont supportés par l'architecture de build mais testés
> partiellement — cas connus + dépannage cross-OS dans la section *Dépannage*
> de [BUILD.md](BUILD.md). Retours bienvenus via les
> [issues GitHub](https://github.com/nico579/gpxsolar/issues).

---

## Ce que ça produit

À partir d'un fichier GPX + date/heure :

- **Profil d'ensoleillement** le long de la trace : chaque point est classé
  *soleil* / *ombre* en simulant la position du soleil (azimut + hauteur via
  `pysolar`) et en projetant un rayon contre le relief et la canopée.
- **Ombres de relief** depuis un MNT, avec plusieurs sources d'altitude au choix :
  - **Copernicus DEM 30 m** (par défaut) et **SRTM 90 m** (30 m aux États-Unis) — mondial
  - **IGN BD ALTI 25 m** — France, moyenne résolution
  - **IGN RGE ALTI 5 m** — France, haute résolution
  - **IGN LiDAR HD 0.5 m** — France, très haute résolution (MNT, MNS, MNH)
- **Ombres de végétation** via ESA WorldCover (hauteur de canopée estimée),
  désactivables.
- **Mode pente** (`--analysis-type pente`, alternative au soleil/ombre) : colore
  la trace selon l'inclinaison calculée depuis le MNT, jamais depuis l'altitude
  GPX (peu fiable, le GPS bugue souvent). Pour les sources France, il interroge
  l'API de points d'altitude IGN RGE ALTI 1 m, donc sans téléchargement de tuile.
  La *résolution d'analyse* fixe la fenêtre de lissage de la pente (au moins la
  maille du MNT : 30 m avec Copernicus, 90 m avec SRTM), et les flèches de sens
  de parcours sont optionnelles (`--show-slope-arrows`).
- **Sorties** : KMZ colorisé (Google Earth), overlay **MBTiles** + trace **KML**
  pour les apps GPS smartphone (Locus Map, OsmAnd…), et CSV agrégé. Option de
  points de passage horodatés tout au long du parcours.
  Détail des fichiers et superposition smartphone : section
  [Fichiers de sortie](#fichiers-de-sortie--superposition-smartphone).

---

## Installation et utilisation

Deux façons d'utiliser gpxsolar :

| | **A. Script Python** | **B. Exécutable autonome** |
|---|---|---|
| **Prérequis** | Python 3.12 | Aucun |
| **Première install** | ~5 min (bootstrap deps) | Aucun |
| **Mises à jour** | `git pull` + relance | Elle s'installe seule : la page et le menu de l'icône proposent « Installer », le programme est remplacé puis relancé, et l'ancienne version revient si la nouvelle ne démarre pas |
| **Distribuable** | Non — chaque utilisateur installe Python | Oui : le dossier extrait, ou `GPXSOLAR.app`, est l'application entière |
| **Idéal pour** | dev / Linux / contribuer | utilisateur final / distribuer |

### A. Script Python

Au premier lancement, le script crée `~/.gpxsolar/venv` et y installe ses
dépendances (numpy, pyproj, rasterio, shapely, pysolar, pystray, simplekml,
timezonefinder, gpxpy…), aux versions exactes et avec les empreintes
SHA-256 du fichier `requirements.txt`. Quelques centaines de Mo, **une seule fois**.

#### Windows 10+
```powershell
git clone https://github.com/nico579/gpxsolar
cd gpxsolar
python gpxsolar.py
```

#### macOS 11+
```bash
brew install python@3.12
git clone https://github.com/nico579/gpxsolar
cd gpxsolar
python3.12 gpxsolar.py
```

#### Linux (Debian / Ubuntu)
```bash
sudo apt install python3.12 python3.12-venv git
git clone https://github.com/nico579/gpxsolar
cd gpxsolar
python3.12 gpxsolar.py
```

Modes de bootstrap : `--bootstrap=auto` (défaut, venv isolé), `--bootstrap=pip`
(install dans le Python courant), `--bootstrap=none` (vérifie seulement),
`--help-bootstrap` (aide).

### B. Exécutable autonome

Pas de Python à installer côté utilisateur final. Le livrable contient son propre
runtime (Python embarqué + dépendances).

#### 1. Obtenir le livrable

**Option a — Télécharger depuis [Releases](https://github.com/nico579/gpxsolar/releases)** :

| OS | Archive | Extraire avec |
|----|---------|---------------|
| Windows 10/11 (x86_64) | `gpxsolar-windows-x86_64.zip` | `Expand-Archive` ou double-clic |
| Linux Ubuntu 24.04+ (x86_64) | `gpxsolar-linux-x86_64.tar.gz` | `tar xzf` |
| macOS 12+ (Apple Silicon) | `gpxsolar-macos-arm64.zip` | Finder (double-clic) ou `ditto -x -k`, puis `xattr -dr com.apple.quarantine GPXSOLAR.app` |
| macOS 12+ (Intel) | `gpxsolar-macos-x86_64.zip` | idem |

Le dossier extrait est l'application elle-même : `gpxsolar.exe` (Windows) ou
`gpxsolar` (Linux) à côté du dossier `_internal` dont il a besoin, ou
`GPXSOLAR.app` sous macOS. Rangez-le où bon vous semble, par exemple dans
`%LOCALAPPDATA%\Programs` sous Windows, et `GPXSOLAR.app` dans
`/Applications`. Sous macOS, préférez le Finder ou `ditto` aux autres outils de
décompression : l'application contient des liens symboliques qui doivent
survivre à l'extraction.

**Option b — Builder soi-même.** Un script de setup machine (à faire **une fois**)
puis un script de build (à relancer à chaque mise à jour de `gpxsolar.py`).

##### Windows
```powershell
git clone https://github.com/nico579/gpxsolar
cd gpxsolar
.\setup_build_windows.ps1     # 1. Setup : Python 3.12, deps, PyInstaller
.\gpxsolar_win_build.ps1      # 2. Build -> dist\gpxsolar\ (gpxsolar.exe + _internal\)
```

##### macOS (Apple Silicon ou Intel)
```bash
git clone https://github.com/nico579/gpxsolar
cd gpxsolar
bash setup_build_mac.sh       # 1. Setup
bash gpxsolar_mac_build.sh    # 2. Build -> dist/GPXSOLAR.app + dist/gpxsolar-macos-<arch>.zip
```
L'archive prend l'architecture de la machine de build (`arm64` ou `x86_64`).
PyInstaller ne cross-compile pas : un build Intel exige un Mac Intel (ou
Rosetta 2 avec un Python x86_64).

##### Linux (Ubuntu / Debian)
Linux réutilise la spec `gpxsolar_win.spec` (PyInstaller produit un ELF sous Linux,
le nom `_win` est trompeur).
```bash
git clone https://github.com/nico579/gpxsolar
cd gpxsolar
bash setup_build_linux.sh       # 1. Setup
bash gpxsolar_linux_build.sh    # 2. Build -> dist/gpxsolar/ (gpxsolar + _internal/)
```

Documentation complète du build (empaquetage, releases, dépannage) :
**[BUILD.md](BUILD.md)**.

#### 2. Lancer le livrable

| OS | Commande |
|----|----------|
| Windows | Double-clic sur `gpxsolar.exe` (ou terminal pour voir le log) |
| Linux | `chmod +x gpxsolar && ./gpxsolar` dans le dossier extrait |
| macOS | Double-clic sur `GPXSOLAR.app`. 1er lancement bloqué par Gatekeeper : `xattr -dr com.apple.quarantine GPXSOLAR.app` puis double-clic |

L'interface s'ouvre dans votre navigateur (voir [Utilisation](#utilisation)).
Le programme démarre directement depuis le dossier extrait, sans rien
décompresser au préalable. Jusqu'à la version 1.4, un lanceur l'extrayait au
premier lancement, en 20 à 30 secondes, dans une seconde copie :
- Windows : `%LOCALAPPDATA%\gpxsolar\`
- macOS : `~/Library/Application Support/gpxsolar/`
- Linux : `~/.local/share/gpxsolar/`

La version 1.5 supprime cette copie à son premier démarrage, ainsi que le
`gpxsolar_bundle.zip` que l'ancien lanceur laisse à côté du programme quand on
décompresse la nouvelle archive par-dessus l'ancienne.

De même, la version 1.6.1 retire à son premier démarrage les fichiers de
l'ancienne fenêtre Qt que la version 1.5 laisse dans `_internal` quand on
décompresse la 1.6 par-dessus : près de 600 Mo sous Windows et Linux. Ces
fichiers-là seulement, et seulement s'ils sont plus anciens que le reste du
programme.

Désinstallation propre : `gpxsolar(.exe) --desinstaller` supprime le venv de
l'installation depuis les sources et, s'il en reste, la copie extraite par
l'ancien lanceur ; jamais le programme lui-même, vos réglages ni vos sorties.

### Où gpxsolar range ses fichiers

Depuis la 1.4.0, gpxsolar n'écrit plus à côté du programme. Vos réglages, votre
historique et votre choix de langue vivent dans le dossier de données standard
du système : `%LOCALAPPDATA%\gpxsolar-data` sous Windows,
`~/Library/Application Support/gpxsolar-data` sous macOS,
`~/.local/share/gpxsolar-data` sous Linux. Les sorties (`GPX_Ombres/`) et les
caches de relief et de végétation (`HGT/`, `WorldCover/`, `LIDAR_CACHE/`,
`RGEALTI_CACHE/`), que vous parcourez, copiez et supprimez vous-même, vont dans
`Documents/gpxsolar`.

Vous venez d'une 1.3 ou antérieure ? Au premier lancement, gpxsolar copie vos
réglages et votre historique depuis le dossier où il écrivait (à côté de
l'exécutable, ou là d'où vous lanciez le script), et laisse vos sorties et vos
caches où ils sont : rien n'est à retélécharger. Rien n'est effacé, et revenir
à la 1.3 reste possible. Pour tout garder dans un seul dossier (une clé USB,
par exemple), faites pointer la variable d'environnement `GPXSOLAR_HOME` dessus.

---

## Utilisation

Deux modes, sélectionnés automatiquement selon les arguments (même logique que
le projet jumeau [lidar2map](https://github.com/nico579/lidar2map)) :

- **Sans argument → interface dans le navigateur**. Mode courant.
- **Avec arguments → calcul en ligne de commande** (headless, sans interface).
  Pratique pour scripter, lancer sur un serveur, ou reproduire un rendu précis.

### Mode interface (sans argument)

| Plateforme | Lancer |
|---|---|
| **Windows** | double-clic sur **`gpxsolar.exe`** (ou en terminal pour voir le log) |
| **Linux** | **`./gpxsolar`** dans le dossier extrait |
| **macOS** | double-clic sur **`GPXSOLAR.app`** |
| Script (dev) | `python gpxsolar.py` |

Depuis la 1.6.0, l'interface s'ouvre dans votre navigateur, à l'adresse
`http://127.0.0.1:8768/`, comme celles de lidar2map et blink2video : gpxsolar
la sert lui-même, sur votre machine seulement. Une icône apparaît dans la zone
de notification (la barre des menus sous macOS) pour la rouvrir, redémarrer ou
arrêter gpxsolar. Jusqu'à la 1.5, elle s'affichait dans une fenêtre Qt, qui
pesait à elle seule plus de la moitié du programme.

Puis dans la page :
1. Choisissez un fichier **GPX** (le bouton « … » parcourt vos dossiers).
2. Sélectionnez **date** et **heure de départ**.
3. Choisissez une **source d'altitude** : en France, IGN RGE ALTI, plus précis
   (ou IGN LiDAR HD, MNT/MNS/MNH) ; ailleurs, Copernicus, le choix par défaut.
4. Choisissez le **type d'analyse** (soleil/ombre, ou coloration de pente) et
   réglez les options (type d'ombre, végétation, résolution d'analyse).
5. **Lancez le calcul** → KML/KMZ + CSV.

Relancer gpxsolar alors qu'il tourne déjà rouvre simplement la page. Pour un
calcul en parallèle, choisissez « Nouvelle instance » : un second serveur
démarre sur le port suivant. Options du mode interface : `--serve-gui` suivi
de `--port N` (port de départ, 8768 par défaut), `--no-browser`, `--no-tray`
ou `--new-instance` ; voir `gpxsolar --serve-gui --help`.

Pendant qu'il tourne, son icône de la zone de notification propose le même
menu que les autres applications de l'auteur : Ouvrir, « Mettre à jour vers
x.y » quand une version plus récente est publiée (elle la télécharge, vérifie
son SHA-256, remplace le programme et le relance ; si l'installation ne peut pas
se remplacer elle-même, par exemple depuis les sources, elle ouvre la page de
cette version), Redémarrer, Arrêter, et « Créer un raccourci sur le Bureau ». La
page web affiche la même proposition dans un bandeau en haut, avec
l'avancement du téléchargement.

### Mode ligne de commande (headless)

Dès qu'on passe un argument (autre que `--serve-gui`), gpxsolar calcule
**sans ouvrir l'interface** et écrit
les sorties dans `Documents/gpxsolar/GPX_Ombres/` (KMZ / MBTiles / KML selon les options — voir
[Fichiers de sortie](#fichiers-de-sortie--superposition-smartphone)), plus le CSV. Le minimum requis est
`--gpx` + `--date` (JJ/MM/AAAA) + `--time` (HH:MM). Tout ce qui suit vaut pour le
binaire comme pour le script — remplacez simplement `gpxsolar.exe` par
`./gpxsolar` (Linux) ou `python gpxsolar.py` (dev).

Les trois commandes ci-dessous reproduisent exactement les trois rendus
Google Earth de la section [Captures d'écran](#captures-décran) :

```powershell
# 1) Tracé coloré soleil / ombre (rendu de base)
gpxsolar.exe --gpx rando.gpx --date 21/06/2024 --time 09:00 --dem-source ign_lidar_hd

# 2) + fond de carte (carte d'ombre raster en KMZ)
gpxsolar.exe --gpx rando.gpx --date 21/06/2024 --time 09:00 --dem-source ign_lidar_hd `
             --generate-shadow-map

# 3) + rayons solaires simulés
gpxsolar.exe --gpx rando.gpx --date 21/06/2024 --time 09:00 --dem-source ign_lidar_hd `
             --generate-shadow-map --visualize-sun-rays --sun-ray-interval 20
```

> Le backtick `` ` `` est la continuation de ligne PowerShell. Sous Linux/macOS,
> utilisez `\` ou mettez tout sur une seule ligne.

---

## Fichiers de sortie & superposition smartphone

Toutes les sorties atterrissent dans `GPX_Ombres/`, au sein de `Documents/gpxsolar` (voir
[Où gpxsolar range ses fichiers](#où-gpxsolar-range-ses-fichiers)). Le préfixe `<base>` encode
le GPX, la date, l'heure, la source d'altitude, le type d'ombre et le sens.

**Sans `--generate-shadow-map`** (tracé seul) :

| Fichier | Contenu | Pour |
|---|---|---|
| `<base>.kml` | trace colorée soleil/ombre (vectorielle) | Google Earth, Locus, OsmAnd, QGIS |

**Avec `--generate-shadow-map`** (tracé + carte d'ombre) — trois fichiers, un par usage :

| Fichier | Contenu | Pour |
|---|---|---|
| `<base>.kmz` | **tout-en-un** : trace colorée **+** carte d'ombre | **Google Earth** (desktop) |
| `<base>.mbtiles` | carte d'ombre seule, **overlay raster** (tuiles PNG, Web Mercator) | **Locus Map / OsmAnd / OruxMaps / QGIS** |
| `<base>_trace.kml` | trace colorée seule (vectorielle) | **Locus Map / OsmAnd** (comme *track*) |

Plus le **CSV** récapitulatif (`analyse_solaire.csv` par défaut), une ligne par run.

### Pourquoi trois fichiers et pas un seul

Google Earth lit le **KMZ** (image d'ombre + trace fusionnées) sans souci. Mais
les apps smartphone gèrent mal le GroundOverlay KML : on leur fournit donc la
carte d'ombre au format **MBTiles** (le standard d'overlay raster qu'elles
savent toutes afficher) et la trace en **KML** séparé.

### Superposer ombre + trace sur smartphone (Locus Map, OsmAnd)

Le réflexe « je ne peux activer qu'**un** overlay-carte » est exact — mais une
app GPS a **trois couches indépendantes** :

1. le **fond de carte** (topo, satellite…) ;
2. **un** overlay-carte par-dessus → c'est le **`.mbtiles`** d'ombre ;
3. autant de **tracks/itinéraires** qu'on veut → c'est le **`_trace.kml`**.

Un *track* n'est **pas** une « carte » : il ne compte pas dans la limite d'un
seul overlay. On charge donc l'ombre **et** la trace comme **deux couches de
nature différente**, et elles s'affichent ensemble.

**Locus Map :**
- *Ombre* : copier `<base>.mbtiles` dans `Locus/mapItems/` (ou `Locus/maps/`),
  puis l'activer comme **overlay** (gestionnaire de cartes → bouton overlay).
  **Laisser l'opacité du calque à 100 %** (voir l'encadré ci-dessous).
- *Trace* : **importer** `<base>_trace.kml` → elle apparaît comme **track**,
  nette et cliquable, par-dessus l'overlay.

**OsmAnd :**
- *Ombre* : *Configurer la carte → Couche de carte en superposition* → choisir
  le `.mbtiles`. **Laisser la transparence du calque au maximum / à 0 %.**
- *Trace* : *Mes données / Pistes* → **importer** le `.kml` (ou `.gpx`).

> **Laisse l'opacité du calque à 100 % dans Locus/OsmAnd.** La semi-transparence
> est déjà **bakée dans les tuiles** (l'ombre laisse voir le fond topo) — rien à
> régler. Baisser l'opacité **du calque** ne fait qu'accentuer un artefact de
> Locus.
>
> **Coutures de tuiles fines dans Locus :** Locus dessine les tuiles d'un overlay
> semi-transparent avec un léger recouvrement, ce qui laisse de **fines lignes**
> aux bords de tuiles. C'est une **limite de rendu de Locus** (indépendante du
> format : MBTiles, RMAP ou SQLitedb donnent la même chose), pas un défaut des
> données — les tuiles sont contiguës au pixel près. **QGIS et Google Earth
> rendent sans couture.** Pour le SIG, préfère de toute façon le GeoTIFF
> (EPSG:2154) ou le MBTiles ouvert dans QGIS.

Principales options (liste complète : `gpxsolar.exe --help`) :

```
--gpx CHEMIN                     # fichier GPX (déclenche le mode ligne de commande)
--date JJ/MM/AAAA --time HH:MM   # date et heure de départ
--dem-source {copernicus,srtm1,ign_bdalti_25m,ign_rgealti_5m,ign_lidar_hd}  # défaut: copernicus
--analysis-type {ombre_soleil,pente}  # analyse : soleil/ombre (défaut) ou pente
--shadow-mode {relief,vegetation,both}      # type d'ombre (défaut: both)
--direction {CW,CCW,both}        # sens de parcours simulé (défaut: both)
--generate-shadow-map            # carte d'ombre raster (fond de carte) en KMZ
--visualize-sun-rays             # dessiner les rayons solaires
--visualize-tiles                # dessiner les dalles/tuiles DEM utilisées
--show-slope-arrows              # flèches de sens de parcours (mode pente)
--sun-ray-interval 20            # espacement des rayons solaires
--analysis-resolution 5.0        # pas d'échantillonnage ombre, ou fenêtre de lissage pente (m)
--max-shadow-distance 1000       # portée max de détection d'ombre (m)
--margin-meters 500              # marge bbox autour de la trace, carte d'ombre (m)
--passage-interval-min 0         # points de passage horodatés (0=aucun)
--line-width 8                   # largeur de la trace dans le KML (pixels)
--no-vegetation-shadow           # ignorer l'ombre de la végétation
--no-download-vegetation         # ne pas télécharger WorldCover
--output analyse_solaire.csv     # nom du CSV de sortie
--open                           # ouvrir le résultat à la fin (Windows)
```

---

## Captures d'écran

### L'ombre au fil de la journée

La même randonnée à 9h, 13h et 18h (vue satellite 3D, Google Earth) : l'ombre
portée balaie le versant à mesure que le soleil tourne.

![La même randonnée à 9h, 13h et 18h : l'ombre portée se déplace sur le versant](screenshots/track_3times.jpg)

### Interface graphique

Formulaire dans le navigateur : choix du GPX, date et heure de départ, source d'altitude
(Copernicus / SRTM / IGN ALTI / IGN LiDAR HD), type d'analyse (soleil/ombre ou
pente), type d'ombre et options. En mode pente, les champs liés à l'ombre sont masqués.
Pendant un calcul, la page peut être rechargée, ou fermée puis rouverte : elle en reprend
le suivi, journal compris.

| Analyse soleil / ombre | Analyse de pente (depuis MNT) |
|---|---|
| ![Interface soleil/ombre gpxsolar](screenshots/GUI.PNG) | ![Interface pente gpxsolar](screenshots/GUI_Pente.PNG) |

### Rendu dans Google Earth

Le tracé GPX colorisé soleil / ombre le long du parcours, avec le relief, le fond
de carte et les rayons solaires simulés.

| Tracé coloré soleil/ombre | + fond de carte | + rayons solaires |
|---|---|---|
| ![Ombres du tracé GPX](screenshots/ombres_gpx.PNG) | ![Tracé GPX + carte](screenshots/ombres_gpx_carte.PNG) | ![Tracé GPX + carte + rayons](screenshots/ombres_gpx_carte_rayons.PNG) |

Et en **mode pente** (`--analysis-type pente`), la trace est colorée selon
l'inclinaison calculée depuis le MNT (vert = plat, puis orange, jusqu'au rouge
foncé = raide) :

![Tracé GPX coloré selon la pente](screenshots/pente.PNG)

---

## Documentation

- **README utilisateur** : ce fichier
- **Build & déploiement** : [BUILD.md](BUILD.md) — empaquetage, scripts par OS, releases, dépannage (incluant cas spécifiques Linux et macOS)
- **Aide intégrée** : `python gpxsolar.py --help`

## Licence

Code distribué sous **GNU General Public License v3.0** — voir [LICENSE](LICENSE).
Vous êtes libre d'utiliser, modifier et redistribuer selon les termes de la GPL v3.

## Auteur

Conçu et architecturé par **Nicolas Martin** ([@nico579](https://github.com/nico579)).
Code développé avec l'assistance de Claude (Anthropic) comme outil de développement.

## Remerciements

Données et outils :
- **IGN** — BD ALTI, RGE ALTI, LiDAR HD (licence Etalab 2.0)
- **NASA / USGS** — SRTM ; **Copernicus** — DEM GLO-30
- **ESA WorldCover** — couverture du sol / végétation
- Bibliothèques : pysolar, pyproj, rasterio, shapely, numpy, gpxpy,
  simplekml, timezonefinder, pystray, Pillow, numba, nico579-commons.
