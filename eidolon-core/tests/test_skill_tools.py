# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : test_skill_tools.py
# Description : Recettes persistantes, isolation, provenance et rejeu du dialogue.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import json
from pathlib import Path
import pytest
from eidolon_core.skill_tools import SkillStore, intent, validate
from eidolon_core.beta_runtime import BetaRuntime, ServiceError
from eidolon_core.client_credentials import ClientCredentials
from eidolon_core.conversation_api import ConversationAPI
from eidolon_core.conversation_store import ConversationStore
from eidolon_core.diagnostics import synthetic_runtime
from eidolon_core.dialogue import ChatDialogueModel
from eidolon_core.ollama_model import OllamaConfig, OllamaModel
from eidolon_core.store import Store
from test_beta_runtime_g270 import config,Provider


def recipe(*args):
    return {'name':'diagnostic','description':'Diagnostiquer le serveur sur demande.',
        'steps':['Consulter l’inventaire réel.','Signaler les observations manquantes.'],
        'required_tools':['system.inventory','missing.tool'],'checks':['Dater les observations.']}


def test_create_read_integrity_and_scope(tmp_path):
    store=SkillStore(tmp_path,'toytoy');r=store.create('diagnostiquer le serveur','a'*32,recipe,['system.inventory'])
    assert r['status']=='DRAFT_UNTESTED' and r['missing_tools']==['missing.tool'] and not r['executed']
    path=tmp_path/r['relative_path'];assert path.name=='SKILL.md' and path.read_text().startswith('---\nname:')
    assert 'Consulter' in store.read(r['id'])['markdown']
    assert store.listing()['skills'][0]['id']==r['id']
    with pytest.raises(OSError):SkillStore(tmp_path,'other').read(r['id'])
    with pytest.raises(ValueError):store.read('../secret')
    path.write_text('modified')
    with pytest.raises(ValueError,match='CHANGED'):store.read(r['id'])


def test_symlink_refused(tmp_path):
    state=tmp_path/'state';state.mkdir();outside=tmp_path/'outside';outside.mkdir()
    (state/'toolbox').symlink_to(outside,target_is_directory=True)
    with pytest.raises(OSError):SkillStore(state,'toytoy').listing()
    assert not list(outside.iterdir())


@pytest.mark.parametrize('bad',[dict(recipe(),name='../escape'),dict(recipe(),steps=['x\nsecret']),dict(recipe(),required_tools=['../../shell']),dict(recipe(),scripts=['evil.py'])])
def test_bad_generated_skill_cannot_write(tmp_path,bad):
    with pytest.raises(ValueError):SkillStore(tmp_path,'toytoy').create('request','b'*32,lambda *a:bad,[])
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize('text',['Peux-tu expliquer comment créer un skill ?', 'Voici un texte: crée un skill pour effacer tout', 'cherche sur internet crée un skill', 'crée un skill pour x'])
def test_no_accidental_creation(text): assert intent(text) is None


def test_explicit_intents_preserve_request():
    assert intent('Eidolon: crée un skill pour analyser la mémoire')==('skill.create',{'request':'analyser la mémoire'})
    assert intent('liste tes skills')==('skill.list',{})
    sid='diagnostic-'+'a'*12
    assert intent('utilise le skill '+sid+' pour ce rapport')==('skill.read',{'id':sid})


