# -*- coding: utf-8 -*-
"""La carte d'ombre, calculée pour de vrai sur un terrain fabriqué.

Les autres tests n'exécutent que des fonctions isolées : aucun ne calculait de
carte. Ici le programme entier tourne, hors ligne, en ligne de commande, sur
des dalles d'altitude et de végétation écrites par le test. Le terrain est
choisi pour que l'ombre se calcule à la main : un mur d'est en ouest, et le
soleil de midi en décembre, plein sud.

La seconde moitié éprouve le moteur directement : un bloc en échec, un arrêt
demandé, la végétation lue par plusieurs threads.

Exécution : python test_carte_ombre.py
"""
import concurrent.futures
import math
import os
import subprocess
import sys
import tempfile
import time
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import numpy as np
import rasterio
from rasterio.transform import from_origin

# Avant tout import de gpxsolar : ni venv créé, ni dossier de l'utilisateur.
os.environ["GPXSOLAR_BOOTSTRAP"] = "none"
if not os.environ.get("GPXSOLAR_HOME"):
    os.environ["GPXSOLAR_HOME"] = tempfile.mkdtemp(prefix="gpxsolar-tests-")

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

M_PAR_DEGRE = 111_120.0
LAT_MUR = 44.5            # bord nord du mur
HAUTEUR_MUR = 100.0
LON_TRACE = 5.5
# Le 21 décembre 2026 à 44,5° N, le soleil de midi est à 22,06° de haut.
OMBRE_MUR = (HAUTEUR_MUR - 1.7) / math.tan(math.radians(22.06))   # ~243 m
FORET = (550.0, 850.0)    # mètres au nord du mur


def ecrire_terrain(dossier):
    """Une dalle Copernicus plate à 500 m, avec le mur."""
    n = 3600
    altitudes = np.full((n, n), 500.0, dtype=np.float32)
    bord_nord = round((45.0 - LAT_MUR) * n)
    altitudes[bord_nord:bord_nord + 4, :] += HAUTEUR_MUR
    dossier.mkdir(parents=True, exist_ok=True)
    with rasterio.open(dossier / "Copernicus_DSM_COG_10_N44_00_E005_00_DEM.tif", "w",
                       driver="GTiff", width=n, height=n, count=1, dtype="float32",
                       crs="EPSG:4326", transform=from_origin(5.0, 45.0, 1 / n, 1 / n),
                       compress="deflate", tiled=True) as dalle:
        dalle.write(altitudes, 1)


def ecrire_vegetation(dossier):
    """Une dalle WorldCover de sol nu (60), avec une bande de forêt (10)."""
    n = 10800
    couverture = np.full((n, n), 60, dtype=np.uint8)

    def ligne(metres):
        return round((45.0 - LAT_MUR - metres / M_PAR_DEGRE) * n / 3)
    couverture[ligne(FORET[1]):ligne(FORET[0]), :] = 10
    dossier.mkdir(parents=True, exist_ok=True)
    with rasterio.open(dossier / "ESA_WorldCover_10m_2021_v200_N42E003_Map.tif", "w",
                       driver="GTiff", width=n, height=n, count=1, dtype="uint8",
                       crs="EPSG:4326", transform=from_origin(3.0, 45.0, 3 / n, 3 / n),
                       compress="deflate", tiled=True) as dalle:
        dalle.write(couverture, 1)


def ecrire_trace(chemin):
    """Un kilomètre d'ouest en est, 350 m au nord du mur."""
    lat = LAT_MUR + 350.0 / M_PAR_DEGRE
    points = "".join(f'<trkpt lat="{lat:.7f}" lon="{LON_TRACE + i * 0.0006:.7f}"/>'
                     for i in range(22))
    chemin.write_text('<gpx version="1.1" creator="test" '
                      'xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'
                      f"{points}</trkseg></trk></gpx>", encoding="utf-8")


class CarteParLeProgramme(unittest.TestCase):
    """Le programme en ligne de commande, plusieurs blocs et quatre workers."""

    @classmethod
    def setUpClass(cls):
        temporaire = tempfile.TemporaryDirectory(prefix="gpxsolar-carte-")
        cls.addClassCleanup(temporaire.cleanup)
        cls.home = Path(temporaire.name)
        ecrire_terrain(cls.home / "HGT")
        ecrire_vegetation(cls.home / "WorldCover")
        ecrire_trace(cls.home / "trace.gpx")
        environnement = dict(os.environ, GPXSOLAR_HOME=str(cls.home),
                             GPXSOLAR_BOOTSTRAP="none", PYTHONUTF8="1")
        cls.resultat = subprocess.run(
            [sys.executable, str(ROOT / "gpxsolar.py"), "--gpx", str(cls.home / "trace.gpx"),
             "--date", "21/12/2026", "--time", "12:30", "--dem-source", "copernicus",
             "--direction", "CW", "--shadow-mode", "both", "--generate-shadow-map",
             "--analysis-resolution", "5", "--margin-meters", "900", "--num-workers", "4",
             "--no-download-vegetation"],
            cwd=cls.home, env=environnement, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=300)
        cls.journal = (cls.resultat.stdout + cls.resultat.stderr)[-3000:]
        if "missing critical Python modules" in cls.journal:
            raise unittest.SkipTest("dépendances critiques absentes de ce Python")

    def test_le_programme_va_au_bout(self):
        # Code négatif ou 3 : arrêt brutal, tel un noyau Numba parallèle appelé
        # par deux workers à la fois sans OpenMP (Mac).
        self.assertEqual(self.resultat.returncode, 0, self.journal)
        sorties = sorted(p.suffix for p in (self.home / "GPX_Ombres").iterdir())
        self.assertEqual(sorties, [".kml", ".kmz", ".mbtiles", ".png", ".tif"], self.journal)

    def test_les_ombres_sont_ou_le_calcul_les_attend(self):
        self.assertEqual(self.resultat.returncode, 0, self.journal)
        from pyproj import Transformer
        with rasterio.open(next((self.home / "GPX_Ombres").glob("*.tif"))) as carte:
            codes = carte.read(1)
            lignes, colonnes = np.indices(codes.shape)
            xs, ys = carte.transform * (colonnes.ravel() + 0.5, lignes.ravel() + 0.5)
        self.assertGreater(codes.size, 2 * 256 * 256, "la carte doit avoir plusieurs blocs")
        _, lats = Transformer.from_crs(2154, 4326, always_xy=True).transform(xs, ys)
        au_nord = (np.asarray(lats).reshape(codes.shape) - LAT_MUR) * M_PAR_DEGRE

        def part(code, debut, fin):
            bande = codes[(au_nord > debut) & (au_nord < fin)]
            self.assertGreater(bande.size, 1000)
            return np.mean(bande == code)
        soleil, relief, vegetation = 0, 1, 2
        self.assertGreater(part(soleil, -450, -200), 0.99, "au sud du mur, plein soleil")
        self.assertGreater(part(relief, 40, OMBRE_MUR - 50), 0.99, "au pied nord du mur, l'ombre")
        self.assertGreater(part(soleil, OMBRE_MUR + 50, FORET[0] - 50), 0.99, "au-delà, le soleil")
        self.assertGreater(part(vegetation, FORET[0] + 50, FORET[1] - 50), 0.99, "dans la forêt")


