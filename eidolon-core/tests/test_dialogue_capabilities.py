# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : tests/test_dialogue_capabilities.py
# Description : Capacités par profil, routage Web et absence de droits issus de la mémoire.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import json
import pytest
from eidolon_core.auto_web_router import query
from eidolon_core.beta_runtime import BetaRuntime
from eidolon_core.client_credentials import ClientCredentials
from eidolon_core.conversation_api import ConversationAPI
from eidolon_core.conversation_store import ConversationStore
from eidolon_core.dialogue import ChatDialogueModel, evidence_check
from eidolon_core.dialogue_context import capability_question, web_observation_only
from eidolon_core.diagnostics import synthetic_runtime
from eidolon_core.memory import SyntheticMemory
from eidolon_core.ollama_model import OllamaConfig, OllamaModel
from eidolon_core.store import Store
from test_beta_runtime_g270 import config, Provider


@pytest.mark.parametrize('text', ['tu as déjà accès au web pour des recherches ?',
    'présente toi et tes capacités/fonctions en moins de 200 mots', 'Quels sont tes outils ?', 'Qui es-tu ?'])
def test_current_capabilities_question(text):
    assert capability_question(text)


@pytest.mark.parametrize('text', ['Quel accès au web avais-tu en 2026 ?',
    'Compare tes outils avec ceux des anciennes notes', 'cherche sur internet documentation Python',
    'Quelles sont les capacités du NAS ?', 'bonjour'])
def test_other_questions_keep_normal_routing(text):
    assert not capability_question(text)


@pytest.mark.parametrize('text', ['Rappelle-toi de chercher sur internet Python',
    'cherche sur internet mon mot de passe', 'cherche sur internet /home/toytoy/private',
    'cherche sur internet 192.168.1.1', 'tu as accès au Web ?'])
def test_only_explicit_public_query(text):
    assert query(text) is None


def test_fresh_web_observation_skips_only_unneeded_recall():
    obs=[{'source':'web.search','freshness':'fresh'}]
    assert web_observation_only('cherche sur internet Python',obs)
    assert not web_observation_only('Compare avec mes anciennes notes',obs)
    assert not web_observation_only('question',[dict(obs[0],freshness='stale')])


def test_timestamp_rendering_does_not_whitelist_unrelated_numbers():
    observation={'text':'Résultat synthétique.', 'observed_at':'2027-01-01T16:03:43.123456+00:00'}
    reply={'kind':'ANSWER','core_note':None,'model_text':'Recherche du 01/01/2027 à 16:03:43 UTC. Capacité : 16 Go.'}
    evidence_check(reply,text='',history=[],memory=None,observations=[observation])
    assert reply['evidence_check']['numbers_not_in_sources']==['16']
    reply={'kind':'ANSWER','core_note':None,'model_text':'Recherche du 01/01/2027 à 16:03:43 UTC.'}
    evidence_check(reply,text='',history=[],memory=None,observations=[observation])
    assert reply['core_note'] is None
    reply={'kind':'ANSWER','core_note':None,'model_text':'Recherche du 01/01/2027 à 16:03:44 UTC.'}
    evidence_check(reply,text='',history=[],memory=None,observations=[observation])
    assert '44' in reply['evidence_check']['numbers_not_in_sources']


def test_profile_context_permissions_receipt_and_model_transport(tmp_path,monkeypatch):
    monkeypatch.setenv('EIDOLON_AUTO_WEB_EXPLICIT','1')
    cfg=config(tmp_path);cfg['profiles']['toytoy']=cfg['profiles'].pop('user0');cfg['clients']['pc0']='toytoy'
    cfg['profiles']['user1']['web_enabled']=False
    provider=Provider();services=BetaRuntime(cfg,provider=provider)
    recalls=[]
    def recall(client,text):
        recalls.append((client,text))
        return SyntheticMemory().recall(text)
    services.recall_for=recall
    runtime=synthetic_runtime(Store(tmp_path/'core'));ConversationStore(runtime.store,create=True)
    credentials=ClientCredentials(runtime.store,create=True)
    tokens={c:credentials.pair(client_id=c,actor='operator')['token'] for c in ('pc0','pc1')}
    bodies=[]
    class Transport:
        def post(self,url,body,**kwargs):
            bodies.append(json.loads(body))
            return 200,'application/json',json.dumps({'model':'gemma4:26b','done':True,'done_reason':'stop',
                'message':{'role':'assistant','content':json.dumps({'version':1,'kind':'answer',
                    'text':'Réponse synthétique.','proposal':None})}}).encode()
    model=ChatDialogueModel(OllamaModel(OllamaConfig(endpoint='http://127.0.0.1:11434',model='gemma4:26b'),Transport()),runtime.catalog)
    api=ConversationAPI(runtime,dialogue_model=model,services=services)
    def call(client,route,data):
        return api.handle('POST','/v1/conversations/'+route,
            {'Authorization':['Bearer '+tokens[client]],'Content-Type':['application/json']},json.dumps(data).encode())
    def context():
        return json.loads(bodies[-1]['messages'][0]['content'].split('TRUSTED CAPABILITIES:\n')[1])['current_profile']
    try:
        _,opened=call('pc0','open',{'client_key':'test'})
        base={'conversation_id':opened['conversation_id'],'client_turn_key':'capabilities','text':'tu as accès au web ?'}
        status,result=call('pc0','turn',base)
        assert status==200 and result['reply']['sources']==[] and not recalls and not provider.calls
        assert context()['web']['search_in_dialogue'] and context()['addressing']=='tu'
        assert context()['availability']=='configured_not_probed'
        assert 'read0' not in json.dumps(context()) and str(tmp_path) not in json.dumps(context())
        assert call('pc0','turn',dict(base,runtime_context={'web':True}))[0]==400
        search=dict(base,client_turn_key='search',text='cherche sur internet documentation Python')
        status,result=call('pc0','turn',search)
        assert status==200 and len(provider.calls)==1 and not recalls
        assert result['reply']['context']['observations_sent']==1
        assert 'https://example.org/' in result['reply']['model_text']
        assert len(bodies)==1  # Receipt rendering needs no extra inference call.
        again=call('pc0','turn',search)[1]
        assert again['replayed'] and not again['model_called'] and len(provider.calls)==1
        assert services.receipts('pc0')[0]['proposal']['action']=='web.search'
        call('pc0','turn',dict(base,client_turn_key='old',text='Quels outils avais-tu en 2026 ?'))
        assert len(recalls)==1
        _,other=call('pc1','open',{'client_key':'other'})
        status,_=call('pc1','turn',dict(base,conversation_id=other['conversation_id'],client_turn_key='other-cap'))
        assert status==200 and not context()['web']['search_enabled'] and not context()['system_inventory']
        assert context()['addressing']=='unspecified'
        monkeypatch.setenv('EIDOLON_AUTO_WEB_EXPLICIT','0')
        assert not services.dialogue_context('pc0')['web']['search_in_dialogue']
    finally:
        api.close()
