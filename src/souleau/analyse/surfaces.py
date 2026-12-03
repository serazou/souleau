"""Séries de surfaces en eau Sentinel-2 et surface plein bord des plans d'eau d'une zone.

    uv run souleau-surfaces 86                      # 5 plans d'eau tests, saisons 2025 et 2026
    uv run souleau-surfaces 86 --tous               # tous les plans d'eau mesurables
    uv run souleau-surfaces 86 --annees 2026 --mois 6-8
    uv run souleau-surfaces 86 --tous --tuiles 31TCM   # une dalle à la fois (reprise possible)

Plusieurs dalles Sentinel-2 couvrent le département (config.TUILES) : chaque plan d'eau est
mesuré sur la première qui le contient. Les mesures de chaque image sont gardées dans
data/cache/s2_<sel>_<code>/<dalle>/ : relancer ne relit que les images manquantes.

Écrit dans data/analyse/ :
  plans_<sel>_<code>.geojson   plans d'eau traités ;
  surfaces_<sel>_<code>.csv    une ligne par plan d'eau et par jour (.csv.gz pour --tous) ;
  plein_bord_<sel>_<code>.csv  surface plein bord de chaque plan d'eau ;
avec <sel> = tests ou tous.
"""
import argparse
import csv
import gzip
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Dict, List

from . import config
from . import sentinel2 as s2
from .inpe import charger_zone, choisir_plans_tests, visible_par_satellite
from .plein_bord import plein_bord

RACINE = Path(__file__).resolve().parents[3]
SORTIE = RACINE / 'data' / 'analyse'
CACHE = RACINE / 'data' / 'cache'


def emprise_tuile(produit: s2.Produit):
    """Fonction qui dit si un plan d'eau est entièrement dans la dalle (1 km de marge)."""
    import rasterio
    from rasterio.warp import transform
    with rasterio.Env(**s2.ENV_GDAL), rasterio.open(produit.urls['vert']) as ds:
        b, crs = ds.bounds, ds.crs

    def dedans(f: Dict) -> bool:
        xs, ys = s2._xy(f['geometry']['coordinates'])
        X, Y = transform('EPSG:4326', crs, xs, ys)
        return (min(X) > b.left + 1000 and max(X) < b.right - 1000
                and min(Y) > b.bottom + 1000 and max(Y) < b.top - 1000)
    return dedans


def mesurables(plans, dedans) -> List[Dict]:
    """Plans d'eau assez grands et vus en eau par le satellite, dans la dalle."""
    return [f for f in plans
            if (f['properties']['superficie'] or 0) >= config.SURFACE_MIN_M2
            and visible_par_satellite(f) and dedans(f)]


def liste_entiers(texte: str) -> List[int]:
    if '-' in texte:
        a, b = texte.split('-')
        return list(range(int(a), int(b) + 1))
    return [int(m) for m in texte.split(',')]


def ecrire_surfaces(mesures: List[s2.Mesure], plans: Dict[str, Dict], fichier: Path) -> Dict[str, List[float]]:
    """Écrit le CSV des surfaces et renvoie, par plan d'eau, les surfaces propres."""
    propres: Dict[str, List[float]] = {pid: [] for pid in plans}
    par_plan: Dict[str, List[s2.Mesure]] = {}
    for m in mesures:
        par_plan.setdefault(m.plan_id, []).append(m)
    ouvrir = gzip.open if fichier.suffix == '.gz' else open
    with ouvrir(fichier, 'wt', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['plan_id', 'date', 'produit', 'superficie_inpe_m2', 'pixels_contour',
                    'pixels_masques', 'pixels_eau', 'pixels_eau_couverte', 'part_masquee', 'surface_eau_m2', 'aberrante'])
        for pid, ms in par_plan.items():
            ref = plans[pid]['properties']['superficie']
            ab = s2.aberrantes([m.surface_eau_m2 for m in ms], ref)
            for m, a in zip(ms, ab):
                s = m.surface_eau_m2
                if s is not None and not a:
                    propres[pid].append(s)
                w.writerow([m.plan_id, m.date.date().isoformat(), m.produit, ref, m.pixels_contour,
                            m.pixels_masques, m.pixels_eau, m.pixels_couverts, round(m.part_masquee, 3),
                            '' if s is None else round(s), int(a)])
    return propres


