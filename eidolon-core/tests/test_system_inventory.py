# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : tests/test_system_inventory.py
# Description : Inventaire appairé, routage, reprise et fraîcheur du dialogue.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import json
from datetime import datetime, timezone
import pytest
from eidolon_core import system_inventory as inventory
from eidolon_core.beta_runtime import BetaRuntime, ServiceError
from eidolon_core.dialogue import SimulatedDialogueModel, validate_observations
from eidolon_core.conversation_api import ConversationAPI
from eidolon_core.conversation_store import ConversationStore
from eidolon_core.client_credentials import ClientCredentials
from eidolon_core.diagnostics import synthetic_runtime
from eidolon_core.store import Store
from test_beta_runtime_g270 import config


@pytest.mark.parametrize('text', ['quelle est ta configuration matérielle actuelle ?',
    'Vérifie ton CPU et ta RAM', 'Quels sont tes GPU ?', 'Eidolon, décris ton matériel', 'Ta V100 a 16 ou 32 Go ?'])
def test_routes_current_host(text):
    assert inventory.wants_inventory(text)


@pytest.mark.parametrize('text', ['bonjour', 'Quelle était ta configuration en 2026 ?',
    'Quelle configuration pour mon prochain PC ?', 'Voici un souvenir à conserver', 'x'*1001])
def test_other_topics_do_not_run_inventory(text):
    assert not inventory.wants_inventory(text)


def setup(tmp_path):
    conf = config(tmp_path)
    conf['profiles']['toytoy'] = conf['profiles'].pop('user0')
    conf['clients']['pc0'] = 'toytoy'
    return BetaRuntime(conf)


def test_fixed_parameters_profile_and_receipt_reuse(tmp_path, monkeypatch):
    services = setup(tmp_path); calls = []
    monkeypatch.setattr(inventory, 'collect', lambda: calls.append(1) or {'status':'OK','cpu':'synthetic'})
    try:
        with pytest.raises(ServiceError):
            services.preview('pc1','actor','denied','system.inventory',{})
        with pytest.raises(ServiceError):
            services.preview('pc0','actor','cmd','system.inventory',{'command':'arbitrary'})
        first = inventory.action_id(services,'pc0','actor','conversation','turn','ta configuration actuelle')
        assert inventory.action_id(services,'pc0','actor','conversation','turn','ta configuration actuelle') == first
        assert len(calls) == 1
        observations = services.turn_observations('pc0','conversation','turn','ta configuration actuelle',first)
        checked = validate_observations(observations)
        assert checked[0]['source'] == 'system.inventory' and checked[0]['freshness'] == 'fresh'
        assert checked[0]['observed_at']
        with pytest.raises(ServiceError):
            services.turn_observations('pc1','other','t','question',first)
        old = dict(observations[0], observed_at='2020-01-01T00:00:00+00:00')
        assert validate_observations([old])[0]['freshness'] == 'stale'
    finally:
        services.close()


def test_authenticated_turn_delivers_inventory_to_model_once(tmp_path, monkeypatch):
    services = setup(tmp_path); calls = []; seen = []
    monkeypatch.setattr(inventory,'collect',lambda: calls.append(1) or {'status':'OK','cpu':{'model':'Current CPU'}})
    # Memory unavailable does not remove a live tool observation.
    def unavailable(*args): raise RuntimeError('synthetic unavailable')
    services.recall_for = unavailable
    runtime = synthetic_runtime(Store(tmp_path/'core'))
    ConversationStore(runtime.store,create=True)
    credentials = ClientCredentials(runtime.store,create=True)
    token = credentials.pair(client_id='pc0',actor='toytoy')['token']
    class Model(SimulatedDialogueModel):
        def reply(self,text,history,memory,observations=None,**kwargs):
            seen.extend(observations or [])
            return super().reply(text,history,memory,observations,**kwargs)
    api = ConversationAPI(runtime,dialogue_model=Model(runtime.catalog),services=services)
    def call(route,body):
        return api.handle('POST','/v1/conversations/'+route,
            {'Authorization':['Bearer '+token],'Content-Type':['application/json']},json.dumps(body).encode())
    try:
        status, opened = call('open',{'client_key':'inventory-test'})
        assert status == 200
        body={'conversation_id':opened['conversation_id'],'client_turn_key':'first',
              'text':'quelle est ta configuration matérielle actuelle ?'}
        status, result=call('turn',body)
        assert status == 200 and result['model_called']
        assert result['reply']['context']['memory']=='none'
        assert seen[0]['source']=='system.inventory' and 'Current CPU' in seen[0]['text']
        status, replay=call('turn',body)
        assert status == 200 and replay['replayed'] and not replay['model_called']
        assert calls == [1]
        assert call('turn',dict(body,observations=[]))[0] == 400
    finally:
        api.close()


def test_collection_failure_does_not_fall_back_to_old_memory(tmp_path, monkeypatch):
    services = setup(tmp_path)
    def failed(): raise OSError('synthetic unavailable')
    monkeypatch.setattr(inventory, 'collect', failed)
    try:
        with pytest.raises(ServiceError, match='SYSTEM_INVENTORY_UNAVAILABLE'):
            inventory.action_id(services,'pc0','actor','conversation','turn','ta configuration actuelle')
    finally:
        services.close()


def test_collector_fixed_commands_and_partial_results(monkeypatch):
    from pathlib import Path
    import subprocess
    calls=[]
    def command(argv):
        calls.append(argv)
        if argv[0]=='/usr/bin/lsmem':
            return '{"memory":[{"size":137438953472,"state":"online"}]}'
        return 'Tesla V100, 32768, 100\n'
    def read(path, *args, **kwargs):
        if str(path)=='/proc/cpuinfo':
            return 'model name : Synthetic CPU\nphysical id : 0\ncore id : 0\n'
        return 'MemTotal: 131072000 kB\nMemAvailable: 100000000 kB\n'
    class Connection:
        def __init__(self,*args,**kwargs): pass
        def request(self,*args): raise OSError('unavailable')
        def close(self): pass
    monkeypatch.setattr(inventory,'_command',command)
    monkeypatch.setattr(Path,'read_text',read)
    monkeypatch.setattr(inventory.http.client,'HTTPConnection',Connection)
    result=inventory.collect()
    assert result['ram']['online_physical_gib']==128
    assert result['gpus'][0]['vram_total_mib']==32768
    assert result['status']=='PARTIAL' and result['unavailable']==['ollama_loaded_models']
    assert calls[1]==['/usr/bin/nvidia-smi','--query-gpu=name,memory.total,memory.used','--format=csv,noheader,nounits']
    def timeout(argv): raise subprocess.TimeoutExpired(argv,3)
    monkeypatch.setattr(inventory,'_command',timeout)
    result=inventory.collect()
    assert 'gpus' in result['unavailable'] and 'gpus' not in result


def test_current_inventory_skips_memory_but_comparisons_keep_it():
    obs=[{'source':'system.inventory','freshness':'fresh'}]
    assert inventory.inventory_only('quelle est ta configuration actuelle ?', obs)
    assert not inventory.inventory_only('Compare ta config actuelle avec ton ancien matériel', obs)
    assert not inventory.inventory_only('quelle est ta configuration actuelle ?', [dict(obs[0],freshness='stale')])
