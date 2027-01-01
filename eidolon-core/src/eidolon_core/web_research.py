# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : web_research.py
# Description : Recherche et lectures HTTPS bornees, avec preuves et erreurs separees.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import re
import unicodedata
from urllib.parse import urlsplit
from .egress import WebPolicy
from .research import _classify_page, ResearchLimits


def focused_extract(body, query):
    # Select a window near the user's query, avoiding long menus before the article.
    def norm(value):
        return ''.join(c for c in unicodedata.normalize('NFKD',value.casefold()) if not unicodedata.combining(c))
    words = set(re.findall(r"[a-z0-9]{3,}", norm(query))) - {'les','des','dans','sur','pour','avec','livre'}
    if not words: return body[:2400]
    offset=0; best=(0,0)
    for line in body.splitlines(True):
        found=len(words & set(re.findall(r"[a-z0-9]{3,}",norm(line))))
        if found > best[0]: best=(found,offset)
        offset+=len(line)
    start=max(0,best[1]-80)
    return body[start:start+2400]


def execute(provider, reader, query):
    hits, unavailable = provider.query(query, 5)
    pages, rejected, hosts = [], [], set()
    attempts = 0
    for hit in hits:
        if attempts >= 2: break
        url = hit['url']
        parsed = urlsplit(url)
        host = parsed.hostname or ''
        family = 'amazon' if re.fullmatch(r'(?:www\.)?amazon\.(?:[a-z]{2,3}|(?:com|co)\.[a-z]{2})', host) else host
        if parsed.scheme != 'https' or not host or family in hosts: continue
        # Avoid downloading books/files while researching bibliographic metadata.
        if parsed.path.lower().endswith(('.pdf', '.epub', '.zip', '.mp3', '.mp4')): continue
        hosts.add(family)
        attempts += 1
        try:
            page = reader.read(url, WebPolicy())
            # Redirected challenge pages are not successful article reads even if
            # their HTML title is generic or localized and the status is HTTP 200.
            if re.search(r'(?i)/(?:captcha|challenge|login|signin)(?:[/?#]|$)', page.url):
                rejected.append({'url':url, 'reason':'CHALLENGE_OR_LOGIN'})
                continue
            status, body, _ = _classify_page(page, ResearchLimits())
            if status == 'READ' and body.strip():
                pages.append({'url':page.url, 'title':hit['title'], 'text':focused_extract(body, query), 'status':'FETCHED', 'untrusted':True})
            else: rejected.append({'url':url, 'reason':status})
        except Exception as exc:
            code = getattr(exc, 'code', None)
            reason = code if code in {'TOO_LARGE','TIMEOUT','ACCESS_DENIED','RATE_LIMITED','TLS_ERROR','POLICY_REFUSED','UNSUPPORTED_CONTENT','UNAVAILABLE'} else 'FETCH_UNAVAILABLE'
            rejected.append({'url':url, 'reason':reason})
    return {'status':'OK' if pages else 'UNVERIFIED', 'verified_pages':pages,
            'results':hits, 'citations_allowed':[p['url'] for p in pages],
            'candidate_count':len(hits), 'rejected':rejected, 'read_attempts':attempts,
            'unresponsive_engines':unavailable, 'provider':provider.provider_id, 'untrusted':True,
            'note':'Search snippets are not page reads. Bounded research is not exhaustive.'}
