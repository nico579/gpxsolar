***English** | [Français](README.fr.md)*

# gpxsolar

### Will I be in sun or shade on my hike?

gpxsolar casts a ray toward the sun from **every point** of a GPX track and
tests it against the terrain **and** the vegetation (0.5 m HD LiDAR / IGN), for a
given date and time. It tells you, meter by meter, sun or shade.

![Animation: the cast shadow sweeps across the hillside along a hike at 9:00, 13:00 and 18:00 — Google Earth 3D satellite view, colored sun/shade track](screenshots/hero.png)

> *Will I be in sun or shade on my hike?* gpxsolar ray-traces the sun against
> terrain **and** vegetation (0.5 m LiDAR) along a GPX track, for a given date
> and time — point by point, sun or shade.

**Outputs: KMZ (Google Earth), MBTiles overlay + KML track (Locus Map / OsmAnd) and CSV.**

A self-contained Python tool that takes a GPX track, a start date and time, then
computes for each point of the route whether it is in sun or shade, accounting
for the terrain (digital elevation model) and the vegetation (ESA WorldCover). It
produces a colorized KML/KMZ to open in Google Earth and a CSV summary.

> ⚠️ **Status**: personal project, publicly released. Developed and tested on
> Windows 10/11. Linux and macOS are supported by the build architecture but
> tested partially — known cases + cross-OS troubleshooting in the
> *Troubleshooting* section of [BUILD.md](BUILD.md). Feedback welcome via
> [GitHub issues](https://github.com/nico579/gpxsolar/issues).

---

## What it produces

From a GPX file + date/time:

- **Sun-exposure profile** along the track: each point is classified
  *sun* / *shade* by simulating the sun's position (azimuth + altitude via
  `pysolar`) and casting a ray against the terrain and the canopy.
- **Relief shadows** from a DEM, with several elevation sources to choose from:
  - **Copernicus DEM 30 m** (default) and **SRTM 90 m** (30 m in the US) — global
  - **IGN BD ALTI 25 m** — France, medium resolution
  - **IGN RGE ALTI 5 m** — France, high resolution
  - **IGN LiDAR HD 0.5 m** — France, very high resolution (DTM, DSM, CHM)
- **Vegetation shadows** via ESA WorldCover (estimated canopy height), which can
  be disabled.
- **Slope mode** (`--analysis-type pente`, an alternative to sun/shade): colors
  the track by gradient computed from the DEM, never from the GPX elevation
  (which GPS makes unreliable). For France sources it queries the IGN RGE ALTI
  1 m elevation point API, so it downloads no tiles. The *analysis resolution*
  sets the slope smoothing window (never finer than the DEM itself: 30 m with
  Copernicus, 90 m with SRTM), and travel-direction arrows are optional
  (`--show-slope-arrows`).
