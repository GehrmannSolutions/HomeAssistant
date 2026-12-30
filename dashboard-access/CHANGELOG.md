# Changelog

Dashboard Access (`dashboard_access`). Entries in German, like the other changelogs of this repository.

## 0.1.1 – 2026-12-30

- **Anzeige:** Die Übersicht in den Optionen zeigt eingebaute Seiten mit ihrem übersetzten Namen („Kalender“,
  „Medien“) statt des internen Schlüssels (`calendar`, `media_browser`). Keine Änderung an der Zuordnung.

## 0.1.0 – 2026-12-30

- **Neu:** Pro Benutzer festlegen, welche Dashboards und Seiten (auch Verlauf, Aktivität, Karte, Energie …) er sieht.
  Admins und Besitzer sehen immer alles, Entitätsrechte bleiben unverändert.
- Serverseitig: `get_panels` und `lovelace/dashboards/list` gefiltert, `lovelace/config` für nicht zugeordnete
  Dashboards `unauthorized`. Die Original-Befehle werden beim Entfernen sofort wiederhergestellt.
- Startseite pro Benutzer (Frontend-Profil `core.default_panel`), beim Speichern der Optionen geschrieben.
- Benutzer ohne Zuordnung: Standard „alles sehen“, wahlweise „nur diese Dashboards“. Aus-Schalter.
- Config Flow + Options Flow (Übersicht, ein Benutzer nach dem anderen), Texte deutsch und englisch.
- 12 pytest-Tests (pytest-homeassistant-custom-component, HA 2026.10.4), Ende-zu-Ende geprüft auf einer
  Test-Instanz mit HA 2026.12.0 (zwei Nicht-Admins, ein Admin: Seitenleiste, direkte Adresse, `lovelace/config`,
  Startseite, Aus-Schalter, Neustart, Entfernen).
