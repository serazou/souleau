# Chaîne d'analyse SAOUL'EAU

Estime chaque semaine, pour chaque réserve, le volume restant, le taux de remplissage et la couleur affichée sur la carte, sans mesurer la profondeur. Voir la fiche architecture du projet.

```
python3 -m pip install -r analyse/requirements.txt
python3 -m pytest analyse
```

| Étape | Module | État |
|---|---|---|
| 0. Socle : réglages, dépendances, tests | `config.py`, `requirements.txt` | fait |
| 1. Taux de remplissage et couleur | `remplissage.py` | fait |
| 2. Courbe surface-volume | `volume.py` | fait |
| 3. Fusion pondérée | à venir | |
| 4. Surface en eau Sentinel-2 | à venir | |
| 5. LiDAR HD IGN | à venir | |
| 6. Branchement dans l'appli | à venir | |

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
