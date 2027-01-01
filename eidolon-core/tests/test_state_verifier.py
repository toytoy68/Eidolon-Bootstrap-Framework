# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : test_state_verifier.py
# Description : Preuves recentes, indisponibilite, GPU et absence de commandes libres.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import importlib.util
from pathlib import Path
import time
import pytest
from eidolon_core.toolbox_router import intent
from eidolon_core.state_probe import observations
from eidolon_core.dialogue import validate_observations
from eidolon_core.dialogue_context import web_observation_only

spec=importlib.util.spec_from_file_location('verifier',Path(__file__).parents[1]/'toolbox/catalog/state_extension.py')
v=importlib.util.module_from_spec(spec);spec.loader.exec_module(v)


@pytest.mark.parametrize('text,tool',[
 ('Est-ce que tu es connecté à Internet ?','network.check'),
 ('on est bien connecté au web ?','network.check'),
 ('Eidolon est-il opérationnel ?','state.quick'),
 ('Quel est l’état ?','state.quick'),
 ('Fais un diagnostic système complet','diagnostics.deep'),
 ('Fais-moi un bilan d’Eidolon','state.verify'),
 ('Tes GPU sont libres ou occupés ?','gpu.status'),
 ('Pourquoi Eidolon est lent ?','diagnostics.deep'),
])
def test_verification_before_claim(text,tool):assert intent(text)==('toolbox.call',{'tool':tool,'arguments':{}})


@pytest.mark.parametrize('text',['Explique comment fonctionne une connexion Internet','Hier tu étais connecté à Internet ?','Voici une idée : comment fonctionne un GPU ?'])
def test_not_historical_or_explanatory(text):assert intent(text) is None


def test_vram_does_not_mean_computing(monkeypatch):
    def command(args,timeout=3):
        if '--query-compute-apps=gpu_uuid,pid,process_name,used_gpu_memory' in args:return 'GPU-1, 123, /usr/bin/ollama, 19000\n'
        return '0, GPU-1, Tesla V100, 0, 32768, 19000, 35, 38\n'
    monkeypatch.setattr(v,'command',command);r=v.gpu();g=r['gpus'][0]
    assert g['vram_used_mib']==19000 and g['activity']=='no_compute_observed_at_sample'
    assert r['compute_processes'][0]['process']=='ollama'


def test_unavailable_is_not_down_and_duration_measured():
    def slow():time.sleep(.02);return {'ok':True}
    r=v.check('sample',slow);assert r['duration_ms']>=15
    r=v.check('offline',lambda:1/0);assert r['state']=='UNAVAILABLE' and 'data' not in r and r['reason']=='NO_CURRENT_EVIDENCE'


def test_split_evidence_no_silent_lost_checks():
    result={'scope':'core_host','overall':'PARTIAL','authorization':'Core read-only','checks':[
        {'check':str(i),'state':'OBSERVED','observed_at':v.stamp(),'data':{'sample':'x'*850}} for i in range(8)]}
    chunks=observations(result,'a'*32);assert len(chunks)<=5 and all(len(o['text'])<4000 for o in chunks)
    validated=validate_observations(chunks);assert all(o['freshness']=='fresh' for o in validated)
    assert web_observation_only('Eidolon est-il opérationnel ?',validated)
    assert all(o['freshness']=='stale' for o in validate_observations(chunks,now=time.time()+40))


def test_parallel_check_failures_are_reported(monkeypatch):
    monkeypatch.setattr(v,'gpu',lambda:1/0)
    r=v.invoke('gpu.status',{}, {'memory_probe':lambda:{},'inference_probe':lambda:{}})
    assert r['overall']=='PARTIAL' and r['checks'][0]['state']=='UNAVAILABLE'
    with pytest.raises(ValueError):v.invoke('gpu.status',{'command':'arbitrary'}, {})


def test_guard_fixed_policy_peer_nonce_and_rate():
    from eidolon_core.verifier_guard import Policy
    p=Policy(1000);request={'operation':'network.check','nonce':'a'*32}
    assert p.decide(1001,request)['decision']=='DENY'
    assert p.decide(1000,dict(request,operation='shell.execute'))['decision']=='DENY'
    assert p.decide(1000,dict(request,url='https://arbitrary.invalid'))['decision']=='DENY'
    for _ in range(60):assert p.decide(1000,request)['decision']=='ALLOW'
    assert p.decide(1000,request)['decision']=='DENY'


def test_guard_unavailable_prevents_diagnostic(tmp_path):
    # No test socket configured: there is no fallback to an unguarded check.
    import os
    from unittest.mock import patch
    from eidolon_core.toolbox_router import execute
    with patch.dict(os.environ,{'EIDOLON_TOOLBOX_AUTO_INSTALL':'1','EIDOLON_VERIFIER_GUARD_SOCKET':'/nonexistent-guard.sock'}):
        result=execute(tmp_path,'toytoy','toolbox.call',{'tool':'network.check','arguments':{}})
    assert result['status']=='DARME_GUARD_UNAVAILABLE_OR_DENIED' and result['measurements'] is None


