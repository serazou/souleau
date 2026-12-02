#!/usr/bin/env python3
"""Ajoute aux données d'un SDIS les points d'eau qui manquent dans OpenStreetMap.

    python3 outils/ajouter_bornes.py 11

Lit data/ajouts/<code>.csv (liste fournie par la mairie ou le SDIS) et met à jour data/<code>.json.
Colonnes : ref ; type (PI, BI, CI, PA) ; latitude ; longitude ; commune (facultatif).
Relancer le script remplace les ajouts précédents : le fichier CSV fait foi.
prep_sdis.py appelle aussi ce script, donc les ajouts survivent à une nouvelle préparation.
"""
import csv, io, json, math, os, sys, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, '..', 'data'))
TYPES = {'PI', 'BI', 'CI', 'PA'}

def norm(s):
    s = unicodedata.normalize('NFKD', str(s or '')).encode('ascii', 'ignore').decode().lower()
    return ' '.join(''.join(c if c.isalnum() else ' ' for c in s).split())

def num(s):
    try: return float(str(s).strip().replace(',', '.'))
    except ValueError: return None

def merge(code, verbose=True):
    src = os.path.join(DATA, 'ajouts', f'{code}.csv')
    dst = os.path.join(DATA, f'{code}.json')
    if not os.path.exists(src) or not os.path.exists(dst): return 0
    d = json.load(open(dst, encoding='utf-8'))
    d['hydrants'] = [h for h in d['hydrants'] if not (len(h) > 6 and h[6] == 'ajout')]
    known = {h[2] for h in d['hydrants']}
    communes = {norm(c[0]): i for i, c in enumerate(d['communes'])}
    text = open(src, encoding='utf-8-sig').read()
    sep = ';' if text.split('\n', 1)[0].count(';') >= text.split('\n', 1)[0].count(',') else ','
    rows = list(csv.DictReader(io.StringIO(text), delimiter=sep))
    b = d['bbox']; added = 0; errors = []
    for n, row in enumerate(rows, start=2):
        r = {norm(k).replace(' ', '_'): (v or '').strip() for k, v in row.items() if k}
        ref = r.get('ref') or r.get('id_pei') or r.get('numero')
        lat = num(r.get('latitude') or r.get('lat')); lon = num(r.get('longitude') or r.get('lon'))
        typ = (r.get('type') or r.get('type_pei') or 'PI').upper()
        if not ref or lat is None or lon is None: errors.append(f'ligne {n} : référence ou coordonnées manquantes'); continue
        if not (b[0] - 0.05 <= lat <= b[2] + 0.05 and b[1] - 0.05 <= lon <= b[3] + 0.05): errors.append(f'ligne {n} : {ref} hors du département'); continue
        if ref in known: errors.append(f'ligne {n} : {ref} existe déjà'); continue
        ci = communes.get(norm(r.get('commune'))) if r.get('commune') else None
        if ci is None:
            ci = min(range(len(d['communes'])), key=lambda i: (d['communes'][i][1] - lat) ** 2 + ((d['communes'][i][2] - lon) * 0.7) ** 2)
        d['hydrants'].append([round(lat, 6), round(lon, 6), ref, typ if typ in TYPES else 'PI', ci, 900000000 + n, 'ajout'])
        known.add(ref); added += 1
    with open(dst, 'w', encoding='utf-8') as f:
        json.dump(d, f, ensure_ascii=False, separators=(',', ':'))
    if verbose:
        print(f'SDIS {code} : {added} point(s) d\'eau ajouté(s)')
        for e in errors: print('   ' + e)
    return added

if __name__ == '__main__':
    sys.path.insert(0, HERE)
    import prep_sdis
    for code in sys.argv[1:]:
        merge(code)
    prep_sdis.rebuild_index()
