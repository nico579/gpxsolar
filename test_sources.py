# -*- coding: utf-8 -*-
"""Sources d'altitude : lecture des dalles, pannes, préchargement, pente, CSV.

Aucun accès au réseau : les dalles sont écrites par le test, les serveurs
remplacés. Que les vrais serveurs répondent, c'est l'affaire de
smoke_gpxsolar.py.

Exécution : python test_sources.py
"""
import contextlib
import csv
import io
import os
import re
import sys
import tempfile
import types
import unittest
import zipfile
from pathlib import Path
from unittest import mock

import numpy as np
import rasterio
import requests
from rasterio.transform import from_origin

# Avant tout import de gpxsolar : ni venv créé, ni dossier de l'utilisateur.
os.environ["GPXSOLAR_BOOTSTRAP"] = "none"
if not os.environ.get("GPXSOLAR_HOME"):
    os.environ["GPXSOLAR_HOME"] = tempfile.mkdtemp(prefix="gpxsolar-tests-")

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
with mock.patch.object(sys, "argv", ["gpxsolar.py"]):
    import gpxsolar

COPERNICUS = "Copernicus_DSM_COG_10_N44_00_E005_00_DEM.tif"
LAT, LON = 44.5, 5.5


def muet(*_):
    pass


def dalle_srtm(cote, trous=()):
    """Un plan incliné, exact en interpolation : ligne + 2 x colonne."""
    lignes, colonnes = np.indices((cote, cote), dtype=np.int64)
    altitudes = (lignes + 2 * colonnes).astype(">i2")
    for ligne, colonne in trous:
        altitudes[ligne, colonne] = -32768
    return altitudes.tobytes()


def dalle_copernicus(chemin, pente=0.0):
    """Une dalle de 1° à 500 m, qui monte de `pente` mètres par pixel (~220 m) vers l'est."""
    n = 360
    altitudes = np.broadcast_to(500.0 + pente * np.arange(n), (n, n)).astype(np.float32)
    with rasterio.open(chemin, "w", driver="GTiff", width=n, height=n, count=1, dtype="float32",
                       crs="EPSG:4326", transform=from_origin(5.0, 45.0, 1 / n, 1 / n)) as dalle:
        dalle.write(altitudes, 1)


class Isole(unittest.TestCase):

    def setUp(self):
        temporaire = tempfile.TemporaryDirectory(prefix="gpxsolar-sources-")
        self.addCleanup(temporaire.cleanup)
        self.dossier = Path(temporaire.name)
        self.addCleanup(os.chdir, os.getcwd())
        os.chdir(self.dossier)
        attente = mock.patch.object(gpxsolar.time, "sleep")
        self.sleep = attente.start()
        self.addCleanup(attente.stop)

    def gestionnaire(self, source, **options):
        return gpxsolar.HGTDataManager(str(self.dossier / "HGT"), None, source,
                                       log_func=muet, **options)


