# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : test_model_residency.py
# Description : Residence et prechargement sans conversation.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import json
import pytest
from eidolon_core.contracts import ContractError
from eidolon_core.model_config import _decode
from eidolon_core.ollama_model import OllamaConfig, OllamaModel
from eidolon_core.model_warmup import warmup
from eidolon_core.dialogue import ChatDialogueModel, build_messages
from eidolon_core.diagnostics import demo_catalog


def config(**kw):
    return OllamaConfig(endpoint='http://127.0.0.1:11434',model='fixture',options={'num_predict':128,'num_ctx':16384},**kw)


@pytest.mark.parametrize('bad',[True,False,-2,86401,1.5,'-1',{},[]])
def test_invalid_residency(bad):
    with pytest.raises(ContractError): config(keep_alive=bad)


@pytest.mark.parametrize('keep',[None,-1,0,1800,86400])
def test_loader_and_dialogue_payload(keep):
    value={'version':1,'provider':'ollama','endpoint':'http://127.0.0.1:11434','model':'fixture',
           'options':{'num_predict':128},'keep_alive':keep,'think':False}
    adapter=_decode(json.dumps(value).encode())
    assert adapter.config.keep_alive == keep
    catalog=demo_catalog()
    model=ChatDialogueModel(adapter,catalog)
    for text in ['salut','Que disent les notes ?']:
        sent=json.loads(model._wrap(build_messages(text,[],None,catalog)))
        assert sent['keep_alive'] == (keep if keep is not None else '30m')
        assert sent['think'] is False
    if keep is not None: assert adapter.config.manifest()['keep_alive']==keep
    else: assert 'keep_alive' not in adapter.config.manifest()


def test_residency_affects_model_identity():
    assert OllamaModel(config()).model_id != OllamaModel(config(keep_alive=-1)).model_id


def test_warmup_empty_messages_matches_context_and_no_conversation():
    seen=[]
    class Transport:
        def post(self,url,body,**limits):
            seen.append(json.loads(body));assert limits['timeout']<=60
            return 200,'application/json',b'{"done":true,"done_reason":"load"}'
    result=warmup(OllamaModel(config(keep_alive=-1),Transport()))
    assert result['status']=='WARMUP_COMPLETED' and result['conversation_created'] is False
    assert seen==[{'model':'fixture','messages':[],'stream':False,'options':{'num_ctx':16384,'num_predict':128},'keep_alive':-1}]


@pytest.mark.parametrize('payload,status',[(b'{"done":false}',200),(b'{"done":true,"error":"failure"}',200),(b'{}',503),(b'not-json',200)])
def test_failed_warmup_never_reports_ready(payload,status):
    class Transport:
        def post(self,*args,**kwargs): return status,'application/json',payload
    with pytest.raises(ValueError): warmup(OllamaModel(config(keep_alive=-1),Transport()))


@pytest.mark.parametrize('keep',[None,0])
def test_warmup_requires_explicit_retention(keep):
    with pytest.raises(ValueError): warmup(OllamaModel(config(keep_alive=keep)))
