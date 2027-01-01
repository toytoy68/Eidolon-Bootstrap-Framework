# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : state_extension.py
# Description : Eidolon State Verifier, observations datees et diagnostics bornes.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import concurrent.futures
import csv
from datetime import datetime,timezone
import http.client
import json
import os
from pathlib import Path
import ssl
import subprocess
import time


def stamp():return datetime.now(timezone.utc).isoformat()


def command(args,timeout=3):
    p=subprocess.run(args,stdin=subprocess.DEVNULL,capture_output=True,text=True,timeout=timeout,
        env={'PATH':'/usr/bin:/bin','LC_ALL':'C'},shell=False)
    if p.returncode or len(p.stdout)>65536:raise ValueError('COMMAND_UNAVAILABLE')
    return p.stdout


def number(value):
    try:return float(value.strip())
    except (ValueError,TypeError):return None


def gpu():
    rows=csv.reader(command(['/usr/bin/nvidia-smi','--query-gpu=index,uuid,name,utilization.gpu,memory.total,memory.used,power.draw,temperature.gpu','--format=csv,noheader,nounits']).splitlines())
    result=[]
    for r in rows:
        if len(r)!=8:raise ValueError('INVALID_GPU_RESPONSE')
        busy=number(r[3]);memory=number(r[5])
        result.append({'index':int(r[0]),'uuid':r[1].strip(),'name':r[2].strip(),'utilization_percent':busy,
            'vram_total_mib':number(r[4]),'vram_used_mib':memory,'power_w':number(r[6]),'temperature_c':number(r[7]),
            'activity':'computing_at_sample' if busy is not None and busy>0 else 'no_compute_observed_at_sample' if busy==0 else 'unknown',
            'memory_is_not_compute':True})
    processes=[];process_state='OK'
    try:
        for r in csv.reader(command(['/usr/bin/nvidia-smi','--query-compute-apps=gpu_uuid,pid,process_name,used_gpu_memory','--format=csv,noheader,nounits']).splitlines()):
            if len(r)==4:processes.append({'gpu_uuid':r[0].strip(),'pid':int(r[1]),'process':Path(r[2].strip()).name[:80],'vram_mib':number(r[3])})
    except Exception:process_state='UNAVAILABLE'
    return {'gpus':result[:8],'compute_processes':processes[:16],'compute_processes_state':process_state,'sampling':'instantaneous_not_a_reservation'}


def host():
    mem={k:int(v.split()[0]) for k,v in (l.split(':',1) for l in Path('/proc/meminfo').read_text().splitlines())}
    temperatures=[]
    for p in list(Path('/sys/class/hwmon').glob('hwmon*/temp*_input'))[:30]:
        try:
            value=int(p.read_text())/1000;label=p.with_name(p.name.replace('_input','_label'))
            temperatures.append({'sensor':p.parent.name+'/'+p.stem,'label':label.read_text().strip()[:40] if label.exists() else 'unlabelled','celsius':value if 0<value<150 else None,'raw_celsius':value,'quality':'unvalidated_sensor' if 0<value<150 else 'implausible_not_used'})
        except (OSError,ValueError):pass
    total=mem['MemTotal'];available=mem['MemAvailable'];cpu=Path('/proc/cpuinfo').read_text()[:262144]
    models=[l.split(':',1)[1].strip() for l in cpu.splitlines() if l.startswith('model name')]
    return {'cpu_model':models[0] if models else None,'logical_cpus':os.cpu_count(),'load_1_5_15':[round(v,2) for v in os.getloadavg()],
        'ram_total_gib':round(total/1048576,2),'ram_available_gib':round(available/1048576,2),
        'ram_used_percent':round(100*(total-available)/total,1),'temperatures':temperatures[:10],
        'kernel':os.uname().release,'uptime_seconds':int(float(Path('/proc/uptime').read_text().split()[0]))}


def storage():
    rows=[]
    for path in ('/','/home','/srv','/opt'):
        st=os.statvfs(path);total=st.f_blocks*st.f_frsize;free=st.f_bavail*st.f_frsize
        rows.append({'mount_probe':path,'available_gib':round(free/2**30,2),'used_percent':round(100*(1-free/total),1) if total else None})
    return {'filesystems':rows,'disk_hardware_errors':'not_measured','smart_status':'not_measured'}


def model_status():
    c=http.client.HTTPConnection('127.0.0.1',11434,timeout=2);start=time.monotonic()
    try:
        c.request('GET','/api/ps');r=c.getresponse();raw=r.read(65537)
        if r.status!=200 or len(raw)>65536:raise ValueError('INFERENCE_STATUS_UNAVAILABLE')
        values=json.loads(raw)['models']
        return {'engine':'ollama','api_responded':True,'http_ms':round((time.monotonic()-start)*1000,1),
            'models':[{'name':m['name'][:120],'vram_gib':round(m.get('size_vram',0)/2**30,2)} for m in values][:8],
            'generation_tested':False}
    finally:c.close()


