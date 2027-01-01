# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : contextual_web.py
# Description : Requete Web explicite extraite uniquement des messages utilisateur.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import re
import unicodedata

PRIVATE=re.compile(r'(?i)(?:mot\s+de\s+passe|password|secret|token|api[_ -]?key|clé\s+privée|clé\s+ssh|souvenirs?\s+personnel|mémoire\s+privée|mes\s+(?:mails|emails)|/home/|/etc/|192\.168\.|10\.\d+\.\d+\.|172\.(?:1[6-9]|2\d|3[01])\.)')
POLITE=r'(?:(?:peux|pourrais)[ -]tu\s+|tu peux\s+)?'
PUBLIC=re.compile(r'^\s*'+POLITE+r'(?:cherche(?:r)?|recherche(?:r)?)\s+(?:sur\s+)?(?:internet|(?:le\s+)?web)\s*[:：,]?\s+(.+?)\s*$',re.I|re.S)
INFORMATION=re.compile(r'^\s*'+POLITE+r'(?:cherche(?:r)?|recherche(?:r)?|trouve(?:r)?)\s+(?:des?\s+)?(?:infos?|informations?|renseignements?)\s+(?:sur|concernant|au sujet de)\s+(.+?)\s*$',re.I|re.S)


def normalized(text):
    return ''.join(c for c in unicodedata.normalize('NFKD',text.lower()) if not unicodedata.combining(c)).strip().rstrip(' .!?')


SEARCH_LINK_HOSTS = {'google.com', 'www.google.com', 'google.fr', 'www.google.fr', 'www.bing.com', 'bing.com'}
NEGATED = re.compile(r"\b(?:ne|n['’])\s*(?:me\s+)?(?:cherche|recherche|relance)|\b(?:sans|pas de|aucune)\s+recherche", re.I)


def clean_query(value):
    value = ' '.join(value.replace('\\"', '"').split()).strip(' ?!')
    value = re.sub(r"^(?:le|un)\s+(?:livre|ouvrage)\s*:?\s*", '', value, flags=re.I)
    value = value.strip('"«» ')
    if 3 <= len(value) <= 200 and not PRIVATE.search(value) and not re.search(r'https?://|[\x00-\x1f]', value):
        return value
    return None


def search_link_query(text):
    # Interpret only the query of a known search link. Never fetch its tracking URL.
    from urllib.parse import urlsplit, parse_qs
    for url in re.findall(r'https://[^\s<>]+', text):
        try:
            u = urlsplit(url.rstrip(').,]'))
            if u.hostname not in SEARCH_LINK_HOSTS or u.path != '/search' or u.username or u.password or u.port not in (None, 443):
                continue
            values = parse_qs(u.query, max_num_fields=100).get('q', [])
            if len(values) == 1:
                return clean_query(values[0])
        except ValueError:
            continue
    return None


def reference_request(text):
    if not isinstance(text, str) or NEGATED.search(text): return False
    t = normalized(text)
    return bool(re.fullmatch(r'(?:recherche|cherche)(?: sur (?:internet|le web))?(?: (?:par rapport a|sur|concernant) (?:ma|la) question precedente)?', t)
                or re.fullmatch(r'(?:cherche|recherche) (?:ca|cela) sur (?:internet|le web)', t)
                or re.search(r'\b(?:recherche|cherche)(?:s|r)?\s+(?:mieux|encore|davantage|plus loin)\b', t)
                or re.search(r'\brelance(?:r)?\s+(?:une|la|ta|cette)\s+recherche\b', t)
                or re.search(r'\b(?:cherche|recherche|trouve)(?:r)?\s+(?:toutes? les? |plus d[’\']|davantage d[’\'])(?:infos?|informations?)\b', t))


def deep_request(text):
    t = normalized(text)
    return bool(re.search(r'\b(?:approfondi|approfondie|detaillee|verifiee)\b|\btoutes les (?:infos|informations)\b|\bcherche et verifie\b', t))


def direct_query(text):
    if not isinstance(text, str) or len(text) > 8000 or NEGATED.search(text): return None
    linked = search_link_query(text)
    if linked: return linked
    if len(text) > 1200 or PRIVATE.search(text): return None
    explicit = re.search(r"(?i)\b(?:cherche|recherche|trouve)(?:r)?\s+(?:toutes les |des )(?:infos|informations)(?: que tu peux trouver)?\s+sur\s+(.+)", text)
    if explicit and normalized(explicit[1]).removesuffix(' stp') not in ('ce livre','cet ouvrage','ce sujet','cela','ca'):
        return clean_query(re.sub(r'(?i)\s+stp[ !?.]*$', '', explicit[1]))
    if reference_request(text): return None
    match = PUBLIC.fullmatch(text) or INFORMATION.fullmatch(text)
    if not match: return None
    return clean_query(match[1])


def resolve(text, conversations=None, conversation=None, turn_key=None):
    value = direct_query(text)
    if value or conversations is None: return value
    if not isinstance(text, str) or PRIVATE.search(text) or NEGATED.search(text): return None
    confirmation = normalized(text) in ('oui', 'oui merci', 'oui stp', 'vas-y')
    if not reference_request(text) and not confirmation: return None
    previous = conversations.recent_user_turns(conversation, turn_key, limit=8)
    if not previous: return None
    if confirmation:
        reply = previous[0].get('reply_text') or ''
        if not re.search(r'(?i)(?:souhaites.tu|veux.tu).{0,120}(?:recherche|chercher).{0,80}(?:web|internet).{0,80}\?', reply): return None
    retailer = ' Amazon' if re.search(r'\bamazon\b', text, re.I) else ''
    for row in previous:
        message = row['text']
        value = direct_query(message)
        if value:
            return clean_query(value + retailer) if retailer and 'amazon' not in value.lower() else value
        if PRIVATE.search(message) or NEGATED.search(message): return None
        if reference_request(message):
            if re.search(r'\bamazon\b', message, re.I): retailer = ' Amazon'
            continue
        # A narrowly scoped correction can refine the last explicit public topic.
        if re.search(r"(?i)\b(?:ce livre|cet ouvrage)\b", message) and re.search(r'(?i)\bamazon\b', message):
            retailer = ' Amazon'
            continue
        return None  # Changed topic: do not mine unrelated/private history.
    return None