- **Outputs**: colorized KMZ (Google Earth), **MBTiles** overlay + **KML** track
  for smartphone GPS apps (Locus Map, OsmAnd…), and an aggregated CSV. Optional
  timestamped waypoints along the route.
  Details of the files and smartphone overlay: see
  [Output files](#output-files--smartphone-overlay).

---

## Installation and usage

Two ways to use gpxsolar:

| | **A. Python script** | **B. Standalone executable** |
|---|---|---|
| **Requirements** | Python 3.12 | None |
| **First install** | ~5 min (deps bootstrap) | None |
| **Updates** | `git pull` + relaunch | Installs itself: the page and the tray menu offer "Install", the program is replaced and restarted, the previous version comes back if the new one does not start |
| **Distributable** | No — each user installs Python | Yes: the extracted folder, or `GPXSOLAR.app`, is the whole application |
| **Best for** | dev / Linux / contributing | end user / distributing |

### A. Python script

On first launch, the script creates `~/.gpxsolar/venv` and installs its
dependencies there (numpy, pyproj, rasterio, shapely, pysolar, pystray, simplekml,
timezonefinder, gpxpy…), at the exact versions pinned, with their
SHA-256 hashes, in `requirements.txt`. A few hundred MB, **once**.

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

Bootstrap modes: `--bootstrap=auto` (default, isolated venv), `--bootstrap=pip`
(install into the current Python), `--bootstrap=none` (check only),
`--help-bootstrap` (help).

### B. Standalone executable

No Python for the end user to install. The deliverable carries its own runtime
(embedded Python + dependencies).

#### 1. Get the deliverable

**Option a — Download from [Releases](https://github.com/nico579/gpxsolar/releases)**:

| OS | Archive | Extract with |
|----|---------|--------------|
| Windows 10/11 (x86_64) | `gpxsolar-windows-x86_64.zip` | `Expand-Archive` or double-click |
| Linux Ubuntu 24.04+ (x86_64) | `gpxsolar-linux-x86_64.tar.gz` | `tar xzf` |
| macOS 12+ (Apple Silicon) | `gpxsolar-macos-arm64.zip` | Finder (double-click) or `ditto -x -k`, then `xattr -dr com.apple.quarantine GPXSOLAR.app` |
| macOS 12+ (Intel) | `gpxsolar-macos-x86_64.zip` | same |

The extracted folder is the application itself: `gpxsolar.exe` (Windows) or
`gpxsolar` (Linux) next to the `_internal` folder it needs, or `GPXSOLAR.app`
on macOS. Put it wherever you like, for instance in `%LOCALAPPDATA%\Programs`
on Windows, and `GPXSOLAR.app` in `/Applications`. On macOS, prefer Finder or
`ditto` to other unzip tools: the application contains symbolic links that
must survive extraction.

**Option b — Build it yourself.** A machine setup script (do **once**) then a
build script (re-run each time `gpxsolar.py` is updated).

##### Windows
```powershell
git clone https://github.com/nico579/gpxsolar
cd gpxsolar
.\setup_build_windows.ps1     # 1. Setup: Python 3.12, deps, PyInstaller
.\gpxsolar_win_build.ps1      # 2. Build -> dist\gpxsolar\ (gpxsolar.exe + _internal\)
```

##### macOS (Apple Silicon or Intel)
```bash
git clone https://github.com/nico579/gpxsolar
cd gpxsolar
bash setup_build_mac.sh       # 1. Setup
bash gpxsolar_mac_build.sh    # 2. Build -> dist/GPXSOLAR.app + dist/gpxsolar-macos-<arch>.zip
```
The archive takes the architecture of the machine it is built on (`arm64` or
`x86_64`). PyInstaller does not cross-compile, so an Intel build requires an
Intel Mac (or Rosetta 2 with an x86_64 Python).

##### Linux (Ubuntu / Debian)
Linux reuses the `gpxsolar_win.spec` spec (PyInstaller produces an ELF on Linux —
the `_win` name is misleading).
```bash
git clone https://github.com/nico579/gpxsolar
cd gpxsolar
bash setup_build_linux.sh       # 1. Setup
bash gpxsolar_linux_build.sh    # 2. Build -> dist/gpxsolar/ (gpxsolar + _internal/)
```

Full build documentation (packaging, releases, troubleshooting):
**[BUILD.md](BUILD.md)**.

#### 2. Run the deliverable

| OS | Command |
|----|---------|
| Windows | Double-click `gpxsolar.exe` (or a terminal to see the log) |
| Linux | `chmod +x gpxsolar && ./gpxsolar` in the extracted folder |
| macOS | Double-click `GPXSOLAR.app`. First launch blocked by Gatekeeper: `xattr -dr com.apple.quarantine GPXSOLAR.app` then double-click |

The interface opens in your browser (see [Usage](#usage)).
The program starts straight from the extracted folder, with nothing to unpack
first. Up to version 1.4, a launcher extracted it on first launch, which took
20 to 30 seconds, into a second copy:
- Windows: `%LOCALAPPDATA%\gpxsolar\`
- macOS: `~/Library/Application Support/gpxsolar/`
- Linux: `~/.local/share/gpxsolar/`

Version 1.5 deletes that copy the first time it starts, along with the
`gpxsolar_bundle.zip` that the old launcher leaves next to the program when
you extract the new archive over the old one.

In the same way, version 1.6.1 removes, the first time it starts, the files
of the old Qt window that version 1.5 leaves in `_internal` when 1.6 is
extracted over it: close to 600 MB under Windows and Linux. Only those
files go, and only when they are older than the rest of the program.

Clean uninstall: `gpxsolar(.exe) --desinstaller` removes the source
installation's venv and, if one is left, the old launcher's extracted copy;
never the program itself, your settings or your outputs.

### Where gpxsolar keeps its files

Since 1.4.0, gpxsolar no longer writes next to the program. Your settings,
history and language choice live in your system's standard data folder:
`%LOCALAPPDATA%\gpxsolar-data` on Windows,
`~/Library/Application Support/gpxsolar-data` on macOS,
`~/.local/share/gpxsolar-data` on Linux. The outputs (`GPX_Ombres/`) and the
elevation and vegetation caches (`HGT/`, `WorldCover/`, `LIDAR_CACHE/`,
`RGEALTI_CACHE/`), which you browse, copy and delete yourself, go to
`Documents/gpxsolar`.

Coming from 1.3 or earlier? On first launch, gpxsolar copies your settings and
history from the folder it used to write into (next to the executable, or
wherever you ran the script), and leaves your outputs and caches where they
are, so nothing gets downloaded again. Nothing is deleted: going back to 1.3
remains possible. To keep everything in a single folder instead (a USB stick,
for instance), point the `GPXSOLAR_HOME` environment variable at it.

---

## Usage

Two modes, selected automatically based on the arguments (same logic as the twin
project [lidar2map](https://github.com/nico579/lidar2map)):

- **No argument → interface in the browser**. The common mode.
- **With arguments → command-line computation** (headless, no interface).
  Handy for scripting, running on a server, or reproducing an exact render.

### Interface mode (no argument)

| Platform | Launch |
|---|---|
| **Windows** | double-click **`gpxsolar.exe`** (or a terminal to see the log) |
| **Linux** | **`./gpxsolar`** in the extracted folder |
| **macOS** | double-click **`GPXSOLAR.app`** |
| Script (dev) | `python gpxsolar.py` |

Since 1.6.0, the interface opens in your browser at `http://127.0.0.1:8768/`,
like those of lidar2map and blink2video: gpxsolar serves it itself, to your
own machine only. An icon appears in the notification area (the menu bar on
macOS) to reopen it, restart or stop gpxsolar. Up to 1.5, it lived in a Qt
window, which alone weighed more than half of the program.

Then in the page:
1. Choose a **GPX** file (the "…" button browses your folders).
2. Select the **date** and **start time**.
3. Choose an **elevation source**: in France, IGN RGE ALTI, more accurate (or
   IGN LiDAR HD, DTM/DSM/CHM); elsewhere, Copernicus, the default.
4. Choose the **analysis type** (sun/shade, or slope coloring) and set the
   options (shadow type, vegetation, analysis resolution).
5. **Run the computation** → KML/KMZ + CSV.

Launching gpxsolar again while it runs simply reopens the page. For a parallel
computation, choose "New instance": a second server starts on the next port.
Interface mode options: `--serve-gui` followed by `--port N` (starting port,
8768 by default), `--no-browser`, `--no-tray` or `--new-instance`; see
`gpxsolar --serve-gui --help`.

While it runs, its tray icon offers the same menu as the author's other apps:
Open, "Update to x.y" when a newer version is published (it downloads it,
checks its SHA-256, replaces the program and restarts it; if the installation
cannot replace itself, for instance when run from the sources, it opens the
release's page), Restart, Stop, and "Create a Desktop shortcut". The web page
shows the same offer in a banner at the top, with the download progress.

### Command-line mode (headless)

As soon as you pass an argument (other than `--serve-gui`), gpxsolar computes
**without opening the interface** and
writes the outputs into `Documents/gpxsolar/GPX_Ombres/` (KMZ / MBTiles / KML depending on the options —
see [Output files](#output-files--smartphone-overlay)), plus the CSV. The minimum required is
`--gpx` + `--date` (DD/MM/YYYY) + `--time` (HH:MM). Everything below applies to the
binary as well as the script — just replace `gpxsolar.exe` with
`./gpxsolar` (Linux) or `python gpxsolar.py` (dev).

The three commands below reproduce exactly the three Google Earth renders in the
[Screenshots](#screenshots) section:

```powershell
# 1) Colored sun / shade track (basic render)
gpxsolar.exe --gpx hike.gpx --date 21/06/2024 --time 09:00 --dem-source ign_lidar_hd

# 2) + base map (raster shadow map in KMZ)
gpxsolar.exe --gpx hike.gpx --date 21/06/2024 --time 09:00 --dem-source ign_lidar_hd `
             --generate-shadow-map

# 3) + simulated sun rays
gpxsolar.exe --gpx hike.gpx --date 21/06/2024 --time 09:00 --dem-source ign_lidar_hd `
             --generate-shadow-map --visualize-sun-rays --sun-ray-interval 20
```

> The backtick `` ` `` is the PowerShell line continuation. On Linux/macOS,
> use `\` or put everything on a single line.

---

## Output files & smartphone overlay

All outputs land in `GPX_Ombres/`, inside `Documents/gpxsolar` (see
[Where gpxsolar keeps its files](#where-gpxsolar-keeps-its-files)). The `<base>` prefix encodes the GPX, the date,
the time, the elevation source, the shadow type and the direction.

**Without `--generate-shadow-map`** (track only):

| File | Content | For |
|---|---|---|
| `<base>.kml` | colored sun/shade track (vector) | Google Earth, Locus, OsmAnd, QGIS |

**With `--generate-shadow-map`** (track + shadow map) — three files, one per use:

| File | Content | For |
|---|---|---|
| `<base>.kmz` | **all-in-one**: colored track **+** shadow map | **Google Earth** (desktop) |
| `<base>.mbtiles` | shadow map only, **raster overlay** (PNG tiles, Web Mercator) | **Locus Map / OsmAnd / OruxMaps / QGIS** |
| `<base>_trace.kml` | colored track only (vector) | **Locus Map / OsmAnd** (as a *track*) |

Plus the **CSV** summary (`analyse_solaire.csv` by default), one line per run.

### Why three files and not just one

Google Earth reads the **KMZ** (shadow image + track merged) without trouble. But
smartphone apps handle the KML GroundOverlay poorly: so we give them the shadow
map as **MBTiles** (the raster overlay standard they can all display) and the
track as a separate **KML**.

### Overlaying shadow + track on a smartphone (Locus Map, OsmAnd)

The instinct "I can only enable **one** map overlay" is correct — but a GPS app
has **three independent layers**:

1. the **base map** (topo, satellite…);
2. **one** map overlay on top → that's the shadow **`.mbtiles`**;
3. as many **tracks/routes** as you want → that's the **`_trace.kml`**.

A *track* is **not** a "map": it doesn't count toward the single-overlay limit.
So you load the shadow **and** the track as **two layers of different kinds**, and
they display together.

**Locus Map:**
- *Shadow*: copy `<base>.mbtiles` into `Locus/mapItems/` (or `Locus/maps/`), then
  enable it as an **overlay** (map manager → overlay button).
  **Leave the layer opacity at 100 %** (see the note below).
- *Track*: **import** `<base>_trace.kml` → it appears as a **track**, crisp and
  clickable, on top of the overlay.

**OsmAnd:**
- *Shadow*: *Configure map → Overlay map layer* → choose the `.mbtiles`.
  **Leave the layer transparency at maximum / at 0 %.**
- *Track*: *My Places / Tracks* → **import** the `.kml` (or `.gpx`).

> **Leave the layer opacity at 100 % in Locus/OsmAnd.** The semi-transparency is
> already **baked into the tiles** (the shadow lets the topo base show through) —
> nothing to adjust. Lowering the **layer** opacity only emphasizes a Locus
> artifact.
>
> **Faint tile seams in Locus:** Locus draws the tiles of a semi-transparent
> overlay with a slight overlap, which leaves **thin lines** at the tile edges.
> This is a **Locus rendering limitation** (format-independent: MBTiles, RMAP or
> SQLitedb all show the same), not a data defect — the tiles are pixel-perfectly
> contiguous. **QGIS and Google Earth render seamlessly.** For GIS, prefer the
> GeoTIFF (EPSG:2154) or the MBTiles opened in QGIS anyway.

Main options (full list: `gpxsolar.exe --help`):

```
--gpx PATH                       # GPX file (triggers command-line mode)
--date DD/MM/YYYY --time HH:MM   # start date and time
--dem-source {copernicus,srtm1,ign_bdalti_25m,ign_rgealti_5m,ign_lidar_hd}  # default: copernicus
--analysis-type {ombre_soleil,pente}  # sun/shade (default) or slope coloring
--shadow-mode {relief,vegetation,both}      # shadow type (default: both)
--direction {CW,CCW,both}        # simulated travel direction (default: both)
--generate-shadow-map            # raster shadow map (base map) in KMZ
--visualize-sun-rays             # draw the sun rays
--visualize-tiles                # draw the DEM tiles used
--show-slope-arrows              # travel-direction arrows (slope mode)
--sun-ray-interval 20            # spacing of the sun rays
--analysis-resolution 5.0        # shadow sampling step, or slope smoothing window (m)
--max-shadow-distance 1000       # max shadow-detection range (m)
--margin-meters 500              # bbox margin around the track, shadow map (m)
--passage-interval-min 0         # timestamped waypoints (0=none)
--line-width 8                   # track width in the KML (pixels)
--no-vegetation-shadow           # ignore the vegetation shadow
--no-download-vegetation         # do not download WorldCover
--output analyse_solaire.csv     # output CSV name
--open                           # open the result at the end (Windows)
```

---

## Screenshots

### Shadow over the course of the day

The same hike at 9:00, 13:00 and 18:00 (3D satellite view, Google Earth): the cast
shadow sweeps across the hillside as the sun moves.

![The same hike at 9:00, 13:00 and 18:00: the cast shadow moves across the hillside](screenshots/track_3times.jpg)

### Graphical interface

Form in the browser: GPX choice, start date and time, elevation source
(Copernicus / SRTM / IGN ALTI / IGN LiDAR HD), analysis type (sun/shade or
slope), shadow type and options. In slope mode the shadow-only fields are hidden.
While a run is in progress you can reload the page, or close it and open it again: it picks
up where it was, log included.

| Sun / shade analysis | Slope analysis (from DEM) |
|---|---|
| ![gpxsolar sun/shade interface](screenshots/GUI.PNG) | ![gpxsolar slope interface](screenshots/GUI_Pente.PNG) |

### Rendering in Google Earth

The GPX track colorized sun / shade along the route, with the terrain, the base
map and the simulated sun rays.

| Colored sun/shade track | + base map | + sun rays |
|---|---|---|
| ![GPX track shadows](screenshots/ombres_gpx.PNG) | ![GPX track + map](screenshots/ombres_gpx_carte.PNG) | ![GPX track + map + rays](screenshots/ombres_gpx_carte_rayons.PNG) |

And in **slope mode** (`--analysis-type pente`), the track is colored by gradient
computed from the DEM (green = flat, through orange, to dark red = steep):

![GPX track colored by slope](screenshots/pente.PNG)

---

## Documentation

- **User README**: this file
- **Build & deployment**: [BUILD.md](BUILD.md) — packaging, per-OS scripts, releases, troubleshooting (including Linux- and macOS-specific cases)
- **Built-in help**: `python gpxsolar.py --help`

## License

Code distributed under the **GNU General Public License v3.0** — see [LICENSE](LICENSE).
You are free to use, modify and redistribute under the terms of the GPL v3.

## Author

Designed and architected by **Nicolas Martin** ([@nico579](https://github.com/nico579)).
Code developed with the assistance of Claude (Anthropic) as a development tool.

## Acknowledgements

Data and tools:
- **IGN** — BD ALTI, RGE ALTI, LiDAR HD (Etalab 2.0 license)
- **NASA / USGS** — SRTM; **Copernicus** — DEM GLO-30
- **ESA WorldCover** — land cover / vegetation
- Libraries: pysolar, pyproj, rasterio, shapely, numpy, gpxpy,
  simplekml, timezonefinder, pystray, Pillow, numba, nico579-commons.
