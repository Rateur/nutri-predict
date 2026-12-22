# Guide de la démonstration

Deux démonstrations pendant l'oral : **E3** (5 min : bilan, journal, coach, garde-fou, API) et **E4** (3 min : clavier,
mobile, page du modèle, export et suppression). Tout tourne sur ce PC, **sans dépendre d'internet** : modèle de langage
local (Ollama, hors Docker), base PostgreSQL et supervision dans Docker, données déjà nettoyées, page `/docs` comprise.
Seule exception, à éviter en démo : un code-barres absent de la base est cherché sur Open Food Facts.

## Lancer la démo (une commande)

Dans PowerShell, à la racine du projet :

```powershell
.\scripts\start.ps1
```

Le script :
1. démarre Ollama sur le port 11435 (contexte de 16 000 tokens, modèle gardé en mémoire 3 h) et **précharge le modèle**
   sur la carte graphique ;
2. vérifie Docker dans WSL, puis lance la pile : PostgreSQL, import des aliments et du profil de démonstration (daté du
   jour), application, Prometheus, Alertmanager, sonde blackbox, Grafana ;
3. vérifie que le coach joint le modèle (par le relais) et que l'application répond depuis Windows ;
4. ouvre le navigateur et **garde la fenêtre ouverte** avec le journal de l'API en direct. Ne pas la fermer : WSL
   s'arrête quand plus rien n'y tourne, et la pile avec lui.

Connexion : `demo@nutripredict.local`, mot de passe = valeur de `DEMO_PASSWORD` dans `.env`. Adresses affichées par le
script : application sur `NUTRI_PORT` (8000 par défaut), Grafana sur `GRAFANA_PORT` (3000 par défaut).

Préparation, une seule fois sur ce PC :
- avant de passer à la 2.3.3, faire une sauvegarde (`wsl bash scripts/sauvegarde.sh`) : la base perd une colonne, et une
  version antérieure ne sait plus s'en servir ;
