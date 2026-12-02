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
| 2. Courbe surface-volume | à venir | |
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
