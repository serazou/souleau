# Vérification terrain : l'« eau couverte » est-elle de l'eau ?

## Pourquoi

Le satellite voit mal l'eau couverte de végétation flottante ou d'algues. Depuis l'ajout du critère « eau couverte » (moyen infrarouge B11 < 0,12, voir `ANALYSE.md`), les plans d'eau couverts ne sont plus faussement rouges. Mais ce critère n'a été calé que sur 8 plans d'eau et un seul cas à sec, et il pourrait compter de la vase humide ou une roselière comme de l'eau, donc **annoncer de l'eau qui n'existe pas**.

L'enjeu est grand : en août, la couleur de 257 à 324 plans d'eau sur 703 (36 à 46 %) dépend de ce critère (rouge en eau libre seule, orange ou vert avec l'eau couverte).

## La tournée

20 plans d'eau d'au moins 5 000 m², dans un rayon de 12 km autour de Civaux / Queaux / Persac, dans l'ordre d'une tournée (environ 81 km à vol d'oiseau) :

- **16 douteux** : rouges en eau libre seule, pas avec l'eau couverte ; choisis pour couvrir toute la plage de part d'eau couverte (22 à 100 %).
- **2 témoins pleins** : beaucoup d'eau libre, peu d'eau couverte. Le satellite devrait avoir raison.
- **2 témoins bas** : vus à 0 % en août et en octobre. Vraiment vides, ou eau invisible ?

Taux de remplissage vu par satellite, « total » (eau libre + couverte) / « eau libre seule » :

| N° | Type | Commune | Surface INPE (m²) | Août 2026 total / libre | Oct. 2026 total / libre | Part couverte oct. | Liens |
|---|---|---|---|---|---|---|---|
| 1 | douteux | Civaux | 14 972 | 65 % / 8 % | 91 % / 6 % | 78 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.66581,46.45178&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.45178,0.66581) |
| 2 | témoin plein | Civaux | 26 472 | 73 % / 68 % | 92 % / 74 % | 9 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.66420,46.44319&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.44319,0.66420) |
| 3 | douteux | Civaux | 9 428 | 58 % / 15 % | 90 % / 9 % | 71 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.67481,46.44067&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.44067,0.67481) |
| 4 | douteux | Mazerolles | 11 210 | 79 % / 2 % | 80 % / 0 % | 96 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.68552,46.41205&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.41205,0.68552) |
| 5 | douteux | Verrières | 21 431 | 27 % / 17 % | 34 % / 12 % | 46 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.62745,46.42060&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.42060,0.62745) |
| 6 | douteux | Verrières | 13 513 | 68 % / 14 % | 97 % / 17 % | 63 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.59551,46.41603&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.41603,0.59551) |
| 7 | douteux | Queaux | 17 662 | 58 % / 1 % | 71 % / 4 % | 80 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.65613,46.33959&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.33959,0.65613) |
| 8 | douteux | Persac | 12 475 | 48 % / 12 % | 60 % / 18 % | 50 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.69505,46.34926&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.34926,0.69505) |
| 9 | témoin bas | Persac | 8 598 | 0 % / 0 % | 0 % / 0 % | 0 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.75514,46.37016&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.37016,0.75514) |
| 10 | témoin bas | Persac | 44 298 | 0 % / 0 % | 0 % / 0 % | 0 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.76316,46.35779&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.35779,0.76316) |
| 11 | douteux | Moulismes | 7 927 | 54 % / 43 % | 63 % / 21 % | 54 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.79813,46.33178&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.33178,0.79813) |
| 12 | douteux | Adriers | 10 176 | 57 % / 4 % | 52 % / 2 % | 84 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.80318,46.28319&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.28319,0.80318) |
| 13 | douteux | Moussac | 15 366 | 48 % / 4 % | 34 % / 0 % | 100 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.70743,46.27474&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.27474,0.70743) |
| 14 | douteux | Moussac | 5 321 | 55 % / 0 % | 78 % / 0 % | 100 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.68547,46.26832&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.26832,0.68547) |
| 15 | douteux | Queaux | 9 654 | 48 % / 0 % | 57 % / 0 % | 100 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.63929,46.30622&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.30622,0.63929) |
| 16 | douteux | Queaux | 13 398 | 53 % / 23 % | 51 % / 23 % | 37 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.62705,46.31230&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.31230,0.62705) |
| 17 | douteux | Queaux | 28 054 | 41 % / 24 % | 38 % / 24 % | 22 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.61507,46.32023&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.32023,0.61507) |
| 18 | douteux | Usson-du-Poitou | 14 017 | 41 % / 0 % | 27 % / 1 % | 89 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.58205,46.30735&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.30735,0.58205) |
| 19 | témoin plein | Bouresse | 9 978 | 77 % / 73 % | 82 % / 64 % | 18 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.57671,46.31972&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.31972,0.57671) |
| 20 | douteux | Sillars | 18 781 | 13 % / 0 % | 31 % / 0 % | 100 % | [carte](https://www.geoportail.gouv.fr/carte?c=0.76096,46.42327&z=18&l0=ORTHOIMAGERY.ORTHOPHOTOS::GEOPORTAIL:OGC:WMTS(1)&permalink=yes) · [itinéraire](https://www.google.com/maps/dir/?api=1&destination=46.42327,0.76096) |

Fichiers : `data/analyse/verification_terrain_86.csv` (s'importe dans Google My Maps ou un GPS) et `data/analyse/verification_terrain_86.geojson` (contours et points, pour QGIS).

## Avant de partir

1. **Autorisation** : ce sont surtout des retenues privées. Prévenir ou demander l'accord du propriétaire ; ne pas entrer sans accord (c'est aussi l'occasion de tester la relation avec les agriculteurs).
2. **Date** : les chiffres ci-dessus datent d'août et d'octobre 2026 ; les pluies d'automne ont pu tout changer. Donner la date de la visite : je recalcule l'état satellite des 20 plans d'eau sur les images les plus proches (une image tous les 2 à 3 jours, si pas de nuages).
3. **Saison** : en hiver, la végétation flottante régresse. Une visite maintenant vérifie déjà le critère sur les plans d'eau encore couverts ; une seconde tournée en **juillet-août 2027**, au plus fort de la végétation et des baisses, sera la vraie validation.

## Fiche de relevé (une par plan d'eau)

| Champ | À noter |
|---|---|
| N°, date, heure | |
| Eau libre visible | part de la surface du contour en eau libre : 0, 25, 50, 75, 100 % |
| Végétation flottante | aucune / lentilles d'eau / algues / nénuphars / autre ; part de la surface couverte |
| Sous la végétation | eau (enfoncer un bâton depuis la berge) / vase humide / sol sec |
| Roselière, berges végétalisées | part du contour |
| Vase exposée | aucune / humide / sèche ; largeur de la bande |
| Niveau estimé | % du plein bord (repères : laisses, traces sur les berges, végétation des berges) |
| Accès camion | oui / non ; distance au chemin le plus proche (bonus pour l'appli) |
| Photos | une vue d'ensemble depuis la berge, une en gros plan de la surface |

## Ce qu'on en tirera

- Pour chaque plan d'eau : taux satellite (total et eau libre) contre niveau estimé sur place.
- Si l'eau couverte est bien de l'eau sur les douteux, le critère est validé ; sinon, on resserre le seuil B11 (ou on ne garde l'eau couverte qu'au-dessus d'une part de végétation), et on recalcule.
- L'objectif du pilote reste 8 plans d'eau sur 10 dans la bonne couleur.
