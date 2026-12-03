# Évaluation de la chaîne d'analyse (étape 7)

Le SDIS 86 et ses 709 plans d'eau du Sud-Vienne ont été suivis par Sentinel-2 en 2025 et 2026. On n'a **aucune mesure terrain** pour l'instant : cette évaluation dit si les chiffres sont précis et cohérents, pas s'ils sont justes plan d'eau par plan d'eau. Ce sera le rôle de la tournée de `docs/VERIFICATION_TERRAIN.md`.

```
uv run souleau-evaluation 86      # -> data/analyse/evaluation_86.json
```

## En bref

| Contrôle | Résultat | Ce qu'on en tire |
|---|---|---|
| Répétabilité du satellite | ±5,5 points de taux par mesure ; 8 % des paires à plus de 20 points | mesure précise, mais une mesure sur 12 peut sauter : ne jamais décider sur un seul passage |
| Surface en eau 20 % du temps (INPE 2017-2022) | écart médian +2 % du contour, 5 % des plans d'eau à plus de 30 points | le haut de la plage (plein bord) est fiable |
| Surface en eau 80 % du temps (INPE) | +19 % du contour avec l'eau couverte, −7 % en eau libre seule | le bas de la plage dépend de l'eau couverte de végétation : c'est le point à vérifier sur le terrain |
| Hauteur de digue LiDAR / INPE | −0,8 m en médiane (revanche), écart moyen 1,4 m, corrélation 0,78 | la profondeur au barrage est crédible ; elle a permis de corriger l'étape 5 |
| Sécheresse (réseau ONDE) | corrélation −0,93 entre la part de ruisseaux à sec et le niveau médian des plans d'eau | la baisse estivale vue par le satellite suit la sécheresse réelle |

## 1. Répétabilité du satellite

Le niveau d'une retenue bouge peu en 2 jours. On compare donc les mesures prises à 2 jours au plus d'écart, sur des images Sentinel-2 différentes (S2A, S2B, S2C) : 17 860 paires propres et 23 870 en comptant les mesures écartées par le filtre. L'écart type d'une mesure est estimé de façon robuste (MAD).

