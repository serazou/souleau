# Chaîne d'analyse SAOUL'EAU

Estime chaque semaine, pour chaque réserve, le volume restant, le taux de remplissage et la couleur affichée sur la carte, sans mesurer la profondeur. Voir la fiche architecture du projet.

Le code est dans `src/souleau/analyse/`, les tests dans `tests/analyse/`. Dépendances gérées par [uv](https://docs.astral.sh/uv/) :

```
uv sync
uv run pytest
```

| Étape | Module | État |
|---|---|---|
| 0. Socle : réglages, dépendances, tests | `config.py`, `pyproject.toml` | fait |
| 1. Taux de remplissage et couleur | `remplissage.py` | fait |
| 2. Courbe surface-volume | `volume.py` | fait |
| 3. Fusion pondérée | `fusion.py` | fait |
| 4. Surface en eau Sentinel-2 | `inpe.py`, `sentinel2.py`, `surfaces.py` | fait (Vienne entière : 1 555 plans d'eau, 4 dalles, 2025-2026) |
| 5. LiDAR HD IGN | `lidar.py`, `cuvettes.py` | fait (1 532 plans d'eau couverts, 1 217 capacités) |
| 6. Branchement dans l'appli | `export_appli.py`, `index.html` | fait (SDIS 86) |
| 7. Évaluation | `evaluation.py` | fait sans vérité terrain : voir `docs/EVALUATION.md` |

## Étape 1 : taux et couleur

- Taux restant ≈ (surface du jour / surface plein bord)^k, avec k = 1,75 par défaut et une fourchette de k = 1,5 (haut) à k = 2 (bas). 50 % de surface donnent 25 à 35 % du volume.
- Une surface supérieure à la surface plein bord compte comme 100 %.
- Couleur : vert ≥ 60 %, orange 25 à 59 %, rouge < 25 %, gris si le taux est inconnu ou si la donnée a plus de 30 jours.
- `statut_appli()` traduit la couleur dans les statuts de `index.html` (`full`, `low`, `dry`, `unk`).

Tous les seuils sont dans `config.py` : ce sont des hypothèses de départ, à recalibrer pendant le pilote.

## Étape 2 : courbe surface-volume

Toutes les méthodes partagent le même modèle de cuvette : A = c·(z − z_fond)^m, d'où V = A·(z − z_fond)/(m + 1) et taux = (A/A_plein)^k avec k = 1 + 1/m. Un cône donne k = 1,5, un paraboloïde k = 2 : c'est la fourchette de l'étape 1.

| Méthode | Fonction | Entrées | Incertitude de départ |
|---|---|---|---|
| LiDAR à sec | `capacite_lidar_sec` | courbe surface-altitude complète | ±10 % |
| Déclaration | `capacite_declaration` | volume connu, ou profondeur max (V = A·h·(k−1)/k) | ±20 % |
| Berges LiDAR | `capacite_berges` | au moins 4 couples (altitude, surface) au-dessus de l'eau | ±30 % |
| Loi générique | `capacite_loi_generique` | surface plein bord, V = a·A^b | ±35 % |

- `meilleure_capacite()` garde la méthode la plus précise disponible.
- `volume_du_jour()` multiplie la capacité par le taux et combine les deux incertitudes : celle de la capacité et celle de la forme de la cuvette (nulle si l'ajustement des berges a donné un k propre à la réserve).
- Ajustement des berges : m est borné entre 1 et 2. Sans cette borne, 3 % de bruit sur les surfaces donnait 18 à 42 % d'erreur médiane ; avec, environ 10 % (90 % des cas sous 17 à 34 %), cohérent avec l'hypothèse de ±30 %.
- **Coefficients de la loi générique provisoires** (`LOI_A`, `LOI_B` dans `config.py`) : choisis pour une profondeur moyenne d'environ 1 m à 1 000 m² et 2,5 m à 50 000 m². À remplacer par ceux de Marín-Comitre et al. (2021).

## Étape 3 : fusion pondérée

Toutes les observations deviennent un taux de remplissage (0 à 1) avec un écart type, en points de taux :

| Observation | Fonction | Écart type de départ |
|---|---|---|
| Satellite | `obs_satellite(date, surface_jour, surface_pleine, k=None)` | forme de la cuvette (k de 1,5 à 2) et erreur de 10 % sur la surface ; 0,05 au minimum |
| SMS 1 / 2 / 3 | `obs_sms(date, reponse)` | 100 %, 50 % ou 10 %, ±0,25 |
| Relevé pompier | `obs_pompier(date, taux)` | ±0,10 |

`fusionner(observations, maintenant, capacite=None)` :

1. ignore les observations de plus de 30 jours (sans observation : gris) ;
2. si un relevé pompier a moins de 48 h, le plus récent l'emporte ; sinon, si un SMS a moins de 15 jours, le plus récent l'emporte ;
3. sinon, moyenne des taux pondérée par 1/σ², où σ grandit avec l'âge (σ² = σ₀² + (0,01 × âge en jours)²) ;
4. donne le taux et sa fourchette (± σ), la confiance (haute si σ ≤ 0,10, moyenne si σ ≤ 0,20, sinon faible), la couleur, le statut de l'appli et, avec une capacité de l'étape 2, le volume en m³ et sa fourchette.

Exemple : un satellite « plein » d'hier et un SMS « presque vide » d'il y a 20 jours donnent 79 %. Le SMS n'est plus prioritaire, mais il compte encore pour environ un quart.

Toutes les valeurs (écarts types, vieillissement, seuils de confiance) sont dans `config.py`.

## Étape 4 : surface en eau Sentinel-2

```
uv run souleau-surfaces 86            # 5 plans d'eau tests, saisons 2025 et 2026 (avril-octobre)
uv run souleau-surfaces 86 --tous     # tous les plans d'eau mesurables
```

1. **Contours** : les 13 953 plans d'eau INPE dont le centre est dans le département (contour ADMIN EXPRESS de l'IGN ; d'abord mis au point sur 5 462 plans d'eau du Sud-Vienne), par le WFS de la Géoplateforme (`INPE:inpe`), mis en cache dans `data/cache/` (non versionné).
2. **Plans d'eau tests** : avant de traiter tous les plans d'eau, la chaîne est mise au point sur 5 plans d'eau qu'on peut vérifier à la main (à ne pas confondre avec la phase pilote du projet). Un plan d'eau par classe de taille (1 000-3 000, 3 000-10 000, 10 000-20 000, 20 000-50 000, 50 000-300 000 m²), retenue ou mare, entièrement dans la dalle 31TCM et visible par le satellite (`surf_20` INPE ≥ 50 % de la surface ; `surf_20` semble être la surface en eau au moins 20 % du temps sur 2017-2022). Liste dans `data/analyse/plans_tests_86.geojson`.
3. **Images** : Sentinel-2 L2A au format COG du bucket public AWS d'Element 84, listées directement dans le bucket (pas besoin du catalogue STAC ni de compte). Seule la fenêtre autour de chaque plan d'eau est lue. Les dalles à plus de 80 % de nuages sont ignorées.
4. **Mesure** : réflectance = valeur × 0,0001. **Le décalage de −0,1 annoncé dans la fiche n'est pas appliqué** : les COG l'ont déjà retiré (l'eau sombre vaut 200 à 300 en proche infrarouge), et l'appliquer rendait les réflectances négatives. Pixel en eau si NDWI > 0 et MNDWI > 0. Nuages, ombres, cirrus et absences de données masqués par la couche SCL ; date inutilisable si plus de 20 % du contour est masqué ; sinon la part masquée est supposée en eau dans la même proportion que la part visible.
5. **Nettoyage** : une mesure par plan d'eau et par jour (la moins masquée), puis filtre dans le temps : une mesure à plus de 15 points de la médiane de ses 3 voisines de chaque côté est marquée `aberrante` (ombres et voiles que SCL classe « non classé »).
6. **Plans d'eau mesurables** (`--tous`) : au moins 3 000 m² (30 pixels) et vus en eau par le satellite d'après l'INPE. Vienne entière : 1 555 plans d'eau sur 13 953 (Sud-Vienne seul : 791 sur 5 462, mais 81 % de la surface en eau). Les autres restent gris et dépendent du terrain (SMS, pompiers).
7. **Surface plein bord** (`plein_bord.py`) : 95e centile des surfaces propres sur toutes les saisons, plafonné à la surface INPE ; avec moins de 10 mesures, `surf_20` INPE, sinon le contour INPE.
8. **Sorties** dans `data/analyse/` (`<sel>` = `tests` ou `tous`) : `plans_<sel>_86.geojson`, `surfaces_<sel>_86.csv` (une ligne par plan d'eau et par jour ; compressé en `.csv.gz` avec `--tous`), `plein_bord_<sel>_86.csv`.

Pour traiter beaucoup de plans d'eau, chaque image est lue une seule fois, par blocs de 10 km qui contiennent des plans d'eau (`S2_BLOC_M`), au lieu d'une petite fenêtre par plan d'eau. Le département tient sur 4 dalles (`TUILES`) : 31TCM, 31TCN (grille UTM 31) et 30TYS, 30TYT (grille UTM 30, l'ouest). Chaque plan d'eau est mesuré sur la première dalle qui le contient entièrement. Les mesures de chaque image sont gardées dans `data/cache/s2_tous_86/<dalle>/` : un calcul interrompu reprend où il s'était arrêté (`--tuiles` pour ne lire qu'une dalle).

### Résultats sur avril-octobre 2026 (94 images, 77 jours)

Médiane mensuelle de la surface en eau, en % de la surface INPE, mesures aberrantes retirées :

| Plan d'eau test | Surface INPE | Avr | Mai | Juin | Juil | Août | Sept | Oct | Verdict |
|---|---|---|---|---|---|---|---|---|---|
| Lathus-Saint-Rémy | 2 145 m² (21 px) | 14 | 0 | 19 | 0 | 0 | 0 | 0 | trop petit |
| Mauprévoir | 5 705 m² | 70 | 72 | 70 | 72 | 63 | 56 | 42 | cohérent |
| Usson-du-Poitou | 14 017 m² | 58 | 55 | 43 | 34 | 2 | 16 | 16 | cohérent (presque à sec en août) |
| Mauprévoir | 26 760 m² | 89 | 64 | 53 | 58 | 57 | 51 | 54 | cohérent |
| Adriers | 69 720 m² | 40 | 8 | 0 | 35 | 32 | 32 | 27 | peu fiable |

### Limites constatées

- **Contour INPE ≠ surface plein bord** : même plein, un plan d'eau ne montre que 52 à 86 % de son contour INPE en eau libre (roselières, berges, pixels mixtes). D'où la surface plein bord observée : avec elle, les plans d'eau fiables sont à 85-100 % en avril, contre 38-81 % avec la surface INPE.

| Plan d'eau test | Surface INPE | Plein bord observé | Part du contour |
|---|---|---|---|
| Lathus-Saint-Rémy | 2 145 m² | 450 m² | 21 % |
| Mauprévoir | 5 705 m² | 4 400 m² | 77 % |
| Usson-du-Poitou | 14 017 m² | 9 025 m² | 64 % |
| Mauprévoir | 26 760 m² | 23 041 m² | 86 % |
| Adriers | 69 720 m² | 36 540 m² | 52 % |

- **Adriers à 0 % en mai-juin, deux années de suite (2025 et 2026)** : ce n'est pas une ombre mais probablement une végétation flottante saisonnière (nénuphars, algues) qui cache l'eau au satellite. Ces plans d'eau devront être repérés et signalés comme peu fiables à cette saison.
- **Ombres non détectées** : plusieurs dates de suite à Adriers (mai-juin) sont sombres dans toutes les bandes et classées « non classé » par SCL ; le filtre dans le temps ne les détecte pas quand elles se suivent.
- **Petits plans d'eau** : sous environ 3 000 m² (30 pixels), la mesure est trop bruitée.

### Tous les plans d'eau mesurables (Sud-Vienne, dalle 31TCM, 2025 et 2026)

709 plans d'eau, 176 images, 144 jours : 102 096 mesures, dont 63 039 utilisables et 6 744 marquées aberrantes. Environ 10 minutes de calcul.

- **Surface plein bord** : observée pour 656 plans d'eau ; 53 n'ont jamais été vus en eau malgré l'INPE (gris). En médiane, le plein bord observé ne fait que **52 % du contour INPE** (quartiles 30 % et 68 %) : utiliser le contour INPE aurait rendu la carte bien trop rouge.
- **Couleurs** (médiane mensuelle du taux, k = 1,75) :

| Mois | Vert | Orange | Rouge | Gris |
|---|---|---|---|---|
| avril 2025 | 69 % | 11 % | 13 % | 8 % |
| août 2025 | 26 % | 25 % | 41 % | 7 % |
| avril 2026 | 59 % | 13 % | 21 % | 7 % |
| août 2026 | 24 % | 24 % | 45 % | 7 % |
| octobre 2026 | 17 % | 20 % | 55 % | 8 % |

Ces couleurs étaient fausses : 13 à 21 % de plans d'eau rouges dès avril. Voir ci-dessous.

### Eau couverte de végétation (correction)

Sur l'orthophoto IGN, les 8 plans d'eau « rouges en avril deux années de suite » tirés au hasard contiennent tous de l'eau (`docs/img/plans_eau_rouges_avril.jpg`, contour INPE en jaune ; 4 plans d'eau verts en dernière ligne). Ce sont des eaux couvertes de végétation flottante ou d'algues, très fréquentes dans les retenues agricoles : vues du satellite, elles ressemblent à de la végétation (NDVI 0,3 à 0,7), et NDWI / MNDWI n'y voient pas d'eau. Le phénomène touche aussi des plans d'eau sains en été.

L'eau sous le tapis végétal continue d'absorber le moyen infrarouge (B11), pas une vase sèche :

| Cas | B11 médian (hors eau libre) | B11 du sol alentour |
|---|---|---|
| 8 plans d'eau couverts, avril 2026 | 0,06 à 0,10 | 0,17 à 0,21 |
| Retenue vraiment à sec (Usson-du-Poitou, août 2026) | 0,155 | 0,22 |

Un pixel compte donc aussi comme de l'eau (« eau couverte ») si B11 < 0,12 (`SEUIL_MIR_EAU_COUVERTE`). Le CSV garde le compte à part (`pixels_eau_couverte`).

Résultat sur les 709 plans d'eau :

| Mois | Vert | Orange | Rouge | Gris |
|---|---|---|---|---|
| avril 2025 | 96 % | 1 % | 2 % | 1 % |
| août 2025 | 41 % | 36 % | 22 % | 1 % |
| octobre 2025 | 79 % | 13 % | 7 % | 1 % |
| avril 2026 | 95 % | 1 % | 3 % | 1 % |
| août 2026 | 23 % | 40 % | 36 % | 1 % |
| octobre 2026 | 29 % | 30 % | 40 % | 1 % |

- Avril est maintenant cohérent (presque tous pleins) ; la baisse d'été est nette, plus forte en 2026 qu'en 2025, et en 2025 les plans d'eau remontent en automne.
- Le plein bord observé couvre maintenant 92 % du contour INPE en médiane ; seuls 6 plans d'eau n'ont jamais été vus en eau.
- Adriers n'a plus de 0 % en mai-juin.

**Limites à vérifier avant usage** :
- L'eau couverte représente en médiane 57 % des pixels d'eau : la mesure repose beaucoup sur ce seuil, calé sur 8 plans d'eau et un seul cas à sec.
- Une vase encore humide, une roselière ou un bord ombragé peuvent passer sous 0,12 et compter comme de l'eau : risque de **surestimer** l'eau restante (Usson-du-Poitou, presque vide en eau libre en août 2026, ressort à environ 40 %). C'est l'erreur la plus dangereuse pour les pompiers.
- En août, la couleur de 257 à 324 plans d'eau sur 703 dépend de ce critère (rouges en eau libre seule, pas avec l'eau couverte).
- **Fait** : dans la fusion, `obs_satellite(..., part_couverte=…)` ajoute jusqu'à ±0,25 d'écart type selon la part d'eau couverte (`SIGMA_EAU_COUVERTE`), ce qui baisse la confiance ; l'état porte `eau_couverte = True` (« eau peut-être surestimée ») quand la dernière mesure satellite retenue est couverte à plus de 50 %.
- **À faire** : la tournée de vérification de `docs/VERIFICATION_TERRAIN.md` (20 plans d'eau autour de Civaux, Queaux et Persac).

### Département entier (Vienne, 4 dalles, 2025 et 2026)

1 555 plans d'eau (31TCM 1 210, 30TYS 260, 30TYT 48, 31TCN 37), 722 images, 166 jours : 225 023 mesures, dont 132 004 utilisables et 21 020 marquées aberrantes. Environ une heure de calcul (8 images en parallèle).

- **Surface plein bord** : observée pour 1 545 plans d'eau ; 10 n'ont jamais été vus en eau. Elle couvre 93 % du contour INPE en médiane (quartiles 84 % et 97 %).
- L'eau couverte représente 53 % des pixels d'eau en médiane, comme dans le Sud-Vienne : la limite ci-dessus vaut pour tout le département.
- **Couleurs** (médiane mensuelle du taux, k = 1,75, eau couverte comprise) :

| Mois | Vert | Orange | Rouge | Gris |
|---|---|---|---|---|
| avril 2025 | 97 % | 1 % | 1 % | 1 % |
| août 2025 | 47 % | 34 % | 19 % | 1 % |
| octobre 2025 | 77 % | 12 % | 6 % | 6 % |
| avril 2026 | 95 % | 2 % | 2 % | 1 % |
| août 2026 | 25 % | 41 % | 34 % | 1 % |
| octobre 2026 | 36 % | 27 % | 33 % | 4 % |

Mêmes tendances que dans le Sud-Vienne : presque tout est plein en avril, la baisse d'été est plus forte en 2026.

## Étape 6 : branchement dans l'appli

```
uv run souleau-export 86
```

Lit `plans_tous_86.geojson`, `surfaces_tous_86.csv.gz` et `plein_bord_tous_86.csv`, et écrit deux niveaux de données (option « résumé + détail à la demande ») :

| Fichier | Contenu | Taille | Chargé |
|---|---|---|---|
| `data/analyse/appli_86.json` | les 1 555 plans d'eau : contour simplifié à 4 m, plein bord, capacité, et pour chaque passage depuis le 1er avril 2026 : jour, % de remplissage, % d'eau couverte, confiance (0 haute, 1 moyenne, 2 basse) | 1,6 Mo (≈ 410 Ko compressé) | au démarrage |
| `data/analyse/fiches_86/<id>.json` | attributs INPE, contour complet, plein bord, capacité et toute la série 2025-2026 (surface, eau libre, part couverte, part masquée, alerte) | 12 Mo au total, quelques Ko par plan d'eau | à l'ouverture de la fiche |

Dans l'appli (`index.html`), si `appli_<code>.json` existe, les plans d'eau réels remplacent les réserves naturelles simulées du département :
- couleur, niveau et volume du jour viennent du dernier passage Sentinel-2 avant la date simulée (jour 0 = 1er juin 2026) ;
- la fiche ajoute une section « Satellite Sentinel-2 » : niveau, capacité et sa source, plein bord observé contre contour INPE, part d'eau sous la végétation (message d'attention au-delà de 50 %, points creux sur la courbe), confiance ;
- le graphique « Saisons 2025 et 2026 » se charge à l'ouverture de la fiche.

Capacité : volume INPE quand il existe (23 plans d'eau, `capacite_inpe`, ±25 %), sinon loi générique (686). Sur ces 23 volumes, la loi générique surestime de 12 % en médiane (de 0,64 à 2,64 fois) ; un ajustement sur l'INPE donnerait V = 1,32·A^1,045 (×/÷ 1,44). Les coefficients `LOI_A` / `LOI_B` sont gardés tels quels en attendant le LiDAR (étape 5).

Restent simulés dans l'appli : accès, propriétaires, SMS, relevés pompiers, et les autres départements.

## Étape 5 : forme des cuvettes par le LiDAR HD IGN

```
uv run souleau-lidar 86
```

Lit le MNT LiDAR HD de l'IGN (0,5 m, Géoplateforme, WMS-R `IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93`) dans une fenêtre de 40 m autour de chaque contour, et la date de vol de la dalle (WFS `IGNF_LIDAR-HD_METADONNEE:metadata`). Écrit `data/analyse/lidar_tous_86.csv`. Les MNT (environ 1,6 Go pour la Vienne) restent dans `data/cache/lidar_86/`.

**Ce que voit le LiDAR.** Le laser ne traverse pas l'eau. Sous un plan d'eau, l'IGN remplit le MNT par une triangulation des points de rive, ce qui donne de grandes facettes parfaitement planes. Un vrai sol est rugueux à 0,5 m. L'eau est donc repérée par un laplacien nul (`LIDAR_LAPLACIEN_MAX`), et son niveau le jour du vol est la médiane de ces facettes. On monte ensuite l'eau par paliers de 10 cm, en suivant la zone inondée reliée au plan d'eau, jusqu'à ce qu'elle touche le bord de la fenêtre (débordement). Le point le plus bas du MNT lissé (médiane sur 2,5 m), dans un anneau de 2 à 38 m autour du contour, donne le pied de la digue.

**Trois cas** (`capacite_lidar`) :

| Cas | Méthode | Plans d'eau | Incertitude |
|---|---|---|---|
| Eau < 5 % du plein bord le jour du vol | `lidar_sec` : courbe surface-altitude mesurée du fond au plein bord | 3 | ±10 % |
| Eau entre 5 et 60 % du plein bord | `lidar_partiel` : fond découvert mesuré jusqu'au plein bord, partie encore en eau prolongée par l'ajustement A = c(z−z0)^m | 34 | ±25 % |
| Plein, digue ≥ 1 m | `lidar_digue` : V = 0,38 × A × h, h = niveau de l'eau − pied de digue | 1 180 | ±30 % |
| Plein, sans digue (plan d'eau creusé) ou courbe inutilisable | rien : loi générique | 315 | |
| Pas encore de LiDAR HD publié (extrême sud-est) | rien : loi générique | 23 | |

Les vols datent de février 2023 à mars 2024, en hiver : la plupart des retenues sont pleines (part d'eau médiane 88 % du plein bord). C'est pourquoi le cas « à sec », le plus précis, n'arrive presque jamais. La hauteur de digue va de 1,3 à 6,3 m (5e et 95e centiles), avec une médiane de 2,7 m.

**Calage et contrôle sur les 23 volumes INPE.**
- **Hauteur de digue contrôlée** sur les 23 hauteurs de digue INPE (`h_digba`, indépendantes des volumes ; étape 7). Le LiDAR donne 0,8 m de moins en médiane, ce qui correspond à la revanche entre l'eau et la crête. Écart moyen 1,4 m, corrélation 0,78. Une première version (centile 2 d'un anneau de 25 m) ratait le pied des grands barrages (corrélation 0,13) ; elle a été corrigée.
- Pour les 18 retenues pleines au vol, V_INPE / (A × h) a une médiane de 0,38 et des quartiles de 0,32 à 0,47. C'est ce coefficient qui est retenu (`LIDAR_DIGUE_COEF`), entre le cône (1/3) et le paraboloïde (1/2), comme attendu.
- Avec ce coefficient, 15 volumes INPE sur 18 sont retrouvés à ×/÷ 1,5 près, contre 11 sur 18 avec la loi générique (dispersion ×/÷ 1,43 contre 1,53). Le coefficient est calé sur ces mêmes plans d'eau.
- Pour les 4 retenues en partie vides au vol, le volume mesuré vaut 0,42, 0,66, 0,94 et 1,05 fois le volume INPE.
- Sur l'ensemble, la capacité LiDAR digue vaut en médiane 0,61 fois la loi générique (de 0,30 à 1,52 entre les 5e et 95e centiles) : les retenues de la zone sont moins profondes que ne le suppose la loi provisoire. La capacité LiDAR partielle vaut 0,39 fois la loi générique (16 cas).

**Dans l'appli.** L'export garde la capacité la plus précise : LiDAR à sec, puis LiDAR partiel, puis volume INPE, puis LiDAR digue, puis loi générique. Résultat sur la Vienne : 1 140 plans d'eau en `lidar_digue`, 3 en `lidar_sec`, 34 en `lidar_partiel`, 42 en `inpe` et 336 en `loi_generique`. Quand le LiDAR donne la forme de la cuvette (k), le taux de remplissage l'utilise. La fiche affiche un bloc « Relief LiDAR HD IGN » : date du vol, eau ce jour-là, hauteur de digue, capacité et méthode.

**Limites.**
- La hauteur de digue suppose une retenue en barrage, dont le fond près de la digue est au niveau du pied aval. Un plan d'eau creusé à flanc de pente aura une hauteur surestimée. Sur la Vienne entière, 71 plans d'eau dépassent 6 m (jusqu'à 19 m, plafonnés à 10 m dans le calcul) : des plans d'eau au bord des vallées de la Vienne, du Clain ou de la Creuse, à contrôler avant de s'y fier.
- Le coefficient 0,38 est calé sur 18 volumes INPE dont on ne connaît pas la précision.
- À vérifier au pilote : des relevés de profondeur sur quelques retenues de `docs/VERIFICATION_TERRAIN.md`.

## Statut foncier des plans d'eau

```
uv run souleau-proprietaires 86
```

Croise le contour INPE avec le cadastre (Parcellaire Express IGN, WFS de la Géoplateforme) et le fichier DGFiP des parcelles des personnes morales (situation 2024, data.economie.gouv.fr ; en cache dans `data/cache/dgfip/`). La part du contour couverte par chaque parcelle est calculée sur une grille de 1 m. Le statut retenu est celui qui couvre la plus grande part du contour. Écrit `data/analyse/proprietaires_tous_86.csv`.

| Statut | Règle | Plans d'eau |
|---|---|---|
| Public | parcelle d'une personne morale de groupe 1 à 4 ou 9 : État, Région, Département, Commune, établissements publics (dont intercommunalités, ONF) | 141 |
| Privé · personne morale | autre personne morale : SCI, SAS, GFA, SCEA, SARL, associations foncières, conservatoire d'espaces naturels… (le nom est connu) | 323 |
| Privé · particulier | parcelle absente du fichier : personne physique, nom non diffusé | 1 091 |

Il y a 18 plans d'eau mixtes : un deuxième statut y couvre au moins 20 % du contour.

**Limites.**
- La situation date de 2024.
- Le contour INPE peut déborder sur une parcelle voisine.
- Les associations foncières de remembrement, qui sont des établissements publics, sont classées en personnes morales privées (groupe DGFiP 0).

**Dans l'appli.** Les plans d'eau INPE n'ont jamais été déclarés par personne. Ils sortent donc du circuit de validation : pas de niveaux « déclarée / vérifiée / reconnue », pas d'étoile, pas de demande de confirmation par SMS. Leur fiche affiche le statut et le propriétaire (ou « particulier, nom non diffusé », avec contact via la mairie), ainsi que les parcelles. Le circuit de validation reste en place pour les réserves déclarées par les agriculteurs.