def test_deterministic_report_no_global_healthy_or_fabricated_gpu():
    import json
    from eidolon_core.state_report import StateReport
    result={'scope':'core_host','overall':'PARTIAL','authorization':{'decision':'ALLOW'},'checks':[
        {'check':'gpu','state':'OBSERVED','observed_at':v.stamp(),'data':{'gpus':[{'name':'Tesla V100','activity':'no_compute_observed_at_sample','utilization_percent':0.0,'vram_used_mib':19000.0,'vram_total_mib':32768.0,'power_w':35.0,'temperature_c':38.0}],'compute_processes_state':'OK','compute_processes':[]}},
        {'check':'memory','state':'UNAVAILABLE','observed_at':v.stamp(),'reason':'DEADLINE'}]}
    evidence=validate_observations(observations(result,'b'*32));raw,_=StateReport().reply('opérationnel ?',[],None,evidence)
    text=json.loads(raw)['text'];assert 'aucun calcul observé' in text and '19000.0' in text and 'memory : information indisponible' in text
    assert 'opérationnel' not in text
    old=validate_observations(observations(result,'b'*32),now=time.time()+40);raw,_=StateReport().reply('opérationnel ?',[],None,old)
    assert 'périmées' in json.loads(raw)['text'] and '19000' not in raw


def test_numeric_arrays_are_not_mistaken_for_decimal_commas():
    from eidolon_core.dialogue import _evidence_numbers
    result={'scope':'host','overall':'PARTIAL','authorization':{},'checks':[{'check':'host','state':'OBSERVED','observed_at':v.stamp(),'data':{'load':[1.76,1.14,0.9]}}]}
    evidence=observations(result,'c'*32)
    assert {'1.76','1.14','0.9'} <= _evidence_numbers(evidence[0]['text'])


def test_quick_does_not_probe_memory_network_or_inference(monkeypatch):
    monkeypatch.setattr(v,'host',lambda:{'sample':'host'})
    monkeypatch.setattr(v,'gpu',lambda:{'sample':'gpu'})
    def forbidden():raise AssertionError('expensive probe called')
    monkeypatch.setattr(v,'network',forbidden)
    result=v.invoke('state.quick',{}, {'memory_probe':forbidden,'inference_probe':forbidden})
    assert {r['check'] for r in result['checks']}=={'host','gpu'}
    assert all(r['state']=='OBSERVED' for r in result['checks'])


def test_quick_followup_yes_no_replay_and_conversation_isolation(tmp_path,monkeypatch):
    import json
    from eidolon_core.beta_runtime import BetaRuntime
    from eidolon_core.client_credentials import ClientCredentials
    from eidolon_core.conversation_api import ConversationAPI
    from eidolon_core.conversation_store import ConversationStore
    from eidolon_core.diagnostics import synthetic_runtime
    from eidolon_core.store import Store
    from eidolon_core.dialogue import SimulatedDialogueModel
    from eidolon_core.state_followup import decision
    from eidolon_core.state_report import FOLLOWUP_QUESTION
    from test_beta_runtime_g270 import config,Provider
    monkeypatch.setenv('EIDOLON_TOOLBOX_AUTO_INSTALL','1')
    calls=[]
    def execute(state,profile,action,p):
        calls.append(p['tool'])
        return {'schema':'eidolon-state-verifier/1','mode':p['tool'],'scope':'host','overall':'PARTIAL','authorization':{'decision':'ALLOW'},
                'checks':[{'check':'host','state':'UNAVAILABLE','observed_at':v.stamp()}]}
    monkeypatch.setattr('eidolon_core.toolbox_router.execute',execute)
    cfg=config(tmp_path);cfg['profiles']['toytoy']=cfg['profiles'].pop('user0');cfg['clients']['pc0']='toytoy'
    service=BetaRuntime(cfg,provider=Provider());runtime=synthetic_runtime(Store(tmp_path/'core'));ConversationStore(runtime.store,create=True)
    token=ClientCredentials(runtime.store,create=True).pair(client_id='pc0',actor='owner')['token']
    api=ConversationAPI(runtime,dialogue_model=SimulatedDialogueModel(runtime.catalog),services=service)
    def call(route,body):return api.handle('POST','/v1/conversations/'+route,{'Authorization':['Bearer '+token],'Content-Type':['application/json']},json.dumps(body).encode())
    def turn(cid,key,text):
        status,result=call('turn',{'conversation_id':cid,'client_turn_key':key,'text':text})
        assert status==200,result
        return result
    try:
        cid=call('open',{'client_key':'quick'})[1]['conversation_id']
        other=call('open',{'client_key':'other'})[1]['conversation_id']
        first=turn(cid,'q1','quel est l’état ?')
        assert first['reply']['model_text'].endswith(FOLLOWUP_QUESTION)
        assert calls==['state.quick']
        assert decision(api.conversations,other,'yes','oui') is None
        no=turn(cid,'q2','non');assert 'je m’arrête' in no['reply']['model_text'] and calls==['state.quick']
        assert turn(cid,'q2','non')['replayed']
        assert decision(api.conversations,cid,'q3','oui') is None
        turn(cid,'q3','quel est l’état ?')
        yes=turn(cid,'q4','oui');assert calls==['state.quick','state.quick','diagnostics.deep']
        assert not yes['reply']['model_text'].endswith(FOLLOWUP_QUESTION)
        assert turn(cid,'q4','oui')['replayed'] and len(calls)==3
        turn(cid,'q5','salut')
        assert decision(api.conversations,cid,'q6','oui') is None
    finally:api.close()
