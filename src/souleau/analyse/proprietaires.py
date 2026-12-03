"""Statut foncier des plans d'eau : public, privé (personne morale) ou privé (particulier).

    uv run souleau-proprietaires 86

Croise le contour INPE de chaque plan d'eau (plans_tous_<code>.geojson) avec :
  - le cadastre (IGN Parcellaire Express, WFS de la Géoplateforme) ;
  - le fichier DGFiP des parcelles des personnes morales (situation 2024, data.economie.gouv.fr).
Une parcelle absente de ce fichier appartient à une personne physique (particulier) :
son nom n'est pas diffusé.

Écrit data/analyse/proprietaires_tous_<code>.csv. Fichier DGFiP en cache dans
data/cache/dgfip/ (archive de 136 Mo pour les départements 61 à 976).
"""
import argparse
import csv
import io
import json
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import numpy as np

from . import config
from .reseau import json_distant, telecharger

RACINE = Path(__file__).resolve().parents[3]
SORTIE = RACINE / 'data' / 'analyse'
CACHE = RACINE / 'data' / 'cache'

# Groupe de personne DGFiP (champ « Groupe personne ») : 1 État, 2 Région, 3 Département,
# 4 Commune, 9 établissements publics (dont intercommunalités, ONF, SNCF Réseau) -> public.
# 0 personnes morales non remarquables (GAEC, SCEA, associations...), 5 HLM, 6 SEM,
# 7 copropriétés -> privé, personne morale.
GROUPES_PUBLICS = {'1', '2', '3', '4', '9'}
STATUTS = ('public', 'prive_pm', 'particulier')


# --- Fichier DGFiP ------------------------------------------------------------

def fichier_pm(code: str) -> Path:
    """CSV DGFiP du département, téléchargé et extrait au premier appel."""
    dossier = CACHE / 'dgfip'
    csv_dep = dossier / f'PM_24_NB_{code}0.csv'
    if csv_dep.exists():
        return csv_dep
    dossier.mkdir(parents=True, exist_ok=True)
    url = config.DGFIP_PM_URL['01-60' if int(code[:2]) <= 60 else '61-976']
    archive = zipfile.ZipFile(io.BytesIO(telecharger(url, timeout=900)))
    nom = next(n for n in archive.namelist() if n.endswith(f'PM_24_NB_{code}0.csv'))
    csv_dep.write_bytes(archive.read(nom))
    return csv_dep


def idu(dep: str, commune: str, prefixe: str, section: str, numero: str) -> str:
    """Identifiant de parcelle à 14 caractères, comme le champ idu du Parcellaire Express."""
    return (dep + commune.zfill(3) + (prefixe.strip() or '000').zfill(3)
            + section.strip().rjust(2, '0') + numero.strip().zfill(4))


def charger_pm(fichier: Path) -> Dict[str, Tuple[str, str, str]]:
    """{idu: (groupe, forme abrégée, dénomination)} ; le propriétaire (droit P) l'emporte."""
    pm: Dict[str, Tuple[str, str, str]] = {}
    with open(fichier, encoding='utf-8') as f:
        r = csv.reader(f, delimiter=';')
        next(r)
        for row in r:
            cle = idu(row[0], row[2], row[4], row[5], row[6])
            val = (row[20].strip(), row[22].strip(), row[23].strip())
            if cle not in pm or row[17].startswith('P'):
                pm[cle] = val
    return pm


# --- Cadastre -----------------------------------------------------------------

def url_parcelles(bbox: Tuple[float, float, float, float]) -> str:
    s, w, n, e = bbox
    return (f'{config.WFS_GEOPF}?SERVICE=WFS&VERSION=2.0.0&REQUEST=GetFeature'
            f'&TYPENAMES={config.COUCHE_PARCELLES}&OUTPUTFORMAT=application/json&COUNT=1000'
            f'&PROPERTYNAME=idu,geom&BBOX={s},{w},{n},{e},urn:ogc:def:crs:EPSG::4326')


def emprise_wgs84(geom: Dict) -> Tuple[float, float, float, float]:
    xs, ys = [], []

    def parcourir(c):
        if isinstance(c[0], (int, float)):
            xs.append(c[0]); ys.append(c[1])
        else:
            for d in c:
                parcourir(d)
    parcourir(geom['coordinates'])
    return min(ys), min(xs), max(ys), max(xs)


