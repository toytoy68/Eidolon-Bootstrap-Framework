# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : test_contextual_web.py
# Description : Recherche contextuelle, preuves d'execution et rejeu idempotent.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import json
import pytest
from eidolon_core.contextual_web import direct_query,resolve
from eidolon_core.web_reply_guard import guard,bounded_search

BOOK='peux-tu chercher des infos sur le livre : "Dans les bras d\'Eidolon" ?'

@pytest.mark.parametrize('text',[BOOK,'recherche sur internet Python','peux-tu chercher sur le web documentation Python ?'])
def test_natural_public_queries(text):assert direct_query(text)

@pytest.mark.parametrize('text',['ne cherche pas sur internet Python','explique comment chercher sur internet Python','cherche sur internet mon mot de passe','cherche des infos sur /home/toytoy/private','recherche sur internet','recherche par rapport a ma question précédente !'])
def test_no_invented_or_private_query(text):assert direct_query(text) is None

class History:
    def __init__(self,rows):self.rows=rows
    def recent_user_turns(self,*args,**kw):return self.rows

def test_context_uses_only_user_subject_and_stops_at_topic_change():
    previous=History([{'text':'recherche sur internet'},{'text':BOOK,'reply_text':'Je connais un autre titre inventé.'}])
    assert 'Dans les bras' in resolve('recherche par rapport a ma question précédente !',previous,'c','k')
    assert resolve('recherche sur internet',History([{'text':'salut'},{'text':BOOK}]),'c','k') is None
    assert resolve('oui',previous,'c','k') is None
    offered=History([{'text':BOOK,'reply_text':'Souhaites-tu que je tente une recherche sur le web ?'}])
    assert 'Dans les bras' in resolve('oui',offered,'c','k')

def raw(text):return json.dumps({'version':1,'kind':'answer','text':text,'proposal':None})

def test_announcement_requires_receipt_and_reports_results():
    text='Je lance une recherche sur le web pour trouver ce livre.'
    fixed,changed=guard(raw(text),[])
    assert changed and 'Aucun résultat n’est en attente' in json.loads(fixed)['text']
    result={'status':'OK','results':[{'url':'https://example.org/book','title':'Livre témoin','snippet':'Extrait'}]}
    evidence=[{'source':'web.search','freshness':'fresh','text':json.dumps({'result':result})}]
    fixed,changed=guard(raw(text),evidence)
    assert changed and 'https://example.org/book' in json.loads(fixed)['text']
    assert guard(raw('Je peux effectuer des recherches sur le web.'),[])[1] is False
    assert guard(raw('Voici les résultats obtenus.'),evidence)[1] is False
    assert guard(raw(text),[dict(evidence[0],freshness='stale')])[1]
    denial='Je ne peux pas lancer de recherche sans savoir sur quel sujet tu souhaites que je porte mon attention.'
    fixed,changed=guard(raw(denial),evidence)
    assert changed and 'https://example.org/book' in json.loads(fixed)['text']

def test_bounded_observation_keeps_valid_json_with_omissions():
    data=bounded_search({'query':'titre'},{'status':'OK','results':[{'title':'"'*200,'url':'https://example.org/'+'x'*500,'snippet':'"'*2000} for _ in range(5)]})
    assert len(json.dumps(data,ensure_ascii=False))<=3300 and data['result']['omitted_results']>0

def test_core_attaches_actual_query_and_urls_when_model_omits_them():
    evidence=[{'source':'web.search','freshness':'fresh','text':json.dumps({'parameters':{'query':'titre'},'result':{'status':'OK','results':[{'url':'https://example.org/book'}]}})}]
    fixed,changed=guard(raw('Le résultat ne confirme pas ce titre.'),evidence)
    assert changed and 'Requête web exécutée : titre.' in json.loads(fixed)['text']
    assert 'https://example.org/book' in json.loads(fixed)['text']

