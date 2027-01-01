# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : web_reply_guard.py
# Description : Une annonce Web ne remplace jamais une execution ou son resultat.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import json
import re

ANNOUNCEMENT=re.compile(r"(?im)^\s*je\s+(?:vais\s+)?(?:(?:re)?lance(?:r)?|approfondi(?:r|s)|effectue(?:r)?|commence(?:r)?)\s+(?:une|la|ma|mes|les)\s+recherches?\b|^\s*je\s+(?:vais\s+)?(?:cherche(?:r)?|recherche(?:r)?)\s+sur\s+(?:internet|le web)\b")
PAST=re.compile(r"(?im)^\s*j[’']ai\s+(?:effectué|lancé|fait)\s+une recherche\s+(?:sur\s+)?(?:internet|le web)\b")
MISSING_TOPIC=re.compile(r"(?is)(?:ne (?:peux|sais) pas.{0,100}(?:recherch|cherch).{0,100}(?:sans|sujet)|(?:quel sujet|quel terme|que veux.tu que je cherche|précise.{0,30}sujet))")


def resolved_search(observations):
    for observation in observations or []:
        if observation.get('source') not in ('web.search','web.research') or observation.get('freshness')!='fresh':continue
        try:
            encoded=observation['text'];payload=json.loads(encoded[encoded.index('{'):])
            return {'query':payload['parameters']['query'],'status':payload['result']['status'],'action':observation['source']}
        except (ValueError,KeyError,TypeError):continue
    return None


def bounded_search(parameters,result):
    """Keep the observation valid JSON; the complete receipt remains stored."""
    rows=[]
    for item in result.get('results',[])[:3]:
        rows.append({k:str(item.get(k,''))[:size] for k,size in [('title',160),('url',500),('snippet',300)]})
    payload={'action':'web.search','parameters':parameters,'result':{
        'status':result.get('status'),'results':rows,'unresponsive_engines':result.get('unresponsive_engines'),
        'fetched_at':result.get('fetched_at'),'provider':result.get('provider'),'untrusted':True,'omitted_results':max(0,len(result.get('results',[]))-len(rows))}}
    while rows and len(json.dumps(payload,ensure_ascii=False))>3300:
        rows.pop();payload['result']['omitted_results']+=1
    return payload


def bounded_evidence(action, parameters, result):
    payload = bounded_search(parameters, result)
    payload['action'] = action
    if action == 'web.research':
        data = payload['result']
        data['verified_pages'] = [{k: str(p.get(k, ''))[:n] for k,n in [('title',160),('url',500),('text',1800)]}
                                  for p in result.get('verified_pages', [])[:2]]
        data['rejected'] = [{k: str(p.get(k,''))[:n] for k,n in [('url',300),('reason',80)]} for p in result.get('rejected',[])[:2]]
        # Prefer page evidence; remove candidate snippets first, then shorten page extracts.
        for hit in data['results']: hit.pop('snippet', None)
        while data['results'] and len(json.dumps(payload,ensure_ascii=False)) > 3300:
            data['results'].pop(); data['omitted_results'] += 1
        while len(json.dumps(payload,ensure_ascii=False)) > 3300:
            pages = data['verified_pages']
            if any(len(p['text']) > 80 for p in pages):
                for page in pages: page['text'] = page['text'][:max(80,len(page['text'])//2)]
            elif data['rejected']: data['rejected'].pop()
            elif pages: pages.pop()
            else: break
    return payload


def evidence_items(observations):
    for observation in observations or []:
        if observation.get('source') not in ('web.search','web.research') or observation.get('freshness') != 'fresh': continue
        try:
            text = observation['text']; payload = json.loads(text[text.index('{'):])
            yield observation['source'], payload
        except (ValueError, KeyError, TypeError): continue


def evidence_text(action, payload):
    result = payload.get('result', payload)
    lines = ['Requête web exécutée : ' + payload.get('parameters',{}).get('query','sujet demandé') + '.']
    if result.get('provider'): lines.append('Moteur : ' + str(result['provider']) + '.')
    if result.get('unresponsive_engines'):
        lines.append('Recherche partielle : certains moteurs n’ont pas répondu. Aucune conclusion d’absence ne peut en être tirée.')
    rows = result.get('results', [])[:3]
    if rows:
        lines.append('Résultats du moteur (extraits indexés ; une page non lue n’est pas une source vérifiée) :')
        for item in rows:
            url = item.get('url','')
            if re.fullmatch(r'https?://[^\s<>]+',url):
                title = str(item.get('title','Source'))
                # Short quotations only; no full article/book excerpts in search reports.
                excerpt = ' '.join(str(item.get('snippet','')).split()[:max(0,25-len(title.split()))])
                lines.append(title + '\n' + url + ('\nExtrait indexé : « '+excerpt+'… »' if excerpt else ''))
    pages = result.get('verified_pages', [])
    if pages:
        lines.append('Pages effectivement lues :\n' + '\n'.join(p['url'] for p in pages))
    if result.get('rejected'):
        lines.append('Lectures non abouties :\n' + '\n'.join(p['url']+' — '+p['reason'] for p in result['rejected']))
    if not rows and not pages:
        lines.append('Aucun résultat exploitable reçu. Cela ne prouve pas que le sujet ou le livre n’existe pas.')
    if action == 'web.research':
        lines.append('Recherche limitée à une requête et deux tentatives de lecture de pages ; elle n’est pas exhaustive.')
    return '\n\n'.join(lines)


def guard(raw, observations):
    if not isinstance(raw,str): return raw,False
    try: value=json.loads(raw)
    except (ValueError,TypeError): return raw,False
    if type(value) is not dict or value.get('kind') not in ('answer','clarification') or not isinstance(value.get('text'),str): return raw,False
    items = list(evidence_items(observations))
    if items:
        action, payload = items[0]
        # A search response is rendered from actual receipts, never from the model's
        # speculative claims of absence or future work. Deep reads can be summarized.
        answer = evidence_text(action,payload)
        if action == 'web.research' and payload.get('result',{}).get('verified_pages'):
            if not (ANNOUNCEMENT.search(value['text']) or MISSING_TOPIC.search(value['text'])):
                answer = value['text'] + '\n\n' + answer
        value.update(kind='answer',text=answer,proposal=None)
        return json.dumps(value,ensure_ascii=False),True
    false_claim = (ANNOUNCEMENT.search(value['text']) or PAST.search(value['text'])
                   or re.search(r"(?i)je vois (?:maintenant )?(?:les )?résultats.{0,30}google",value['text']))
    if not false_claim: return raw,False
    value.update(kind='answer',text='Aucune recherche web n’a été exécutée pour ce message. Aucun résultat n’est en attente. Précise le sujet à rechercher si je n’ai pas identifié ta demande.',proposal=None)
    return json.dumps(value,ensure_ascii=False),True


def handles_report(observations):
    return any(action == 'web.search' or not payload.get('result',{}).get('verified_pages')
               for action,payload in evidence_items(observations))


class SearchReport:
    """Return receipt-backed search hits immediately; reserve the LLM for page synthesis."""
    model_id='core/web-search-report/1'
    requires_gpu=False

    def reply(self,text,history,memory,observations=None,media=None,personality=None):
        action,payload=next(evidence_items(observations))
        return json.dumps({'version':1,'kind':'answer','text':evidence_text(action,payload),'proposal':None},ensure_ascii=False),{
            'history_used':0,'history_dropped':len(history),'memory_dropped':False,'prompt_bytes':None,
            'observations_used':len(observations or []),'observations_dropped':0}
