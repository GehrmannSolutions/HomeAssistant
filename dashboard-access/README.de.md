# Dashboard-Zuordnung (dashboard_access)

[English](README.md) · **Deutsch**

Eine kleine Custom Integration für Home Assistant: **pro Benutzer festlegen, welche Dashboards und Seiten er
sieht.** Ein Auto-Browser sieht nur sein Unterwegs-Dashboard, ein Familienmitglied nur die Dashboards, die es
interessieren, ein neues Konto bekommt später einfach seine eigenen.

> **Ehrliche Grenze:** Die Integration **ordnet**, sie ist **keine Zugriffskontrolle für Entitäten**. Jeder Benutzer
> kann weiterhin alle Entitäten lesen und schalten, wie ohne diese Integration (über die Suche, den Mehr-Info-Dialog,
> die API oder eine App). Sie entscheidet nur, welche Dashboards und Seiten angeboten werden und ob deren Inhalt
> ausgeliefert wird.

## Was sie kann

| Funktion | Was passiert | Beispiel |
|---|---|---|
| Dashboards pro Benutzer | Nicht zugeordnete Dashboards fehlen in der Seitenleiste und in den Dashboard-Listen, die das Frontend vom Server holt | Das Auto-Konto sieht nur „Unterwegs“ |
| Direkte Adresse | Eine Adresse wie `/hobby/start` zu einem nicht zugeordneten Dashboard zeigt die Startseite des Benutzers | Das Auto-Konto ruft `/hobby` auf und landet auf „Unterwegs“ |
| Inhalt auf dem Server gesperrt | `lovelace/config` liefert für ein nicht zugeordnetes Dashboard `unauthorized` (Home Assistant selbst liefert den Inhalt jedes Dashboards an jeden Benutzer, auch bei „Nur für Admins“) | Eine Abfrage per Websocket bekommt den Aufbau nicht |
| Eingebaute Seiten | Verlauf, Aktivität (Logbuch), Karte, Energie, Kalender, To-do, Medien usw. lassen sich genauso zuordnen | Ein Kind sieht „Verlauf“ nicht in der Seitenleiste |
| Startseite pro Benutzer | Beim Speichern wird die gewählte Startseite in das Profil des Benutzers geschrieben; ohne Wahl das erste sichtbare Dashboard, falls die bisherige Startseite versteckt ist | `/` öffnet beim Auto-Konto sofort „Unterwegs“ |
| Admins und Besitzer | sehen immer alles, sie werden nicht einmal angeboten | – |
| Aus-Schalter | „Aktiv“ aus = Home Assistant wie ohne Integration, die Zuordnungen bleiben gespeichert | Zum Testen kurz ausschalten |
| Entfernen | Integration löschen = die Original-Befehle von Home Assistant sind sofort wieder aktiv, ohne Neustart | – |
| Live | Gespeicherte Änderungen gelten sofort; offene Browser bekommen das Signal, die Seitenleiste neu zu laden | – |

### Standard für neue Benutzer: alles sehen

Benutzer ohne Zuordnung sehen **alles, wie in Home Assistant**. Gründe: Die Installation ändert nichts, bis du
jemanden zuordnest; da es ums Ordnen und nicht um Schutz geht, schadet ein vergessenes neues Konto nicht; und ein
neues Konto steht nicht vor einem leeren Home Assistant. Wer es anders will, stellt „Benutzer ohne Zuordnung“ auf
**„Nur diese Dashboards“** und wählt z. B. nur das Familien-Dashboard.

Zugeordnete Benutzer sehen **nur, was angehakt ist**: Ein neu angelegtes Dashboard erscheint bei ihnen erst, wenn du es
ihnen zuordnest.

## So sieht es aus

Bilder von einer Test-Instanz mit Testbenutzern, kein echter Haushalt.

**Übersicht in den Optionen** (Einstellungen → Geräte & Dienste → Dashboard-Zuordnung → Konfigurieren): wer was
sieht, der Aus-Schalter und die Regel für Benutzer ohne Zuordnung. Unten wählst du einen Benutzer oder „Speichern“.

![Optionen: Übersicht](docs/images/options-overview.png)

