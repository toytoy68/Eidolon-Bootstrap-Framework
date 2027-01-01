# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : system_inventory.py
# Description : Inventaire local en lecture seule, sans commande fournie par le modèle.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
"""Fixed host observations; no shell, arbitrary arguments, identifiers or secrets.

Only the paired operator profile may execute this tool. The dialogue router reads
the current user turn, never instructions retrieved from memory or web pages.
"""
import csv
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import subprocess
import unicodedata


def wants_inventory(text):
    if type(text) is not str or len(text) > 1000:
        return False
    value = ''.join(c for c in unicodedata.normalize('NFKD', text.lower())
                    if not unicodedata.combining(c))
    if re.search(r'\b(ancien\w*|avant|hier|futur\w*|prevu\w*|en 20\d\d)\b', value) and not re.search(r'\b(actuel\w*|maintenant|aujourd.hui)\b', value):
        return False
    own = re.search(r'\b(ta|ton|tes|tu|eidolon|x399)\b', value)
    hardware = re.search(r'\b(config(?:uration)?|materiel\w*|hardware|processeur\w*|cpu|gpu|v100|rtx|nvidia|vram|ram|carte\w* graphique\w*|memoire vive)\b', value)
    return bool(own and hardware)


def _command(argv):
    result = subprocess.run(argv, shell=False, stdin=subprocess.DEVNULL,
        capture_output=True, text=True, timeout=3, check=False,
        env={'PATH':'/usr/bin:/bin', 'LC_ALL':'C'})
    if result.returncode or len(result.stdout) > 65536:
        raise ValueError('inventory command unavailable')
    return result.stdout


def inventory_only(text, observations):
    value = ''.join(c for c in unicodedata.normalize('NFKD', text.lower())
                    if not unicodedata.combining(c))
    historical = re.search(r'\b(ancien\w*|avant|hier|futur\w*|prevu\w*|compar\w*|evolution|20\d\d)\b', value)
    return wants_inventory(text) and not historical and any(
        o.get('source') == 'system.inventory' and o.get('freshness') == 'fresh'
        for o in observations or ())


def _gib(value):
    number = round(value / 2**30, 2)
    return int(number) if number.is_integer() else number


def collect():
    result = {'schema':'eidolon-system-inventory/1', 'scope':'core_host',
              'read_only':True, 'status':'OK', 'unavailable':[],
              'gpu_memory_usage_scope':'all_processes_not_only_models',
              'ollama_gpu_assignment':'not_measured'}
    try:
        text = Path('/proc/cpuinfo').read_text()[:262144]
        names = re.findall(r'^model name\s*:\s*(.+)$', text, re.M)
        physical = set()
        for block in text.split('\n\n'):
            fields = dict(line.split(':', 1) for line in block.splitlines() if ':' in line)
            fields = {k.strip():v.strip() for k,v in fields.items()}
            if 'physical id' in fields and 'core id' in fields:
                physical.add((fields['physical id'], fields['core id']))
        result['cpu'] = {'model': names[0][:160] if names else 'unknown',
                         'logical_threads':os.cpu_count(), 'physical_cores':len(physical) or None}
        memory = dict(line.split(':', 1) for line in Path('/proc/meminfo').read_text().splitlines())
        result['ram'] = {'os_usable_gib':round(int(memory['MemTotal'].split()[0])/1048576, 2),
                         'available_gib':round(int(memory['MemAvailable'].split()[0])/1048576, 2)}
    except (OSError, ValueError, KeyError):
        result['unavailable'].append('cpu_ram')
    try:
        blocks = json.loads(_command(['/usr/bin/lsmem','--json','--bytes','--output','SIZE,STATE']))['memory']
        result.setdefault('ram', {})['online_physical_gib'] = _gib(sum(int(b['size']) for b in blocks if b['state']=='online'))
    except (OSError, ValueError, KeyError, TypeError, subprocess.TimeoutExpired):
        result['unavailable'].append('physical_ram')
    try:
        rows = csv.reader(_command(['/usr/bin/nvidia-smi','--query-gpu=name,memory.total,memory.used',
                                     '--format=csv,noheader,nounits']).splitlines())
        result['gpus'] = [{'model':r[0].strip()[:160], 'vram_total_mib':int(r[1]),
                           'vram_used_mib':int(r[2]), 'vram_total_gib':_gib(int(r[1])*2**20),
                           'vram_used_gib':_gib(int(r[2])*2**20)} for r in rows][:8]
    except (OSError, ValueError, IndexError, subprocess.TimeoutExpired):
        result['unavailable'].append('gpus')
    connection = http.client.HTTPConnection('127.0.0.1', 11434, timeout=2)
    try:
        connection.request('GET', '/api/ps')
        response = connection.getresponse(); raw = response.read(65537)
        if response.status != 200 or len(raw)>65536:
            raise ValueError('ollama unavailable')
        result['ollama_loaded_models'] = [{'model':m['name'][:160],
            'vram_gib':round(m.get('size_vram',0)/2**30,2)} for m in json.loads(raw)['models']][:8]
    except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
        result['unavailable'].append('ollama_loaded_models')
    finally:
        connection.close()
    result['os'] = {'system':os.uname().sysname, 'kernel':os.uname().release}
    if result['unavailable']:
        result['status'] = 'PARTIAL'
    return result


def action_id(services, client, actor, conversation, turn_key, text):
    if not wants_inventory(text):
        return None
    profile, _ = services.profile(client)
    if profile != 'toytoy':
        return None
    key = hashlib.sha256(('system.inventory/1\0'+client+'\0'+conversation+'\0'+turn_key).encode()).hexdigest()
    preview = services.preview(client, actor, key, 'system.inventory', {})
    receipt = services.commit(client, preview['proposal']['id'], preview['sha256'])
    # Even an unavailable observation must reach the model; historical memory
    # is not an implicit fallback for the current host state.
    if receipt['state'] != 'COMMITTED':
        from .beta_runtime import ServiceError
        raise ServiceError('SYSTEM_INVENTORY_UNAVAILABLE', 503)
    return preview['proposal']['id']
