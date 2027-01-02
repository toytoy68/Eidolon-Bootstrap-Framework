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

# Opt-in read-only local diagnostics. The proposal is untrusted and must be
# mapped to a fixed action/argument allowlist before preview/commit.
import importlib.util
import os

LOCAL_REQUEST = re.compile(r'^\\s*(?:eidolon[, :]+)?(?:vérifie|verifie|consulte|contrôle|controle)\\s+(?:(?:le|les|la)\\s+)?(?:statut|état|etat|ressources|mémoire|memoire|ram|cpu|service)\\b.*$', re.I | re.S)


def local_action_id(services, client, actor, conversation, turn_key, text):
    if type(text) is not str or len(text) > 300 or not LOCAL_REQUEST.fullmatch(text):
        return None
    if re.search(r'(?i)\\b(?:supprime|efface|redémarre|redemarre|arrête|arrete|modifie|installe|désactive|desactive|transfère|transfere|envoie|secret|password|mot\\s+de\\s+passe|token|sudo|shell)\\b', text):
        return None
    profile, _ = services.profile(client)
    operator = os.environ.get("EIDOLON_OPERATOR_PROFILE", "toytoy")
    if profile != operator or os.environ.get("EIDOLON_LOCAL_ROUTER") != "1":
        return None
    # The orchestrator is an operator-installed, trusted local module.
    path = os.environ.get("EIDOLON_LOCAL_ROUTER_PATH")
    if not path or not os.path.isabs(path):
        return None
    spec = importlib.util.spec_from_file_location("eidolon_orchestrator_ro", path)
    if spec is None or spec.loader is None:
        return None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    proposed = module.propose(text)
    if type(proposed) is not dict or proposed.get("state") != "PROPOSED":
        return None
    name, args = proposed.get("tool"), proposed.get("arguments")
    if name == "system_status" and args == {}:
        action, parameters = "system.status", {}
    elif (name == "service_status" and type(args) is dict and set(args) == {"service"}
          and args["service"] in services.READONLY_SERVICES):
        action, parameters = "service.status", args
    else:
        return None
    key = hashlib.sha256(("auto-readonly/1\\0" + client + "\\0" + conversation + "\\0" + turn_key).encode()).hexdigest()[:32]
    preview = services.preview(client, actor, key, action, parameters)
    receipt = services.commit(client, preview["proposal"]["id"], preview["sha256"])
    if receipt["state"] != "COMMITTED" or receipt.get("result", {}).get("status") != "OK":
        return None
    return preview["proposal"]["id"]
