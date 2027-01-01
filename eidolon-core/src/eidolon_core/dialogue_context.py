# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : dialogue_context.py
# Description : Capacités du profil transmises par Core, jamais par la mémoire.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import os
import re
import unicodedata


def profile_context(name, settings, *, provider_configured):
    web = settings['web_enabled'] and provider_configured
    return {
        'source': 'core_profile_configuration',
        'availability': 'configured_not_probed',
        'addressing': 'tu' if name == 'toytoy' else 'unspecified',
        'memory_read': True,
        'memory_write_after_confirmation': settings['write_token_file'] is not None,
        'web': {'search_enabled': web, 'public_https_reading': web,
                'search_in_dialogue': web and os.environ.get('EIDOLON_AUTO_WEB_EXPLICIT') == '1',
                'request_example': 'cherche sur internet la documentation officielle de Python' if web else None},
        'system_inventory': name == 'toytoy',
        'scoped_file_reading': bool(settings['file_roots']),
        'document_upload_and_reading': True,
        'arbitrary_shell': False,
        'permissions_changed_by_model': False,
    }


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFKD', text.lower())
                   if not unicodedata.combining(c))


def historical(text):
    return bool(re.search(r'\b(ancien\w*|avant|hier|compar\w*|souvenir\w*|notes?|20\d\d)\b', normalized(text)))


def capability_question(text):
    if type(text) is not str or len(text) > 400 or historical(text):
        return False
    value = normalized(text)
    if re.search(r'\bpresente[ -]toi\b|\bqui es[ -]tu\b', value):
        return True
    own = re.search(r'\b(tu|tes|toi|eidolon)\b', value)
    topic = re.search(r'\b(capacite\w*|fonction\w*|outils?|acces|web|internet)\b', value)
    question = '?' in value or re.search(r'\b(quels?|quelles?|peux|as|sais|dispose\w*)\b', value)
    return bool(own and topic and question)


def web_observation_only(text, observations):
    return not historical(text) and any(
        o.get('source') in ('web.search', 'web.fetch', 'web.research') and o.get('freshness') == 'fresh'
        for o in observations or ())
