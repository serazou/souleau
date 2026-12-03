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
    'lidar_sec': 0.10,      # mare presque vide le jour du vol LiDAR : cuvette mesurée
    'lidar_partiel': 0.25,  # en partie vide : fond découvert mesuré, le reste prolongé (0,42 à 1,05 × INPE sur 4 cas)
    'lidar_digue': 0.30,    # pleine : profondeur au barrage (15 volumes INPE sur 18 à ×/÷ 1,5 près, loi générique 11)
    'declaration': 0.20,
    'sms': 0.25,
    'berges': 0.30,
    'loi_generique': 0.35,
    'inpe': 0.25,          # volume de l'INPE (champ vol_ou_cla), connu pour 23 plans d'eau sur 709
}

# --- Loi générique V = a * A ** b (étape 2) ----------------------------------
# PROVISOIRE : coefficients choisis pour une profondeur moyenne d'environ 1 m à
# 1 000 m² et 2,5 m à 50 000 m². À remplacer par ceux de Marín-Comitre et al.
# (2021) une fois l'article relu, puis à recalibrer au pilote.
LOI_A = 0.198
LOI_B = 1.234
# Contrôle sur les 23 volumes INPE du Sud-Vienne (6 000 à 290 000 m²) : cette loi les
# surestime de 12 % en médiane (0,64 à 2,64 fois) ; un ajustement direct donne
# V = 1,32 * A ** 1,045, dispersion d'un facteur 1,44 (cohérent avec ±35 %).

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
# Eau couverte (végétation flottante) : critère B11 encore peu vérifié, qui peut compter
# de la vase humide ou une roselière comme de l'eau. Écart type ajouté au taux, en
# proportion de la part d'eau couverte : 100 % couverte -> ±0,25, comme un SMS.
SIGMA_EAU_COUVERTE = 0.25
# Au-delà de cette part d'eau couverte, l'état porte une alerte « eau peut-être surestimée ».
ALERTE_EAU_COUVERTE = 0.5
SURFACE_INCERTITUDE = 0.10     # erreur relative sur la surface en eau Sentinel-2 (pixels de 10 m)
VIEILLISSEMENT_PAR_JOUR = 0.01 # le niveau bouge d'environ 1 point par jour en été
REPONSES_SMS = {1: 1.00, 2: 0.50, 3: 0.10}

# Confiance affichée selon l'écart type final sur le taux.
CONFIANCE_HAUTE = 0.10
CONFIANCE_MOYENNE = 0.20

# --- Priorités terrain (étape 3) -------------------------------------------
SMS_PRIORITAIRE_JOURS = 15
RELEVE_POMPIER_PRIORITAIRE_HEURES = 48

# --- Données d'entrée (étape 4) -----------------------------------------------
# Zones d'étude (lat_min, lon_min, lat_max, lon_max), comme dans outils/prep_sdis.py.
# Les plans d'eau gardés sont ceux dont le centre est dans le département (contour ADMIN EXPRESS).
ZONES = {
    '86': ('Vienne', (46.04, -0.11, 47.18, 1.22)),
}
COUCHE_DEPARTEMENTS = 'ADMINEXPRESS-COG-CARTO.LATEST:departement'
WFS_GEOPF = 'https://data.geopf.fr/wfs/ows'
COUCHE_INPE = 'INPE:inpe'

# --- Statut foncier (cadastre IGN et fichier DGFiP des personnes morales) ------
COUCHE_PARCELLES = 'CADASTRALPARCELS.PARCELLAIRE_EXPRESS:parcelle'
_DGFIP = ('https://data.economie.gouv.fr/api/v2/catalog/datasets/'
          'fichiers-des-locaux-et-des-parcelles-des-personnes-morales/attachments/')
DGFIP_PM_URL = {'01-60': _DGFIP + 'fichier_des_parcelles_situation_2024_dpts_01_a_60_zip',
                '61-976': _DGFIP + 'fichiers_des_parcelles_situation_2024_dpts_61_a_976_zip'}