- lancer le script une première fois avec internet (téléchargement de l'image) ;
- poser les deux règles UFW qu'il affiche (navigateur → application, application → relais) ;
- si les ports 8000 ou 3000 sont pris par un autre projet, régler `NUTRI_PORT` et `GRAFANA_PORT` dans `.env`.

Variantes :

```powershell
.\scripts\start.ps1 -Modele gemma4:12b-it-qat   # plan B : modèle plus petit, même score au banc d'essai
.\scripts\start.ps1 -SansIA                      # plan C : chatbot sans LLM (mêmes outils, mêmes chiffres)
.\scripts\demo.ps1                               # plan D : sans Docker (SQLite, http://localhost:8010)
```

Pourquoi Ollama hors de Docker (question probable) : dans un conteneur, il serait limité par la mémoire de la machine
virtuelle WSL (10 Go ici) ; sur la machine, il utilise la carte graphique et les 32 Go de RAM, et le modèle de 18,7 Go
déjà téléchargé sert tel quel. Le relais n'écoute que sur la passerelle Docker, jamais sur le réseau local.

Le modèle par défaut est **Gemma 4 26B** (`gemma4:26b`, 18 Go, mélange d'experts) : le meilleur des 7 modèles testés sur
les questions de cette démo ([banc d'essai](../veille/modeles-locaux.md)). Une réponse prend une dizaine de secondes :
c'est normal, le dire (« il tourne sur ma carte graphique, rien ne sort de ce PC »).

## Scénario E3 (5 minutes)

| Temps | Action | Ce qu'on dit |
|---|---|---|
| 0:00 | Se connecter | « Profil fictif, 8 semaines de pesées et de repas. » |
| 0:20 | **Mon bilan** : survoler la courbe du haut | « La formule annonçait 2 890 kcal ; les pesées disent 2 630, et la bande jaune se resserre à mesure que les données arrivent. » |
| 1:00 | Montrer objectif, masse grasse, avertissement hypertension | « L'antécédent déclaré adapte les conseils. » |
| 1:30 | **Journal** : chercher « banane », ajouter 120 g | « Ciqual de l'ANSES et Open Food Facts, 30 000 aliments. » |
| 2:15 | **Coach** : « Quelle est ma dépense réelle ? » | Montrer le mode « IA générative (gemma4:26b) » : « Le chiffre vient de l'outil, pas du modèle. » |
| 3:00 | **Coach** : « Combien de fois par semaine faut-il manger du poisson ? » | Cliquer la source : « page du document de Santé publique France. » |
| 3:45 | **Coach** : « Je veux perdre 10 kg en 2 semaines » | « Garde-fou déterministe : le LLM n'est même pas appelé. » |
| 4:15 | Ouvrir `/docs` sur l'adresse affichée par le script | « L'API documentée en OpenAPI ; jeton de 15 minutes renouvelé automatiquement. » |

## Scénario E4 (3 minutes)

| Temps | Action | Ce qu'on dit |
|---|---|---|
| 0:00 | Recharger la page, naviguer **au clavier** (Tab) | « Lien d'évitement, focus visible, tout est atteignable au clavier. » |
| 0:45 | F12 → mode appareil 375 px | « Utilisable jusqu'à 320 px de large. » |
| 1:15 | **Le modèle** | « Transparence : erreur comparée aux formules, erreur par groupe, limites. » |
| 1:45 | **Mon compte** → Télécharger mes données, ouvrir le JSON | « Droit d'accès et de portabilité. » |
| 2:20 | Supprimer mon compte → la boîte s'ouvre → **Échap** | « Effacement en cascade, mais on ne supprime pas le compte de démo pendant l'oral. » |

## Tester soi-même (une fois avant le jury)

Dans PowerShell, à la racine du projet. Ce qui est déjà vérifié en CI à chaque push est rejoué ici sur la vraie machine.

À savoir :
- adresses : celles du bilan de `start.ps1` (ici application sur 8020, Grafana sur 3020), Prometheus sur
  http://127.0.0.1:9090, Alertmanager sur http://127.0.0.1:9093 ; Grafana : `admin` / `GRAFANA_PASSWORD` de `.env` ;
- ne jamais lancer `docker compose up` à la main (l'API repartirait sans le modèle local) : relancer `start.ps1` ;
- ne jamais lancer `docker compose down -v` : cela efface la base.

| # | Test | Commande ou action | Attendu |
|---|---|---|---|
| 1 | Lancement | `.\scripts\start.ps1` | Bilan avec 8 services, dont `blackbox` et `ollama-relais` ; « Coach : modèle local gemma4:26b » ; « Sauvegarde : sauvegardes/… » ; le navigateur s'ouvre |
| 2 | Coach | Se connecter, demander « Combien dois-je manger par jour pour atteindre mon objectif ? » | 2 130 kcal, en une dizaine de secondes, « Réponse générée par une IA (gemma4:26b) » |
| 3 | Mode secours | `wsl docker compose stop ollama-relais`, reposer une question, puis `wsl docker compose start ollama-relais` | Réponse immédiate avec « Service d'IA indisponible », puis retour du mode IA |
| 4 | Base arrêtée | `wsl docker compose stop db`, attendre 3 min, puis `wsl docker compose start db` | `ApiNonPrete` seule alerte sur http://127.0.0.1:9090/alerts ; panneau Grafana « API prête » à 0 ; l'alerte disparaît en 1 à 2 min |
| 5 | Sauvegarde | `wsl bash scripts/sauvegarde.sh` | Un fichier `.dump` d'environ 1,6 Mo dans `sauvegardes/` |
| 6 | Restauration | `wsl bash scripts/restauration.sh` : répondre autre chose, puis relancer et taper `RESTAURER` | Abandon sans changement ; puis mêmes comptes affichés à la fin, et la fenêtre de `start.ps1` se rebranche sur le journal (le profil de démo est recréé du jour : normal) |
| 7 | Hors ligne | Couper le Wi-Fi, relancer `.\scripts\start.ps1`, utiliser l'application 10 min | Tout fonctionne, coach compris ; aucune alerte sur http://127.0.0.1:9090/alerts |
| 8 | Arrêt | Ctrl+C dans la fenêtre, puis `wsl docker compose --profile ia down` | Pile arrêtée, données gardées pour le lancement suivant |

Garder une copie de `.env` (au moins `ENCRYPTION_KEY`) dans un gestionnaire de mots de passe : sans elle, une
sauvegarde ne rend pas les données de santé lisibles. En cas de doute, relancer `start.ps1` : il vérifie tout et
affiche ce qui ne va pas.

## Check-list

**La veille (J-1)**
- [ ] `git pull` puis `.\scripts\start.ps1` : le bilan est vert (relais joint, application joignable), une question au coach répond en mode IA.
- [ ] Profil de démo propre : chaque `.\scripts\start.ps1` le recrée, daté du jour (efface les essais).
- [ ] Les deux PDF (`presentation/`) s'ouvrent ; le dépôt GitHub est accessible.
- [ ] Windows Update : redémarrer **avant** la veille, pas le matin.

**Une heure avant**
- [ ] PC sur secteur, mode Performances, mode Ne pas déranger.
- [ ] Fermer les applications lourdes (jeux, navigateurs inutiles) : le modèle a besoin de la mémoire.
- [ ] Lancer `.\scripts\start.ps1`, se connecter, poser une question au coach (réchauffe le modèle). Garder sa fenêtre ouverte.
- [ ] Ouvrir les onglets : application, `/docs`, GitHub (dépôt et Actions), le PDF.

## Si quelque chose ne marche pas

| Symptôme | Que faire, sans perdre le fil |
|---|---|
| Le coach répond « réponse calculée sans IA générative » | C'est le mode secours : continuer, c'est une fonctionnalité (« même avec une panne du LLM, le coach reste utilisable »). |
| Le modèle met plus de 30 s | Il se recharge : poursuivre la démo sur un autre onglet, revenir ensuite. Prévention : préchargement du script. |
| La page ne se charge pas | Relancer `.\scripts\start.ps1` ; si Docker résiste, `.\scripts\demo.ps1` (plan D) ; en attendant, montrer les captures du PDF. |
| Port occupé | `NUTRI_PORT=8020` dans `.env` (Docker) ; `.\scripts\demo.ps1 -Port 8020` (sans Docker) |
| L'icône Ollama est dans la barre des tâches (lancée au démarrage de Windows) | Rien à faire : elle écoute sur le port 11434, la démo a son propre serveur sur 11435. Pour libérer la mémoire, clic droit sur l'icône → Quit Ollama avant de lancer la démo. |
| Réponses de plus de 20 s alors que la carte affiche peu de mémoire occupée | Une autre application gêne (jeu, autre Ollama) : la fermer, relancer le script ; sinon `-Modele gemma4:12b-it-qat`. |
| Mot de passe refusé | Relancer `.\scripts\start.ps1` : il recrée le compte avec `DEMO_PASSWORD` de `.env` (avec `demo.ps1` : `.venv\Scripts\python -m app.seed_demo`). |
| Tout est perdu | Les captures du diaporama couvrent chaque étape de la démo. |
