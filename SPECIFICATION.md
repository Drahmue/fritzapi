# fritzapi - Spezifikation für Claude Code

## Projekt-Übersicht

**Projektname:** fritzapi  
**Zweck:** Verwaltung der AVM FRITZ!Box 7580 Geräteliste via TR-064 API — auslesen, filtern, exportieren und inaktive Einträge löschen.  
**Hauptfunktionen:**
- Alle Netzwerkgeräte (aktiv + inaktiv) aus der Fritzbox auslesen
- Gefilterte, sortierte Tabellenansicht (DHCP-Reservation, inaktiv, außerhalb Pool)
- CSV-Export mit Zeitstempel
- Interaktives Löschen inaktiver Geräte mit Bestätigungsschritt

**Zielumgebung:**
- Betriebssystem: Windows 11
- Python-Version: 3.12.10
- Deployment: Desktop (manueller Start, kein Scheduler)

---

## Voraussetzungen

### System
- Windows 11, Python 3.12.10 im PATH
- Fritzbox 7580 im lokalen Netzwerk, IP 192.168.178.1
- TR-064-Zugriff in der Fritzbox aktiviert (Heimnetz → Netzwerk → Heimnetzfreigaben)

### Externe Dependencies
- **fritzconnection**: TR-064 Client-Library für Python (neueste Version)
- **tabulate**: Tabellenformatierung für Bildschirmausgabe

### Benutzer-Setup erforderlich
- [ ] Fritzbox-Passwort in `config/fritzbox_geraete.ini` eintragen
- [ ] TR-064 in der Fritzbox aktivieren (Einstellungen → Heimnetz → Netzwerk → Häkchen bei "Zugriff für Anwendungen zulassen")
- [ ] `.venv` aktivieren und `pip install -r requirements.txt` ausführen

---

## WICHTIG: Anweisungen für Claude Code

### ⚠️ Diese Instruktionen VOR Code-Generierung lesen!

### Phase 1: Analyse (ZWINGEND vor Implementierung)

**Externe Libraries analysieren:**
```markdown
1. [ ] Analysiere fritzconnection
   - FritzHosts-Klasse und get_hosts_info() verstehen
   - Welche Felder liefert get_hosts_info() pro Host zurück?
   - Wie wird DHCP-Reservation erkannt? (LANHostConfigManagement:1 oder X_AVM-DE_HostFilter?)
   - Wie wird "letzter Kontakt" abgefragt? (nicht immer verfügbar)
   - Wie werden Hosts gelöscht? (X_AVM-DE_GetHostListPath, WANIPConnection oder FritzConnection direkt?)
   - Dokumentiere welche API-Methode für welchen Zweck verwendet wird und warum

2. [ ] Analysiere tabulate
   - Geeignetes Format für Tabellenausgabe wählen (empfohlen: "simple" oder "github")
   - Spaltenausrichtung (IP linksbündig, Zahlen rechtsbündig)

3. [ ] Dokumentiere Analyse-Ergebnisse:
   - In SPECIFICATION.md Sektion "Bibliotheken-Entscheidungen": Dependency-Matrix ausfüllen
   - In Code-Kommentaren: welche fritzconnection-Methode warum verwendet
```

**Warum wichtig:** fritzconnection hat viele Klassen (FritzHosts, FritzConnection, FritzWLAN etc.) — falsche Klasse führt zu fehlenden Feldern oder nicht verfügbaren Methoden.

---

### Phase 2: Design-Entscheidungen dokumentieren

**Bei jeder wichtigen Entscheidung:**
1. **Library-Auswahl:** Eintrag in Dependency-Matrix
2. **API-Methode:** Begründung im Code-Kommentar (warum diese Methode, nicht Alternative)
3. **Nicht verfügbare Felder:** In `screen_and_log()` als Hinweis ausgeben, Feld mit `"unbekannt"` befüllen

---

### Phase 3: Implementierungs-Strategie

#### **Iterativer Ansatz (EMPFOHLEN):**
```
1. Setup & Konfiguration (load_config, setup_logging, screen_and_log)
   ↓
2. Verbindung herstellen (connect_to_fritzbox)
   ↓
3. Geräteliste auslesen (get_all_hosts)
   ↓ testen mit echtem Fritzbox-Zugriff
4. Filter-Logik implementieren (filter_hosts)
   ↓
5. Tabellenausgabe (display_hosts mit tabulate)
   ↓
6. CSV-Export (export_to_csv)
   ↓
7. Löschen inaktiver Geräte (delete_inactive_hosts)
   ↓
8. Hauptprogramm-Menü (main)
```