**Ein Benutzer:** Dashboards und Seiten anhaken, darunter die Startseite.

![Optionen: Dashboards eines Benutzers](docs/images/options-user.png)

**Was die Benutzer danach sehen:** das Auto-Konto nur sein Dashboard, das Familienkonto zwei Dashboards und den Verlauf.

![Auto-Konto](docs/images/user-car.png)

![Familienkonto](docs/images/user-family.png)

## Installation

1. Den Ordner `custom_components/dashboard_access` nach `<config>/custom_components/dashboard_access` kopieren.
2. Home Assistant neu starten.
3. Einstellungen → Geräte & Dienste → Integration hinzufügen → „Dashboard Access“ → Bestätigen. Danach ändert sich noch
   nichts.
4. Bei der Integration auf **Konfigurieren**: Benutzer wählen, Dashboards anhaken, Startseite wählen, **OK**, zurück in
   der Übersicht **Speichern** wählen und **OK**.

Getestet mit Home Assistant 2026.12.0 (Test-Instanz) und den automatischen Tests gegen 2026.10.4. Es gibt keinen
HACS-Eintrag (das Repository enthält mehrere Projekte).

## Grenzen

- **Entitäten bleiben offen:** Zustände lesen, Dienste aufrufen, Verlauf/Logbuch/Energie-Daten per Websocket, Kamera-
  bilder: alles wie ohne die Integration. Eine versteckte Seite (z. B. „Verlauf“) ist nur aus dem Menü und von der
  Adresse weg, ihre Daten nicht.
- **Ansichten innerhalb eines Dashboards** filtert sie nicht; dafür gibt es in Home Assistant die Sichtbarkeit pro
  Benutzer an der Ansicht.
- **Seiten „Nur für Admins“** werden nicht angeboten: Nicht-Admins sehen sie ohnehin nicht.
- **Startseite:** Sie wird nur beim Speichern der Optionen in das Profil geschrieben (und beim Start, wenn die
  bisherige Startseite versteckt ist). Der Benutzer kann danach selbst ein anderes seiner Dashboards wählen. Beim
  Entfernen bleibt seine Startseite stehen, das ist eine normale Home-Assistant-Einstellung.
- **Abhängig von Home Assistant:** Die Integration ersetzt drei Websocket-Befehle (`get_panels`, `lovelace/config`,
  `lovelace/dashboards/list`) durch Versionen, die das Original aufrufen und das Ergebnis filtern, und schreibt die
  Startseite über den Profil-Speicher des Frontends. Ändert Home Assistant diese Stellen, kann sie brechen: nach jedem
  Update kurz prüfen. Fehlt ein Befehl, schreibt sie eine Warnung ins Log und filtert diesen Teil nicht.
- **Keine Benutzer-Daten nach außen:** Die Zuordnung liegt in den Optionen des Config Entry
  (`.storage/core.config_entries`), nichts verlässt Home Assistant.

## Was technisch passiert

| Befehl | Ohne Integration | Mit Integration (Nicht-Admin, zugeordnet) |
|---|---|---|
| `get_panels` | alle Seiten außer „Nur für Admins“ | nur die zugeordneten, dazu `profile`, `notfound`, `_my_redirect`, `app` |
| `lovelace/config` | Inhalt jedes Dashboards | `unauthorized` für nicht zugeordnete |
| `lovelace/dashboards/list` | Liste aller Dashboards | nur die zugeordneten |
| Frontend-Profil `core.default_panel` | eigene Wahl | beim Speichern die gewählte Startseite |

## Tests

```bash
python3.14 -m venv .venv
.venv/bin/pip install pytest-homeassistant-custom-component==0.13.375 home-assistant-frontend==20260930.5
.venv/bin/python -m pytest -q
```

12 Tests: Filter für zugeordnete und nicht zugeordnete Benutzer, Admins ungefiltert, Entitäten unverändert, „Nur diese
Dashboards“, Aus-Schalter, Entfernen stellt die Original-Befehle wieder her, Änderungen gelten live, Startseite, Config
Flow und Options Flow mit Fehlermeldungen.

## Lizenz

MIT, siehe [LICENSE](../LICENSE).