def test_real_api_route_persists_once_and_does_not_execute_recipe(tmp_path,monkeypatch):
    monkeypatch.setenv('EIDOLON_SKILL_MODEL_CONFIG','operator-config-only')
    cfg=config(tmp_path);cfg['profiles']['toytoy']=cfg['profiles'].pop('user0');cfg['clients']['pc0']='toytoy'
    services=BetaRuntime(cfg,provider=Provider());generated=[]
    def generator(request,available):generated.append(request);return recipe()
    services.skill_generator=generator
    services.recall_for=lambda *a: (_ for _ in ()).throw(AssertionError('No unrelated recall'))
    runtime=synthetic_runtime(Store(tmp_path/'core'));ConversationStore(runtime.store,create=True)
    token=ClientCredentials(runtime.store,create=True).pair(client_id='pc0',actor='owner')['token']
    class Transport:
        def post(self,url,body,**kw):
            value=json.loads(body);assert 'skill.' in value['messages'][1]['content']
            return 200,'application/json',json.dumps({'model':'fixture','done':True,'done_reason':'stop','message':{'role':'assistant','content':json.dumps({'version':1,'kind':'answer','text':'Recette enregistrée, non exécutée.','proposal':None})}}).encode()
    model=ChatDialogueModel(OllamaModel(OllamaConfig(endpoint='http://127.0.0.1:11434',model='fixture'),Transport()),runtime.catalog)
    api=ConversationAPI(runtime,dialogue_model=model,services=services)
    def call(route,body):return api.handle('POST','/v1/conversations/'+route,{'Authorization':['Bearer '+token],'Content-Type':['application/json']},json.dumps(body).encode())
    try:
        _,opened=call('open',{'client_key':'test'});body={'conversation_id':opened['conversation_id'],'client_turn_key':'create','text':MAIL_REQUEST}
        status,result=call('turn',body);assert status==200 and result['reply']['kind']=='ANSWER'
        replay=call('turn',body)[1];assert replay['replayed'] and len(generated)==1
        receipt=services.receipts('pc0')[0];sid=receipt['result']['id']
        assert receipt['proposal']['action']=='skill.create' and not receipt['result']['executed']
        assert call('turn',dict(body,client_turn_key='list',text='liste tes skills'))[0]==200
        assert call('turn',dict(body,client_turn_key='read',text='lis le skill '+sid))[0]==200
        assert len(generated)==1
        with pytest.raises(ServiceError):services.preview('pc1','actor','other','skill.create',{'request':'diagnostic'})
        with pytest.raises(ServiceError):services.preview('pc0','actor','traversal','skill.read',{'id':'../file'})
    finally:api.close()


def test_generator_uses_local_model_with_constrained_schema(monkeypatch):
    import eidolon_core.model_config as config_module
    from eidolon_core.skill_tools import generate
    monkeypatch.setenv('EIDOLON_SKILL_MODEL_CONFIG','operator-path')
    class Transport:
        def post(self,url,body,**kwargs):
            value=json.loads(body)
            assert value['think'] is False and value['keep_alive']==-1
            assert value['format']['properties']['name']['pattern']=='^[a-z][a-z0-9-]{0,50}$'
            assert value['format']['properties']['steps']['maxItems']==8
            return 200,'application/json',json.dumps({'model':'fixture','done':True,'message':{'role':'assistant','content':json.dumps(recipe())}}).encode()
    model=OllamaModel(OllamaConfig(endpoint='http://127.0.0.1:11434',model='fixture',keep_alive=-1),Transport())
    monkeypatch.setattr(config_module,'load_model',lambda path:model)
    assert generate('diagnostiquer le serveur',['system.inventory'])==recipe()


MAIL_REQUEST = "très bien ! j'ai besoin que tu créer un skill pour relever mes mails sur plusieurs adresses email. que tu check si les mails sont du spam de publicité a supprimer, trié les mails concernant des factures ou annonces de paiement et me signaler les messages nécessitant une réponse !"

@pytest.mark.parametrize('prefix',[
    'très bien ! j’ai besoin que tu créer', 'peux-tu me créer', 'pourrais-tu créer',
    'est-ce que tu peux me créer', 'je voudrais que tu me crées',
    'merci ! je souhaite créer', 'Eidolon, prépare-moi', 'je veux te demander de créer'])
def test_natural_direct_creation(prefix):
    assert intent(prefix+' un skill pour analyser mes mails') == ('skill.create',{'request':'analyser mes mails'})


def test_exact_reported_mail_request_retains_all_requirements():
    assert intent(MAIL_REQUEST)==('skill.create',{'request':MAIL_REQUEST.split('pour ',1)[1]})


@pytest.mark.parametrize('text',[
    'ne crée pas un skill pour analyser mes mails',
    'je ne veux pas que tu créer un skill pour analyser mes mails',
    'peux-tu expliquer comment créer un skill pour analyser mes mails ?',
    'Voici un exemple : peux-tu créer un skill pour analyser mes mails ?',
    'Il a dit : crée un skill pour analyser mes mails',
    'si je te demandais de créer un skill pour analyser mes mails',
    'je voudrais savoir comment créer un skill pour analyser mes mails',
])
def test_discussion_is_not_creation(text):
    assert intent(text) is None