def services():
    result=[]
    for name in ('eidolon-core-api.service','ollama.service','eidolon-memory-tunnel.service','eidolon-darme.service'):
        p=subprocess.run(['/usr/bin/systemctl','show','--property=ActiveState,SubState,LoadState','--',name],capture_output=True,text=True,timeout=2,env={'PATH':'/usr/bin:/bin','LC_ALL':'C'},shell=False)
        values=dict(l.split('=',1) for l in p.stdout.splitlines() if '=' in l)
        result.append({'service':name,'active':values.get('ActiveState','unknown'),'substate':values.get('SubState','unknown'),'load':values.get('LoadState','unknown')})
    return {'services':result,'darme_authorization_backend':'separate_verifier_guard','darme_service_active_is_not_a_security_verdict':True}


def endpoint(hostname):
    out={'host':hostname,'dns':'UNKNOWN','https':'UNKNOWN'};start=time.monotonic()
    try:
        command(['/usr/bin/getent','ahostsv4',hostname],2);out['dns']='OK';out['dns_ms']=round((time.monotonic()-start)*1000,1)
    except Exception:out['dns']='UNAVAILABLE'
    c=http.client.HTTPSConnection(hostname,443,timeout=2,context=ssl.create_default_context());start=time.monotonic()
    try:
        c.request('HEAD','/',headers={'User-Agent':'Eidolon-State-Verifier/1'});r=c.getresponse()
        out.update(https='OK',http_status=r.status,https_ms=round((time.monotonic()-start)*1000,1))
    except Exception:out['https']='UNAVAILABLE'
    finally:c.close()
    return out


def network():
    targets=('www.python.org','www.wikipedia.org');pool=concurrent.futures.ThreadPoolExecutor(max_workers=2)
    futures={pool.submit(endpoint,t):t for t in targets};done,pending=concurrent.futures.wait(futures,timeout=5)
    rows=[f.result() for f in done]+[{'host':futures[f],'dns':'UNKNOWN','https':'UNKNOWN','reason':'DEADLINE'} for f in pending]
    pool.shutdown(wait=False,cancel_futures=True)
    return {'targets':sorted(rows,key=lambda r:r['host']),'internet_reachable_to_tested_targets':any(r['dns']=='OK' and r['https']=='OK' for r in rows),
        'outcome':'TARGET_REACHABILITY_VERIFIED' if any(r['dns']=='OK' and r['https']=='OK' for r in rows) else 'NOT_CONFIRMED','scope':'fixed_public_endpoints_no_arbitrary_url','failure_does_not_prove_internet_outage':True,'icmp_used':False}


def check(name,fn):
    start=time.monotonic()
    try:
        data=fn()
        return {'check':name,'state':'OBSERVED','observed_at':stamp(),'duration_ms':round((time.monotonic()-start)*1000,1),'data':data}
    except Exception:return {'check':name,'state':'UNAVAILABLE','observed_at':stamp(),'duration_ms':round((time.monotonic()-start)*1000,1),'reason':'NO_CURRENT_EVIDENCE'}


def invoke(tool,params,context):
    if params!={}:raise ValueError('NO_DIAGNOSTIC_ARGUMENTS_ALLOWED')
    functions={'network.check':{'network':network},'gpu.status':{'gpu':gpu},'state.quick':{'host':host,'gpu':gpu},
        'state.verify':{'host':host,'gpu':gpu,'storage':storage,'inference':model_status,'services':services,'network':network,'memory':context['memory_probe']}}
    functions['diagnostics.deep']=dict(functions['state.verify'],inference_probe=context['inference_probe'])
    if tool not in functions:raise ValueError('TOOL_NOT_SUPPORTED')
    selected=functions[tool];pool=concurrent.futures.ThreadPoolExecutor(max_workers=len(selected));start=time.monotonic()
    futures={pool.submit(check,k,f):k for k,f in selected.items()};done,pending=concurrent.futures.wait(futures,timeout=12 if tool=='diagnostics.deep' else 2 if tool=='state.quick' else 7)
    rows=[f.result() for f in done]+[{'check':futures[f],'state':'UNAVAILABLE','observed_at':stamp(),'reason':'DEADLINE'} for f in pending]
    pool.shutdown(wait=False,cancel_futures=True)
    return {'schema':'eidolon-state-verifier/1','mode':tool,'observed_at':stamp(),'duration_ms':round((time.monotonic()-start)*1000,1),
        'checks':sorted(rows,key=lambda r:r['check']),'read_only':True,'scope':'core_host_and_configured_memory_bridge',
        'overall':'PARTIAL' if any(r['state']!='OBSERVED' for r in rows) else 'MEASUREMENTS_AVAILABLE_NOT_A_COMPLETE_HEALTH_GUARANTEE',
        'no_reply_is_not_proof_of_power_off':True,'post_action_power_verification':'not_connected',
        'authorization':'Requires_Core_profile_and_Darme_companion_guard_receipt'}


def self_test():
    assert number('N/A') is None and number('12.5')==12.5
    row=check('fixture',lambda:{'value':1});assert row['state']=='OBSERVED' and row['data']['value']==1
    row=check('failure',lambda:1/0);assert row['state']=='UNAVAILABLE' and 'data' not in row
    print('SELF_TEST_OK')

if __name__=='__main__':
    import sys
    if sys.argv[1:]==['--self-test']:self_test()
    else:raise SystemExit(2)