class Srtm(Isole):

    def poser(self, contenu, nom="N44E005.hgt"):
        (self.dossier / "HGT").mkdir(exist_ok=True)
        (self.dossier / "HGT" / nom).write_bytes(contenu)

    def test_lit_entre_les_noeuds(self):
        self.poser(dalle_srtm(1201))
        # Ligne 600,25 et colonne 300,75, comptées depuis le nord-ouest.
        lats, lons = np.array([45 - 600.25 / 1200]), np.array([5 + 300.75 / 1200])
        lu = self.gestionnaire("srtm1").get_ground_elevations_vec(lats, lons)
        self.assertAlmostEqual(lu[0], 600.25 + 2 * 300.75, places=6)
        # « nearest » : le nœud le plus proche, pas toujours celui du nord-ouest.
        lu = self.gestionnaire("srtm1", interpolation="nearest").get_ground_elevations_vec(lats, lons)
        self.assertEqual(lu[0], 600 + 2 * 301)

    def test_la_maille_est_celle_de_la_dalle(self):
        for cote, maille in ((1201, 90), (3601, 30)):
            self.poser(np.zeros(cote * cote, dtype=">i2").tobytes())
            mgr = self.gestionnaire("srtm1")
            mgr.get_ground_elevations_vec(np.array([LAT]), np.array([LON]))
            self.assertEqual(mgr.resolution, maille)

    def test_un_trou_est_compte_sans_donnee(self):
        self.poser(dalle_srtm(1201, trous=[(600, 600)]))
        mgr = self.gestionnaire("srtm1")
        lu = mgr.get_ground_elevations_vec(np.array([LAT, LAT]), np.array([LON, 5.25]))
        self.assertEqual(list(lu), [0.0, 600 + 2 * 300])
        self.assertEqual(mgr.coverage_report(), (1, 2))

    def test_la_dalle_telechargee_va_dans_hgt_dir(self):
        archive = io.BytesIO()
        with zipfile.ZipFile(archive, "w") as z:
            z.writestr("N44E005.hgt", dalle_srtm(1201))
        reponse = types.SimpleNamespace(status_code=200, content=archive.getvalue())
        with mock.patch("srtm.data.mod_requests.get", return_value=reponse) as get:
            for _ in range(2):   # le second calcul la relit sur disque
                self.gestionnaire("srtm1").get_ground_elevations_vec(np.array([LAT]), np.array([LON]))
        self.assertEqual(get.call_count, 1)
        self.assertEqual(os.listdir(self.dossier / "HGT"), ["N44E005.hgt"])

    def test_une_panne_n_est_pas_redemandee_a_chaque_bloc(self):
        with mock.patch("srtm.data.mod_requests.get", side_effect=requests.ConnectionError) as get:
            mgr = self.gestionnaire("srtm1")
            for _ in range(5):
                mgr.get_ground_elevations_vec(np.array([LAT]), np.array([LON]))
        self.assertEqual(get.call_count, 1)
        self.assertEqual(mgr.coverage_report(), (5, 5))


class Pannes(Isole):

    def test_copernicus_une_dalle_en_mer_n_est_demandee_qu_une_fois(self):
        absente = types.SimpleNamespace(status_code=404)
        with mock.patch.object(gpxsolar.requests, "get", return_value=absente) as get:
            mgr = self.gestionnaire("copernicus")
            for _ in range(5):
                mgr.get_ground_elevations_vec(np.array([LAT]), np.array([LON]))
        self.assertEqual(get.call_count, 1)
        self.assertEqual(mgr.coverage_report(), (5, 5))

    def test_copernicus_retente_apres_une_coupure(self):
        dalle_copernicus(self.dossier / "servie.tif")
        contenu = (self.dossier / "servie.tif").read_bytes()
        servie = types.SimpleNamespace(status_code=200, headers={}, raise_for_status=muet,
                                       iter_content=lambda chunk_size: [contenu])
        with mock.patch.object(gpxsolar.requests, "get",
                               side_effect=[requests.ConnectionError("coupure"), servie]) as get:
            lu = self.gestionnaire("copernicus").get_ground_elevations_vec(
                np.array([LAT]), np.array([LON]))
        self.assertEqual((get.call_count, lu[0]), (2, 500.0))
        self.assertEqual(os.listdir(self.dossier / "HGT"), [COPERNICUS])

    def test_wms_trois_essais_pour_tout_le_calcul(self):
        mgr = gpxsolar.LidarManager(muet, cache_dir=str(self.dossier / "cache"))
        with mock.patch.object(mgr.session, "get", side_effect=requests.Timeout) as get:
            for _ in range(5):
                mgr.get_values_vec("mnt", np.array([LAT]), np.array([LON]))
        self.assertEqual(get.call_count, mgr.MAX_RETRIES)
        self.assertEqual(mgr.used_tiles, set(), "une dalle absente n'a pas servi")


