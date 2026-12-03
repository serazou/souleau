# Le parcours des données — SAOUL'EAU (démo)

De la donnée brute à l'écran. Chaque brique est **réelle** (utilisée telle quelle aujourd'hui), **simulée** (fabriquée pour la démo) ou **prévue** (branchée en production). Le même schéma est visible dans l'application via le bouton **« Comment ça marche »** du bandeau démo.

```mermaid
flowchart LR
  subgraph E["ENTRÉES"]
    direction TB
    E1["OpenStreetMap<br/>bornes, plans d'eau"]
    E2["IGN Géoplateforme<br/>fond + ortho"]
    E3["Sentinel-2<br/>images satellite"]
    E4["LiDAR HD<br/>relief"]
    E5["Agriculteurs<br/>déclarations + SMS"]
    E6["Mairies<br/>contrôles CSV"]
  end
  subgraph T["TRAITEMENTS"]
    direction TB
    T1["Détection d'eau<br/>NDWI / MNDWI"]
    T2["Estimation volume<br/>relief + surface"]
    T3["Niveau + validation<br/>3 niveaux"]
    T4["Accès camions<br/>+ pleins de CCF"]
    T5["Tri autour du feu"]
  end
  subgraph S["SORTIES"]
    direction TB
    S1["Carte + fiches"]
    S2["Mode feu<br/>points triés + eau"]
    S3["Alertes SMS<br/>volontaires"]
    S4["Exports SDIS<br/>GeoJSON, Afigéo, GPKG"]
    S5["Bilan Département<br/>PDF"]
    S6["Interconnexion<br/>REMOcRA / SIG"]
  end
  E3 --> T1
  E4 --> T2
  E1 --> T3
  E5 --> T3
  E6 --> T3
  T1 --> T2 --> T3 --> T4 --> T5
  E2 --> S1
  T3 --> S1
  T5 --> S2
  E5 --> S3
  T3 --> S4
  T4 --> S5
  S4 --> S6
  classDef reel fill:#dcf1e3,stroke:#1d8748,color:#0f3d22;
  classDef sim fill:#ffe7bd,stroke:#8a4b00,color:#5a3200;
  classDef prevu fill:#dbe6f7,stroke:#003798,color:#002a66;
  class E1,E2,E6,T1,T2,T3,T4,T5,S1,S2,S4,S5 reel;
  class E3,E4,E5,S3 sim;
  class S6 prevu;
```

## Le détail

| Étape | Élément | État | Détail |
|-------|---------|------|--------|
| Entrée | OpenStreetMap | réel | Bornes, mares, étangs, citernes (ODbL). |
| Entrée | IGN Géoplateforme | réel | Fond cartographique et images aériennes (ortho). |
| Entrée | Sentinel-2 | simulé | Images satellite reconstituées pour la démo (`synthS2`). |
| Entrée | LiDAR HD | simulé | Relief reconstitué autour du plan d'eau (`buildDEM`). |
| Entrée | Agriculteurs | simulé | Déclarations, photos, niveaux et réponses SMS d'exemple. |
| Entrée | Mairies | réel | Import CSV des contrôles de bornes (exemple fourni). |
| Traitement | Détection d'eau | réel | NDWI / MNDWI : contour de la surface en eau. |
| Traitement | Estimation du volume | réel | Surface + relief, écart affiché vs vérité terrain. |
| Traitement | Niveau + validation | réel | Plein / basse / à sec ; déclarée → vérifiée → reconnue. |
| Traitement | Accès + pleins de CCF | réel | Camions en même temps ; volume × 80 % ÷ 4 m³. |
| Sortie | Carte et fiches | réel | Niveaux, accès, jauge, courbe, historique. |
| Sortie | Mode feu | réel | Points triés, besoin en eau, pleins de CCF. |
| Sortie | Alertes SMS | simulé | Appel à volontaires (OUI / NON), niveau (1 / 2 / 3), STOP. |
| Sortie | Exports SDIS | réel | GeoJSON, CSV, Afigéo PEI, GeoPackage. |
| Sortie | Bilan Département | réel | PDF ; chiffres simulés. |
| Sortie | Interconnexion | prévu | REMOcRA / SIG : branchement prévu en production. |
