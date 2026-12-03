"""Téléchargements HTTP avec nouvelles tentatives (data.gouv et la Géoplateforme coupent parfois)."""
import json
import time
import urllib.error
import urllib.request

UA = 'saouleau-analyse/0.1'


def telecharger(url: str, essais: int = 5, delai: float = 3.0, timeout: float = 120) -> bytes:
    derniere = None
    for k in range(essais):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': UA})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            derniere = e
            if isinstance(e, urllib.error.HTTPError) and e.code == 404:
                raise
            time.sleep(delai * (k + 1))
    raise RuntimeError(f'échec après {essais} essais : {url}') from derniere


def json_distant(url: str, **kw):
    return json.loads(telecharger(url, **kw))
