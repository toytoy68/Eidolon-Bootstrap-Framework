# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : auto_web_router.py
# Description : Recherche Web explicite, requête utilisateur et reçu idempotent.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
"""Portable web.search route. The installed extended router remains independently preserved."""
import hashlib
import re

PREFIX = re.compile(r'^\s*(?:cherche(?:r)?\s+(?:sur\s+)?internet|recherche\s+web|recherche\s+internet|cherche\s+sur\s+le\s+web)\s*[:：,]?\s+(.+?)\s*$', re.I | re.S)
PRIVATE = re.compile(r'(?i)(?:mot\s+de\s+passe|password|secret|token|api[_ -]?key|clé\s+privée|clé\s+ssh|souvenirs?\s+personnel|mémoire\s+privée|/home/|/etc/|192\.168\.|10\.\d+\.\d+\.|172\.(?:1[6-9]|2\d|3[01])\.)')


def query(text):
    from .contextual_web import direct_query
    return direct_query(text)


def action_id(services, client, actor, conversation, turn_key, text, conversations=None):
    from .contextual_web import resolve, deep_request
    value = query(text) or resolve(text,conversations,conversation,turn_key)
    if value is None:
        return None
    _, profile = services.profile(client)
    if not profile['web_enabled']:
        return None
    key = hashlib.sha256(('auto-web/1\0'+client+'\0'+conversation+'\0'+turn_key).encode()).hexdigest()[:32]
    action = 'web.research' if deep_request(text) else 'web.search'
    preview = services.preview(client, actor, key, action, {'query': value})
    receipt = services.commit(client, preview['proposal']['id'], preview['sha256'])
    if receipt['state'] != 'COMMITTED':
        return None
    return preview['proposal']['id']
