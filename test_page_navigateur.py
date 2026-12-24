# -*- coding: utf-8 -*-
"""La page de gpxsolar dans un vrai navigateur.

test_serve_web.py vérifie le serveur et le texte de la page, sans jamais
exécuter son JavaScript. Ici, gpxsolar est lancé depuis les sources comme par
un utilisateur (sans navigateur ni icône, dossier d'état jetable, sans
amorçage), et Playwright (bibliothèque de Microsoft qui pilote un vrai
Chromium) charge sa page : aucune erreur JavaScript ni réponse en échec,
bascule FR / EN, panneau Réglages commun (version, case de démarrage
automatique), aide, historique, parcours des fichiers par le serveur, et
suivi d'un calcul par une page rechargée.

Sans Playwright, le test est sauté ; la CI l'installe (job « navigateur »).

    python -m pip install playwright
    python -m playwright install chromium
    python test_page_navigateur.py
"""
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from nico579_commons import serveweb

try:
    from playwright.sync_api import Error as ErreurPlaywright, expect, sync_playwright
except ImportError:
    sync_playwright = None

RACINE = Path(__file__).resolve().parent
VERSION = re.search(r'^VERSION\s*=\s*"([^"]+)"', (RACINE / "gpxsolar.py").read_text(encoding="utf-8"),
                    re.MULTILINE).group(1)


def port_libre():
    with socket.socket() as sonde:
        sonde.bind(("127.0.0.1", 0))
        return sonde.getsockname()[1]


