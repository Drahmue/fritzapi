[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

# ---------------------------------------------------------------------------
# Helper: Parse a simple INI file into a hashtable
# ---------------------------------------------------------------------------
function Read-IniFile {
    param([string]$Path)
    $ini = @{}
    if (!(Test-Path $Path)) { return $ini }
    foreach ($line in Get-Content $Path -Encoding UTF8) {
        $line = $line.Trim()
        if ($line -match '^\s*[;#]' -or $line -eq '') { continue }   # comment / blank
        if ($line -match '^\[') { continue }                          # section header
        if ($line -match '^(?<key>[^=]+)=(?<val>.*)$') {
            $ini[$Matches['key'].Trim()] = $Matches['val'].Trim()
        }
    }
    return $ini
}

# ---------------------------------------------------------------------------
# 0. Load configuration from INI
# ---------------------------------------------------------------------------
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$IniPath   = Join-Path $ScriptDir "project_init.ini"

if (!(Test-Path $IniPath)) {
    Write-Host "FEHLER: Konfigurationsdatei nicht gefunden: $IniPath" -ForegroundColor Red
    Write-Host "Bitte project_init.ini im gleichen Verzeichnis anlegen." -ForegroundColor Yellow
    Read-Host "`nDrücken Sie Enter zum Schließen"
    exit 1
}

$Config = Read-IniFile -Path $IniPath

$DevPath            = $Config['dev_path']
$GitHubAccount      = $Config['github_account']
$RepoVisibility     = ($Config['repo_visibility'] ?? 'public').ToLower()
$DefaultDescription = $Config['default_description'] ?? 'Automatisierungsprojekt'
$TplPrompt          = $Config['template_prompt']
$TplSpec            = $Config['template_spec']
$TplGlobalInst      = $Config['template_global_instructions']

# Validate required INI values
if ([string]::IsNullOrWhiteSpace($DevPath)) {
    Write-Host "FEHLER: 'dev_path' fehlt in project_init.ini." -ForegroundColor Red
    Read-Host "`nDrücken Sie Enter zum Schließen"; exit 1
}
if ([string]::IsNullOrWhiteSpace($GitHubAccount)) {
    Write-Host "FEHLER: 'github_account' fehlt in project_init.ini." -ForegroundColor Red
    Read-Host "`nDrücken Sie Enter zum Schließen"; exit 1
}
if ($RepoVisibility -notin @('public', 'private')) {
    Write-Host "FEHLER: 'repo_visibility' in project_init.ini muss 'public' oder 'private' sein (Wert: '$RepoVisibility')." -ForegroundColor Red
    Read-Host "`nDrücken Sie Enter zum Schließen"; exit 1
}
if (!(Test-Path $DevPath)) {
    Write-Host "FEHLER: dev_path existiert nicht: $DevPath" -ForegroundColor Red
    Read-Host "`nDrücken Sie Enter zum Schließen"; exit 1
}
if ([string]::IsNullOrWhiteSpace($TplPrompt)) {
    Write-Host "FEHLER: 'template_prompt' fehlt in project_init.ini." -ForegroundColor Red
    Read-Host "`nDrücken Sie Enter zum Schließen"; exit 1
}
if ([string]::IsNullOrWhiteSpace($TplSpec)) {
    Write-Host "FEHLER: 'template_spec' fehlt in project_init.ini." -ForegroundColor Red
    Read-Host "`nDrücken Sie Enter zum Schließen"; exit 1
}

# Resolve full paths for templates and check existence early (before any work is done)
$PromptTemplatePath = Join-Path $DevPath $TplPrompt
$SpecTemplatePath   = Join-Path $DevPath $TplSpec

$templateErrors = @()
if (!(Test-Path $PromptTemplatePath)) { $templateErrors += "  FEHLER: template_prompt nicht gefunden: $PromptTemplatePath" }
if (!(Test-Path $SpecTemplatePath))   { $templateErrors += "  FEHLER: template_spec nicht gefunden:   $SpecTemplatePath" }

if ($templateErrors.Count -gt 0) {
    Write-Host "`nFEHLER: Template-Dateien fehlen:" -ForegroundColor Red
    $templateErrors | ForEach-Object { Write-Host $_ -ForegroundColor Red }
    Write-Host "Bitte Dateinamen in project_init.ini und Dateien in '$DevPath' prüfen." -ForegroundColor Yellow
    Read-Host "`nDrücken Sie Enter zum Schließen"; exit 1
}

# Optional global instructions template (only warn if configured but missing)
$GlobalInstPath = $null
if (![string]::IsNullOrWhiteSpace($TplGlobalInst)) {
    $GlobalInstPath = Join-Path $DevPath $TplGlobalInst
    if (!(Test-Path $GlobalInstPath)) {
        Write-Host "HINWEIS: template_global_instructions nicht gefunden: $GlobalInstPath (Symlink wird übersprungen)." -ForegroundColor Yellow
        $GlobalInstPath = $null
    }
}

Write-Host "`n--- Projekt-Initialisierung v2.0 ---" -ForegroundColor Cyan
Write-Host "  Dev-Pfad    : $DevPath"                    -ForegroundColor Gray
Write-Host "  GitHub      : $GitHubAccount"              -ForegroundColor Gray
Write-Host "  Sichtbarkeit: $RepoVisibility"             -ForegroundColor Gray
Write-Host "  Tpl Prompt  : $TplPrompt"                  -ForegroundColor Gray
Write-Host "  Tpl Spec    : $TplSpec"                    -ForegroundColor Gray
if ($GlobalInstPath) {
    Write-Host "  Tpl Global  : $TplGlobalInst"          -ForegroundColor Gray
} else {
    Write-Host "  Tpl Global  : (nicht konfiguriert/gefunden, wird übersprungen)" -ForegroundColor DarkGray
}

# ---------------------------------------------------------------------------
# 1. Project name — interactive prompt with validation loop
# ---------------------------------------------------------------------------
$ProjectName = $null
while ($true) {
    $ProjectName = (Read-Host "`nProjektname eingeben").Trim()

    if ([string]::IsNullOrWhiteSpace($ProjectName)) {
        Write-Host "Abbruch: Kein Projektname eingegeben." -ForegroundColor Yellow
        Read-Host "`nDrücken Sie Enter zum Schließen"; exit 0
    }

    # Validity check: only letters, digits, hyphens, underscores; no spaces
    if ($ProjectName -notmatch '^[A-Za-z0-9_\-]+$') {
        Write-Host "UNGÜLTIG: Der Projektname darf nur Buchstaben, Ziffern, '-' und '_' enthalten (keine Leerzeichen)." -ForegroundColor Red
        continue
    }

    # Length check
    if ($ProjectName.Length -gt 100) {
        Write-Host "UNGÜLTIG: Projektname darf maximal 100 Zeichen lang sein." -ForegroundColor Red
        continue
    }

    break
}

# ---------------------------------------------------------------------------
# 2. Check: local folder already exists?
# ---------------------------------------------------------------------------
$ProjectPath = Join-Path $DevPath $ProjectName
if (Test-Path $ProjectPath) {
    Write-Host "`nFEHLER: Lokaler Ordner existiert bereits: $ProjectPath" -ForegroundColor Red
    Write-Host "Bitte einen anderen Projektnamen wählen oder den Ordner zuerst entfernen." -ForegroundColor Yellow
    Read-Host "`nDrücken Sie Enter zum Schließen"; exit 1
}

# ---------------------------------------------------------------------------
# 3. Check: GitHub repository already exists?
# ---------------------------------------------------------------------------
Write-Host "`nPrüfe GitHub-Repository '$GitHubAccount/$ProjectName'..." -ForegroundColor Gray
$ghCheck = gh repo view "$GitHubAccount/$ProjectName" 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Host "FEHLER: GitHub-Repository '$GitHubAccount/$ProjectName' existiert bereits." -ForegroundColor Red
    Write-Host "Bitte einen anderen Projektnamen wählen oder das Repository zuerst löschen." -ForegroundColor Yellow
    Read-Host "`nDrücken Sie Enter zum Schließen"; exit 1
}
Write-Host "OK: Kein bestehendes Repository gefunden." -ForegroundColor Green

