<#
.SYNOPSIS
  Lance la démonstration NutriPredict en une commande : modèle local (Ollama), application, navigateur.

.EXAMPLE
  .\scripts\demo.ps1                       # modèle par défaut, préchargé sur la carte graphique
  .\scripts\demo.ps1 -Modele gemma4:12b-it-qat   # plan B : plus petit, même score au banc d'essai
  .\scripts\demo.ps1 -SansIA                     # plan C : chatbot en mode secours, sans LLM
#>
param(
    [string]$Modele = "gemma4:26b",
    [string]$Effort = "none",
    [int]$Port = 8010,
    [switch]$SansIA
)
$ErrorActionPreference = "Stop"
$Racine = Split-Path -Parent $PSScriptRoot
Set-Location $Racine
$Python = Join-Path $Racine ".venv\Scripts\python.exe"
$Ollama = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
$OllamaHote = "127.0.0.1:11435"   # port dédié : n'entre jamais en conflit avec un Ollama de WSL (11434)

function Etape($texte) { Write-Host "`n==> $texte" -ForegroundColor Magenta }

Etape "Vérifications"
if (-not (Test-Path $Python)) { throw "Environnement Python absent : python -m venv .venv puis pip install -r requirements-dev.txt" }
if (-not (Test-Path ".env")) { throw "Fichier .env absent : copier .env.example en .env et remplir les secrets" }
if (-not (Test-Path "nutripredict.db")) {
    Etape "Première utilisation : création de la base"
    & $Python -m pipeline.import_db
}
# À chaque lancement, comme le service init de Docker : le profil est daté du jour, l'écran montre les chiffres des documents.
& $Python -m app.seed_demo

if (-not $SansIA) {
    Etape "Modèle local $Modele sur la carte graphique"
    if (-not (Test-Path $Ollama)) { throw "Ollama absent : winget install Ollama.Ollama (ou relancer avec -SansIA)" }
    $env:OLLAMA_HOST = $OllamaHote
    $env:OLLAMA_CONTEXT_LENGTH = "16384"   # le contexte par défaut (4 096) est trop court pour les outils + extraits
    $env:OLLAMA_KEEP_ALIVE = "3h"          # le modèle reste chargé toute la soutenance
    $enMarche = $false
    try { Invoke-RestMethod "http://$OllamaHote/api/version" -TimeoutSec 2 | Out-Null; $enMarche = $true } catch {}
    if (-not $enMarche) {
        Start-Process -FilePath $Ollama -ArgumentList "serve" -WindowStyle Minimized
        foreach ($i in 1..30) { try { Invoke-RestMethod "http://$OllamaHote/api/version" -TimeoutSec 2 | Out-Null; break } catch { Start-Sleep 1 } }
    }
    $presents = (Invoke-RestMethod "http://$OllamaHote/api/tags").models.name
    if ($presents -notcontains $Modele) { & $Ollama pull $Modele }
    Write-Host "Préchargement (environ 1 min pour gemma4:26b)..."
    $corps = @{ model = $Modele; prompt = "Bonjour"; stream = $false; keep_alive = "3h"; options = @{ num_predict = 1 } } | ConvertTo-Json
    Invoke-RestMethod "http://$OllamaHote/api/generate" -Method Post -Body $corps -ContentType "application/json" -TimeoutSec 300 | Out-Null
    # La part sur GPU annoncée par Ollama est fausse pour les modèles à experts : on mesure la carte directement.
    if (Get-Command nvidia-smi -ErrorAction SilentlyContinue) {
        $vram = (nvidia-smi --query-gpu=memory.used,memory.total --format=csv,noheader,nounits) -split ",\s*"
        Write-Host ("Modèle chargé. Carte graphique : {0:N1} / {1:N1} Go occupés" -f ($vram[0] / 1024), ($vram[1] / 1024))
    } else { Write-Host "Modèle chargé." }

    $env:LLM_API_URL = "http://$OllamaHote/v1/chat/completions"
    $env:LLM_MODEL = $Modele
    $env:LLM_API_KEY = "ollama-local"
    $env:LLM_REASONING_EFFORT = $Effort
    $env:LLM_TIMEOUT_SECONDS = "90"
} else {
    $env:LLM_API_KEY = ""
    Write-Host "Mode secours : le chatbot répond sans LLM, avec les mêmes outils et les mêmes chiffres."
}

Etape "Application sur http://localhost:$Port"
$env:ALLOWED_ORIGINS = "http://localhost:$Port"
Start-Job -ScriptBlock { param($p) Start-Sleep 4; Start-Process "http://localhost:$p" } -ArgumentList $Port | Out-Null
Write-Host "Compte de démonstration : demo@nutripredict.local (mot de passe : DEMO_PASSWORD dans .env)"
Write-Host "Arrêt : Ctrl+C dans cette fenêtre.`n"
$env:OMP_NUM_THREADS = "1"  # une prédiction = une personne : un fil par cœur la ralentit quand la machine est chargée
& $Python -m uvicorn app.main:app --port $Port
