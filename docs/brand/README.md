# Identité visuelle

## Le symbole

Une feuille pleine. Sa nervure, découpée en creux, part en zigzag comme des pesées brutes, puis se redresse et finit
sur un point jaune d'œuf : la vraie valeur, trouvée. C'est ce que fait le filtre de Kalman de NutriPredict.

| Fichier | Usage |
|---|---|
| `logo-horizontal.svg` | Logotype sur fond clair : en-têtes, README, documents |
| `logo-horizontal-dark.svg` | Logotype sur fond vert-900 ou sombre |
| `logo-mark.svg` | Symbole seul, à partir de 24 px |
| `logo-square.svg` | Icône d'application et avatar (réseaux) ; `icon-512.png`, `icon-192.png`, `icon-180.png` (Apple, opaque) |
| `favicon.svg` | Onglets et très petites tailles : sans le point, nervure élargie, version sombre automatique |

Marge autour du symbole : au moins la largeur du point jaune. Ne pas déformer, recolorer, ni ajouter d'ombre ou de
contour. Pas de croix verte ni de caducée : la croix est une marque réservée aux pharmaciens.

Le mot est en Schibsted Grotesk ExtraBold (SIL Open Font License), converti en tracés par `build_brand.py` :
il s'affiche à l'identique sans la police.

## Palette « Persil & jaune d'œuf »

Une seule gamme de verts glisse du vert herbe (clairs) au vert clinique (foncés) : nourriture saine et confiance
médicale. Le jaune d'œuf est le seul accent : un aliment, et une couleur qui reste distincte pour les daltoniens.

| Rôle | Couleur | Contraste |
|---|---|---|
| Fond | `#F9FAF6` | encre dessus 15,8:1 |
| Surface | `#FFFFFF` | |
| Encre (texte) | `#13221A` | 16,5:1 sur blanc |
| Texte secondaire | `#55625A` | 6,1:1 sur le fond |
| Bordure décorative | `#D9E1D5` | |
| Bordure de champ | `#869483` | 3,2:1 (minimum 3:1 pour un composant) |
| Vert 50 · 100 · 200 · 300 | `#F3F8F1` · `#E3EFDF` · `#C6E0BF` · `#9CCB93` | fonds, bande d'incertitude, survols |
| Vert 400 · 500 | `#6AAE62` · `#3D8F43` | illustrations, texte de 24 px et plus |
| **Vert 600, principal** | **`#2B7534`** | blanc dessus 5,7:1 |
| Vert 700 · 800 · 900 | `#205C29` · `#17421F` · `#0F2A15` | liens (7,6:1), titres, aplats sombres |
| **Jaune d'œuf, accent** | **`#F2B33D`** | en aplat seulement : encre dessus 8,9:1, sur vert-900 8,3:1 |
| Safran · texte jaune | `#B97A0A` · `#7A4D00` | trait sur blanc · texte (6,9:1) |
| Succès · avertissement · danger · information | `#0B7A61` · `#A84D07` · `#B42318` · `#1D5EA8` | toujours avec un mot ou une icône |

Règles : le texte courant est toujours à l'encre ; le jaune d'œuf ne sert jamais de texte sur fond clair ; aucune
échelle maison du vert à l'orange (on la confondrait avec le Nutri-Score).

Sources : rôles des pas d'après Radix Colors, gris teintés inspirés de ses gammes sage et olive ; contrastes calculés
avec la formule WCAG 2.x.

## Typographie

- Site de présentation et logotype : Schibsted Grotesk (400, 600, 800), hébergée sur le site, aucune requête à un tiers.
- Application : polices système (aucune police web : sobriété), même encre et mêmes verts.

## Images

Gravures de l'album Vilmorin-Andrieux (1883-1904, domaine public), passées en bichromie vert et papier, comme une
impression deux couleurs. Les captures de l'application restent en couleurs réelles.