# ---------------------------------------------------------------------------
# Summary & confirmation
# ---------------------------------------------------------------------------
Write-Host "`n--- Zusammenfassung ---" -ForegroundColor Cyan
Write-Host "  Projektname  : $ProjectName"
Write-Host "  Lokaler Pfad : $ProjectPath"
Write-Host "  GitHub-Repo  : https://github.com/$GitHubAccount/$ProjectName ($RepoVisibility)"
$confirm = Read-Host "`nFortfahren? (j/n)"
if ($confirm -notmatch '^[jJyY]') {
    Write-Host "Abgebrochen." -ForegroundColor Yellow
    Read-Host "`nDrücken Sie Enter zum Schließen"; exit 0
}

# ---------------------------------------------------------------------------
# 4. GitHub Repo erstellen
# ---------------------------------------------------------------------------
Write-Host "`n[1/8] Erstelle GitHub-Repository..." -ForegroundColor Cyan
gh repo create $ProjectName "--$RepoVisibility" --description $DefaultDescription
if ($LASTEXITCODE -ne 0) {
    Write-Host "FEHLER: GitHub-Repository konnte nicht erstellt werden." -ForegroundColor Red
    Read-Host "`nDrücken Sie Enter zum Schließen"; exit 1
}

# ---------------------------------------------------------------------------
# 5. Lokale Ordnerstruktur anlegen
# ---------------------------------------------------------------------------
Write-Host "[2/8] Erstelle lokale Ordnerstruktur..." -ForegroundColor Cyan
$SubFolders = @("src", "tests", "config", "logs", "data")
foreach ($Folder in $SubFolders) {
    New-Item -ItemType Directory -Path (Join-Path $ProjectPath $Folder) -Force | Out-Null
}
Set-Location $ProjectPath

