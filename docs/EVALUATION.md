# Évaluation de la chaîne d'analyse (étape 7)

Le SDIS 86 et ses 1 555 plans d'eau mesurables (Vienne entière ; d'abord 709 dans le Sud-Vienne) ont été suivis par Sentinel-2 en 2025 et 2026. On n'a **aucune mesure terrain** pour l'instant : cette évaluation dit si les chiffres sont précis et cohérents, pas s'ils sont justes plan d'eau par plan d'eau. Ce sera le rôle de la tournée de `docs/VERIFICATION_TERRAIN.md`.

```
uv run souleau-evaluation 86      # -> data/analyse/evaluation_86.json
```

## En bref

| Contrôle | Résultat | Ce qu'on en tire |
|---|---|---|
| Répétabilité du satellite | ±5,5 points de taux par mesure ; 8 % des paires à plus de 20 points | mesure précise, mais une mesure sur 12 peut sauter : ne jamais décider sur un seul passage |
| Surface en eau 20 % du temps (INPE 2017-2022) | écart médian +2 % du contour, 6 % des plans d'eau à plus de 30 points | le haut de la plage (plein bord) est fiable |
| Surface en eau 80 % du temps (INPE) | +22 % du contour avec l'eau couverte, −5 % en eau libre seule | le bas de la plage dépend de l'eau couverte de végétation : c'est le point à vérifier sur le terrain |
| Hauteur de digue LiDAR / INPE | 46 barrages : −0,4 m en médiane (revanche), écart moyen 1,1 m, corrélation 0,86 | la profondeur au barrage est crédible ; elle a permis de corriger l'étape 5 |
| Sécheresse (réseau ONDE) | 94 stations : corrélation −0,94 entre la part de ruisseaux à sec et le niveau médian des plans d'eau | la baisse estivale vue par le satellite suit la sécheresse réelle |

## 1. Répétabilité du satellite

Le niveau d'une retenue bouge peu en 2 jours. On compare donc les mesures prises à 2 jours au plus d'écart, sur des images Sentinel-2 différentes (S2A, S2B, S2C) : 37 138 paires propres et 49 947 en comptant les mesures écartées par le filtre. L'écart type d'une mesure est estimé de façon robuste (MAD).