| | Paires | Écart type d'une mesure | 90 % des paires à moins de | Paires à plus de 20 points |
|---|---|---|---|---|
| Toutes, y compris aberrantes | 23 870 | 0,085 | 0,38 | 24 % |
| Propres (après le filtre de l'étape 4) | 17 860 | 0,055 | 0,19 | 8 % |

| Plein bord | Écart type | Paires à plus de 20 points |
|---|---|---|
| 3 000 à 5 000 m² | 0,066 | 10 % |
| 5 000 à 10 000 m² | 0,068 | 9 % |
| 10 000 à 20 000 m² | 0,061 | 8 % |
| 20 000 à 50 000 m² | 0,043 | 6 % |
| plus de 50 000 m² | 0,035 | 4 % |

| Eau sous la végétation | Écart type | σ supposé par la fusion |
|---|---|---|
| moins de 20 % | 0,028 | 0,09 |
| 20 à 50 % | 0,064 | 0,16 |
| plus de 50 % | 0,069 | 0,25 |

- Le filtre des aberrantes (étape 4) est utile : il divise par trois les sauts de plus de 20 points.
- Le seuil de 3 000 m² tient : même les plus petits plans d'eau gardent un bruit de ±7 points.
- L'eau sous la végétation rend la mesure 2,5 fois plus bruitée, ce qui justifie la baisse de confiance de l'étape 3.
- Le σ de la fusion (0,09 à 0,25) est 3 à 4 fois plus grand que le bruit mesuré. C'est voulu : il couvre aussi les erreurs systématiques (forme de la cuvette, eau couverte comptée à tort) que la répétabilité ne voit pas. Seul le terrain dira si cette marge est juste.

## 2. Cohérence avec l'INPE (surfaces en eau 2017-2022)

L'INPE donne pour chaque plan d'eau la surface en eau au moins 20 % du temps (`surf_20`) et au moins 80 % du temps (`surf_80`), calculées par l'IGN sur 2017-2022. On les compare à nos centiles 80 et 20 de 2025-2026, en part du contour.

| Comparaison | Écart médian | 10e à 90e centile | Écart de plus de 30 points |
|---|---|---|---|
| `surf_20` / notre P80 | +0,02 | −0,17 à +0,13 | 5 % |
| `surf_80` / notre P20 (eau libre et couverte) | +0,19 | −0,03 à +0,52 | 32 % |
| `surf_80` / notre P20 (eau libre seule) | −0,07 | −0,35 à +0,15 | 20 % |

- **Haut de la plage** : on retrouve l'INPE, ce qui confirme le plein bord.
- **Bas de la plage** : l'INPE ne compte que l'eau libre. Avec l'eau couverte, nos niveaux bas sont 19 points plus hauts ; en eau libre seule, 7 points plus bas. La vérité est entre les deux.

C'est la question ouverte de l'étape 4 : l'eau sous un tapis de végétation est-elle disponible pour un camion ? La tournée terrain doit trancher (relever la végétation flottante et la profondeur dessous).

## 3. Hauteur de digue LiDAR et INPE

L'INPE donne la hauteur de digue (`h_digba`) de 23 barrages. C'est une mesure indépendante des volumes qui ont servi au calage de l'étape 5.

| Version | Écart médian | Écart moyen | Corrélation |
|---|---|---|---|
| Première version : centile 2 d'un anneau de 25 m | −2,8 m | 3,7 m | 0,13 |
| Version retenue : point bas du MNT lissé, anneau de 38 m | −0,8 m | 1,4 m | 0,78 |

La première version ratait le pied des grands barrages, trop loin ou noyé dans le terrain plus haut. La version retenue mesure l'eau moins le pied aval. Elle est donc logiquement plus basse que la hauteur de digue (de la crête au pied), et l'écart de 0,8 m correspond à la revanche habituelle.

Cette correction a changé l'étape 5 : le coefficient V = c × A × h passe de 0,70 à 0,38. C'est la valeur attendue entre un cône (1/3) et un paraboloïde (1/2), et elle remplace un calage qui compensait une hauteur sous-estimée. Les capacités LiDAR valent maintenant 0,61 fois la loi générique en médiane.

## 4. Sécheresse : réseau ONDE (Hub'Eau)

Les agents de l'OFB notent chaque mois, de mai à septembre, si les petits cours d'eau coulent (réseau ONDE). 29 stations sont dans la zone. Pour chaque campagne, on compare la part de ruisseaux à sec (écoulement non visible ou assec) au niveau des plans d'eau mesurés dans les 7 jours.

| Campagne | Ruisseaux à sec | Plans d'eau mesurés | Niveau médian | En rouge |
|---|---|---|---|---|
| 26/05/2025 | 0 % | 366 | 77 % | 5 % |
| 25/06/2025 | 17 % | 702 | 64 % | 10 % |
| 25/07/2025 | 21 % | 270 | 62 % | 20 % |
| 26/08/2025 | 31 % | 640 | 54 % | 22 % |
| 25/09/2025 | 17 % | 599 | 84 % | 10 % |
| 24/04/2026 | 0 % | 703 | 96 % | 3 % |
| 26/05/2026 | 3 % | 699 | 76 % | 5 % |
| 25/06/2026 | 31 % | 703 | 51 % | 22 % |
| 08/07/2026 | 38 % | 700 | 49 % | 25 % |
| 25/07/2026 | 41 % | 703 | 41 % | 33 % |
| 10/08/2026 | 41 % | 702 | 38 % | 37 % |
| 25/08/2026 | 38 % | 689 | 37 % | 37 % |
| 25/09/2026 | 41 % | 663 | 38 % | 38 % |
| 26/10/2026 | 31 % | 433 | 43 % | 42 % |

- La corrélation entre la part de ruisseaux à sec et le niveau médian est de −0,93 ; avec la part de plans d'eau en rouge, elle est de +0,91.
- Le satellite voit bien 2026 plus sèche que 2025, et la remontée de septembre 2025, que les ruisseaux montrent aussi.
- En local, le signal est plus faible. De juillet à septembre, les plans d'eau à moins de 5 km d'un ruisseau à sec sont à 45 % en médiane, contre 54 % près d'un ruisseau qui coule. Une retenue dépend surtout de ses prélèvements et de sa digue, pas du ruisseau voisin.

Ce contrôle valide la tendance d'ensemble, pas chaque plan d'eau.

## 5. Relevés terrain (à venir)

`evaluation.terrain(releves)` note l'appli dès que des relevés sont saisis (`pct_appli`, `pct_terrain`). Il calcule la matrice de confusion vert / orange / rouge, l'erreur moyenne sur le taux et le taux de **faux verts** : vert dans l'appli, rouge sur place, l'erreur dangereuse pour les pompiers.

## Sources

- Contains modified Copernicus Sentinel data 2025-2026.
- INPE, LiDAR HD et Parcellaire Express (IGN).
- Observations ONDE, OFB, via Hub'Eau (hubeau.eaufrance.fr).