# --- LiDAR HD IGN (étape 5) ----------------------------------------------------
WMS_R_GEOPF = 'https://data.geopf.fr/wms-r/wms'
COUCHE_LIDAR_MNT = 'IGNF_LIDAR-HD_MNT_ELEVATION.ELEVATIONGRIDCOVERAGE.LAMB93'
COUCHE_LIDAR_META = 'IGNF_LIDAR-HD_METADONNEE:metadata'
LIDAR_MARGE_M = 40            # fenêtre lue autour du contour
LIDAR_ANNEAU_M = 38           # point bas cherché de 2 à 38 m autour du contour (pied de digue ; fenêtre de 40 m)
LIDAR_LAPLACIEN_MAX = 0.002  # sous l'eau, MNT plan par morceaux (triangulation des rives)
LIDAR_PALIER_M = 0.10         # paliers de la courbe des berges
LIDAR_HAUTEUR_MAX_M = 3.0     # on remonte au plus de 3 m au-dessus de l'eau
LIDAR_PART_PLEIN = 0.6        # eau du jour du vol < 60 % du plein bord : fond en partie découvert
LIDAR_PART_SEC = 0.05         # moins de 5 % : mare vue (presque) à sec
LIDAR_COURBE_MIN = 0.9        # la courbe doit atteindre 90 % du plein bord avant de déborder
LIDAR_DIGUE_H_MIN = 1.0       # en dessous : plan d'eau creusé, pas de digue mesurable
LIDAR_DIGUE_H_MAX = 10.0
# V = coef * A * h : médiane de V_INPE / (A * h) sur 18 retenues pleines au vol (quartiles
# 0,32 à 0,47), entre le cône (1/3) et le paraboloïde (1/2). La hauteur h (eau - pied aval)
# a été contrôlée sur les 23 hauteurs de digue INPE (h_digba) : 0,8 m de moins en médiane
# (la revanche entre l'eau et la crête), écart moyen 1,4 m, corrélation 0,78 (étape 7).
LIDAR_DIGUE_COEF = 0.38
# Plans d'eau traités par satellite : au moins 3 000 m² (30 pixels de 10 m) et vus en
# eau par le satellite (INPE surf_20). Plus petits : trop de pixels de bord, mesure
# qui saute d'une date à l'autre ; ils restent gris et dépendent du terrain (SMS, pompiers).
# Sud-Vienne : 791 plans d'eau sur 5 462, mais 81 % de la surface en eau.
SURFACE_MIN_M2 = 3000

# --- Sentinel-2 (étape 4) -------------------------------------------------------
# Images L2A au format COG sur AWS (bucket public, Element 84), sans compte.
S2_BUCKET = 'https://sentinel-cogs.s3.us-west-2.amazonaws.com'
S2_PREFIXE = 'sentinel-s2-l2a-cogs'
# Dalles qui couvrent chaque zone d'étude (grille MGRS).
# Un plan d'eau est mesuré sur la première dalle de la liste qui le contient entièrement.
TUILES = {'86': ['31TCM', '31TCN', '30TYS', '30TYT']}
S2_BLOC_M = 10_000        # images lues par blocs de 10 km (seulement ceux qui ont des plans d'eau)
# La fiche des images annonce un décalage de -0,1 (traitement 04.00 et suivants),
# mais les COG de ce dépôt l'ont déjà retiré : l'eau sombre y vaut 200 à 300 en
# proche infrarouge, impossible si +1 000 était inclus. L'appliquer une seconde
# fois rend les réflectances négatives et fausse NDWI et MNDWI.
S2_APPLIQUER_DECALAGE = False
S2_NUAGES_MAX = 80        # % de nuages sur la dalle entière : au-delà, on ne lit pas l'image
# Détection de l'eau : pixel en eau si NDWI > seuil ET MNDWI > seuil.
# NDWI = (vert - PIR) / (vert + PIR) ; MNDWI = (vert - MIR) / (vert + MIR).
SEUIL_NDWI = 0.0
SEUIL_MNDWI = 0.0
# Eau couverte : sous un tapis de végétation flottante ou d'algues (eaux eutrophes,
# très fréquentes ici), NDWI et MNDWI ne voient plus l'eau, mais le moyen infrarouge
# (B11) reste très bas car l'eau dessous l'absorbe. Mesuré en avril 2026 : 0,06 à 0,10
# sur 8 plans d'eau couverts (en eau sur l'orthophoto), contre 0,155 sur une retenue
# vraiment à sec en août et 0,17 à 0,21 sur les sols alentour.
SEUIL_MIR_EAU_COUVERTE = 0.12
COMPTER_EAU_COUVERTE = True
# Classes SCL (scene classification) considérées comme masquées :
# 0 sans donnée, 1 saturé, 3 ombre de nuage, 8 et 9 nuages, 10 cirrus, 11 neige.
SCL_MASQUE = (0, 1, 3, 8, 9, 10, 11)
PART_MASQUEE_MAX = 0.20   # au-delà, la date est inutilisable pour ce plan d'eau
MARGE_M = 30              # marge lue autour du contour, en mètres

# Filtre des mesures aberrantes (ombres et voiles non détectés par SCL) :
# une mesure s'écartant de plus de ECART_MAX (en part de la surface INPE) de la
# médiane de ses voisines (VOISINES de chaque côté) est écartée.
FILTRE_VOISINES = 3
FILTRE_ECART_MAX = 0.15

# --- Surface plein bord (étape 4) ----------------------------------------------
# Le contour INPE inclut roselières, berges et pixels mixtes : même plein, un plan
# d'eau n'y montre que 40 à 90 % d'eau libre. La surface plein bord est donc une
# surface haute observée par le satellite, sur plusieurs saisons.
PLEIN_BORD_CENTILE = 95       # pas le maximum : un pic isolé peut être une erreur
PLEIN_BORD_MESURES_MIN = 10   # moins de mesures propres : on se rabat sur INPE
