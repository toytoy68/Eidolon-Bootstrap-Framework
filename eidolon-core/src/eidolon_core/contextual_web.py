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


def reference_request(text):
    if not isinstance(text,str):return False
    t=normalized(text)
    return bool(re.fullmatch(r'(?:recherche|cherche)(?: sur (?:internet|le web))?(?: (?:par rapport a|sur|concernant) (?:ma|la) question precedente)?',t)
                or re.fullmatch(r'(?:cherche|recherche) (?:ca|cela) sur (?:internet|le web)',t))


def direct_query(text):
    if not isinstance(text,str) or len(text)>1200 or PRIVATE.search(text) or reference_request(text):return None
    match=PUBLIC.fullmatch(text) or INFORMATION.fullmatch(text)
    if not match:return None
    value=' '.join(match[1].replace('\\"','"').split()).rstrip(' ?!')
    return value if 3<=len(value)<=200 else None


def resolve(text,conversations=None,conversation=None,turn_key=None):
    value=direct_query(text)
    if value or conversations is None:return value
    if not isinstance(text,str):return None
    confirmation=normalized(text) in ('oui','oui merci','oui stp','vas-y')
    if not reference_request(text) and not confirmation:return None
    previous=conversations.recent_user_turns(conversation,turn_key,limit=8)
    if not previous:return None
    if confirmation:
        reply=previous[0].get('reply_text') or ''
        if not re.search(r'(?i)(?:souhaites.tu|veux.tu).{0,120}(?:recherche|chercher).{0,80}(?:web|internet).{0,80}\?',reply):return None
    # Do not skip a changed topic or borrow an assistant/memory-generated query.
    for row in previous:
        message=row['text']
        if reference_request(message):continue
        return direct_query(message)
    return None