# ---------------------------------------------------------------------------
# 6. Git initialisieren & Remote konfigurieren
# ---------------------------------------------------------------------------
Write-Host "[3/8] Initialisiere Git..." -ForegroundColor Cyan
git init
git branch -M main
$remotes = git remote 2>&1
if ($remotes -contains 'origin') {
    git remote set-url origin "https://github.com/$GitHubAccount/$ProjectName.git"
} else {
    git remote add origin "https://github.com/$GitHubAccount/$ProjectName.git"
}

# ---------------------------------------------------------------------------
# 7. .gitignore & requirements.txt
# ---------------------------------------------------------------------------
Write-Host "[4/8] Erstelle .gitignore und requirements.txt..." -ForegroundColor Cyan
$gitignoreContent = "*.ini`n!config.ini.template`nlogs/`n*.log`n__pycache__/`n.venv/`n*.xlsx`n*.csv`n.vscode/`n/data/"
$gitignoreContent | Out-File -FilePath ".gitignore" -Encoding utf8

$reqContent = "numpy`npandas==2.2.3`nopenpyxl`nyfinance`ngit+https://github.com/$GitHubAccount/ahlib.git"
$reqContent | Out-File -FilePath "requirements.txt" -Encoding utf8

# ---------------------------------------------------------------------------
# 8. Template-Dateien kopieren
# ---------------------------------------------------------------------------
Write-Host "[5/8] Kopiere Template-Dateien..." -ForegroundColor Cyan
Copy-Item $PromptTemplatePath "$ProjectPath\"
Write-Host "  Kopiert: $TplPrompt"
Copy-Item $SpecTemplatePath "$ProjectPath\SPECIFICATION.md"
Write-Host "  Kopiert: $TplSpec → SPECIFICATION.md"

if ($GlobalInstPath) {
    if (!(Test-Path (Join-Path $ProjectPath "gemini_global.md"))) {
        New-Item -ItemType SymbolicLink -Path "gemini_global.md" -Target $GlobalInstPath -ErrorAction SilentlyContinue
        if ($LASTEXITCODE -ne 0) {
            Write-Host "  HINWEIS: Symlink gemini_global.md konnte nicht erstellt werden (ggf. Admin-Rechte erforderlich)." -ForegroundColor Yellow
        } else {
            Write-Host "  Symlink: gemini_global.md → $GlobalInstPath"
        }
    }
}

# ---------------------------------------------------------------------------
# 9. .venv erstellen & Dependencies installieren
# ---------------------------------------------------------------------------
Write-Host "[6/8] Erstelle .venv und installiere Dependencies..." -ForegroundColor Cyan
if (!(Test-Path ".venv")) { python -m venv .venv }
& .\.venv\Scripts\pip install --upgrade pip
& .\.venv\Scripts\pip install -r requirements.txt

# ---------------------------------------------------------------------------
# 10. README, Changelog, Config-Template
# ---------------------------------------------------------------------------
Write-Host "[7/8] Erstelle README, Changelog und Config-Template..." -ForegroundColor Cyan
"# $ProjectName`n`n$DefaultDescription" | Out-File -FilePath "README.md" -Encoding utf8
"## [1.0.0] - $(Get-Date -Format 'yyyy-MM-dd')`n- Initiales Setup" | Out-File -FilePath "changelog.md" -Encoding utf8
"; Konfigurationsvorlage`n[Section]`nnetzwerk_pfad = \\\\server\\freigabe" | Out-File -FilePath "config\config.ini.template" -Encoding utf8

# ---------------------------------------------------------------------------
# 11. Initial Commit & Push
# ---------------------------------------------------------------------------
Write-Host "[8/8] Initialer Commit und Push..." -ForegroundColor Cyan
git add .
git commit -m "Initial automated setup including requirements.txt"
git push -u origin main
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNUNG: Push fehlgeschlagen. Bitte manuell prüfen." -ForegroundColor Yellow
}

# ---------------------------------------------------------------------------
# Done
# ---------------------------------------------------------------------------
Write-Host "`n--- Projekt '$ProjectName' erfolgreich erstellt! ---" -ForegroundColor Green
Write-Host "  Lokal : $ProjectPath"
Write-Host "  GitHub: https://github.com/$GitHubAccount/$ProjectName"
Write-Host "`nHINWEIS: Zum Löschen des Projekts (lokal + GitHub) kann project_cleanup.ps1 verwendet werden." -ForegroundColor DarkGray
Read-Host "`nDrücken Sie Enter zum Schließen"