@unittest.skipIf(sync_playwright is None, "Playwright absent")
class PageGpxsolar(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dossier = tempfile.TemporaryDirectory()
        cls.journal = open(Path(cls.dossier.name) / "serveur.log", "wb")
        depart = port_libre()
        # Un réseau qui accepte les connexions sans jamais répondre : un calcul
        # qui télécharge une dalle reste en cours aussi longtemps qu'il le faut.
        cls.reseau = socket.create_server(("127.0.0.1", 0))
        proxy = "http://127.0.0.1:%d" % cls.reseau.getsockname()[1]
        environnement = dict(os.environ, GPXSOLAR_HOME=cls.dossier.name, GPXSOLAR_BOOTSTRAP="none",
                             HTTPS_PROXY=proxy, HTTP_PROXY=proxy, NO_PROXY="127.0.0.1,localhost")
        cls.trace = Path(cls.dossier.name) / "trace.gpx"
        cls.trace.write_text('<gpx version="1.1" creator="test" '
                             'xmlns="http://www.topografix.com/GPX/1/1"><trk><trkseg>'
                             '<trkpt lat="44.5" lon="5.5"/><trkpt lat="44.501" lon="5.5"/>'
                             "</trkseg></trk></gpx>", encoding="utf-8")
        cls.processus = subprocess.Popen(
            [sys.executable, str(RACINE / "gpxsolar.py"), "--serve-gui", "--port", str(depart),
             "--no-browser", "--no-tray"],
            cwd=cls.dossier.name, env=environnement, stdout=cls.journal, stderr=subprocess.STDOUT)
        cls.adresse = None
        limite = time.monotonic() + 120
        while cls.adresse is None and time.monotonic() < limite:
            if cls.processus.poll() is not None:
                break
            for port in range(depart, depart + 10):
                if serveweb.instance_existante("gpxsolar", "127.0.0.1", port, timeout=.3):
                    cls.adresse = f"http://127.0.0.1:{port}/"
                    break
            time.sleep(.2)
        if cls.adresse is None:
            cls.arreter()
            raise AssertionError("gpxsolar n'a pas démarré : "
                                 + (Path(cls.dossier.name) / "serveur.log").read_text(errors="replace")[-2000:])
        cls.playwright = sync_playwright().start()
        try:
            cls.navigateur = cls.playwright.chromium.launch(headless=True)
        except ErreurPlaywright as erreur:
            cls.playwright.stop()
            cls.arreter()
            raise unittest.SkipTest(f"Chromium absent : {erreur}")

    @classmethod
    def arreter(cls):
        # Sans icône, gpxsolar ne s'arrête que par Ctrl+C : le test le termine.
        if cls.processus.poll() is None:
            cls.processus.terminate()
            try:
                cls.processus.wait(15)
            except subprocess.TimeoutExpired:
                cls.processus.kill()
                cls.processus.wait()
        cls.reseau.close()
        cls.journal.close()
        cls.dossier.cleanup()

    @classmethod
    def tearDownClass(cls):
        cls.navigateur.close()
        cls.playwright.stop()
        cls.arreter()

    def setUp(self):
        # Les réglages du test précédent, enregistrés à chaque lancement.
        for reglages in Path(self.dossier.name).rglob("gpx_analyzer_config.json"):
            reglages.unlink()
        self.contexte = self.navigateur.new_context(locale="fr-FR", viewport={"width": 1280, "height": 800})
        self.page = self.contexte.new_page()
        self.erreurs = []
        self.page.on("pageerror", lambda erreur: self.erreurs.append(str(erreur)))
        self.page.on("console", lambda message: self.erreurs.append(message.text)
                     if message.type == "error" else None)
        self.page.on("response", lambda r: self.erreurs.append(f"HTTP {r.status} {r.url}")
                     if r.status >= 400 else None)
        self.page.goto(self.adresse)
        self.attendre_prete()

    def attendre_prete(self):
        # Les sources d'altitude arrivent avec les réglages (/api/init), qui
        # effaceraient ce qu'un test aurait déjà saisi.
        expect(self.page.locator("label[for=dem-copernicus]")).to_be_visible()

    def tearDown(self):
        # Une réponse encore retenue par un test en échec ne compte pas au suivant.
        self.page.unroute_all(behavior="ignoreErrors")
        self.contexte.close()
        self.assertEqual(self.erreurs, [])

    def test_la_page_se_charge_et_change_de_langue(self):
        expect(self.page.locator("#btn-run")).to_have_text("▶ Lancer le calcul")
        self.page.get_by_role("button", name="EN", exact=True).click()
        expect(self.page.locator("html")).to_have_attribute("lang", "en")
        expect(self.page.locator("#btn-run")).to_have_text("▶ Run")
        expect(self.page.locator("#nico579-reglages-bouton")).to_have_text("⚙ Settings…")
        self.page.get_by_role("button", name="FR", exact=True).click()
        expect(self.page.locator("#btn-run")).to_have_text("▶ Lancer le calcul")
        expect(self.page.locator("#nico579-maj")).to_be_hidden()

    def test_le_panneau_reglages_commun(self):
        self.page.locator("#nico579-reglages-bouton").click()
        panneau = self.page.get_by_role("dialog", name="Réglages")
        expect(panneau).to_contain_text(f"Version {VERSION}")
        # La case « Démarrer automatiquement avec le système » : affichée, jamais
        # cochée ici, puisqu'elle écrit dans le système.
        expect(panneau.get_by_role("checkbox")).to_be_visible()
        self.page.keyboard.press("Escape")
        expect(panneau).to_be_hidden()

    def test_aide_et_historique(self):
        # L'aide est le README de la version installée, dans la langue de la
        # page, ouvert dans un nouvel onglet : pas de fenêtre d'aide à part.
        aide = self.page.locator("#aide")
        expect(aide).to_have_attribute("target", "_blank")
        expect(aide).to_have_attribute(
            "href", re.compile(rf"/nico579/gpxsolar/blob/v{re.escape(VERSION)}/README(\.fr)?\.md$"))
        self.page.locator("#btn-hist").click()
        expect(self.page.locator("#panneau-hist")).to_be_visible()
        self.page.locator("#btn-hist").click()
        expect(self.page.locator("#panneau-hist")).to_be_hidden()

    def test_la_largeur_de_trace_part_avec_les_reglages(self):
        largeur = self.page.get_by_label("Largeur de la trace (px)")
        expect(largeur).to_have_value("8")
        largeur.fill("12")
        self.assertEqual(self.page.evaluate("getConfig().line_width"), "12")
        # Le réglage vaut aussi pour l'analyse de pente.
        self.page.locator("label[for=an-pente]").click()
        expect(largeur).to_be_visible()

    def test_le_serveur_parcourt_les_dossiers(self):
        self.page.locator("#f-gpx + button").click()
        parcours = self.page.locator("#browse-modal")
        expect(parcours).to_be_visible()
        expect(self.page.locator("#browse-path")).not_to_be_empty()
        expect(self.page.locator("#browse-list > *").first).to_be_visible()
        parcours.get_by_role("button", name="Fermer").click()
        expect(parcours).to_be_hidden()

    def test_le_parcours_remonte_jusqu_aux_lecteurs(self):
        # Les réponses d'un serveur Windows, quel que soit le système du test.
        dossiers = {
            "": {"path": "C:\\", "parent": "lecteurs:", "dirs": ["Users"], "files": []},
            "lecteurs:": {"path": "", "parent": None, "dirs": ["C:\\", "D:\\"], "files": []},
            "D:\\": {"path": "D:\\", "parent": "lecteurs:", "dirs": ["cle-usb"], "files": []}}
        dossiers["C:\\"] = dossiers[""]
        self.page.route("**/api/browse-dir?*", lambda route: route.fulfill(
            json=dossiers[parse_qs(urlparse(route.request.url).query).get("path", [""])[0]]))
        self.page.locator("#f-gpx + button").click()
        self.page.locator("#browse-up").click()
        expect(self.page.locator("#browse-path")).to_have_text("Lecteurs")
        expect(self.page.locator("#browse-up")).to_be_disabled()
        self.page.locator("#browse-list > *", has_text="D:").click()
        expect(self.page.locator("#browse-path")).to_have_text("D:\\")
        expect(self.page.locator("#browse-list")).to_contain_text("cle-usb")

    # ── Suivi d'un calcul ────────────────────────────────────────────────

    def lancer(self):
        self.page.locator("#f-gpx").fill(str(self.trace))
        self.page.locator("#f-date").fill("2026-06-21")
        self.page.locator("label[for=dem-copernicus]").click()
        self.page.locator("#btn-run").click()

    def attendre_en_cours(self):
        expect(self.page.locator("#btn-stop")).to_be_enabled()
        expect(self.page.locator("#btn-run")).to_be_disabled()
        expect(self.page.locator("#f-gpx")).to_be_disabled()
        expect(self.page.locator("#log-content")).to_contain_text("$ ")

    def arreter_le_calcul(self):
        self.page.locator("#btn-stop").click()
        expect(self.page.locator("#log-status")).to_have_text("⚠ Arrêté", timeout=20_000)
        expect(self.page.locator("#btn-run")).to_be_enabled()

    def test_une_page_rechargee_reprend_le_calcul(self):
        self.lancer()
        self.attendre_en_cours()
        lignes = self.page.locator("#log-content span")
        expect(lignes.filter(has_text="Loading TimezoneFinder")).to_have_count(1, timeout=30_000)
        self.page.reload()
        self.attendre_en_cours()
        expect(lignes.filter(has_text="Loading TimezoneFinder")).to_have_count(1)
        # Un second onglet voit la même chose, sans rien prendre au premier.
        second = self.contexte.new_page()
        second.goto(self.adresse)
        expect(second.locator("#btn-stop")).to_be_enabled()
        expect(second.locator("#log-content")).to_contain_text("Loading TimezoneFinder")
        self.arreter_le_calcul()
        expect(second.locator("#log-status")).to_have_text("⚠ Arrêté")
        # Un onglet endormi pendant qu'un autre arrête ce calcul et en fait un
        # second en entier : il ne doit pas rester sur « En cours ».
        second.evaluate("clearTimeout(_polling); _precedent = null; afficherEnCours()")
        self.page.locator("#btn-run").click()
        self.attendre_en_cours()
        self.arreter_le_calcul()
        second.evaluate("boucleDeSondage()")
        expect(second.locator("#log-status")).to_have_text("⚠ Arrêté")
        second.close()

    def repondre_en_retard(self, route):
        reponse = route.fetch()
        self.page.wait_for_timeout(400)
        route.fulfill(response=reponse)

    def test_un_arret_confirme_apres_coup_reste_un_arret(self):
        # Tuer les processus prend du temps : le journal annonce parfois la fin
        # avant que le serveur ait répondu à « Arrêter ».
        self.lancer()
        self.attendre_en_cours()
        self.page.route("**/api/stop", self.repondre_en_retard)
        with self.page.expect_response("**/api/stop"):
            self.arreter_le_calcul()
        self.page.wait_for_timeout(100)
        expect(self.page.locator("#log-status")).to_have_text("⚠ Arrêté", timeout=1)

    def test_une_relance_n_est_pas_prise_pour_la_fin_du_calcul_precedent(self):
        self.lancer()
        self.attendre_en_cours()
        self.arreter_le_calcul()

        def lent(route):
            self.page.wait_for_timeout(1000)   # quatre sondages du journal
            route.continue_()
        self.page.route("**/api/launch", lent)
        for rechargee in (False, True):
            with self.subTest(rechargee=rechargee):
                if rechargee:   # et n'ayant encore rien reçu du journal
                    self.page.route("**/api/poll-log?*", self.repondre_en_retard, times=1)
                    self.page.reload()
                    self.attendre_prete()
                self.page.locator("#btn-run").click()
                self.page.wait_for_timeout(700)
                expect(self.page.locator("#btn-run")).to_be_disabled(timeout=1)
                expect(self.page.locator("#btn-stop")).to_be_disabled(timeout=1)
                self.page.wait_for_timeout(1000)
                self.attendre_en_cours()
                self.arreter_le_calcul()

    def test_un_nombre_a_corriger_est_montre_sur_place(self):
        marge = self.page.locator("#f-margin-meters")
        for saisie, message in (("", "Nombre attendu"), ("-5", "Au moins 0."), ("2.5", "Nombre entier")):
            marge.fill(saisie)
            self.lancer()
            expect(self.page.locator("#btn-run")).to_be_enabled()
            self.assertIn(message, marge.evaluate("champ => champ.validationMessage"))
        # 250 n'est pas un multiple du pas des flèches (100), et convient.
        marge.fill("250")
        self.assertEqual(self.page.evaluate("[nombresCorrects(), getConfig().margin_meters]"), [True, "250"])
        # En mode pente la marge est masquée : elle ne doit plus rien bloquer.
        marge.fill("")
        self.page.locator("label[for=an-pente]").click()
        expect(marge).to_be_hidden()
        self.assertEqual(self.page.evaluate("[nombresCorrects(), 'margin_meters' in JSON.parse(JSON.stringify(getConfig()))]"),
                         [True, False])

    def test_un_refus_de_la_ligne_de_commande_est_explique(self):
        messages = []
        self.page.on("dialog", lambda boite: (messages.append(boite.message), boite.dismiss()))
        self.page.evaluate("""gpx => api.launch({gpx_file: gpx, date: '21/06/2026', time: '08:00',
                                                margin_meters: 'abc'})""", str(self.trace))
        expect(self.page.locator("#log-status")).to_have_text("✗ Erreur (code 2)", timeout=20_000)
        self.page.wait_for_timeout(300)
        self.assertEqual(len(messages), 1)
        self.assertIn("argument --margin-meters", messages[0])


if __name__ == "__main__":
    unittest.main()
