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

# --- Priorités terrain (étape 3) -------------------------------------------
SMS_PRIORITAIRE_JOURS = 15
RELEVE_POMPIER_PRIORITAIRE_HEURES = 48