class Ign(Isole):

    def test_chaque_source_a_sa_couche_et_ses_dalles(self):
        demandes, fichiers = [], set()
        for source in ("ign_rgealti_5m", "ign_bdalti_25m"):
            mnt = self.gestionnaire(source).wms_dem
            with mock.patch.object(mnt.session, "get", side_effect=requests.Timeout) as get:
                mnt.get_values_vec("mnt", np.array([LAT]), np.array([LON]))
            params = get.call_args.kwargs["params"]
            ouest, _, est, _ = map(int, params["BBOX"].split(","))
            demandes.append((params["LAYERS"], (est - ouest) / params["WIDTH"]))
            fichiers.add(mnt._tile_cache_path("mnt", 932, 6254))
        # « HIGHRES » est le RGE ALTI ; sans suffixe, la couche est la BD ALTI.
        self.assertEqual(demandes, [("ELEVATION.ELEVATIONGRIDCOVERAGE.HIGHRES", 5),
                                    ("ELEVATION.ELEVATIONGRIDCOVERAGE", 25)])
        self.assertEqual(len(fichiers), 2)

    @staticmethod
    def servir_un_versant(url, params, timeout):
        """Le WMS, sur un terrain qui monte de 4 % vers l'est et de 2 % vers le nord."""
        x0, y0, x1, y1 = map(float, params["BBOX"].split(","))
        n = params["WIDTH"]
        pas = (x1 - x0) / n
        centres = (np.arange(n) + 0.5) * pas
        altitudes = (0.04 * (x0 + centres - 932000)
                     + 0.02 * (y1 - centres - 6254000)[:, None]).astype(np.float32)
        with rasterio.MemoryFile() as fichier:
            with fichier.open(driver="GTiff", width=n, height=n, count=1, dtype="float32",
                              crs="EPSG:2154", transform=from_origin(x0, y1, pas, pas)) as dalle:
                dalle.write(altitudes, 1)
            return types.SimpleNamespace(content=fichier.read(), raise_for_status=muet)

    def test_ni_escalier_entre_deux_pixels_ni_marche_entre_deux_dalles(self):
        # Tous les 5 m vers l'est et 2,5 m vers le nord, par-dessus un coin de dalle.
        pas = np.arange(-400.0, 400.0, 5.0)
        lons, lats = gpxsolar.TransformerPool.lambert_to_wgs84().transform(
            933000 + pas, 6255000 + pas / 2)
        for source in ("ign_rgealti_5m", "ign_bdalti_25m"):
            with self.subTest(source=source):
                mnt = self.gestionnaire(source).wms_dem
                with mock.patch.object(mnt.session, "get", side_effect=self.servir_un_versant):
                    lu = mnt.get_values_vec("mnt", lats, lons)
                self.assertGreater(len(mnt.used_tiles), 1)
                np.testing.assert_allclose(np.diff(lu), 5 * 0.04 + 2.5 * 0.02, atol=2e-3)


    def test_au_bord_de_la_mer_pas_d_altitude_inventee(self):
        # Ce que renvoie le serveur : 3 m sur la moitié ouest, la mer à l'est,
        # et deux pixels où il a fait la moyenne des deux.
        for source, absent in (("ign_rgealti_5m", -99999.0), ("ign_lidar_hd", -9999.0)):
            def servir(url, params, timeout):
                n, terre = params["WIDTH"], params["WIDTH"] // 2
                x0, _, x1, y1 = map(float, params["BBOX"].split(","))
                ligne = np.full(n, absent + 0.0078125, np.float32)
                ligne[:terre] = 3.0
                ligne[terre:terre + 2] = -20.0, 0.45 * absent
                with rasterio.MemoryFile() as fichier:
                    with fichier.open(driver="GTiff", width=n, height=n, count=1, dtype="float32",
                                      crs="EPSG:2154", nodata=absent,
                                      transform=from_origin(x0, y1, (x1 - x0) / n, (x1 - x0) / n)) as d:
                        d.write(np.broadcast_to(ligne, (n, n)), 1)
                    return types.SimpleNamespace(content=fichier.read(), raise_for_status=muet)

            with self.subTest(source=source):
                mgr = self.gestionnaire(source)
                mnt = mgr.wms_dem or mgr.lidar_manager
                xs = np.arange(932480.0, 932520.0, 0.5)
                lons, lats = gpxsolar.TransformerPool.lambert_to_wgs84().transform(
                    xs, np.full(xs.size, 6254500.0))
                with mock.patch.object(mnt.session, "get", side_effect=servir):
                    lu = mnt.get_values_vec("mnt", lats, lons)
                self.assertEqual(set(lu), {3.0, 0.0})
                self.assertEqual(mgr.coverage_report(), (np.count_nonzero(lu == 0.0), xs.size))


