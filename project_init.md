# project_init — Dokumentation

## Versionen

| Datei | Version | Status |
|-------|---------|--------|
| `project_init.ps1` | 1.0 | veraltet |
| `project_init_v2.0.ps1` | 2.0 | aktuell |
| `project_init.ini` | — | Konfigurationsdatei für v2.0 |

---

## Zweck

Automatisiert die vollständige Initialisierung eines neuen Python-Automatisierungsprojekts:
GitHub-Repository erstellen, lokale Ordnerstruktur anlegen, Git konfigurieren, Dependencies
installieren und einen ersten Commit pushen — alles in einem Schritt.

---

## Konfigurationsdatei `project_init.ini`

Muss im gleichen Verzeichnis wie das Skript liegen. Das Skript bricht ab, wenn die Datei fehlt
oder Pflichtfelder leer sind.

```ini
[Settings]
; Lokaler Entwicklungsordner (Basis für alle Projekte)
dev_path = C:\Users\ah\dev

; GitHub-Account-Name (für Remote-URL und Repo-Prüfung)
github_account = Drahmue

; Repository-Sichtbarkeit: public oder private
repo_visibility = public

; Standard-Projektbeschreibung
default_description = Automatisierungsprojekt (Drahmue)

; Template-Dateinamen (müssen in dev_path liegen)
template_prompt = Python_Standard_Prompt.md
template_spec = PROJECT_SPEC_TEMPLATE.md
template_global_instructions = gemini_global_instructions.md
```

| Schlüssel | Pflicht | Erlaubte Werte / Hinweis |
|-----------|---------|--------------------------|
| `dev_path` | ja | Absoluter Pfad, muss existieren |
| `github_account` | ja | Beliebiger GitHub-Nutzername |
| `repo_visibility` | ja | `public` oder `private` |
| `default_description` | nein | Beliebiger Text |
| `template_prompt` | ja | Dateiname (nicht Pfad) — muss in `dev_path` existieren, wird direkt ins Projektverzeichnis kopiert |
| `template_spec` | ja | Dateiname (nicht Pfad) — muss in `dev_path` existieren, wird als `SPECIFICATION.md` kopiert |
| `template_global_instructions` | nein | Dateiname (nicht Pfad) — falls konfiguriert aber nicht gefunden, wird nur ein Hinweis ausgegeben (kein Abbruch) |

---

## Funktionsweise v2.0 (Schritt für Schritt)

| Schritt | Aktion |
|---------|--------|
| 0 | INI-Datei lesen, alle Werte validieren und Existenz der Template-Dateien prüfen — Abbruch vor jeder weiteren Aktion wenn etwas fehlt |
| 1 | Projektnamen interaktiv abfragen (mit Validierungsschleife) |
| 2 | Prüfen ob lokaler Ordner `<dev_path>\<ProjectName>` bereits existiert |
| 3 | Prüfen ob GitHub-Repository `<github_account>/<ProjectName>` bereits existiert |
| — | Zusammenfassung anzeigen und Bestätigung einholen (`j/n`) |
| 4 | GitHub-Repository erstellen (`public` oder `private` laut INI) |
| 5 | Lokale Unterordner anlegen: `src`, `tests`, `config`, `logs`, `data` |
| 6 | Git initialisieren, Branch auf `main` setzen, Remote `origin` konfigurieren |
| 7 | `.gitignore` und `requirements.txt` mit Standardinhalt erstellen |
| 8 | Template-Dateien kopieren: `template_prompt` und `template_spec` (laut INI) → `SPECIFICATION.md`; optional Symlink `gemini_global.md` auf `template_global_instructions` |
| 9 | Python Virtual Environment `.venv` erstellen, pip upgraden, `requirements.txt` installieren |
| 10 | `README.md`, `changelog.md` und `config\config.ini.template` erstellen |
| 11 | `git add .` → `git commit` → `git push -u origin main` |

### Projektname — Validierungsregeln

- Nur Buchstaben (`A-Z`, `a-z`), Ziffern (`0-9`), Bindestriche (`-`) und Unterstriche (`_`)
- Keine Leerzeichen oder Sonderzeichen
- Maximal 100 Zeichen
- Das Skript wiederholt die Abfrage bei ungültiger Eingabe

### Standard-`requirements.txt`-Inhalt

```
numpy
pandas==2.2.3
openpyxl
yfinance
git+https://github.com/<github_account>/ahlib.git
```

### Standard-`.gitignore`-Inhalt

```
*.ini
!config.ini.template
logs/
*.log
__pycache__/
.venv/
*.xlsx
*.csv
.vscode/
/data/
```

---

## Verwendung v2.0

### Normaler Aufruf (immer interaktiv)

```powershell
.\project_init_v2.0.ps1
```

