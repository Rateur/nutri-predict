# Contributing

**English** · [Français](#contribuer)

Thanks for taking the time. NutriPredict is a personal project, so the bar is simple: keep it working, keep it tested, keep health data safe.

## Report a bug or suggest an idea

Open an [issue](https://github.com/Rateur/nutri-predict/issues/new/choose) with the form that fits. For a security problem, don't open an issue: follow [SECURITY.md](SECURITY.md).

## Change the code

1. Fork the repository and branch from `dev`: `feature/<topic>`, `fix/<topic>` or `docs/<topic>`.
2. Set up the project as in the [README](README.md#anywhere-with-python-312).
3. Run what CI runs before you push:

   ```bash
   ruff check app pipeline ml monitoring tests
   pytest
   ```

4. Write commit messages in the [Conventional Commits](https://www.conventionalcommits.org) form, in French like the rest of the history: `fix(chatbot): …`, `feat(api): …`, `docs: …`.
5. Open the pull request against `dev`. New logic comes with a test; a change to a number shown to the user says where the number comes from.

`main` only receives releases from `dev`, and each `vX.Y.Z` tag publishes the Docker image and the release.

---

## Contribuer

[English](#contributing) · **Français**

Merci de prendre le temps. NutriPredict est un projet personnel, la règle est donc simple : que ça marche, que ce soit testé, que les données de santé restent protégées.

## Signaler un bug ou proposer une idée

Ouvrez une [issue](https://github.com/Rateur/nutri-predict/issues/new/choose) avec le formulaire qui convient. Pour un problème de sécurité, n'ouvrez pas d'issue : suivez [SECURITY.md](SECURITY.md).

## Modifier le code

1. Forkez le dépôt et partez de `dev` : `feature/<sujet>`, `fix/<sujet>` ou `docs/<sujet>`.
2. Installez le projet comme dans le [README](README.fr.md#partout-avec-python-312).
3. Lancez ce que lance la CI avant de pousser :

   ```bash
   ruff check app pipeline ml monitoring tests
   pytest
   ```

4. Écrivez les messages de commit au format [Conventional Commits](https://www.conventionalcommits.org), en français : `fix(chatbot): …`, `feat(api): …`, `docs: …`.
5. Ouvrez la pull request vers `dev`. Une nouvelle logique arrive avec son test ; un chiffre montré à l'utilisateur dit d'où il vient.

`main` ne reçoit que les versions issues de `dev`, et chaque tag `vX.Y.Z` publie l'image Docker et la release.