def parts_par_parcelle(contour_l93: Dict, parcelles_l93: List[Tuple[str, Dict]],
                       pas: float = 1.0) -> Dict[str, float]:
    """Part du contour couverte par chaque parcelle (grille de `pas` m). '' = hors cadastre."""
    from rasterio.features import rasterize
    from rasterio.transform import from_origin
    from .lidar import emprise_l93
    x0, y0, x1, y1 = emprise_l93(contour_l93, 0)
    w, h = max(1, round((x1 - x0) / pas)), max(1, round((y1 - y0) / pas))
    tr = from_origin(x0, y1, pas, pas)
    dans = rasterize([contour_l93], out_shape=(h, w), transform=tr).astype(bool)
    if not dans.any():
        return {}
    ids = rasterize([(g, i + 1) for i, (_, g) in enumerate(parcelles_l93)], out_shape=(h, w),
                    transform=tr, fill=0, dtype='int32') if parcelles_l93 else np.zeros((h, w), 'int32')
    comptes = np.bincount(ids[dans], minlength=len(parcelles_l93) + 1)
    total = dans.sum()
    parts = {'': comptes[0] / total} if comptes[0] else {}
    for i, (cle, _) in enumerate(parcelles_l93):
        if comptes[i + 1]:
            parts[cle] = parts.get(cle, 0.0) + comptes[i + 1] / total
    return parts


# --- Statut d'un plan d'eau ---------------------------------------------------

def categorie(proprio: Optional[Tuple[str, str, str]]) -> str:
    if proprio is None:
        return 'particulier'
    return 'public' if proprio[0] in GROUPES_PUBLICS else 'prive_pm'


def statut(parts: Dict[str, float], pm: Dict[str, Tuple[str, str, str]]) -> Dict:
    """Statut dominant (en surface), propriétaire principal et part couverte."""
    par_cat: Dict[str, float] = defaultdict(float)
    par_nom: Dict[Tuple[str, str], float] = defaultdict(float)
    hors = parts.get('', 0.0)
    for cle, part in parts.items():
        if not cle:
            continue
        p = pm.get(cle)
        cat = categorie(p)
        par_cat[cat] += part
        if p:
            par_nom[(cat, p[2])] += part
    if not par_cat:
        return {'statut': '', 'part': 0.0, 'proprietaire': '', 'forme': '', 'hors_cadastre': round(hors, 2)}
    cat = max(par_cat, key=par_cat.get)
    noms = [(k[1], v) for k, v in par_nom.items() if k[0] == cat]
    nom = max(noms, key=lambda x: x[1])[0] if noms else ''
    forme = next((p[1] for c, p in pm.items() if p[2] == nom), '') if nom else ''
    cadastre = sum(par_cat.values())
    return {'statut': cat, 'part': round(par_cat[cat] / cadastre, 2), 'proprietaire': nom,
            'forme': forme, 'hors_cadastre': round(hors, 2),
            'mixte': len([v for v in par_cat.values() if v / cadastre >= 0.2]) > 1}


def main(argv=None) -> None:
    from .lidar import geom_l93
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('code', help='code du SDIS (ex. 86)')
    ap.add_argument('--fils', type=int, default=6)
    a = ap.parse_args(argv)

    plans = json.loads((SORTIE / f'plans_tous_{a.code}.geojson').read_text())['features']
    pm = charger_pm(fichier_pm(a.code))
    print(f"{len(plans)} plans d'eau ; {len(pm)} parcelles de personnes morales dans le département.", flush=True)
    formes = {}

    def un(f):
        pid = f['properties']['id']
        data = json_distant(url_parcelles(emprise_wgs84(f['geometry'])))
        parc = [(x['properties']['idu'], geom_l93(x['geometry'])) for x in data['features']]
        parts = parts_par_parcelle(geom_l93(f['geometry']), parc)
        s = statut(parts, pm)
        s['plan_id'] = pid
        s['parcelles'] = ' '.join(sorted(k for k in parts if k))
        return s

    lignes = []
    with ThreadPoolExecutor(a.fils) as ex:
        for i, l in enumerate(ex.map(un, plans), 1):
            lignes.append(l)
            if i % 100 == 0:
                print(f'  {i}/{len(plans)}', flush=True)
    cols = ['plan_id', 'statut', 'part', 'mixte', 'proprietaire', 'forme', 'hors_cadastre', 'parcelles']
    sortie = SORTIE / f'proprietaires_tous_{a.code}.csv'
    with open(sortie, 'w', newline='') as fh:
        w = csv.DictWriter(fh, cols, extrasaction='ignore')
        w.writeheader()
        for l in lignes:
            l['mixte'] = int(bool(l.get('mixte')))
            w.writerow(l)
    compte = defaultdict(int)
    for l in lignes:
        compte[l['statut'] or 'inconnu'] += 1
    print(f'{sortie.name} : {dict(compte)}')


if __name__ == '__main__':
    main()
