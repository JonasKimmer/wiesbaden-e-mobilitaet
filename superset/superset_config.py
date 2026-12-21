"""Superset-Konfiguration für das E-Mobilitäts-Dashboard (lokaler Betrieb)."""

import os

SECRET_KEY = os.environ["SUPERSET_SECRET_KEY"]
SQLALCHEMY_DATABASE_URI = os.environ["SUPERSET_METADATA_URI"]

# Deutsche Oberfläche und Zahlenformate (1.234,5)
BABEL_DEFAULT_LOCALE = "de"
LANGUAGES = {"de": {"flag": "de", "name": "Deutsch"}, "en": {"flag": "us", "name": "English"}}
D3_FORMAT = {"decimal": ",", "thousands": ".", "grouping": [3], "currency": ["", " €"]}

# Karten ohne Mapbox-Schlüssel: OpenStreetMap-Kacheln (in der Standard-CSP bereits erlaubt)
DECKGL_BASE_MAP = [
    ["tile://https://tile.openstreetmap.org/{z}/{x}/{y}.png", "OpenStreetMap"],
]

FEATURE_FLAGS = {
    "DASHBOARD_CROSS_FILTERS": True,   # Klick auf Ortsbezirk filtert andere Diagramme
    "DASHBOARD_NATIVE_FILTERS": True,
}

# Lokaler Betrieb ohne HTTPS
TALISMAN_ENABLED = True
SESSION_COOKIE_SECURE = False

# --------------------------------------------------------------------------- #
# Gestaltung (Superset-6-Theming)
# Farben aus einer geprüften Palette (Farbfehlsichtigkeit + Kontrast validiert):
# kategorial blau/orange/aqua, sequenziell eine Blau-Rampe, Status grün/gelb/rot.
# --------------------------------------------------------------------------- #
FONT_STACK = 'system-ui, -apple-system, "Segoe UI", Roboto, sans-serif'
THEME_DEFAULT = {
    "algorithm": "default",
    "token": {
        "colorPrimary": "#2370cd",
        "colorLink": "#2370cd",
        "colorSuccess": "#0aac23",
        "colorWarning": "#fbb315",
        "colorError": "#dc3c3d",
        "colorText": "#191919",
        "colorTextSecondary": "#666666",
        "colorBgLayout": "#f4f5f7",
        "colorBorder": "#e7e7e7",
        "colorBorderSecondary": "#efefef",
        "fontFamily": FONT_STACK,
        "fontFamilyCode": "ui-monospace, SFMono-Regular, Menlo, monospace",
        "borderRadius": 6,
        "fontSize": 14,
        "brandAppName": "E-Mobilität Wiesbaden",
    },
}
# Ein ruhiges helles Theme für alle (Präsentation, Druck). THEME_DARK = None reicht in 6.0
# nicht, weil das System-Dunkelthema aus der Datenbank greift -> Dunkel = Hell.
THEME_DARK = THEME_DEFAULT

EXTRA_CATEGORICAL_COLOR_SCHEMES = [
    {
        "id": "emob",
        "label": "E-Mobilität Wiesbaden",
        "isDefault": True,
        # feste Reihenfolge – Farbe folgt der Entität, nie dem Rang
        "colors": ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac", "#008a17", "#6a4ce2", "#ec4647"],
    }
]
EXTRA_SEQUENTIAL_COLOR_SCHEMES = [
    {
        "id": "emob_status",
        "label": "E-Mobilität Versorgung (gut · angespannt · Nachholbedarf)",
        "isDiverging": False,
        "colors": ["#0aac23", "#fbb315", "#dc3c3d"],
    },
    {
        "id": "emob_blau",
        "label": "E-Mobilität Blau (sequenziell)",
        "isDiverging": False,
        "isDefault": True,
        "colors": ["#cce3fd", "#84b9f3", "#519ced", "#2370cd", "#1757ac", "#0e3d7e"],
    }
]

# Eigene HTML-Bausteine (Handlebars-Diagramme): Klassen, Inline-Breiten und <style> erlauben
HTML_SANITIZATION_SCHEMA_EXTENSIONS = {
    "attributes": {"*": ["className", "style"]},
    "tagNames": ["style", "section", "figure", "figcaption"],
}

# Handlebars-Diagramme kompilieren ihre Vorlagen zur Laufzeit -> 'unsafe-eval' nötig.
# Bewusste Abwägung für den lokalen Prototyp; vor einem Produktivbetrieb prüfen (siehe README).
import copy  # noqa: E402

from superset.config import TALISMAN_CONFIG as _TALISMAN_DEFAULT  # noqa: E402

TALISMAN_CONFIG = copy.deepcopy(_TALISMAN_DEFAULT)
TALISMAN_CONFIG["content_security_policy"]["script-src"] = ["'self'", "'strict-dynamic'", "'unsafe-eval'"]