def ecrire_plein_bord(plans: Dict[str, Dict], propres: Dict[str, List[float]], fichier: Path) -> None:
    with fichier.open('w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['plan_id', 'superficie_inpe_m2', 'surface_plein_bord_m2', 'part_du_contour', 'source', 'mesures'])
        for pid, f in plans.items():
            pb = plein_bord(pid, f['properties'], propres.get(pid, []))
            s = pb.surface_m2
            w.writerow([pid, pb.superficie_inpe_m2, '' if s is None else round(s),
                        '' if s is None else round(s / pb.superficie_inpe_m2, 2), pb.source, pb.mesures])


def repartir(plans: List[Dict], emprises: List) -> List[List[Dict]]:
    """Chaque plan d'eau va à la première dalle qui le contient entièrement."""
    out = [[] for _ in emprises]
    for f in plans:
        k = next((k for k, dedans in enumerate(emprises) if dedans(f)), None)
        if k is not None:
            out[k].append(f)
    return out


def mesurer_avec_cache(pr: s2.Produit, choisis: List[Dict], dossier: Path) -> List[s2.Mesure]:
    """Mesures d'une image, gardées sur disque : une reprise ne relit pas les images déjà faites."""
    f = dossier / f'{pr.nom}.json'
    if f.exists():
        return [s2.Mesure(l[0], pr.date, pr.nom, *l[1:]) for l in json.loads(f.read_text())]
    ms = s2.mesurer(pr, choisis)
    f.write_text(json.dumps([[m.plan_id, m.pixels_contour, m.pixels_masques, m.pixels_eau, m.pixels_couverts]
                             for m in ms]))
    return ms


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('code', help='code du SDIS (ex. 86)')
    ap.add_argument('--annees', default='2025-2026', help='ex. 2025-2026 ou 2026')
    ap.add_argument('--mois', default='4-10', help='ex. 4-10 ou 5,6,7')
    ap.add_argument('--tous', action='store_true', help="tous les plans d'eau mesurables, pas seulement les 5 tests")
    ap.add_argument('--fils', type=int, default=4, help='images lues en parallèle')
    ap.add_argument('--tuiles', help='dalles à lire cette fois (ex. 31TCM,30TYS) ; les autres viennent du cache')
    a = ap.parse_args(argv)

    plans = charger_zone(a.code, CACHE)
    tuiles = config.TUILES[a.code]
    mois = liste_entiers(a.mois)
    print(f"{len(plans)} plans d'eau INPE. Dalles {', '.join(tuiles)}, années {a.annees}, mois {a.mois}…", flush=True)
    produits = {t: [p for an in liste_entiers(a.annees) for p in s2.produits_saison(t, an, mois)] for t in tuiles}
    for t in tuiles:
        print(f'  {t} : {len(produits[t])} images avec au plus {config.S2_NUAGES_MAX} % de nuages.', flush=True)
    emprises = [emprise_tuile(produits[t][0]) for t in tuiles]
    sel = 'tous' if a.tous else 'tests'
    if a.tous:
        par_tuile = repartir(mesurables(plans, lambda f: True), emprises)
    else:
        par_tuile = [choisir_plans_tests(plans, emprises[0])] + [[] for _ in tuiles[1:]]
    choisis = [f for ps in par_tuile for f in ps]
    print(f"{len(choisis)} plans d'eau traités ({sel}) : "
          + ', '.join(f'{t} {len(ps)}' for t, ps in zip(tuiles, par_tuile)), flush=True)
    if not a.tous:
        for f in choisis:
            p = f['properties']
            print(f"  plan d'eau test {f['id']} {p['nature']} {p['superficie']} m² ({p['commune']})")

    a_lire = set(a.tuiles.split(',')) if a.tuiles else set(tuiles)
    mesures = []
    for t, ps in zip(tuiles, par_tuile):
        if not ps:
            continue
        dossier = CACHE / f's2_{sel}_{a.code}' / t
        dossier.mkdir(parents=True, exist_ok=True)
        prs = [pr for pr in produits[t] if t in a_lire or (dossier / f'{pr.nom}.json').exists()]

        def une(pr, ps=ps, dossier=dossier):
            try:
                return mesurer_avec_cache(pr, ps, dossier)
            except Exception as e:  # une image illisible ne doit pas arrêter la saison
                print(f'  {pr.nom} illisible : {e}', flush=True)
                return []

        with ThreadPoolExecutor(a.fils) as ex:
            for i, ms in enumerate(ex.map(une, prs), 1):
                mesures += ms
                if i % 10 == 0:
                    print(f'  {t} {i}/{len(prs)} images', flush=True)
    mesures = s2.meilleure_par_jour(mesures)

    SORTIE.mkdir(parents=True, exist_ok=True)
    par_id = {f['id']: f for f in choisis}
    (SORTIE / f'plans_{sel}_{a.code}.geojson').write_text(
        json.dumps({'type': 'FeatureCollection', 'features': choisis}, ensure_ascii=False))
    # Tous les plans d'eau : plusieurs centaines de milliers de lignes, écrites compressées.
    nom_surfaces = f'surfaces_{sel}_{a.code}.csv' + ('.gz' if a.tous else '')
    propres = ecrire_surfaces(mesures, par_id, SORTIE / nom_surfaces)
    ecrire_plein_bord(par_id, propres, SORTIE / f'plein_bord_{sel}_{a.code}.csv')
    ok = sum(m.utilisable for m in mesures)
    print(f'{len(mesures)} mesures, {ok} utilisables -> data/analyse/{nom_surfaces}, '
          f'plein_bord_{sel}_{a.code}.csv', flush=True)


if __name__ == '__main__':
    main()