def test_paired_conversation_context_and_replay(tmp_path,monkeypatch):
    from eidolon_core.beta_runtime import BetaRuntime
    from eidolon_core.client_credentials import ClientCredentials
    from eidolon_core.conversation_api import ConversationAPI
    from eidolon_core.conversation_store import ConversationStore
    from eidolon_core.diagnostics import synthetic_runtime
    from eidolon_core.store import Store
    from eidolon_core.dialogue import SimulatedDialogueModel
    from test_beta_runtime_g270 import config,Provider
    cfg=config(tmp_path);cfg['profiles']['user0']['daily_web_limit']=20
    monkeypatch.setenv('EIDOLON_AUTO_WEB_EXPLICIT','1')
    provider=Provider();services=BetaRuntime(cfg,provider=provider)
    runtime=synthetic_runtime(Store(tmp_path/'core'));ConversationStore(runtime.store,create=True)
    token=ClientCredentials(runtime.store,create=True).pair(client_id='pc0',actor='owner')['token']
    api=ConversationAPI(runtime,dialogue_model=SimulatedDialogueModel(runtime.catalog),services=services)
    def call(route,body):return api.handle('POST','/v1/conversations/'+route,{'Authorization':['Bearer '+token],'Content-Type':['application/json']},json.dumps(body).encode())
    def turn(cid,key,text):
        status,result=call('turn',{'conversation_id':cid,'client_turn_key':key,'text':text});assert status==200,result
        return result
    try:
        cid=call('open',{'client_key':'book'})[1]['conversation_id']
        other=call('open',{'client_key':'other'})[1]['conversation_id']
        turn(cid,'q1',BOOK);assert len(provider.calls)==1
        turn(cid,'q2','recherche sur internet');assert len(provider.calls)==2
        turn(cid,'q3','recherche par rapport a ma question précédente !');assert len(provider.calls)==3
        assert len(set(provider.calls))==1 and 'Dans les bras' in provider.calls[0]
        again=turn(cid,'q3','recherche par rapport a ma question précédente !')
        assert again['replayed'] and len(provider.calls)==3
        assert resolve('recherche sur internet',api.conversations,other,'q1') is None
    finally:api.close()

def test_old_completed_turn_is_not_reexecuted_after_router_upgrade(tmp_path,monkeypatch):
    from eidolon_core.beta_runtime import BetaRuntime
    from eidolon_core.client_credentials import ClientCredentials
    from eidolon_core.conversation_api import ConversationAPI
    from eidolon_core.conversation_store import ConversationStore
    from eidolon_core.diagnostics import synthetic_runtime
    from eidolon_core.store import Store
    from eidolon_core.dialogue import SimulatedDialogueModel
    from test_beta_runtime_g270 import config,Provider
    provider=Provider();services=BetaRuntime(config(tmp_path),provider=provider)
    runtime=synthetic_runtime(Store(tmp_path/'core'));ConversationStore(runtime.store,create=True)
    token=ClientCredentials(runtime.store,create=True).pair(client_id='pc0',actor='owner')['token']
    api=ConversationAPI(runtime,dialogue_model=SimulatedDialogueModel(runtime.catalog),services=services)
    headers={'Authorization':['Bearer '+token],'Content-Type':['application/json']}
    def call(route,body):return api.handle('POST','/v1/conversations/'+route,headers,json.dumps(body).encode())
    try:
        monkeypatch.setenv('EIDOLON_AUTO_WEB_EXPLICIT','0')
        cid=call('open',{'client_key':'before'})[1]['conversation_id']
        request={'conversation_id':cid,'client_turn_key':'old','text':BOOK}
        status,original=call('turn',request);assert status==200 and provider.calls==[]
        monkeypatch.setenv('EIDOLON_AUTO_WEB_EXPLICIT','1')
        status,replayed=call('turn',request)
        assert status==200 and replayed['replayed'] and replayed['reply']==original['reply'] and provider.calls==[]
        assert call('turn',dict(request,text='different text'))[0]!=200
    finally:api.close()