class Programme(Isole):
    """La ligne de commande complète, dans ce processus et sans Numba."""

    def setUp(self):
        super().setUp()
        (self.dossier / "HGT").mkdir()
        self.trace = self.dossier / "trace.gpx"
        points = "".join(f'<trkpt lat="{LAT}" lon="{LON + i * 0.0006:.4f}"/>' for i in range(22))
        self.trace.write_text('<gpx version="1.1" creator="test" '
                              'xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'
                              f"{points}</trkseg></trk></gpx>", encoding="utf-8")

    def lancer(self, *options):
        paris = types.SimpleNamespace(TimezoneFinder=lambda: types.SimpleNamespace(
            timezone_at=lambda **_: "Europe/Paris"))
        journal = io.StringIO()
        with mock.patch.object(sys, "argv", [
                "gpxsolar.py", "--gpx", str(self.trace), "--date", "21/06/2026", "--time", "08:00",
                "--direction", "CW", *options]), \
                mock.patch.dict(sys.modules, timezonefinder=paris), \
                mock.patch.object(gpxsolar, "_try_load_numba"), \
                mock.patch.object(gpxsolar, "_preparer_dossiers"), \
                contextlib.redirect_stderr(journal), self.assertRaises(SystemExit) as sortie:
            gpxsolar.main()
        self.assertEqual(sortie.exception.code, 0, journal.getvalue())
        return journal.getvalue()

    def kml(self, motif="*.kml"):
        fichier, = (self.dossier / "GPX_Ombres").glob(motif)
        return fichier.read_text(encoding="utf-8")

    def lignes_csv(self):
        with open(self.dossier / "analyse_solaire.csv", newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def test_copernicus_par_defaut_et_csv_cumulatif(self):
        dalle_copernicus(self.dossier / "HGT" / COPERNICUS)
        for _ in range(2):
            self.lancer("--no-vegetation-shadow", "--visualize-tiles")
        self.assertIn(f"<name>{COPERNICUS}</name>", self.kml())
        premiere, seconde = self.lignes_csv()   # une seule ligne d'en-tête
        self.assertEqual(premiere, seconde)
        self.assertEqual(premiere["Départ"], "2026-06-21 08:00:00")
        self.assertEqual(premiere["Dist Totale (km)"], "1.0")
        self.assertEqual(premiere["% Ensoleillé"], "100.0")

    def test_deux_modes_d_ombre_font_deux_fichiers(self):
        dalle_copernicus(self.dossier / "HGT" / COPERNICUS)
        for mode in ("relief", "both"):
            self.lancer("--shadow-mode", mode, "--no-download-vegetation")
        noms = [ligne["Fichier"] for ligne in self.lignes_csv()]
        self.assertEqual(noms, [f"trace_2026-06-21_08h00_CopernicusDEM_ombre_soleil_{mode}_CW.kml"
                                for mode in ("relief", "both")])
        self.assertEqual(sorted(os.listdir(self.dossier / "GPX_Ombres")), sorted(noms))

    def test_la_trace_suit_le_relief_entre_ses_points(self):
        dalle_copernicus(self.dossier / "HGT" / COPERNICUS, pente=20.0)
        self.lancer("--no-vegetation-shadow")
        self.lancer("--analysis-type", "pente", "--show-slope-arrows")
        for motif in ("*_ombre_soleil_*.kml", "*_pente_*.kml"):
            lignes = re.findall(r"<LineString.*?</LineString>", self.kml(motif), re.DOTALL)
            self.assertTrue(lignes)
            for ligne in lignes:
                self.assertIn("<tessellate>1</tessellate>", ligne)

    def test_la_pente_n_est_jamais_mesuree_sous_la_maille(self):
        dalle_copernicus(self.dossier / "HGT" / COPERNICUS, pente=20.0)
        journal = self.lancer("--analysis-type", "pente", "--analysis-resolution", "5")
        self.assertIn("Pente mesurée sur 30 m et non 5 m", journal)
        self.assertEqual(self.lignes_csv()[0]["% Ensoleillé"], "")
        journal = self.lancer("--analysis-type", "pente", "--analysis-resolution", "40")
        self.assertNotIn("Pente mesurée", journal)

    def dalles_ign(self, *options):
        """Dalles que le programme demande au WMS, servies plates, et heure du préchargement."""
        demandees, heures = set(), []

        def servir(mgr, couche, tx, ty):
            demandees.add(couche)
            with rasterio.open(mgr._tile_cache_path(couche, tx, ty), "w", driver="GTiff",
                               width=10, height=10, count=1, dtype="float32", crs="EPSG:2154",
                               transform=from_origin(tx * 1000, (ty + 1) * 1000, 100, 100)) as d:
                d.write(np.full((10, 10), 500.0 if couche == "mnt" else 0.0, np.float32), 1)
            return True

        corridor = gpxsolar.compute_lidar_tiles_from_solar_rays_batched

        def noter(**arguments):
            heures.append(arguments["start_time"])
            return corridor(**arguments)

        with mock.patch.object(gpxsolar.LidarManager, "_fetch_tile_to_disk", servir), \
                mock.patch.object(gpxsolar, "compute_lidar_tiles_from_solar_rays_batched", noter):
            self.lancer(*options)
        return demandees, heures

    def test_lidar_precharge_a_l_heure_locale(self):
        demandees, (heure,) = self.dalles_ign("--dem-source", "ign_lidar_hd")
        self.assertEqual(demandees, {"mnt", "mnh"})
        self.assertEqual(heure.isoformat(), "2026-06-21T08:00:00+02:00")

    def test_lidar_relief_seul_ne_telecharge_pas_les_arbres(self):
        demandees, _ = self.dalles_ign("--dem-source", "ign_lidar_hd", "--shadow-mode", "relief")
        self.assertEqual(demandees, {"mnt"})

    def test_lidar_sans_vegetation_ne_telecharge_pas_les_arbres(self):
        demandees, _ = self.dalles_ign("--dem-source", "ign_lidar_hd", "--no-vegetation-shadow")
        self.assertEqual(demandees, {"mnt"})

    def test_les_dalles_du_rge_alti_sont_dessinees(self):
        self.dalles_ign("--dem-source", "ign_rgealti_5m", "--no-vegetation-shadow",
                        "--visualize-tiles")
        self.assertRegex(self.kml(), r"<Placemark[^>]*>\s*<name>ign_rgealti_5m_\d+_\d+</name>")


class Page(unittest.TestCase):

    def test_chaque_source_est_expliquee_dans_les_deux_langues(self):
        js = (ROOT / "gui" / "app.js").read_text(encoding="utf-8")
        for cle in ["hint.dem"] + ["dem." + source for source in gpxsolar.HGTDataManager.SOURCES]:
            self.assertEqual(len(re.findall(f'"{re.escape(cle)}":"[^"]+"', js)), 2, cle)


if __name__ == "__main__":
    unittest.main()