| | Paires | Écart type d'une mesure | 90 % des paires à moins de | Paires à plus de 20 points |
|---|---|---|---|---|
| Toutes, y compris aberrantes | 49 947 | 0,084 | 0,38 | 24 % |
| Propres (après le filtre de l'étape 4) | 37 138 | 0,055 | 0,18 | 8 % |

| Plein bord | Écart type | Paires à plus de 20 points |
|---|---|---|
| 3 000 à 5 000 m² | 0,072 | 11 % |
| 5 000 à 10 000 m² | 0,067 | 9 % |
| 10 000 à 20 000 m² | 0,057 | 7 % |
| 20 000 à 50 000 m² | 0,041 | 5 % |
| plus de 50 000 m² | 0,032 | 3 % |

| Eau sous la végétation | Écart type | σ supposé par la fusion |
|---|---|---|
| moins de 20 % | 0,029 | 0,10 |
| 20 à 50 % | 0,060 | 0,16 |
| plus de 50 % | 0,068 | 0,25 |

- Le filtre des aberrantes (étape 4) est utile : il divise par trois les sauts de plus de 20 points.
- Le seuil de 3 000 m² tient : même les plus petits plans d'eau gardent un bruit de ±7 points.
- L'eau sous la végétation rend la mesure 2,5 fois plus bruitée, ce qui justifie la baisse de confiance de l'étape 3.
- Le σ de la fusion (0,09 à 0,25) est 3 à 4 fois plus grand que le bruit mesuré. C'est voulu : il couvre aussi les erreurs systématiques (forme de la cuvette, eau couverte comptée à tort) que la répétabilité ne voit pas. Seul le terrain dira si cette marge est juste.

## 2. Cohérence avec l'INPE (surfaces en eau 2017-2022)

L'INPE donne pour chaque plan d'eau la surface en eau au moins 20 % du temps (`surf_20`) et au moins 80 % du temps (`surf_80`), calculées par l'IGN sur 2017-2022. On les compare à nos centiles 80 et 20 de 2025-2026, en part du contour.

| Comparaison | Écart médian | 10e à 90e centile | Écart de plus de 30 points |
|---|---|---|---|
| `surf_20` / notre P80 | +0,02 | −0,15 à +0,15 | 6 % |
| `surf_80` / notre P20 (eau libre et couverte) | +0,22 | 0,00 à +0,55 | 38 % |
| `surf_80` / notre P20 (eau libre seule) | −0,05 | −0,32 à +0,16 | 17 % |

- **Haut de la plage** : on retrouve l'INPE, ce qui confirme le plein bord.
- **Bas de la plage** : l'INPE ne compte que l'eau libre. Avec l'eau couverte, nos niveaux bas sont 22 points plus hauts ; en eau libre seule, 5 points plus bas. La vérité est entre les deux.

C'est la question ouverte de l'étape 4 : l'eau sous un tapis de végétation est-elle disponible pour un camion ? La tournée terrain doit trancher (relever la végétation flottante et la profondeur dessous).

## 3. Hauteur de digue LiDAR et INPE

L'INPE donne la hauteur de digue (`h_digba`) de 46 barrages dans la Vienne (23 dans le Sud-Vienne, qui ont servi à la mise au point). C'est une mesure indépendante des volumes qui ont servi au calage de l'étape 5.

| Version | Écart médian | Écart moyen | Corrélation |
|---|---|---|---|
| Première version : centile 2 d'un anneau de 25 m (Sud-Vienne, 23) | −2,8 m | 3,7 m | 0,13 |
| Version retenue (Sud-Vienne, 23) | −0,8 m | 1,4 m | 0,78 |
| Version retenue, Vienne entière (46) | −0,4 m | 1,1 m | 0,86 |

La première version ratait le pied des grands barrages, trop loin ou noyé dans le terrain plus haut. La version retenue mesure l'eau moins le pied aval. Elle est donc logiquement plus basse que la hauteur de digue (de la crête au pied), et l'écart de 0,4 à 0,8 m correspond à la revanche habituelle. Les 23 barrages ajoutés par le reste du département confirment le réglage sans l'avoir servi.

Cette correction a changé l'étape 5 : le coefficient V = c × A × h passe de 0,70 à 0,38. C'est la valeur attendue entre un cône (1/3) et un paraboloïde (1/2), et elle remplace un calage qui compensait une hauteur sous-estimée. Les capacités LiDAR valent maintenant 0,61 fois la loi générique en médiane.

## 4. Sécheresse : réseau ONDE (Hub'Eau)

Les agents de l'OFB notent chaque mois, de mai à septembre, si les petits cours d'eau coulent (réseau ONDE). 94 stations sont dans le département. Pour chaque campagne, on compare la part de ruisseaux à sec (écoulement non visible ou assec) au niveau des plans d'eau mesurés dans les 7 jours.

| Campagne | Ruisseaux à sec | Plans d'eau mesurés | Niveau médian | En rouge |
|---|---|---|---|---|
| 26/05/2025 | 0 % | 862 | 79 % | 5 % |
| 25/06/2025 | 12 % | 1 542 | 66 % | 10 % |
| 25/07/2025 | 15 % | 662 | 62 % | 17 % |
| 26/08/2025 | 21 % | 1 308 | 58 % | 20 % |
| 25/09/2025 | 10 % | 1 277 | 87 % | 9 % |
| 24/04/2026 | 1 % | 1 541 | 94 % | 3 % |
| 26/05/2026 | 5 % | 1 534 | 79 % | 5 % |
| 25/06/2026 | 20 % | 1 544 | 53 % | 21 % |
| 08/07/2026 | 26 % | 1 526 | 50 % | 23 % |
| 25/07/2026 | 29 % | 1 538 | 42 % | 30 % |
| 10/08/2026 | 30 % | 1 543 | 38 % | 35 % |
| 25/08/2026 | 30 % | 1 316 | 37 % | 38 % |
| 25/09/2026 | 31 % | 1 456 | 46 % | 33 % |
| 26/10/2026 | 22 % | 1 015 | 60 % | 33 % |

- La corrélation entre la part de ruisseaux à sec et le niveau médian est de −0,94 ; avec la part de plans d'eau en rouge, elle est de +0,95.
- Le satellite voit bien 2026 plus sèche que 2025, et la remontée de septembre 2025, que les ruisseaux montrent aussi.
- En local (calcul fait sur le Sud-Vienne), le signal est plus faible. De juillet à septembre, les plans d'eau à moins de 5 km d'un ruisseau à sec sont à 45 % en médiane, contre 54 % près d'un ruisseau qui coule. Une retenue dépend surtout de ses prélèvements et de sa digue, pas du ruisseau voisin.

Ce contrôle valide la tendance d'ensemble, pas chaque plan d'eau.

## 5. Relevés terrain (à venir)

`evaluation.terrain(releves)` note l'appli dès que des relevés sont saisis (`pct_appli`, `pct_terrain`). Il calcule la matrice de confusion vert / orange / rouge, l'erreur moyenne sur le taux et le taux de **faux verts** : vert dans l'appli, rouge sur place, l'erreur dangereuse pour les pompiers.

## Sources

- Contains modified Copernicus Sentinel data 2025-2026.
- INPE, LiDAR HD et Parcellaire Express (IGN).
- Observations ONDE, OFB, via Hub'Eau (hubeau.eaufrance.fr).
