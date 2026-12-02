# Parcours des utilisateurs — SAOUL'EAU (démo)

Les six parcours de la démo, un par rôle et par moment clé. Tout est simulé. Les mêmes schémas sont visibles dans l'application via le bouton **« Parcours »** du bandeau démo.

## 1. Agriculteur — déclarer sa réserve

```mermaid
flowchart TD
  A["Reçoit un SMS<br/>avec un lien"] --> B["Ouvre SAOUL'EAU<br/>sans compte ni appli"]
  B --> C["Place sa réserve<br/>sur la carte"]
  C --> D["Photo + description<br/>proposée par l'IA (simulé)"]
  D --> E["Type, volume,<br/>niveau, accès"]
  E --> F["Envoie"]
  F --> G["Réserve déclarée<br/>à vérifier"]
  G --> H["Mes réserves :<br/>voir / modifier / supprimer"]
```

## 2. Agriculteur — alerté pendant un feu

```mermaid
flowchart TD
  A["Feu à proximité"] --> B["SMS SAOUL'EAU (simulé)<br/>ne vous déplacez pas"]
  B --> C{"Répond"}
  C -->|1| D["Pleine"]
  C -->|2| E["À moitié"]
  C -->|3| F["Basse"]
  C -->|STOP| G["Se désinscrit"]
  D --> H["Niveau mis à jour<br/>pour les pompiers"]
  E --> H
  F --> H
```

## 3. SDIS bureau — vérification à distance (validation 3 niveaux)

```mermaid
flowchart TD
  A["Déclaration à vérifier<br/>niveau 1"] --> B["Ouvre les 4 vues :<br/>photo, IGN, satellite, volume"]
  B --> C["Coche les 4 points"]
  C --> D{"Décision"}
  D -->|Valider| E["Vérifiée à distance<br/>niveau 2"]
  D -->|À voir sur place| F["Ajoutée à une tournée"]
  D -->|Refuser| G["Retirée + SMS motif"]
```

## 4. SDIS bureau — préparer une tournée

```mermaid
flowchart TD
  A["Réserves à voir<br/>sur place"] --> B["Affecte à la tournée<br/>d'un chef de secteur"]
  B --> C["SMS au propriétaire (simulé) :<br/>le SDIS passera demain"]
  C --> D["Transmise à l'équipe terrain"]
```

## 5. SDIS terrain — reconnaissance sur place

```mermaid
flowchart TD
  A["Tournée du jour"] --> B["Formulaire sur place :<br/>accès, aspiration, camions, photo"]
  B --> C{"Accès confirmé ?"}
  C -->|Oui| D["Reconnue sur place<br/>niveau 3 (étoile)"]
  C -->|Non| E["Signalée inaccessible<br/>retour niveau 1 + rouge"]
```

## 6. SDIS terrain — mode feu

```mermaid
flowchart TD
  A["Place le feu<br/>GPS ou commune"] --> B["Points d'eau triés<br/>distance + niveau"]
  B --> C["Eau : besoin m³/h<br/>+ pleins de CCF (simulé)"]
  B --> D["SMS volontaires (simulé) :<br/>ne vous déplacez pas"]
  B --> E["Y aller :<br/>itinéraire"]
  C --> F["Clôture du feu"]
  D --> F
```
