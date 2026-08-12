# =============================================================================
# Lanceur du Constructeur de Questions/Reponses
# Usage : ouvrir PowerShell dans ce dossier et lancer :  .\run.ps1
# =============================================================================

$ErrorActionPreference = "Stop"

function Write-Step($msg) {
    Write-Host ""
    Write-Host "==> $msg" -ForegroundColor Cyan
}

# --- 1. Verifier Python ---
Write-Step "Verification de Python..."
$pythonCmd = $null
foreach ($candidate in @("python", "python3", "py")) {
    if (Get-Command $candidate -ErrorAction SilentlyContinue) {
        $pythonCmd = $candidate
        break
    }
}
if (-not $pythonCmd) {
    Write-Host "Python n'est pas installe ou introuvable dans le PATH." -ForegroundColor Red
    Write-Host "Installez Python 3.10+ depuis https://python.org/downloads (cochez 'Add python.exe to PATH')" -ForegroundColor Yellow
    Write-Host "puis relancez ce script." -ForegroundColor Yellow
    exit 1
}
$version = & $pythonCmd --version
Write-Host "Trouve : $version ($pythonCmd)"

# --- 2. Environnement virtuel ---
$venvDir = Join-Path $PSScriptRoot ".venv"
if (-not (Test-Path $venvDir)) {
    Write-Step "Creation de l'environnement virtuel..."
    & $pythonCmd -m venv $venvDir
} else {
    Write-Step "Environnement virtuel deja present."
}

$venvPython = Join-Path $venvDir "Scripts\python.exe"

# --- 3. Dependances ---
$marker = Join-Path $venvDir ".deps_installed"
if (-not (Test-Path $marker)) {
    Write-Step "Installation des dependances (peut prendre quelques minutes)..."
    & $venvPython -m pip install --upgrade pip --quiet
    & $venvPython -m pip install -r (Join-Path $PSScriptRoot "requirements.txt")
    New-Item -ItemType File -Path $marker -Force | Out-Null
} else {
    Write-Step "Dependances deja installees."
}

# --- 4. Cle Groq ---
if (-not $env:GROQ_API_KEY) {
    $keyFile = Join-Path $PSScriptRoot ".groq_key"
    if (Test-Path $keyFile) {
        $env:GROQ_API_KEY = Get-Content $keyFile -Raw
    } else {
        Write-Step "Configuration de la cle Groq"
        Write-Host "Obtenez une cle gratuite sur https://console.groq.com (Create API Key)" -ForegroundColor Yellow
        $key = Read-Host "Collez votre cle Groq ici"
        if ($key) {
            $env:GROQ_API_KEY = $key
            $save = Read-Host "Sauvegarder cette cle localement pour ne plus la redemander ? (o/n)"
            if ($save -eq "o") {
                Set-Content -Path $keyFile -Value $key -NoNewline
            }
        } else {
            Write-Host "Aucune cle fournie -> l'outil utilisera le mode de secours (plus lent)." -ForegroundColor Yellow
        }
    }
}

# --- 5. Lancement ---
Write-Step "Lancement du serveur..."
Write-Host "Ouvrez http://127.0.0.1:5000 dans votre navigateur une fois pret." -ForegroundColor Green
Write-Host "(Ctrl+C pour arreter)" -ForegroundColor Gray
Write-Host ""

Start-Sleep -Seconds 2
Start-Process "http://127.0.0.1:5000"

& $venvPython (Join-Path $PSScriptRoot "app.py")