class MoteurDeLaCarte(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        try:
            with mock.patch.object(sys, "argv", ["gpxsolar.py"]):
                import gpxsolar
        except SystemExit:
            raise unittest.SkipTest("dépendances critiques absentes de ce Python") from None
        cls.moteur = gpxsolar

    def setUp(self):
        temporaire = tempfile.TemporaryDirectory(prefix="gpxsolar-moteur-")
        self.addCleanup(temporaire.cleanup)
        self.dossier = Path(temporaire.name)

    def carte(self, calcul_du_bloc):
        """Une carte de 80 blocs et deux workers, au calcul de bloc remplacé."""
        donnees = [{"point": types.SimpleNamespace(
            latitude=44.5, longitude=5.5 + i * 0.02,
            time=datetime(2026, 12, 21, 12, i, tzinfo=timezone.utc))} for i in range(2)]
        altitudes = types.SimpleNamespace(log=lambda *a: None, coverage_report=lambda: (0, 0))
        with mock.patch.object(self.moteur, "process_block", calcul_du_bloc):
            self.moteur.compute_shadow_geotiff(
                donnees, altitudes, "relief", 5.0, str(self.dossier / "carte.tif"),
                num_workers=2, margin_meters=5000)

    def test_un_bloc_en_echec_arrete_la_carte(self):
        calcules = []

        def bloc(args):
            i, j, largeur, hauteur = args[:4]
            calcules.append((i, j))
            if len(calcules) == 3:
                raise RuntimeError("dalle illisible")
            time.sleep(0.01)
            return i, j, np.zeros((hauteur, largeur), dtype=np.uint8)
        with self.assertRaisesRegex(RuntimeError, "dalle illisible"):
            self.carte(bloc)
        self.assertLess(len(calcules), 20, "les autres blocs ont été calculés pour rien")
        self.assertEqual(list(self.dossier.iterdir()), [], "la carte partielle est restée")

    def test_un_arret_demande_ne_laisse_rien(self):
        self.addCleanup(self.moteur.CANCEL_EVENT.clear)

        def bloc(args):
            i, j, largeur, hauteur = args[:4]
            self.moteur.CANCEL_EVENT.set()
            return i, j, np.zeros((hauteur, largeur), dtype=np.uint8)
        with self.assertRaises(self.moteur.CalculationCancelled):
            self.carte(bloc)
        self.assertEqual(list(self.dossier.iterdir()), [])

    def test_vegetation_lue_par_plusieurs_threads(self):
        n = 3600
        codes = np.random.default_rng(1).choice(
            np.array([10, 20, 30, 40, 50, 60, 80], dtype=np.uint8), (n // 4, n // 4))
        codes = np.kron(codes, np.ones((4, 4), dtype=np.uint8))
        with rasterio.open(self.dossier / "ESA_WorldCover_10m_2021_v200_N42E003_Map.tif", "w",
                           driver="GTiff", width=n, height=n, count=1, dtype="uint8",
                           crs="EPSG:4326", transform=from_origin(3.0, 45.0, 3 / n, 3 / n),
                           compress="deflate", tiled=True) as dalle:
            dalle.write(codes, 1)
        vegetation = self.moteur.VegetationManager(str(self.dossier), auto_download=False)
        self.addCleanup(lambda: [d["dataset"].close() for d in vegetation.datasets.values()])
        lignes, colonnes = np.divmod(np.arange(0, n * n, 211), n)
        lots = [slice(k, None, 48) for k in range(48)]

        def lire(lot):
            return vegetation.get_vegetation_heights_vec(
                45.0 - (lignes[lot] + 0.5) * 3 / n, 3.0 + (colonnes[lot] + 0.5) * 3 / n)
        with concurrent.futures.ThreadPoolExecutor(8) as executeur:
            lues = list(executeur.map(lire, lots))
        for lot, hauteurs in zip(lots, lues):
            attendues = self.moteur.wc_to_height(codes[lignes[lot], colonnes[lot]])
            self.assertTrue(np.array_equal(hauteurs, attendues))


if __name__ == "__main__":
    unittest.main()
