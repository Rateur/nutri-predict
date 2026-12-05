-- Produits vendus en France les plus scannés, avec leurs valeurs nutritionnelles pour 100 g.
-- Source : export Parquet Open Food Facts (~4,8 millions de produits, ~6 Go) lu à distance par DuckDB.
--
-- Choix et optimisations (C2) :
-- * Lecture en colonnes : seules les colonnes citées sont téléchargées (requêtes HTTP par plage),
--   on ne rapatrie jamais le fichier entier.
-- * Le filtre sur countries_tags est appliqué pendant le scan, avant le tri.
-- * obsolete / no_nutrition_data écartent les fiches inutilisables dès la source.
-- * Le tri par nombre de scans uniques garde les produits réellement consommés ; LIMIT borne le volume.
-- * list_filter extrait un nutriment précis du tableau de structures `nutriments`
--   (une ligne par produit, pas de jointure ni de dépivotage coûteux).
SELECT
    code,
    coalesce(list_filter(product_name, lambda x: x.lang = 'fr')[1].text, product_name[1].text) AS name,
    brands,
    food_groups_tags[-1]                                              AS food_group,
    nutriscore_grade,
    nova_group,
    unique_scans_n,
    list_filter(nutriments, lambda n: n.name = 'energy-kcal')[1]."100g"   AS kcal,
    list_filter(nutriments, lambda n: n.name = 'proteins')[1]."100g"      AS protein_g,
    list_filter(nutriments, lambda n: n.name = 'carbohydrates')[1]."100g" AS carbs_g,
    list_filter(nutriments, lambda n: n.name = 'fat')[1]."100g"           AS fat_g,
    list_filter(nutriments, lambda n: n.name = 'sugars')[1]."100g"        AS sugars_g,
    list_filter(nutriments, lambda n: n.name = 'fiber')[1]."100g"         AS fiber_g,
    list_filter(nutriments, lambda n: n.name = 'saturated-fat')[1]."100g" AS sat_fat_g,
    list_filter(nutriments, lambda n: n.name = 'salt')[1]."100g"          AS salt_g
FROM read_parquet($source)
WHERE list_contains(countries_tags, 'en:france')
  AND coalesce(obsolete, false) = false
  AND coalesce(no_nutrition_data, false) = false
  AND unique_scans_n IS NOT NULL
ORDER BY unique_scans_n DESC
LIMIT $limit