**Nicht:** Alles auf einmal implementieren!

---

#### **Error-Handling zuerst:**
```python
# 1. Happy Path implementieren
def connect_to_fritzbox(ip: str, password: str) -> tuple[FritzConnection, FritzHosts]:
    return FritzConnection(address=ip, password=password), FritzHosts(address=ip, password=password)

# 2. Dann Error-Cases hinzufügen
def connect_to_fritzbox(ip: str, password: str) -> tuple[FritzConnection, FritzHosts]:
    try:
        fc = FritzConnection(address=ip, password=password)
        fh = FritzHosts(address=ip, password=password)
        return fc, fh
    except FritzConnectionException as e:
        logger.critical(f"Verbindungsfehler: {e}")
        sys.exit(1)
    except FritzAuthorizationError as e:
        logger.critical(f"Authentifizierungsfehler — Passwort prüfen: {e}")
        sys.exit(1)
```

---

#### **Logging-Strategie:**

Das Projekt verwendet eine eigene `screen_and_log()`-Funktion, die **gleichzeitig** auf Bildschirm ausgibt und in die Log-Datei schreibt. **Keine `print()`-Aufrufe** im restlichen Code — ausnahmslos `screen_and_log()` oder `logger.*` verwenden.

```python
def screen_and_log(message: str) -> None:
    """Gibt Nachricht auf Bildschirm aus und schreibt sie in das Log."""
    print(message)
    logger.info(message)
```

**Log-Levels:**
```python
logger.debug("Technische Details für Debugging")
logger.info("Wichtiger Checkpoint erreicht")
logger.warning("Potentielles Problem, aber fortsetzbar")
logger.error("Fehler aufgetreten, aber behandelt")
logger.critical("Kritischer Fehler, Abbruch nötig")
```

---

#### **Code-Qualität Standards:**

**Zwingend für jede Funktion:**
- [ ] Type Hints für alle Parameter und Returns
- [ ] Vollständiger Docstring (Args, Returns, Raises)
- [ ] Error-Handling für wahrscheinliche Fehler
- [ ] Logging an wichtigen Checkpoints

---

### Phase 4: Testing & Validierung

**Test-First Mindset:**
```
Vor Implementierung überlegen:
- Kann die Funktion ohne echte Fritzbox getestet werden? (Mocking)
- Was sind Erfolgs-Kriterien?
- Was passiert wenn Fritzbox nicht erreichbar?
```

**Während Implementierung:**
- Nach Schritt 3 (get_all_hosts): manuell mit echter Fritzbox testen
- Tabellenausgabe visuell prüfen (Spaltenbreiten, Sortierung)
- CSV-Datei in Editor öffnen und prüfen (UTF-8, Semikolon, Umlaute)

---

### Phase 5: Dokumentations-Update (ZWINGEND)

**Bei JEDER Code-Änderung:**

1. **README.md aktualisieren:**
   - Fritzbox TR-064 Aktivierung beschreiben
   - Alle Kommandozeilenoptionen/Menüoptionen dokumentieren
   - Bekannte Limitierungen (fehlende Felder wie "letzter Kontakt")

2. **CHANGELOG.md pflegen:**
   - Alle Änderungen kategorisieren (Added/Changed/Fixed/Removed)
   - Chronologisch (neueste oben)

---

### Phase 6: Abschluss-Validierung

