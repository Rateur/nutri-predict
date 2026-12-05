# Guide de la démonstration

Deux démonstrations pendant l'oral : **E3** (5 min : bilan, journal, coach, garde-fou, API) et **E4** (3 min : clavier,
mobile, page du modèle, export et suppression). Tout tourne sur ce PC, **sans dépendre d'internet** : modèle de langage
local (Ollama), base SQLite locale, données déjà nettoyées.

## Lancer la démo (une commande)

Dans PowerShell, à la racine du projet :

```powershell
.\scripts\demo.ps1
```

Le script :
1. vérifie l'environnement Python, le fichier `.env` et crée la base et le profil de démonstration si besoin ;
2. démarre Ollama sur le port 11435 (contexte de 16 000 tokens, modèle gardé en mémoire 3 h) ;
3. **précharge le modèle** sur la carte graphique et affiche la part chargée en VRAM ;
4. démarre l'application sur http://localhost:8010 et ouvre le navigateur.

Connexion : `demo@nutripredict.local`, mot de passe = valeur de `DEMO_PASSWORD` dans `.env`.

Variantes :

```powershell
.\scripts\demo.ps1 -Modele gemma4:12b-it-qat   # plan B : modèle plus petit, même score au banc d'essai
.\scripts\demo.ps1 -SansIA                      # plan C : chatbot sans LLM (mêmes outils, mêmes chiffres)
```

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
| 4:15 | Ouvrir http://localhost:8010/docs | « L'API documentée en OpenAPI ; jeton de 15 minutes renouvelé automatiquement. » |

## Scénario E4 (3 minutes)

| Temps | Action | Ce qu'on dit |
|---|---|---|
| 0:00 | Recharger la page, naviguer **au clavier** (Tab) | « Lien d'évitement, focus visible, tout est atteignable au clavier. » |
| 0:45 | F12 → mode appareil 375 px | « Utilisable jusqu'à 320 px de large. » |
| 1:15 | **Le modèle** | « Transparence : erreur comparée aux formules, erreur par groupe, limites. » |
| 1:45 | **Mon compte** → Télécharger mes données, ouvrir le JSON | « Droit d'accès et de portabilité. » |
| 2:20 | Supprimer mon compte → la boîte s'ouvre → **Échap** | « Effacement en cascade, mais on ne supprime pas le compte de démo pendant l'oral. » |

## Check-list

**La veille (J-1)**
- [ ] `git pull` puis `.\scripts\demo.ps1` : la démo démarre, le modèle se charge, une question au coach répond en mode IA.
- [ ] Recréer un profil de démo propre : `.venv\Scripts\python -m app.seed_demo` (efface les essais).
- [ ] Les deux PDF (`presentation/`) s'ouvrent ; le dépôt GitHub est accessible.
- [ ] Windows Update : redémarrer **avant** la veille, pas le matin.

**Une heure avant**
- [ ] PC sur secteur, mode Performances, mode Ne pas déranger.
- [ ] Fermer les applications lourdes (jeux, navigateurs inutiles) : le modèle a besoin de la mémoire.
- [ ] Lancer `.\scripts\demo.ps1`, se connecter, poser une question au coach (réchauffe le modèle).
- [ ] Ouvrir les onglets : application, `/docs`, GitHub (dépôt et Actions), le PDF.

## Si quelque chose ne marche pas

| Symptôme | Que faire, sans perdre le fil |
|---|---|
| Le coach répond « réponse calculée sans IA générative » | C'est le mode secours : continuer, c'est une fonctionnalité (« même avec une panne du LLM, le coach reste utilisable »). |
| Le modèle met plus de 30 s | Il se recharge : poursuivre la démo sur un autre onglet, revenir ensuite. Prévention : préchargement du script. |
| La page ne se charge pas | Relancer `.\scripts\demo.ps1` ; en attendant, montrer les captures du PDF. |
| Port 8010 occupé | `.\scripts\demo.ps1 -Port 8020` |
| L'icône Ollama est dans la barre des tâches (lancée au démarrage de Windows) | Rien à faire : elle écoute sur le port 11434, la démo a son propre serveur sur 11435. Pour libérer la mémoire, clic droit sur l'icône → Quit Ollama avant de lancer la démo. |
| Réponses de plus de 20 s alors que la carte affiche peu de mémoire occupée | Une autre application gêne (jeu, autre Ollama) : la fermer, relancer le script ; sinon `-Modele gemma4:12b-it-qat`. |
| Mot de passe refusé | `.venv\Scripts\python -m app.seed_demo` recrée le compte avec `DEMO_PASSWORD`. |
| Tout est perdu | Les captures du diaporama couvrent chaque étape de la démo. |
