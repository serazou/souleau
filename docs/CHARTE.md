# Charte graphique SAOUL'EAU

Relevée de la plateforme de marque (`SAOUL-EAU_plateforme-de-marque.pdf`) et appliquée à la démo. Source des couleurs : le logo. Règle **60 / 30 / 10** — une couleur domine, une accompagne, une alerte.

## Couleurs

| Rôle | Nom | Hex | Usage |
|------|-----|-----|-------|
| Dominante (60 %) | Bleu marine | `#003798` | Menus, boutons, titres, logo. L'eau profonde, le service public. Rassure. |
| Secondaire (30 %) | Bleu ciel | `#0AAEE6` | Accents, liens, filets, sélection carte. L'eau claire, le satellite, l'innovation. |
| Accent (10 %) | Rouge feu | `#E8110F` | **Uniquement l'urgent** : bouton « Feu en cours », chiffre clé. En petite dose. |
| Fond clair | Gris clair | `#F2F5F9` | Fonds de cartes, surfaces secondaires. |
| Texte | Anthracite | `#1C2430` | Texte courant. |
| Fond | Blanc | `#FFFFFF` | Surfaces principales. |

Variables CSS : `--accent` (bleu marine), `--sky` / `--action` (bleu ciel), `--fire` (rouge feu), `--ink` (anthracite), `--surface` / `--surface-2`. Toutes dans `:root`. L'application est en **thème clair** (comme la charte) : 60 % de neutres (blanc et gris-bleu pâle, texte anthracite), 30 % de bleu marine pour la structure (en-tête, onglets actifs, titres, liens), 10 % de bleu ciel pour l'action principale de chaque écran (un seul bouton plein).

### Contrastes (WCAG, 4,5 minimum)

| Combinaison | Ratio | Usage |
|-------------|-------|-------|
| Blanc sur bleu marine | 10,5 | Tout |
| Anthracite sur blanc | 15,6 | Texte courant |
| Blanc sur rouge feu | 4,6 | Boutons en gras |
| Bleu marine sur bleu ciel | 4,1 | Gros titres seulement |
| Blanc sur bleu ciel | 2,6 | **À éviter** |

## Code fonctionnel des jauges (≠ charte)

Dans l'appli, les couleurs des niveaux d'eau sont un **code métier**, pas la charte :

- Pleine, 60 % et plus — vert
- Basse, 25 à 59 % — orange
- À sec, moins de 25 % — rouge (fonctionnel, distinct du rouge de marque)
- Inconnue — gris
- Eau potable — bleu

Variables : `--m-ok` / `--m-warn` / `--m-bad` / `--m-unk` / `--m-blue` (symboles carte) et `--ok` / `--warn` / `--bad` / `--blue` (pastilles). **Règle : jamais le rouge de marque à côté d'un point d'eau** — le rouge `#E8110F` est réservé au mode feu / urgence.

## Polices (Google Fonts, gratuites)

- **Barlow Condensed** — titres (gras, italique possible) et chiffres clés (volumes, distances). Proche du lettrage du logo : condensée, du mouvement et de l'urgence. → `--f-head`
- **Barlow** — texte et interface (normale). Inspirée des panneaux routiers : lisible vite, de loin, en plein soleil. → `--f-ui`

Règles : titres en Barlow Condensed gras bleu marine, texte en Barlow anthracite. **Deux polices maximum.**

## Logo

La goutte (l'eau) + la borne (les pompiers) + le repère (la carte). Slogan « Jamais à sec » en rouge (l'accent 10 %).

- **Version principale** sur fond blanc ou clair → `charte/SaouleauClair.png`.
- **Version fond foncé** : « SAOUL » passe en blanc → `charte/SaouleauFonce.png`. **Ne pas la poser sur du bleu marine** (le bas de la goutte disparaît).
- **Icône (picto) seule** pour l'appli, les SMS et les petites tailles.

Déclinaisons web dans `assets/` (recadrées depuis `SaouleauClair.png`, fond transparent) :

- `logo.png` — logo complet (goutte + mot + slogan), écran d'accueil.
- `picto.png` — icône goutte seule, marque de l'en-tête.
- `logo-compact.png` — verrou horizontal (picto + mot SAOUL'EAU).
- `favicon-32.png` — favicon 32 px ; `favicon-180.png` — icône tactile (Apple touch).

## À ne pas faire

- Mettre du rouge de marque près d'un point d'eau (confusion avec le niveau « à sec »).
- Utiliser plus de deux polices.
- Poser le logo couleur sur un fond bleu marine.
- Texte en blanc sur bleu ciel (contraste 2,6).
- Mélanger le code fonctionnel des jauges avec les couleurs de la marque.
