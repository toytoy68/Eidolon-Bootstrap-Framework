# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : state_probe.py
# Description : Sondes Core autorisees, sans exposition de jetons aux extensions.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import json
import os
import time
from . import memory_bridge_client
from .bridge_credentials import read_bridge_token

# Populated by BetaRuntime for the active owner's configured Memory Engine only.
_PROFILES={}


def register(state,profile,settings):
    _PROFILES[(str(state),profile)]=(settings['memory_port'],settings['read_token_file'])


def context(state,profile):
    def memory():
        port,token_file=_PROFILES[(str(state),profile)]
        start=time.monotonic()
        result=memory_bridge_client.request('/v1/recall',{'query':'Vérification de disponibilité du moteur mémoire','mode':'operational','max_items':1,'max_chars':200,'max_item_chars':100},
            token=read_bridge_token(token_file),port=port,timeout=4,schema='eidolon-memory-recall/1',expected_profile=profile)
        return {'responded':True,'schema_verified':True,'duration_ms':round((time.monotonic()-start)*1000,1),'content_disclosed':False}
    return {'memory_probe':memory,'inference_probe':inference}


def inference():
    from .model_config import load_model
    from .ollama_model import OllamaModel
    model=load_model(os.environ['EIDOLON_SKILL_MODEL_CONFIG'])
    if not isinstance(model,OllamaModel):raise ValueError('LOCAL_INFERENCE_REQUIRED')
    cfg=model.config;options=dict(cfg.options,num_predict=16,temperature=0)
    payload={'model':cfg.model,'messages':[{'role':'user','content':'Réponds uniquement OK.'}],
        'stream':False,'think':False,'options':options,'keep_alive':cfg.keep_alive if cfg.keep_alive is not None else '30m'}
    status,kind,raw=model.transport.post(cfg.url(),json.dumps(payload).encode(),timeout=10,max_bytes=16000)
    if status!=200 or kind.split(';')[0]!='application/json':raise ValueError('INFERENCE_PROBE_UNAVAILABLE')
    value=json.loads(raw)
    if value.get('done') is not True:raise ValueError('INFERENCE_PROBE_INCOMPLETE')
    result={'test':'tiny_generation_not_full_dialogue_latency','model':cfg.model}
    for key in ('total_duration','load_duration','prompt_eval_duration','eval_duration'):
        v=value.get(key)
        if type(v) not in (int,float) or v<0:raise ValueError('INVALID_METRICS')
        result[key+'_ms']=round(v/1000000,1)
    result['tokens_generated']=value.get('eval_count');return result


def observations(result,action_id):
    """Keep every check visible within the existing five-observation contract."""
    from .contracts import encode
    rows=result.get('checks',[]);groups=[];group=[]
    for row in rows:
        if len(encode(row))>3000:
            row={k:v for k,v in row.items() if k!='data'}|{'state':'UNAVAILABLE','reason':'RESULT_TOO_LARGE'}
        if group and len(encode(group+[row]))>3000:groups.append(group);group=[]
        group.append(row)
    if group:groups.append(group)
    if len(groups)>5:raise ValueError('TOO_MANY_DIAGNOSTIC_RESULTS')
    return [{'source':'state.verifier','reference':'action-'+action_id+'-'+str(i),'state':'UNVERIFIED',
        'observed_at':min(row['observed_at'] for row in group),
        'text':json.dumps({'scope':result['scope'],'overall':result['overall'],'mode':result.get('mode'),'authorization':result['authorization'],
            'checks':group,'no_reply_is_not_proof_of_power_off':True,'post_action_power_verification':'not_connected'},ensure_ascii=False)}
        for i,group in enumerate(groups)]


def authorize(operation):
    import pwd,socket,struct,uuid
    if operation not in ('network.check','gpu.status','state.quick','state.verify','diagnostics.deep'):raise ValueError('DIAGNOSTIC_NOT_ALLOWED')
    nonce=uuid.uuid4().hex;path=os.environ.get('EIDOLON_VERIFIER_GUARD_SOCKET')
    if not path:raise ValueError('DARME_GUARD_NOT_CONFIGURED')
    with socket.socket(socket.AF_UNIX,socket.SOCK_STREAM) as conn:
        conn.settimeout(1);conn.connect(path)
        _,uid,_=struct.unpack('3i',conn.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
        if uid!=pwd.getpwnam('eidolon-darme').pw_uid:raise ValueError('DARME_GUARD_PEER_MISMATCH')
        conn.sendall(json.dumps({'operation':operation,'nonce':nonce}).encode()+b'\n')
        with conn.makefile('rb') as stream:raw=stream.readline(4097)
        if len(raw)>4096:raise ValueError('DARME_GUARD_RESPONSE_INVALID')
        result=json.loads(raw)
        if result.get('decision')!='ALLOW' or result.get('nonce')!=nonce or result.get('operation')!=operation or not time.time()<=result.get('expires_at',0)<=time.time()+6:raise ValueError('DARME_GUARD_DENIED')
        return {k:result[k] for k in ('decision','operation','observed_at','policy','authority')}
