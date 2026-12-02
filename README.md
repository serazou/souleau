# SAOUL'EAU · prototype

Montre aux pompiers où est l'eau, comment y accéder et combien il en reste. Une seule appli web, trois espaces :

| Espace | Adresse | Écrans de la spécification |
|---|---|---|
| Bureau (SDIS prévision) | `/#86-bureau` | B1 tableau de bord, B2 carte, B3 fiche, B4 validations, B6 alertes, exports |
| Terrain (CODIS, chef d'agrès) | `/#86-terrain` | C1 feu en cours, C2 placer le feu, C3 mode feu, C4 fiche simplifiée |
| Agriculteur (lien reçu par SMS) | `/#86-declarer` | A1 à A5 |

Le code du SDIS se choisit en haut à gauche (fichiers `data/<code>.json`).

## Ajouter un SDIS

```
python3 outils/prep_sdis.py 33
```

Le script télécharge les bornes OpenStreetMap, les plans d'eau et le contour du département, puis met à jour `data/index.json`.

## Déployer sur Vercel

1. Le dépôt GitHub `serazou/souleau` est relié au projet Vercel `saouleau` : chaque `git push` sur `main` met en ligne https://saouleau.vercel.app, et chaque autre branche reçoit une adresse de prévisualisation.
2. Variables (Settings › Environment Variables) : `ACCESS_CODE`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_FROM` (voir `.env.example`).
3. Storage › **Upstash Redis** relié au projet : réponses SMS et déclarations partagées entre appareils.
4. Twilio › votre numéro › « A message comes in » : webhook POST `https://saouleau.vercel.app/api/sms-incoming`.

Sans ces variables, l'appli marche en démo : SMS ouverts dans l'app Messages, déclarations gardées dans le navigateur.

## Fonctions serveur (`api/`)

| Route | Rôle |
|---|---|
| `GET /api/status` | Indique si l'envoi réel et le stockage sont branchés |
| `POST /api/sms` | Envoie un SMS (code d'accès obligatoire) |
| `POST /api/sms-incoming` | Webhook Twilio : 1, 2, 3, MODIF, STOP, aide (signature vérifiée) |
| `GET /api/inbox` | Réponses reçues (code d'accès obligatoire) |
| `POST /api/declarations` | Déclaration d'un agriculteur (consentement obligatoire) |
| `GET /api/declarations?sdis=86` | Déclarations du département (code d'accès obligatoire) |

## Écarts avec la spécification

- Pas de comptes (B0) : un code d'accès protège l'envoi de SMS.
- Description de la photo par IA : remplacée par des suggestions à toucher.
- Niveaux satellite simulés (le calcul Sentinel hebdomadaire reste à brancher).
- SMS via Twilio ; la spécification prévoit OVHcloud et un hébergement en France.
- Pas encore de cache hors ligne, de déclenchement VigiEau automatique ni de Météo des forêts.
- Données : bornes et plans d'eau OpenStreetMap (ODbL) ; niveaux, débits, contrôles et propriétaires simulés. Fond IGN Géoplateforme.