Siehe [✅ Validierungs-Checkliste](#-validierungs-checkliste-für-claude-code) am Ende.

**Nicht als "fertig" melden bevor alle Checkpoints ✅ sind!**

---

## Architektur & Komponenten

### Datenfluss

```
FRITZ!Box 7580 (TR-064 API, IP 192.168.178.1)
        ↓ fritzconnection (FritzHosts)
get_all_hosts() → Liste[HostDict]
        ↓
filter_hosts() → gefilterte Liste[HostDict]
        ↓
    ┌───────────────────────────────────┐
    │  display_hosts()  │  export_to_csv()  │  delete_inactive_hosts()  │
    │  (tabulate)       │  (CSV, UTF-8)     │  (interaktiv + Bestätigung)│
    └───────────────────────────────────┘
        ↓
screen_and_log() → Bildschirm + Log-Datei
```

### Komponenten-Übersicht

```
fritzapi/
├── config/
│   └── fritzbox_geraete.ini.template      # Konfigurationsvorlage (committed)
│   └── fritzbox_geraete.ini               # Echte Konfiguration (in .gitignore)
├── src/
│   └── fritzbox_geraete.py        # Haupt-Skript (alle Funktionen)
├── tests/                         # Optional: Unit-Tests
├── logs/                          # Log-Dateien (automatisch erstellt)
├── data/                          # Export-Verzeichnis für CSV-Dateien
├── .gitignore
├── requirements.txt
├── README.md
└── CHANGELOG.md
```

### Modul-Verantwortlichkeiten

**fritzbox_geraete.py** (src/)
- Zweck: Vollständige Geräteverwaltung in einer Datei
- Hauptfunktionen: Auslesen, Filtern, Anzeigen, Exportieren, Löschen
- Abhängigkeiten: fritzconnection, tabulate, configparser, logging, csv, datetime, sys, os

---

## Bibliotheken-Entscheidungen

### Dependency-Matrix

| Bibliothek | Version | Zweck | Warum diese? | Alternative erwogen | Trade-offs |
|------------|---------|-------|--------------|---------------------|------------|
| **fritzconnection** | latest | TR-064 Client | De-facto Standard für Fritzbox, aktiv gepflegt, FritzHosts-Klasse perfekt geeignet | ❌ requests + SOAP direkt (zu aufwändig, SOAP-Handling manuell) | Abhängig von Library-Entwickler für Fritzbox-API-Änderungen |
| **tabulate** | latest | Tabellenformatierung | Einfach, flexibel, viele Formatoptionen (simple/github/grid) | ❌ Manuelle f-string Formatierung (Spaltenbreiten mühsam, Umlaute problematisch) | Eine zusätzliche Dependency |
| **configparser** | stdlib | INI-Datei lesen | Kein Extra-Install, direkt für INI-Format | ✅ python-dotenv (wäre auch OK) | Nur INI-Format, kein JSON/YAML |
| **logging** | stdlib | Log-Datei | Standard, kein Extra-Install | — | — |
| **csv** | stdlib | CSV-Export | Standard, UTF-8 + Semikolon direkt konfigurierbar | — | — |

### Installation & Requirements

**requirements.txt:**
```txt
fritzconnection          # TR-064 Client für AVM FRITZ!Box
tabulate                 # Tabellenformatierung für Bildschirmausgabe
```

---

## ⚠️ KRITISCHE IMPLEMENTIERUNGS-HINWEISE

> **Phase-1-Analyse abgeschlossen** — fritzconnection 1.15.1 vollständig analysiert.
> Alle Hinweise unten sind verifizierte Fakten aus dem Quellcode, keine Vermutungen.

---

### 1. Objektmodell: Nur FritzHosts benötigt

**Erkenntnis:** `FritzHosts` erstellt intern automatisch eine `FritzConnection`. Kein separates `FritzConnection`-Objekt nötig — über `fh.fc` abrufbar.

```python
# ✅ RICHTIG — Ein Objekt reicht
from fritzconnection.lib.fritzhosts import FritzHosts
fh = FritzHosts(address=ip, password=password)
fc = fh.fc          # FritzConnection intern zugänglich
name = fh.modelname  # z.B. "FRITZ!Box 7580"
```

```python
# ❌ FALSCH — Doppelinstanziierung, doppelter API-Aufruf beim Init
from fritzconnection.core.fritzconnection import FritzConnection
from fritzconnection.lib.fritzhosts import FritzHosts
fc = FritzConnection(address=ip, password=password)
fh = FritzHosts(address=ip, password=password)  # initialisiert nochmal alles!
```

---

### 2. `get_hosts_info()` — Exakte Felder (verifiziert)

`get_hosts_info()` gibt eine Liste von Dicts zurück. Die **exakten** Keys (verifiziert in fritzhosts.py:107-131):

| Key | Typ | Quelle (TR-064) | Bedeutung |
|-----|-----|-----------------|-----------|
| `'ip'` | str | `NewIPAddress` | IP-Adresse (kann leer sein `''`) |
| `'name'` | str | `NewHostName` | Gerätename |
| `'mac'` | str | `NewMACAddress` | MAC-Adresse |
| `'status'` | bool | `NewActive` | Aktiv im Netzwerk |
| `'interface_type'` | str | `NewInterfaceType` | z.B. `'Ethernet'`, `'802.11'` |
| `'address_source'` | str | `NewAddressSource` | `'DHCP'` oder `'Static'` |
| `'lease_time_remaining'` | int | `NewLeaseTimeRemaining` | Sekunden bis DHCP-Lease-Ablauf |

**Kein weiteres Feld.** Kein `last_seen`, kein `dhcp_reservation`-Boolean.

---

### 3. DHCP-Reservation: `address_source == 'Static'` (verifiziert)

**Es gibt kein separates DHCP-Reservation-Boolean-Feld.** Stattdessen:

```python
# ✅ RICHTIG — address_source auswerten
host['address_source'] == 'Static'   # → hat DHCP-Reservation (feste IP-Zuweisung)
host['address_source'] == 'DHCP'     # → dynamisch zugewiesene Adresse
```

In der Normalisierungsfunktion `get_all_hosts()`:
```python
'dhcp_reservation': host['address_source'] == 'Static'
```

---

### 4. Letzter Kontakt: NICHT verfügbar via `get_hosts_info()`

**`lease_time_remaining` ist NICHT der Zeitstempel des letzten Kontakts.**
Es sind Sekunden bis zum DHCP-Lease-Ablauf — für inaktive Geräte oft `0`.

**Alternativer Ansatz via `get_hosts_attributes()`:**
Die Methode `fh.get_hosts_attributes()` ruft `X_AVM-DE_GetHostListPath` auf und parst
ein XML-Dokument von einem Lua-Endpoint. Dieses XML kann weitere Felder enthalten
(z.B. `X_AVM-DE_LastActivity`). Da die Felder modell- und firmwareabhängig sind,
muss `Host.__getattr__` dynamisch abgefangen werden.

```python
# ✅ RICHTIG — get_hosts_attributes() für erweiterte Felder
attrs_list = fh.get_hosts_attributes()  # Liste von Dicts mit allen XML-Feldern
# attrs_list[0] könnte enthalten: Index, Active, IPAddress, MACAddress,
# X_AVM-DE_Port, X_AVM-DE_Speed, X_AVM-DE_Guest, X_AVM-DE_VPN,
# X_AVM-DE_Disallow, X_AVM-DE_UpdateAvailable ...
# und MÖGLICHERWEISE: X_AVM-DE_LastActivity (firmwareabhängig!)
```

**Empfehlung:** `get_hosts_attributes()` als sekundäre Quelle verwenden und per MAC-Adresse mit `get_hosts_info()` zusammenführen. Falls `X_AVM-DE_LastActivity` fehlt → Feld `"unbekannt"` und einmalig Hinweis loggen.

---

### 5. ⚠️ LÖSCHEN INAKTIVER GERÄTE: Nicht via TR-064 möglich

**Kritische Einschränkung:** Das TR-064-Protokoll und `fritzconnection` 1.15.1 bieten **keine** Methode zum Löschen von Hosts aus der Fritzbox-Geräteliste.

- Kein `delete_host()` in `FritzHosts`
- Kein Delete-Action im `Hosts1` Service des TR-064-Standards
- `X_AVM-DE_GetHostListPath` ist **read-only** (nur Lesen, kein Schreiben)
- `FritzHosts` bietet: Umbenennen, WakeOnLAN, Update — aber kein Löschen

**Gewählte Lösung (Option B — entschieden):**
Inaktive Geräte auflisten, CSV exportieren, Nutzer zur manuellen Löschung
in der Fritzbox-Oberfläche anleiten.

```
→ http://<ip>/ → Heimnetz → Netzwerk → Alle Geräte
```

Funktion heißt `show_inactive_hosts()` — rein lesend, keine Änderungen an der Fritzbox.

---

### 6. Exceptions — Relevante Typen (verifiziert)

```python
from fritzconnection.core.exceptions import (
    FritzConnectionException,   # Basis-Exception
    FritzAuthorizationError,    # Falsches Passwort / kein Zugriff
    FritzActionError,           # Unbekannte Action aufgerufen
    FritzServiceError,          # Unbekannter Service
    FritzArrayIndexError,       # Index außerhalb der Hostliste (= Ende der Liste)
)
```

`FritzArrayIndexError` erbt von `IndexError` — kann mit `except IndexError` gefangen werden (bereits intern in `get_hosts_info()` so verwendet).

---

### 7. UTF-8 durchgängig

**Problem:** Windows-Konsole und Dateioperationen verwenden nicht automatisch UTF-8.

**NICHT so:**
```python
# ❌ FALSCH — Standard-Encoding unter Windows ist cp1252
with open('output.csv', 'w') as f:
    writer = csv.writer(f)
```

**SONDERN so:**
```python
# ✅ RICHTIG — UTF-8 explizit angeben, BOM für Excel-Kompatibilität
with open(csv_path, 'w', encoding='utf-8-sig', newline='') as f:
    writer = csv.writer(f, delimiter=';')
```

**Warum utf-8-sig:** BOM-Präfix damit Excel die CSV-Datei direkt korrekt öffnet (Umlaute in Gerätenamen).

---

### 6. IP-Adress-Sortierung: Numerisch, nicht alphabetisch

**Problem:** Alphabetische Sortierung von IP-Adressen liefert falsches Ergebnis.

**NICHT so:**
```python
# ❌ FALSCH — alphabetisch: 192.168.178.100 kommt vor 192.168.178.9
hosts.sort(key=lambda h: h['ip'])
```

**SONDERN so:**
```python
# ✅ RICHTIG — numerisch nach Oktetten
from ipaddress import ip_address
hosts.sort(key=lambda h: ip_address(h['ip']) if h['ip'] else ip_address('0.0.0.0'))
```

---

## Funktions-Spezifikationen

### 1. load_config(config_path: str) -> ConfigParser

**Zweck:** INI-Datei laden, Pflichtfelder validieren, ConfigParser zurückgeben.

**Workflow:**
1. ConfigParser initialisieren, INI-Datei lesen
2. Pflichtfelder prüfen: `[fritzbox] ip`, `[fritzbox] password`, `[output] log_file`, `[output] csv_file`
3. Bei fehlendem Pflichtfeld: Fehlermeldung ausgeben, `sys.exit(1)`

**Code-Beispiel:**
```python
def load_config(config_path: str) -> ConfigParser:
    """
    Lädt und validiert die INI-Konfigurationsdatei.
    
    Args:
        config_path (str): Absoluter oder relativer Pfad zur INI-Datei.
        
    Returns:
        ConfigParser: Geladene Konfiguration.
        
    Raises:
        SystemExit: Wenn Datei nicht gefunden oder Pflichtfeld fehlt.
    """
    config = ConfigParser()
    if not config.read(config_path, encoding='utf-8'):
        print(f"FEHLER: Konfigurationsdatei nicht gefunden: {config_path}")
        sys.exit(1)
    
    required = [('fritzbox', 'ip'), ('fritzbox', 'password'),
                ('output', 'log_file'), ('output', 'csv_file')]
    for section, key in required:
        if not config.has_option(section, key) or not config.get(section, key).strip():
            print(f"FEHLER: Pflichtfeld fehlt in INI: [{section}] {key}")
            sys.exit(1)
    
    return config
```

---

### 2. setup_logging(log_file: str) -> logging.Logger

**Zweck:** Logger mit FileHandler (UTF-8) und optionalem StreamHandler einrichten.

**Hinweis:** `screen_and_log()` übernimmt die Bildschirmausgabe — StreamHandler im Logger ist optional, da `screen_and_log()` selbst `print()` aufruft.

---

### 3. screen_and_log(message: str) -> None

**Zweck:** Zentrale Ausgabefunktion — gibt auf Bildschirm aus und schreibt in Log.

**Wichtig:** Kein `print()` außerhalb dieser Funktion im Code!

```python
def screen_and_log(message: str) -> None:
    """Gibt Nachricht auf Bildschirm aus und schreibt sie ins Log."""
    print(message)
    logger.info(message)
```

---

### 4. connect_to_fritzbox(ip: str, password: str) -> FritzHosts

**Zweck:** FritzHosts-Instanz erstellen — beinhaltet intern FritzConnection (via `fh.fc`).

**Signatur geändert:** Gibt nur `FritzHosts` zurück, nicht Tuple — `fh.fc` für FritzConnection.

**Error-Handling:**
- Verbindungsfehler (Fritzbox nicht erreichbar): `except FritzConnectionException` → `logger.critical()` + `sys.exit(1)`
- Authentifizierungsfehler (falsches Passwort): `except FritzAuthorizationError` → `logger.critical()` + `sys.exit(1)`

```python
def connect_to_fritzbox(ip: str, password: str) -> FritzHosts:
    try:
        fh = FritzHosts(address=ip, password=password)
        screen_and_log(f"Verbunden mit: {ip} ({fh.modelname})")
        return fh
    except FritzAuthorizationError as e:
        logger.critical(f"Authentifizierungsfehler — Passwort prüfen: {e}")
        sys.exit(1)
    except FritzConnectionException as e:
        logger.critical(f"Verbindungsfehler — Fritzbox unter {ip} nicht erreichbar: {e}")
        sys.exit(1)
```

---

### 5. get_all_hosts(fh: FritzHosts) -> list[dict]

**Zweck:** Alle Hosts auslesen und in einheitliches, normalisiertes Format überführen.

**Strategie:** `get_hosts_info()` als Primärquelle, `get_hosts_attributes()` als optionale Sekundärquelle für erweiterte Felder. Zusammenführung per MAC-Adresse.

**Rückgabe pro Host (Dict-Keys — verifiziert):**
```python
{
    'name': str,              # Gerätename (NewHostName)
    'mac': str,               # MAC-Adresse (NewMACAddress, Großbuchstaben)
    'ip': str,                # IP-Adresse (NewIPAddress, '' wenn leer)
    'active': bool,           # Aktiv im Netzwerk (NewActive)
    'interface_type': str,    # 'Ethernet', '802.11', etc. (NewInterfaceType)
    'address_source': str,    # 'Static' oder 'DHCP' (NewAddressSource)
    'dhcp_reservation': bool, # True wenn address_source == 'Static'
    'lease_time_remaining': int,  # Sekunden bis Lease-Ablauf (NewLeaseTimeRemaining)
    'last_seen': str,         # 'unbekannt' (nicht via TR-064 verfügbar)
}
```

**Hinweis:** `last_seen` ist technisch nicht über `get_hosts_info()` verfügbar. Falls `get_hosts_attributes()` das Feld `X_AVM-DE_LastActivity` liefert (firmwareabhängig), wird es dort befüllt — sonst `'unbekannt'`. Einmalig Hinweis loggen: `logger.warning("last_seen nicht verfügbar")`.

---

### 6. filter_hosts(hosts: list[dict], dhcp_only: bool = False, inactive_only: bool = False, outside_pool_only: bool = False, pool_limit: int = 200) -> list[dict]

**Zweck:** Hosts nach gesetzten Filtern reduzieren. Filter kombinierbar (AND-Logik).

**Filter-Logik:**
- `dhcp_only`: nur Hosts mit `dhcp_reservation == True`
- `inactive_only`: nur Hosts mit `active == False`
- `outside_pool_only`: nur Hosts mit letztem Oktet > `pool_limit` (z.B. > 200 → IP endet auf .201+)

---

### 7. display_hosts(hosts: list[dict], sort_by: str = 'ip') -> None

**Zweck:** Gefilterte Hosts als formatierte Tabelle mit tabulate ausgeben.

**Sortier-Optionen:** `'ip'` (numerisch), `'name'` (alphabetisch), `'active'` (aktiv zuerst)

**Ausgabe-Beispiel:**
```
Nr  Name                    MAC                IP               Aktiv  Reservation
1   HauServer               10:7C:61:4A:29:82  192.168.178.40   JA     JA
2   raspberrypiha           2C:CF:67:B9:60:5B  192.168.178.134  JA     JA
```

**Kopfzeile (vor Tabelle):**
```
Fritzbox Geräteverwaltung – 14.04.2026 15:30
Verbunden mit: 192.168.178.1 (FRITZ!Box 7580, FRITZ!OS 07.30)
Geräte gesamt: 127 | Aktiv: 89 | Inaktiv: 38 | Mit Reservation: 95
```

---

### 8. export_to_csv(hosts: list[dict], csv_path: str) -> None

**Zweck:** Hostliste als CSV exportieren (UTF-8-BOM, Semikolon-getrennt, Zeitstempel im Dateinamen).

**Dateiname:** `fritzbox_geraete_YYYYMMDD_HHMMSS.csv` (Zeitstempel wird an Basis-Name angehängt)

**Encoding:** `utf-8-sig` (BOM für Excel-Kompatibilität)

---

### 9. show_inactive_hosts(inactive_hosts: list[dict], fh: FritzHosts, csv_base_path: str) -> None

**Zweck:** Inaktive Geräte tabellarisch anzeigen, CSV exportieren und Nutzer zur manuellen Löschung in der Fritzbox-UI anleiten.

**Hintergrund:** Das Löschen von Hosts ist via TR-064/fritzconnection nicht möglich (kein Delete-Action im Hosts1-Service). Option B ist die gewählte Strategie.

**Workflow:**
1. Inaktive Hosts als Tabelle ausgeben (tabulate, gleiche Spalten wie display_hosts)
2. Anzahl ausgeben: "X inaktive Geräte gefunden"
3. CSV der inaktiven Geräte exportieren (Dateiname mit Zeitstempel)
4. Hinweis ausgeben:
   ```
   Diese Geräte können manuell in der Fritzbox-Oberfläche gelöscht werden:
   → http://192.168.178.1/ → Heimnetz → Netzwerk → Alle Geräte
   Die Liste wurde exportiert nach: data/fritzbox_geraete_YYYYMMDD_HHMMSS.csv
   ```

**Sicherheitsmechanismus:** Rein lesend — keine Änderungen an der Fritzbox.

---

### 10. main() -> None

**Zweck:** Programmablauf steuern — nur Funktionsaufrufe, keine Logik.

**Ablauf:**
1. `load_config()` → config
2. `setup_logging()` → logger
3. Kopfzeile ausgeben (Datum, Uhrzeit)
4. `connect_to_fritzbox()` → fc, fh
5. `get_all_hosts()` → alle Hosts
6. Menü anzeigen (Filter/Sortierung/Export/Löschen)
7. Entsprechende Funktion aufrufen

---

## INI-Datei Struktur

**Template: `config/fritzbox_geraete.ini.template`**
```ini
# fritzapi - Konfigurationsvorlage
# ================================================
# ANLEITUNG:
# 1. Kopiere diese Datei nach: config/fritzbox_geraete.ini
# 2. Passe die Werte an deine Umgebung an
# 3. fritzbox_geraete.ini ist in .gitignore (nicht committen!)
# ================================================

[fritzbox]
ip = 192.168.178.1              # IP-Adresse der Fritzbox
password = DEIN_PASSWORT        # Fritzbox-Passwort (Anmeldung Benutzeroberfläche)

[output]
log_file = logs/fritzbox_geraete.log   # Pfad zur Log-Datei
csv_file = data/fritzbox_geraete.csv   # Basis-Pfad für CSV-Export (Zeitstempel wird angehängt)

[filter]
dhcp_pool_limit = 200           # Hosts mit IP-Endung > diesem Wert gelten als "außerhalb DHCP-Pool"
```

---

## Test-Szenarien & Erwartete Ausgaben

### Szenario 1: Erstmaliger Lauf ohne INI

**Voraussetzungen:** `config/fritzbox_geraete.ini` nicht vorhanden

**Erwartete Ausgabe:**
```
FEHLER: Konfigurationsdatei nicht gefunden: config/fritzbox_geraete.ini
```

**Erfolg wenn:** Programm beendet sich mit Exit-Code 1, kein Stacktrace sichtbar.

---

### Szenario 2: Falsches Passwort

**Voraussetzungen:** INI vorhanden, `password` falsch gesetzt

**Erwartete Ausgabe:**
```
KRITISCH: Authentifizierungsfehler — Fritzbox-Passwort prüfen.
```

**Erfolg wenn:** Exit-Code 1, keine unbehandelte Exception.

---

### Szenario 3: Normaler Lauf, alle Geräte anzeigen

**Voraussetzungen:** INI korrekt, Fritzbox erreichbar

**Erwartete Ausgabe:**
```
Fritzbox Geräteverwaltung – 14.04.2026 15:30
Verbunden mit: 192.168.178.1 (FRITZ!Box 7580, FRITZ!OS 07.30)
Geräte gesamt: 127 | Aktiv: 89 | Inaktiv: 38 | Mit Reservation: 95

Nr  Name  MAC  IP  Aktiv  Reservation
...
```

**Erfolg wenn:** Alle Hosts angezeigt, Sortierung nach IP numerisch korrekt.

---

### Szenario 4: Filter — Nur DHCP-Reservation

**Erfolg wenn:** Nur Hosts mit `dhcp_reservation == True` in Tabelle, Gesamtzahl korrekt in Kopfzeile.

---

### Szenario 5: CSV-Export

**Erfolg wenn:** CSV-Datei in `data/` mit Zeitstempel im Namen, Semikolon-getrennt, Umlaute korrekt dargestellt beim Öffnen in Excel.

---

### Szenario 6: Inaktive Geräte anzeigen und CSV exportieren

**Ablauf:** Menüoption "Inaktive Geräte anzeigen" wählen

**Erfolg wenn:** Tabelle der inaktiven Geräte erscheint, CSV wird in `data/` angelegt, Hinweis mit Fritzbox-URL wird ausgegeben.

---

### Szenario 7: Fritzbox nicht erreichbar

**Voraussetzungen:** Falsche IP in INI oder Fritzbox ausgeschaltet

**Erwartete Ausgabe:**
```
KRITISCH: Verbindungsfehler — Fritzbox unter 192.168.178.1 nicht erreichbar.
```

---

## Häufige Fehler & Lösungen

### Error: "Connection refused" / Timeout beim Verbinden

**Ursache:** TR-064 in der Fritzbox nicht aktiviert oder falsche IP.

**Lösung:**
1. Fritzbox-Oberfläche öffnen → Heimnetz → Netzwerk → Einstellungen
2. Häkchen bei "Zugriff für Anwendungen zulassen" setzen
3. IP in `config/fritzbox_geraete.ini` prüfen

---

### Error: "AttributeError: 'FritzHosts' has no attribute..."

**Ursache:** Falsche fritzconnection-Klasse oder veraltete Version.

**Lösung:**
```bash
pip install --upgrade fritzconnection
```
Dann verfügbare Methoden prüfen: `dir(FritzHosts(...))`.

---

### Error: Umlaute in CSV falsch dargestellt (Excel)

**Ursache:** Encoding `utf-8` statt `utf-8-sig` (kein BOM).

**Lösung:** `encoding='utf-8-sig'` in `open()` verwenden.

---

## ✅ Validierungs-Checkliste für Claude Code

#### **Code-Qualität**
- [ ] Alle Funktionen haben Type Hints
- [ ] Alle Funktionen haben vollständige Docstrings (Args/Returns/Raises/Example)
- [ ] UTF-8 durchgängig (utf-8-sig für CSV, utf-8 für Log)
- [ ] Kein `print()` außerhalb von `screen_and_log()`
- [ ] Keine TODO/FIXME im finalen Code

#### **Funktionalität**
- [ ] Alle 10 Funktionen aus Spezifikation implementiert
- [ ] Alle 7 Test-Szenarien erfolgreich durchlaufen
- [ ] Error-Handling für Verbindungs-, Auth- und API-Fehler
- [ ] IP-Sortierung numerisch (nicht alphabetisch)
- [ ] CSV: Semikolon-getrennt, utf-8-sig, Zeitstempel im Dateinamen

#### **fritzconnection API (Phase-1-Ergebnisse)**
- [ ] FritzHosts als einziges Objekt verwendet (`fh.fc` für FritzConnection)
- [ ] DHCP-Reservation korrekt via `address_source == 'Static'` erkannt
- [ ] `last_seen` korrekt als `'unbekannt'` gesetzt (nicht via TR-064 verfügbar)
- [ ] Lösch-Limitation dokumentiert — Option B (Anleitung + CSV) implementiert, kein TR-064-Delete
- [ ] Exception-Handling: `FritzAuthorizationError` und `FritzConnectionException` gefangen

#### **Konfiguration**
- [ ] Alle Parameter aus INI (ip, password, log_file, csv_file, dhcp_pool_limit)
- [ ] `config/fritzbox_geraete.ini.template` erstellt mit Kommentaren
- [ ] `fritzbox_geraete.ini` in `.gitignore` (aber nicht `fritzbox_geraete.ini.template`)

#### **Dokumentation**
- [ ] README.md: TR-064-Aktivierung, Installation, Verwendung, Limitierungen
- [ ] CHANGELOG.md: Initiale Version eingetragen
- [ ] Dependency-Matrix ausgefüllt

#### **Sicherheit**
- [ ] Passwort wird nicht geloggt (weder in Log-Datei noch auf Bildschirm)
- [ ] Keine Credentials im Code oder committed in Git

---

## Anhang

### Nützliche Links
- [fritzconnection Dokumentation](https://fritzconnection.readthedocs.io/)
- [fritzconnection GitHub](https://github.com/kbr/fritzconnection)
- [AVM TR-064 Protokoll-Übersicht](https://avm.de/service/schnittstellen/)
- [tabulate Dokumentation](https://pypi.org/project/tabulate/)

### Glossar
- **TR-064**: UPnP-basiertes Fernkonfigurationsprotokoll von AVM für FRITZ!Box
- **DHCP-Reservation**: Feste IP-Zuweisung für ein Gerät anhand der MAC-Adresse
- **DHCP-Pool**: Bereich der dynamisch vergebenen IP-Adressen (hier: .1–.200)

---

## Versions-Historie dieser Spezifikation

- **v1.0.0** - 2026-04-14: Initiale Spezifikation erstellt

---

**Spezifikation erstellt:** 2026-04-14  
**Zuletzt aktualisiert:** 2026-04-14  
**Version:** 1.0.0
