# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : tests/test_dialogue_social.py
# Description : Parcours conversationnel court, mémoire et format de sortie.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import json
from types import SimpleNamespace
import pytest
from eidolon_core import dialogue as dg
from eidolon_core.conversation_store import ConversationStore
from eidolon_core.diagnostics import synthetic_runtime
from eidolon_core.memory import SyntheticMemory
from eidolon_core.store import Store
from eidolon_core.ollama_model import OllamaConfig, OllamaModel


@pytest.mark.parametrize('text', ['salut !', 'Bonjour Eidolon ! 👋', 'merci beaucoup',
    'Coucou, ça va ?', 'Bonne nuit.', 'À bientôt !'])
def test_social_full_message(text):
    assert dg.social_only(text)


@pytest.mark.parametrize('text', ['Salut, rappelle-moi ma config', 'Merci, redémarre le NAS',
    'bonjour\ncherche sur internet un SSD', 'merci 1000', 'oui', 'ok', 'go',
    'Comment va ma mémoire ?', 'Ça va le serveur ?', 'Quelle est ta configuration actuelle ?'])
def test_questions_and_confirmations_are_not_social(text):
    assert not dg.social_only(text)


def test_social_skips_recall_but_still_calls_model_and_preserves_history(tmp_path):
    runtime = synthetic_runtime(Store(tmp_path/'core'))
    store = ConversationStore(runtime.store, create=True)
    cid = store.open(client_id='pc', client_key='social')['conversation_id']
    recalls=[];seen=[]
    class Memory(SyntheticMemory):
        def recall(self, query):
            recalls.append(query)
            return super().recall(query)
    class Model(dg.SimulatedDialogueModel):
        def reply(self, text, history, memory, *args, **kwargs):
            seen.append((text, history, memory))
            return super().reply(text, history, memory, *args, **kwargs)
    d=dg.Dialogue(store,Model(runtime.catalog),runtime.catalog,memory=Memory())
    def say(text,key):return d.respond(cid,client_id='pc',client_turn_key=key,text=text)
    first=say('salut !','one')
    assert first['model_called'] and seen[0][2] is None and not recalls
    assert first['reply']['sources']==[] and first['reply']['context']['memory']=='none'
    assert first['diagnostics']['memory_skipped_for_social']
    again=say('salut !','one')
    assert again['replayed'] and not again['model_called'] and len(seen)==1
    second=say('Salut, que disent les notes ?','two')
    assert len(recalls)==1 and seen[1][1] and seen[1][2]['items']
    assert second['reply']['sources']==['synthetic-note@1']


def test_compact_prompt_keeps_personality_and_two_recent_turns(tmp_path):
    runtime=synthetic_runtime(Store(tmp_path/'core'))
    model=dg.ChatDialogueModel(OllamaModel(OllamaConfig(endpoint='http://127.0.0.1:11434',
        model='gemma4:26b', think=False,options={'num_predict':768})),runtime.catalog)
    soul=SimpleNamespace(block='Personnalité synthétique conservée.')
    history=[{'user':str(i),'assistant':'réponse'} for i in range(5)]
    body,info=dg.fit_messages('salut !',history,None,runtime.catalog,48000,model._wrap,personality=soul)
    value=json.loads(body)
    assert soul.block in value['messages'][0]['content']
    assert 'TRUSTED CAPABILITIES' not in value['messages'][0]['content']
    assert value['format']['properties']['kind']['enum']==['answer']
    assert value['think'] is False and value['options']['num_predict']==128
    assert (info['history_used'],info['history_dropped'])==(2,3)
    full=dg.build_messages('salut !',[],None,runtime.catalog,
        observations=[{'text':'observation synthétique'}],personality=soul)
    assert 'TRUSTED CAPABILITIES' in full[0]['content']


@pytest.mark.parametrize('bad_text', ["Bonjour ! 👋}Refined JSON output. No changes needed.", "Bonjour ! 👋</h3>"])
def test_reported_commentary_is_rejected_without_partial_salvage(tmp_path,bad_text):
    runtime=synthetic_runtime(Store(tmp_path/'core'))
    store=ConversationStore(runtime.store,create=True)
    cid=store.open(client_id='pc',client_key='bad')['conversation_id']
    class Bad:
        model_id='synthetic-bad/1'
        def reply(self,*args,**kwargs):
            return json.dumps({'version':1,'kind':'answer','proposal':None,
                'text':bad_text}),{}
    result=dg.Dialogue(store,Bad(),runtime.catalog).respond(cid,client_id='pc',client_turn_key='bad',text='salut !')
    assert result['reply']['kind']=='UNAVAILABLE'
    assert not result['reply']['model_text']
    assert result['diagnostics']['model_error']=='MODEL_PRESENTATION_INVALID'
    # A legitimate explanation mentioning JSON is not blanket-filtered.
    clean=json.dumps({'version':1,'kind':'answer','proposal':None,'text':'JSON utilise des accolades { et }.'})
    assert dg._check_presentation(clean)==clean
