# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : state_report.py
# Description : Restitution deterministe des preuves de diagnostic, sans invention LLM.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import json

FOLLOWUP_QUESTION='Veux-tu que j’approfondisse le diagnostic système ?'


def quick_report(rows,dates):
    by_name={r['check']:r for r in rows}
    complete=all(by_name.get(k,{}).get('state')=='OBSERVED' for k in ('host','gpu'))
    lines=['Contrôle rapide effectué : CPU, RAM et GPU accessibles.' if complete else 'Contrôle rapide partiel : certaines mesures sont indisponibles.']
    for name in ('host','gpu'):
        row=by_name.get(name,{})
        if row.get('state')!='OBSERVED':lines.append(name.upper()+' : état inconnu.');continue
        data=row['data']
        if name=='host':
            lines.append('CPU : charge '+str(data['load_1_5_15'][0])+' ; RAM utilisée : '+str(data['ram_used_percent'])+' %.')
        else:
            if not data['gpus']:lines.append('Aucun GPU remonté par le contrôle.')
            for gpu in data['gpus']:
                lines.append(gpu['name']+' : utilisation '+str(gpu['utilization_percent'])+' %, VRAM '+str(gpu['vram_used_mib'])+'/'+str(gpu['vram_total_mib'])+' MiB.')
    lines+=['Mesures : '+min(dates)+'. Réseau, mémoire Eidolon et services restent à vérifier.',FOLLOWUP_QUESTION]
    return '\n'.join(lines)


def handles(observations):
    if any(o.get('source')=='state.followup' and o.get('text')=='DEEP_DIAGNOSTIC_DECLINED' for o in observations):return True
    if any(o.get('source')=='state.verifier' for o in observations):return True
    for o in observations:
        if o.get('source')=='toolbox.call' and 'DARME_GUARD_UNAVAILABLE_OR_DENIED' in o.get('text',''):return True
    return False


class StateReport:
    model_id='core/state-verifier-report/1'
    requires_gpu=False

    def reply(self,text,history,memory,observations=None,media=None,personality=None):
        rows=[];dates=[];unknown=False;guard=None;mode=None
        for observation in observations or []:
            if observation.get('source')!='state.verifier':continue
            if observation.get('freshness')!='fresh':unknown=True;continue
            value=json.loads(observation['text']);rows+=value['checks'];dates.append(observation['observed_at']);guard=value.get('authorization');mode=value.get('mode')
        if any(o.get('source')=='state.followup' and o.get('text')=='DEEP_DIAGNOSTIC_DECLINED' for o in observations or []):
            answer='D’accord, je m’arrête au contrôle rapide.'
        elif mode=='state.quick' and rows and not unknown:
            answer=quick_report(rows,dates)
        elif not rows:
            answer='Je ne peux pas confirmer cet état : '+('les observations disponibles sont périmées.' if unknown else 'la garde Darme est indisponible ou a refusé le diagnostic. Aucun contrôle actuel n’a été réalisé.')
        else:
            lines=['Vérifications horodatées : '+min(dates)+'.']
            for row in rows:
                name=row['check'];data=row.get('data',{})
                if row['state']!='OBSERVED':lines.append(name+' : information indisponible, état inconnu.');continue
                if name=='network':
                    for target in data['targets']:
                        if target.get('dns')=='OK' and target.get('https')=='OK':
                            lines.append('Internet vers '+target['host']+' : DNS réussi ('+str(target['dns_ms'])+' ms), HTTPS réussi ('+str(target['https_ms'])+' ms, réponse HTTP '+str(target['http_status'])+').')
                        else:lines.append('Internet vers '+target['host']+' : connexion non confirmée. Cela ne prouve pas une panne générale.')
                elif name=='gpu':
                    for g in data['gpus']:
                        activity='calcul observé' if g['activity']=='computing_at_sample' else 'aucun calcul observé à cet instant' if g['activity']=='no_compute_observed_at_sample' else 'activité inconnue'
                        lines.append(g['name']+' : '+activity+' ; utilisation '+str(g['utilization_percent'])+' %, VRAM '+str(g['vram_used_mib'])+'/'+str(g['vram_total_mib'])+' MiB, '+str(g['power_w'])+' W, '+str(g['temperature_c'])+' °C.')
                    lines.append('La VRAM utilisée ne signifie pas que le GPU calcule ; cette mesure ne réserve pas les cartes.')
                    if data['compute_processes_state']=='UNAVAILABLE':lines.append('Processus GPU : information indisponible.')
                    else:
                        for p in data['compute_processes']:lines.append('Processus GPU observé : '+p['process']+' (PID '+str(p['pid'])+'), '+str(p['vram_mib'])+' MiB.')
                elif name=='host':
                    lines.append('CPU : '+str(data['cpu_model'])+' ; charge '+', '.join(map(str,data['load_1_5_15']))+'. RAM utilisée : '+str(data['ram_used_percent'])+' %, disponible '+str(data['ram_available_gib'])+' GiB.')
                    if data['temperatures']:
                        lines.append('Sondes thermiques non étalonnées : '+', '.join(t['label']+' '+(str(t['celsius'])+' °C' if t['celsius'] is not None else 'mesure incohérente, écartée') for t in data['temperatures'])+'.')
                    else:lines.append('Températures CPU : indisponibles.')
                elif name=='inference':
                    lines.append('Ollama : API joignable en '+str(data['http_ms'])+' ms. Modèles chargés : '+(', '.join(m['name'] for m in data['models']) or 'aucun observé')+'. Ce contrôle ne teste pas la génération.')
                elif name=='memory':lines.append('Memory Engine : réponse reçue et format vérifié en '+str(data['duration_ms'])+' ms.')
                elif name=='services':
                    lines.append('Services : '+', '.join(s['service']+' = '+s['active'] for s in data['services'])+'. Un service actif ne garantit pas à lui seul son bon fonctionnement.')
                elif name=='storage':
                    lines.append('Espace disponible : '+', '.join(s['mount_probe']+' '+str(s['available_gib'])+' GiB' for s in data['filesystems'])+'. État SMART et erreurs matérielles des disques non contrôlés.')
                elif name=='inference_probe':
                    lines.append('Essai de génération court : total '+str(data['total_duration_ms'])+' ms, chargement '+str(data['load_duration_ms'])+' ms, préparation du prompt '+str(data['prompt_eval_duration_ms'])+' ms, génération '+str(data['eval_duration_ms'])+' ms. Ce test ne mesure pas toute la chaîne de dialogue.')
                    if data['load_duration_ms']>1000:lines.append('Un rechargement du modèle a été observé : c’est une piste possible pour la latence.')
            if unknown:lines.append('Certaines observations sont périmées et ont été écartées.')
            if isinstance(guard,dict) and guard.get('decision')=='ALLOW':lines.append('Diagnostics autorisés par la garde Darme indépendante.')
            answer='\n'.join(lines)
        return json.dumps({'version':1,'kind':'answer','text':answer,'proposal':None},ensure_ascii=False),{
            'history_used':0,'history_dropped':len(history),'memory_dropped':False,'prompt_bytes':None,
            'observations_used':len(observations or []),'observations_dropped':0}
