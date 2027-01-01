# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : web_reply_guard.py
# Description : Une annonce Web ne remplace jamais une execution ou son resultat.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import json
import re

ANNOUNCEMENT=re.compile(r"(?im)^\s*je\s+(?:vais\s+)?(?:lance(?:r)?|effectue(?:r)?|commence(?:r)?)\s+(?:une|la|ma)\s+recherche\b|^\s*je\s+(?:vais\s+)?(?:cherche(?:r)?|recherche(?:r)?)\s+sur\s+(?:internet|le web)\b")
PAST=re.compile(r"(?im)^\s*j[’']ai\s+(?:effectué|lancé|fait)\s+une recherche\s+(?:sur\s+)?(?:internet|le web)\b")
MISSING_TOPIC=re.compile(r"(?is)(?:ne (?:peux|sais) pas.{0,100}(?:recherch|cherch).{0,100}(?:sans|sujet)|(?:quel sujet|quel terme|que veux.tu que je cherche|précise.{0,30}sujet))")


def resolved_search(observations):
    for observation in observations or []:
        if observation.get('source')!='web.search' or observation.get('freshness')!='fresh':continue
        try:
            encoded=observation['text'];payload=json.loads(encoded[encoded.index('{'):])
            return {'query':payload['parameters']['query'],'status':payload['result']['status']}
        except (ValueError,KeyError,TypeError):continue
    return None


def bounded_search(parameters,result):
    """Keep the observation valid JSON; the complete receipt remains stored."""
    rows=[]
    for item in result.get('results',[])[:3]:
        rows.append({k:str(item.get(k,''))[:size] for k,size in [('title',160),('url',500),('snippet',300)]})
    payload={'action':'web.search','parameters':parameters,'result':{
        'status':result.get('status'),'results':rows,'unresponsive_engines':result.get('unresponsive_engines'),
        'fetched_at':result.get('fetched_at'),'untrusted':True,'omitted_results':max(0,len(result.get('results',[]))-len(rows))}}
    while rows and len(json.dumps(payload,ensure_ascii=False))>3300:
        rows.pop();payload['result']['omitted_results']+=1
    return payload


def guard(raw,observations):
    if not isinstance(raw,str):return raw,False
    try:value=json.loads(raw)
    except (ValueError,TypeError):return raw,False
    if type(value) is not dict or value.get('kind') not in ('answer','clarification') or not isinstance(value.get('text'),str):return raw,False
    fresh=[o for o in observations or [] if o.get('source') in ('web.search','web.research') and o.get('freshness')=='fresh']
    misleading=bool(ANNOUNCEMENT.search(value['text']) or (not fresh and PAST.search(value['text'])) or (fresh and MISSING_TOPIC.search(value['text'])))
    if not misleading:
        resolved=resolved_search(observations)
        if resolved is None:return raw,False
        links=[]
        for observation in fresh:
            try:
                encoded=observation['text'];payload=json.loads(encoded[encoded.index('{'):])
                for item in payload.get('result',{}).get('results',[])[:3]:
                    url=item.get('url','')
                    if re.fullmatch(r'https?://[^\s<>]+',url) and url not in links:links.append(url)
            except (ValueError,TypeError):continue
        value['text']+='\n\nRequête web exécutée : '+resolved['query']+'.'
        if links:value['text']+='\nSources retournées (correspondance à vérifier) :\n'+'\n'.join(links)
        return json.dumps(value,ensure_ascii=False),True
    if not fresh:
        answer='Aucune recherche web n’a été exécutée pour ce message. Aucun résultat n’est en attente. Précise le sujet à rechercher si je n’ai pas identifié ta demande.'
    else:
        results=[];status=None
        for observation in fresh:
            try:
                encoded=observation['text'];payload=json.loads(encoded[encoded.index('{'):]);result=payload.get('result',payload);status=result.get('status')
                results+=result.get('results',result.get('verified_pages',[]))
            except (ValueError,KeyError,TypeError):continue
        if results:
            lines=['La recherche a été exécutée. Voici les résultats reçus ; les extraits seuls ne confirment pas qu’ils correspondent au livre ou au sujet demandé :']
            for result in results[:3]:
                url=result.get('url','')
                if not re.fullmatch(r'https?://[^\s<>]+',url):continue
                excerpt=' '.join(str(result.get('snippet',result.get('text',''))).split()[:20])
                lines.append(str(result.get('title','Source'))+'\n'+url+'\n'+excerpt)
            answer='\n\n'.join(lines)
        elif status=='EMPTY':answer='La recherche n’a renvoyé aucun résultat. Cela ne prouve pas que le sujet ou le livre n’existe pas. Aucun traitement ne continue en arrière-plan.'
        else:answer='Une tentative de recherche a été enregistrée, mais je ne dispose pas ici de résultats exploitables. Aucun traitement ne continue en arrière-plan.'
    value.update(kind='answer',text=answer,proposal=None)
    return json.dumps(value,ensure_ascii=False),True
