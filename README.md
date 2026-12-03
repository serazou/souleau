# SAOUL'EAU · démo (pilote SDIS 11 · Aude)

Montre aux pompiers où est l'eau, comment y accéder et combien il en reste. Une seule appli web. Cette version est une **démo** pour le pilote avec le **SDIS de l'Aude (11)** : tout est simulé et affiché comme tel (bandeau « DÉMO · données simulées » sur chaque écran). Elle ouvre sur un accueil où l'on choisit un des quatre profils.

| Espace | Adresse | Écrans de la spécification |
|---|---|---|
| Accueil (choix du profil) | `/#11-accueil` | Écran d'entrée, 4 profils |
| Agriculteur (lien reçu par SMS) | `/#11-declarer` | A1 à A5 + « Mes réserves » |
| Bureau (SDIS prévision) | `/#11-bureau` | B1 tableau de bord, B2 carte, B3 fiche, Validations, Tournées, alertes, exports |
| Terrain (CODIS, chef d'agrès) | `/#11-terrain` | C1 feu en cours, C2 placer le feu, C3 mode feu, C4 fiche, Tournée |
| Département (lecture seule) | `/#11-departement` | Bilan départemental, PDF |

La démo est verrouillée sur le SDIS 11. Les autres départements existent toujours comme données (`data/<code>.json`) mais ne sont pas proposés dans l'interface de démo.

## La démo

- **Accueil** : quatre cartes de profil (Agriculteur, SDIS bureau, SDIS terrain, Département). Un clic simule une connexion pré-remplie puis ouvre l'espace. Un bandeau fixe « DÉMO · données simulées » reste sur tous les écrans, avec **Changer de profil** et **Réinitialiser la démo** (remise à zéro en un clic).
- **Validation à 3 niveaux** : *déclarée* (contour pointillé) → *vérifiée à distance* par le bureau (contour plein) → *reconnue sur place* par le terrain (contour plein + étoile). Les points officiels restent pleins. Une réserve signalée vide ou inaccessible repasse en *déclarée*.
- **Bureau** : onglet **Validations** (4 vues côte à côte + 4 points à cocher), onglet **Tournées** (affectation + SMS « passage demain »), exports GeoJSON / CSV / **Afigéo PEI** / **GeoPackage**.
- **Terrain** : onglet **Tournée** (fiche de reconnaissance → niveau 3), mode feu avec bandeau **SIMULATION**, besoin en eau et pleins de CCF disponibles.
- **Agriculteur** : téléphone pré-rempli, **photo d'exemple** + description **proposée par l'IA** (simulé, modifiable), écran **Mes réserves** (voir / modifier / supprimer).
- **Deux schémas** dans le bandeau démo : **Parcours** (les 6 parcours utilisateurs) et **Comment ça marche** (le parcours des données, réel / simulé / prévu). Voir `docs/PARCOURS.md` et `docs/DONNEES.md`.
- **Charte graphique** appliquée (bleu marine / bleu ciel / rouge feu, polices Barlow) : voir `docs/CHARTE.md`. Logos dans `assets/`.

## Ajouter un SDIS

```
python3 outils/prep_sdis.py 33
```

Le script télécharge les bornes OpenStreetMap, les plans d'eau et le contour du département, puis met à jour `data/index.json`.

## Bornes manquantes

Les bornes viennent d'OpenStreetMap, qui est incomplet dans certaines communes : par exemple, il ne connaît qu'une borne à Laroque-de-Fa (Aude).
Pour ajouter la liste fournie par une mairie ou le SDIS, pour tout le monde :

1. Copier `data/ajouts/modele.csv` en `data/ajouts/<code>.csv` (ex. `data/ajouts/11.csv`) et le remplir :
   `ref;type;latitude;longitude;commune` (type : PI poteau, BI bouche, CI citerne, PA point d'aspiration).
2. `python3 outils/ajouter_bornes.py 11`
3. `git add data && git commit -m "Bornes ajoutées" && git push` : Vercel met en ligne tout seul.

L'import CSV de l'onglet Bornes de l'appli, lui, ne vaut que pour le navigateur de l'opérateur.
Le mieux reste d'ajouter aussi les bornes dans OpenStreetMap, pour qu'elles profitent à tous.

## Déployer sur Vercel

1. Le dépôt GitHub `serazou/souleau` est relié au projet Vercel `saouleau` : chaque `git push` sur `main` met en ligne https://saouleau.vercel.app, et chaque autre branche reçoit une adresse de prévisualisation.
   Le dépôt doit rester **public** : l'offre gratuite de Vercel (Hobby) bloque les commits des autres membres sur un dépôt privé.
2. Variables (Settings › Environment Variables) : `ACCESS_CODE`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM` (voir `.env.example`).
   Facultatif : `MAPBOX_TOKEN`, jeton public Mapbox (`pk.…`) limité à l'adresse du site. Il active la carte 3D (Mapbox GL, photo IGN, relief Terrain Tiles amplifié 1,3 fois) et les fonds Mapbox en 2D ; sans lui, ou s'il est refusé, la carte reste en 2D sur l'IGN. Le bouton 2D / 3D de la carte retient le choix de chacun.
3. Storage › **Upstash Redis** relié au projet : réponses SMS et déclarations partagées entre appareils.
4. Twilio › votre numéro › « A message comes in » : webhook POST `https://saouleau.vercel.app/api/sms-incoming`.

Sans ces variables, l'appli marche en démo : SMS ouverts dans l'app Messages, déclarations gardées dans le navigateur.

## Données partagées entre les postes

Avec Upstash Redis, chaque poste partage tout en direct, sans code d'accès (relecture toutes les 3 secondes) :
réserves retirées, alertes traitées, SMS et réponses, signalements terrain, notes, contrôles de bornes, feux et leurs effectifs.
Chaque changement est une opération ajoutée au journal `saouleau:ops:<code SDIS>` (`api/ops.js`) ; chaque poste rejoue le même journal dans le même ordre.
Sans Upstash, le navigateur garde ses propres données (mode démo). Seul l'envoi de vrais SMS demande `ACCESS_CODE`.

Les réserves déclarées par les agriculteurs passent par une validation à 3 niveaux (déclarée → vérifiée à distance → reconnue sur place). Le SDIS peut aussi en retirer une (erreur, doublon) ; une réserve signalée vide ou inaccessible repasse en « déclarée ».

Effectifs d'un feu : estimation de départ selon la surface et le vent (1 groupe feux de forêts = 4 CCF = 18 sapeurs-pompiers), que le COS peut remplacer.

## Fonctions serveur (`api/`)

| Route | Rôle |
|---|---|
| `GET /api/status` | Indique si l'envoi réel et le stockage sont branchés |
| `POST /api/sms` | Envoie un SMS (code d'accès obligatoire) |
| `POST /api/sms-incoming` | Webhook Twilio : 1, 2, 3, OUI, NON, MODIF, STOP, aide (signature vérifiée) |
| `GET /api/inbox` | Réponses reçues |
| `POST /api/declarations` | Déclaration d'un agriculteur connecté (consentement obligatoire) |
| `GET /api/declarations?sdis=11` | Déclarations du département |
| `DELETE /api/declarations?id=…` | Supprime une réserve de son compte |
| `GET/POST /api/compte` | Compte agriculteur : créer, connexion, déconnexion, supprimer |
| `GET/POST /api/ops?sdis=11` | Journal partagé des changements |

## Ce qui reste simulé (et à brancher en production)

La démo est honnête sur ses données : chaque élément simulé est étiqueté « simulé » à l'écran, et le détail est dans `docs/DONNEES.md` (réel / simulé / prévu).

- **Images Sentinel-2 et relief LiDAR HD** : reconstitués pour la démo (`synthS2`, `buildDEM`). Le calcul Sentinel hebdomadaire réel reste à brancher.
- **Niveaux d'eau et vérité terrain** : simulés, sauf pour le **SDIS 86** (toute la Vienne) où les 1 555 plans d'eau INPE mesurables ont leurs niveaux Sentinel-2 réels 2025-2026 (voir `docs/ANALYSE.md`, étape 6). Les algorithmes (détection d'eau NDWI/MNDWI, estimation de volume, classement) tournent pour de vrai sur ces données.
- **Déclarations d'agriculteurs** : exemples simulés ; la photo d'exemple et la description « proposée par l'IA » sont des stubs modifiables (la vraie description par IA reste à brancher).
- **SMS** : tous simulés dans la démo (cadre de téléphone, étiquette « SMS simulé »). En production, envoi via Twilio (la spécification prévoit OVHcloud et un hébergement en France).
- **Comptes** : un agriculteur doit avoir un compte pour déclarer une réserve (téléphone + mot de passe haché, `api/compte.js`, stocké dans Upstash). Le numéro n'est pas vérifié et un mot de passe oublié n'est pas récupérable tant que l'envoi de SMS n'est pas branché. Les pompiers n'ont pas de compte : la liste des déclarations (nom, téléphone, code du portail) reste lisible sans connexion, à fermer avant tout usage réel ; en production un code d'accès protège l'envoi de SMS et le journal partagé.
- **Interconnexion REMOcRA / SIG** : exports présents (GeoJSON, CSV, Afigéo PEI, GeoPackage, fichiers simulés) ; le branchement live reste à faire.
- Pas encore de cache hors ligne, de déclenchement VigiEau automatique ni de Météo des forêts.
- **Données réelles** : positions des bornes et plans d'eau OpenStreetMap (ODbL), fond et images aériennes IGN Géoplateforme.
