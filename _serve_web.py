"""Réglages de gpxsolar pour le serveur web local de nico579-commons.

Tout le serveur (provenance des requêtes, routes /api/*, fichiers statiques,
réponses JSON) est dans nico579_commons.serveweb, le même pour les quatre
applications. Ce qui reste ici est propre à gpxsolar : le nom de sa variable
d'environnement de proxy local, et la lecture des paramètres des deux routes
qui en prennent, « browse-dir » et « poll-log ».
"""

from nico579_commons import serveweb


def _arguments_browse_dir(requete: dict) -> tuple:
    chemin = (requete.get("path") or [""])[0]
    genre = (requete.get("kind") or [""])[0]
    extensions = [e for e in (requete.get("exts") or [""])[0].split(",") if e]
    mode = (requete.get("mode") or [""])[0]
    return chemin, genre, extensions, mode


def _arguments_poll_log(requete: dict) -> tuple:
    calcul = (requete.get("calcul") or [""])[0]
    lues = (requete.get("lues") or [""])[0]
    return calcul, int(lues) if lues.isdecimal() else 0


class Handler(serveweb.Handler):
    variable_proxy_local = "GPXSOLAR_TRUSTED_LOOPBACK_PROXY"
    arguments_get = {"browse-dir": _arguments_browse_dir, "poll-log": _arguments_poll_log}