Das Skript liest die INI, fragt den Projektnamen ab, führt alle Prüfungen durch und zeigt
eine Zusammenfassung zur Bestätigung an.

### Ausführungsrichtlinie (falls nötig)

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\project_init_v2.0.ps1
```

### Ablauf-Beispiel

```
--- Projekt-Initialisierung v2.0 ---
  Dev-Pfad    : C:\Users\ah\dev
  GitHub      : Drahmue
  Sichtbarkeit: private
  Tpl Prompt  : Python_Standard_Prompt.md
  Tpl Spec    : PROJECT_SPEC_TEMPLATE.md
  Tpl Global  : gemini_global_instructions.md

Projektname eingeben: MeinProjekt

Prüfe GitHub-Repository 'Drahmue/MeinProjekt'...
OK: Kein bestehendes Repository gefunden.

--- Zusammenfassung ---
  Projektname  : MeinProjekt
  Lokaler Pfad : C:\Users\ah\dev\MeinProjekt
  GitHub-Repo  : https://github.com/Drahmue/MeinProjekt (private)

Fortfahren? (j/n): j

[1/8] Erstelle GitHub-Repository...
[2/8] Erstelle lokale Ordnerstruktur...
...
--- Projekt 'MeinProjekt' erfolgreich erstellt! ---
```

---

## Voraussetzungen

| Voraussetzung | Details |
|--------------|---------|
| **`project_init.ini`** | Muss im gleichen Verzeichnis wie das Skript liegen |
| **GitHub CLI** (`gh`) | Muss installiert und authentifiziert sein (`gh auth login`) |
| **Git** | Muss im PATH verfügbar sein |
| **Python** | Muss im PATH verfügbar sein (`python -m venv`) |
| **Template-Dateien** | Die in `template_prompt` und `template_spec` konfigurierten Dateien müssen in `dev_path` liegen — Existenz wird beim Start geprüft |
| **Internetverbindung** | Für GitHub-Repo-Erstellung und pip-Installation |

---

## Limitierungen

- **Kein Rollback**: Bei Fehlern nach Schritt 4 (Repo bereits erstellt) gibt es keine automatische Bereinigung. Manuelles Aufräumen nötig.
- **Symlink erfordert ggf. Admin-Rechte**: Das Anlegen von `gemini_global.md` kann ohne erhöhte Rechte fehlschlagen (Developer Mode oder Admin). Das Skript gibt dann nur einen Hinweis und bricht nicht ab.
- **Standard-Dependencies fix**: `requirements.txt` enthält immer die gleichen Pakete — projektspezifische Anpassungen müssen manuell danach erfolgen.
- **Repo-Name = Ordnername**: Projektname wird gleichzeitig als GitHub-Repo-Name und lokaler Ordnername verwendet.
- **Nur Windows**: Das Skript ist ausschließlich für PowerShell auf Windows ausgelegt (Pfadformat, `.venv\Scripts\pip`).

---

## Ergebnis nach erfolgreicher Ausführung

```
<dev_path>\<ProjectName>\
├── src\
├── tests\
├── config\
│   └── config.ini.template
├── logs\
├── data\
├── .venv\
├── .gitignore
├── requirements.txt
├── README.md
├── changelog.md
├── SPECIFICATION.md          (Kopie von <template_spec>)
├── <template_prompt>         (direkte Kopie)
└── gemini_global.md          (Symlink auf <template_global_instructions>, falls vorhanden)
```

GitHub: `https://github.com/<github_account>/<ProjectName>` (Sichtbarkeit laut INI, mit initialem Commit)

---

## Änderungen v1.0 → v2.0

| Bereich | v1.0 | v2.0 |
|---------|------|------|
| Konfiguration | Hardcodiert im Skript | Ausgelagert in `project_init.ini` |
| Dev-Pfad | Fest: `C:\Users\ah\dev` | Konfigurierbar via INI |
| GitHub-Account | Fest: `Drahmue` | Konfigurierbar via INI |
| Repo-Sichtbarkeit | Immer `public` | `public` oder `private` via INI |
| Template-Dateinamen | Fest: `Python_Standard_Prompt.md`, `PROJECT_SPEC_TEMPLATE.md` | Konfigurierbar via INI; Existenz wird beim Start geprüft (vor jeder Aktion) |
| Projektname | Parameter oder einfache Abfrage | Validierungsschleife mit Regelprüfung |
| Lokale Prüfung | Keine | Abbruch wenn Ordner bereits existiert |
| GitHub-Prüfung | Keine | Abbruch wenn Repo bereits existiert |
| Bestätigung | Keine | Zusammenfassung + `j/n`-Prompt |
| Fehlerbehandlung | Minimal | `$LASTEXITCODE`-Prüfung nach kritischen Schritten |
| Fortschrittsanzeige | Keine Nummerierung | `[1/8]`…`[8/8]` |
