"""Réglages de la chaîne d'analyse (hypothèses de départ, à recalibrer au pilote)."""

# --- Taux de remplissage (étape 1) ---------------------------------------
# Part de volume restante ≈ (surface du jour / surface plein bord) ** K.
# Fond en cuvette : K entre 1,5 et 2 (Hayashi & van der Kamp, 2000).
K_MIN = 1.5
K_MAX = 2.0
K_DEFAUT = (K_MIN + K_MAX) / 2  # 1,75

# --- Couleurs (étape 1) ---------------------------------------------------
SEUIL_VERT = 0.60    # taux >= 60 % -> vert
SEUIL_ORANGE = 0.25  # 25 % <= taux < 60 % -> orange ; < 25 % -> rouge
AGE_MAX_JOURS = 30   # donnée plus vieille -> gris

# Statuts attendus par l'appli (index.html, objet COL).
STATUT = {'vert': 'full', 'orange': 'low', 'rouge': 'dry', 'gris': 'unk'}

# --- Incertitudes de départ, en fraction du volume (étapes 2-3) ----------
INCERTITUDE = {
    'lidar_sec': 0.10,
    'declaration': 0.20,
    'sms': 0.25,
    'berges': 0.30,
    'loi_generique': 0.35,
}

# --- Loi générique V = a * A ** b (étape 2) ----------------------------------
# PROVISOIRE : coefficients choisis pour une profondeur moyenne d'environ 1 m à
# 1 000 m² et 2,5 m à 50 000 m². À remplacer par ceux de Marín-Comitre et al.
# (2021) une fois l'article relu, puis à recalibrer au pilote.
LOI_A = 0.198
LOI_B = 1.234

# --- Ajustement des berges A = c * (z - z_fond) ** m (étape 2) --------------
BERGES_POINTS_MIN = 4        # nombre minimal de couples (altitude, surface)
BERGES_FOND_MAX_M = 10.0     # on cherche le fond jusqu'à 10 m sous la plus basse berge
BERGES_PAS_M = 0.02
# Forme de la cuvette bornée : m = 1 (paraboloïde, k = 2) à m = 2 (cône, k = 1,5).
# Sans cette borne, 3 % de bruit sur les surfaces donne 20 à 40 % d'erreur sur le volume.
BERGES_M_MIN = 1 / (K_MAX - 1)
BERGES_M_MAX = 1 / (K_MIN - 1)

# --- Fusion (étape 3) ---------------------------------------------------------
# Les observations sont fusionnées sur le taux de remplissage (0 à 1).
# Écart type de départ, en points de taux (0,25 = ±25 points) :
SIGMA_TAUX = {
    'pompier': 0.10,   # relevé visuel d'un chef d'agrès
    'sms': 0.25,       # réponse 1 / 2 / 3, classes larges
}
SIGMA_TAUX_MIN = 0.05          # plancher, même pour une très bonne mesure
SURFACE_INCERTITUDE = 0.10     # erreur relative sur la surface en eau Sentinel-2 (pixels de 10 m)
VIEILLISSEMENT_PAR_JOUR = 0.01 # le niveau bouge d'environ 1 point par jour en été
REPONSES_SMS = {1: 1.00, 2: 0.50, 3: 0.10}

# Confiance affichée selon l'écart type final sur le taux.
CONFIANCE_HAUTE = 0.10
CONFIANCE_MOYENNE = 0.20

# --- Priorités terrain (étape 3) -------------------------------------------
SMS_PRIORITAIRE_JOURS = 15
RELEVE_POMPIER_PRIORITAIRE_HEURES = 48
