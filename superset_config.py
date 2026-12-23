# Lokale Demo mit SQLite, ausschließlich auf localhost betreiben.
PREVENT_UNSAFE_DB_CONNECTIONS = False
WTF_CSRF_ENABLED = True

# Deutsche Zahlen und die Farben der Webseite, immer im hellen Modus
D3_FORMAT = {"decimal": ",", "thousands": ".", "grouping": [3], "currency": ["", " €"]}
THEME_DEFAULT = {
    "algorithm": "default",
    "token": {
        "brandAppName": "Superset",
        "colorPrimary": "#2D52E4",
        "colorLink": "#2D52E4",
        "borderRadius": 8,
        "fontFamily": "Inter, system-ui, -apple-system, 'Segoe UI', sans-serif",
    },
}
# None genügt nicht: Dann greift das dunkle Standardthema von Superset.
THEME_DARK = THEME_DEFAULT
