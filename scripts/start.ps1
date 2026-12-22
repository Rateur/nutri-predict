<#
.SYNOPSIS
  NutriPredict en une commande sous Windows : Ollama sur la machine (GPU, toute la mémoire), le reste dans Docker (WSL).

.DESCRIPTION
  Lance et précharge le modèle local avec Ollama, vérifie Docker dans WSL, puis confie le démarrage de la pile
  à scripts/start.sh (une seule source de vérité pour Docker). Ouvre le navigateur si tout est vert.
  Sans Docker, scripts/demo.ps1 reste disponible.

.EXAMPLE
  .\scripts\start.ps1                           # modèle gemma4:26b, image publiée
  .\scripts\start.ps1 -Modele gemma4:12b-it-qat # plus petit, même score au banc d'essai
  .\scripts\start.ps1 -SansIA                   # coach en mode secours, sans Ollama
  .\scripts\start.ps1 -Build                    # reconstruit l'image depuis le code
#>
param(
    [string]$Modele = "gemma4:26b",
    [switch]$SansIA,
    [switch]$Build,
    [string]$Distro = ""   # distribution WSL qui porte Docker (vide : celle par défaut)
)
$ErrorActionPreference = "Stop"
$Racine = Split-Path -Parent $PSScriptRoot
Set-Location $Racine
function Etape($texte) { Write-Host "`n==> $texte" -ForegroundColor Magenta }
$Wsl = @(); if ($Distro) { $Wsl = @("-d", $Distro) }

if (-not $SansIA) {
    # shortcut: bloc dupliqué de demo.ps1 (gardé intact pour le jury), à factoriser dans scripts/ollama.ps1 après la soutenance.
    Etape "Modèle local $Modele sur la carte graphique"
    $Ollama = Join-Path $env:LOCALAPPDATA "Programs\Ollama\ollama.exe"
    $OllamaHote = "127.0.0.1:11435"   # port dédié, jamais sur le réseau local
    if (-not (Test-Path $Ollama)) { throw "Ollama absent : winget install Ollama.Ollama (ou relancer avec -SansIA)" }
    $env:OLLAMA_HOST = $OllamaHote
    $env:OLLAMA_CONTEXT_LENGTH = "16384"   # le contexte par défaut (4 096) est trop court pour les outils + extraits
    $env:OLLAMA_KEEP_ALIVE = "3h"          # le modèle reste chargé toute la séance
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
    Write-Host "Modèle chargé."
}

Etape "Docker dans WSL"
# Erreur masquée dans WSL, pas ici : sous Windows PowerShell 5.1, « 2>$null » arrête le script avant le message ci-dessous.
& wsl.exe @Wsl -e sh -c "docker info --format 'Docker {{.ServerVersion}}' 2>/dev/null"
if ($LASTEXITCODE -ne 0) {
    throw "Docker ne répond pas dans WSL$(if ($Distro) { " ($Distro)" }). Démarrez-le (wsl -e sudo service docker start), précisez -Distro, ou utilisez scripts\demo.ps1 (sans Docker)."
}

$Options = @()
if ($SansIA) { $Options += "--sans-ia" } else { $Options += @("--modele", $Modele) }
if ($Build) { $Options += "--build" }
& wsl.exe @Wsl --cd $Racine -e bash scripts/start.sh @Options
$code = $LASTEXITCODE

$port = "8000"
$ligne = Select-String -Path ".env" -Pattern '^NUTRI_PORT=(\d+)' -ErrorAction SilentlyContinue | Select-Object -Last 1
if ($ligne) { $port = $ligne.Matches[0].Groups[1].Value }
if ($code -eq 0) { Start-Process "http://127.0.0.1:$port" }
else { Write-Host "`nLa pile tourne, mais un contrôle a échoué : lisez les consignes ci-dessus." -ForegroundColor Yellow }
if ($code -le 1) {
    # WSL s'arrête quelques secondes après la dernière commande wsl ouverte, et Docker avec lui : la fenêtre reste
    # ouverte, comme avec demo.ps1, et montre les requêtes en direct.
    Write-Host "`nLaissez cette fenêtre ouverte pendant l'utilisation (journal de l'API ci-dessous). Ctrl+C pour la fermer." -ForegroundColor Cyan
    # « logs -f » s'arrête avec l'API (restauration, redémarrage) : on s'y rebranche, sinon WSL et la pile s'arrêteraient.
    while ($true) {
        & wsl.exe @Wsl --cd $Racine -e docker compose logs -f --tail 0 api
        Start-Sleep -Seconds 2
    }
}
exit $code
