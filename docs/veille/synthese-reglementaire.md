# Synthèse de veille réglementaire — AI Act et données de santé

Mise à jour : 22 décembre 2026 (omnibus IA) ; le reste a été vérifié le 5 décembre 2026 (liens en fin de section).

## 1. AI Act (règlement (UE) 2024/1689) : où en est-on fin 2026 ?

- **En vigueur depuis le 1er août 2024**, avec une application par étapes : pratiques interdites depuis le 2 février 2025,
  modèles d'IA à usage général (GPAI) depuis le 2 août 2025, contrôle par le Bureau de l'IA et les autorités nationales
  depuis le 2 août 2026.
- **Transparence (article 50) applicable depuis le 2 août 2026** : un chatbot doit informer l'utilisateur qu'il échange
  avec une IA. La lettre d'information EU AI Act Newsletter n° 108 (12/08/2026) rapporte que la Commission a confirmé
  l'entrée en application de ces règles de transparence.
- **Omnibus IA** : le règlement (UE) 2026/1744 du 8 juillet 2026, publié au Journal officiel le 24 juillet, en vigueur depuis
  le **27 juillet 2026**, modifie l'AI Act. Les règles du haut risque s'appliquent au **2 décembre 2027** (annexe III) et au
  **2 août 2028** (IA intégrée à des produits réglementés) : article 113 modifié.
- **Ce que l'omnibus ne change pas pour NutriPredict** : la transparence des chatbots reste applicable depuis le 2 août 2026.
  Le délai jusqu'au 2 décembre 2026 (article 111, paragraphe 4) ne concernait que le marquage lisible par une machine des
  contenus générés (art. 50.2), pour les systèmes déjà sur le marché.
- **Lignes directrices de la Commission sur l'article 50** (publiées le 20 juillet 2026, version C(2026) 7702 du 5 novembre) :
  l'information doit être claire **dès le début de la première interaction** ; une mention écrite au lancement de la
  conversation, complétée par une étiquette visible, fait partie des exemples donnés. Le texte généré entre dans le champ du
  marquage ; les réponses d'un chatbot n'y sont pas citées parmi les exclusions.

**Classement de NutriPredict** : application de bien-être, sans finalité médicale (ni diagnostic, ni traitement).
Elle n'entre pas dans l'annexe III (haut risque) et n'est pas un dispositif médical au sens du règlement (UE) 2017/745.
C'est un système à **risque limité** : obligation de transparence.

**Ce que le projet fait** :
- chaque réponse du chatbot indique son mode (« IA générative (nom du modèle) », « réponse calculée sans IA générative »,
  « garde-fou santé ») et porte une mention d'information ;
- la page « Le modèle » publie la fiche du modèle (performances, limites, erreurs par sous-groupe) ;
- les réponses de l'API portent leur origine sous une forme lisible par une machine (`mode`, `modele`) ; avant une mise sur le
  marché, il faudrait choisir une technique de marquage reconnue par le code de bonnes pratiques européen ;
- le chatbot n'émet aucun diagnostic et oriente vers un professionnel dans les situations sensibles.

## 2. RGPD : des données de santé

- Le poids, les mensurations et les objectifs liés à une personne sont des **données concernant la santé** (art. 4.15 et 9).
  Leur traitement suppose une exception de l'article 9.2 : ici le **consentement explicite** (case non pré-cochée,
  horodatée en base).
- Hébergement : un hébergement certifié **HDS** (art. L.1111-8 du Code de la santé publique) serait requis pour une mise
  en production réelle avec des données de personnes ; la démonstration n'utilise que des profils fictifs.
- **Guide CNIL – HAS « IA en contexte de soins »** (publié le 27/11/2026) : onze fiches sur le cycle de vie d'un système
  d'IA (information des usagers, consentement et droits, supervision humaine, traçabilité des usages et des résultats).
  Il vise d'abord les professionnels et organisations de santé ; NutriPredict n'en est pas un, mais ses fiches servent
  de grille de bonnes pratiques.

**Ce que le projet fait** : chiffrement AES-256-GCM des mesures, registre des traitements, durées de conservation et
purge automatique, export et effacement en libre-service, journal des prédictions anonyme, aucune donnée d'identité
transmise au fournisseur du LLM.

## 3. Points à surveiller

| Sujet | Échéance | Action prévue |
|---|---|---|
| Marquage lisible par une machine des textes générés (art. 50.2) | applicable | Suivre le code de bonnes pratiques et choisir une technique avant toute mise sur le marché |
| Contenu détaillé du guide CNIL – HAS (PDF) | lecture prévue semaine 50 | Comparer la fiche « Information des usagers » à l'interface |

## Sources

- Règlement (UE) 2024/1689 (AI Act), EUR-Lex : https://eur-lex.europa.eu/eli/reg/2024/1689/oj
- Règlement (UE) 2026/1744 (omnibus IA), EUR-Lex : https://eur-lex.europa.eu/eli/reg/2026/1744/oj
- AI Act consolidé au 27 juillet 2026, service d'assistance de la Commission : https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-113 et https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-111
- Commission européenne, lignes directrices sur l'article 50, C(2026) 7702 : https://digital-strategy.ec.europa.eu/en/library/guidelines-transparency-obligations-providers-and-deployers-ai-systems
- Commission européenne, « AI Omnibus enters into force » (mise à jour du 31/07/2026) : https://digital-strategy.ec.europa.eu/en/news/ai-omnibus-enters-force
- Commission européenne, règles de transparence en bref (29/07/2026) : https://digital-strategy.ec.europa.eu/en/factpages/quick-facts-transparency-rules-ai-systems
- EU AI Act Newsletter n° 108, « Enforcement » (12/08/2026) : https://artificialintelligenceact.substack.com/p/the-eu-ai-act-newsletter-108-enforcement
- EU AI Act Newsletter n° 115 (24/11/2026) : https://artificialintelligenceact.substack.com/p/the-eu-ai-act-newsletter-115-global
- CNIL, « IA en contexte de soins : accompagner le bon usage avec le guide CNIL et HAS » (27/11/2026) : https://www.cnil.fr/fr/ia-en-soins-guide-has-cnil
- CNIL, applications mobiles en santé et protection des données : https://www.cnil.fr/fr/applications-mobiles-en-sante-et-protection-des-donnees-personnelles-les-questions-se-poser
