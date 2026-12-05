# Security

NutriPredict stores health data: weight, body measurements and medical history. Security reports are taken seriously.

## Report a vulnerability

Please don't open a public issue. Use GitHub's [private vulnerability reporting](https://github.com/Rateur/nutri-predict/security/advisories/new) instead. You'll get an answer within a week, and credit in the fix if you want it.

## Supported versions

Only the [latest release](https://github.com/Rateur/nutri-predict/releases/latest) receives fixes.

## What is already in place

Short-lived tokens with rotation, per-object access control, AES-256-GCM encryption of health data, a strict Content Security Policy, a non-root Docker image, and checks against the OWASP API and LLM Top 10. See [app/security.py](app/security.py) and the [skills matrix](docs/competences.md) (in French).

---

**Français.** Pour signaler une faille, n'ouvrez pas d'issue publique : utilisez le [signalement privé de GitHub](https://github.com/Rateur/nutri-predict/security/advisories/new). Réponse sous une semaine. Seule la dernière version reçoit des correctifs.
