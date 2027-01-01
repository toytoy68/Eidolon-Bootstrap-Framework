# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : state_followup.py
# Description : Suite oui/non liee au dernier diagnostic rapide de cette conversation.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import re
import time
from datetime import datetime,timezone
from .state_report import FOLLOWUP_QUESTION


def decision(conversations,conversation_id,key,text):
    if not isinstance(text,str):return None
    value=text.lower().strip().rstrip(' .!?👍')
    if not re.fullmatch(r'(oui|oui merci|oui stp|oui vas-y|vas-y|non|non merci)',value):return None
    previous=conversations.previous_reply(conversation_id,key)
    if not previous or not previous['reply']:return None
    reply=previous['reply']
    if reply.get('model',{}).get('model_id')!='core/state-verifier-report/1':return None
    if not (reply.get('model_text') or '').endswith(FOLLOWUP_QUESTION):return None
    age=time.time()-datetime.fromisoformat(previous['received_at'].replace('Z','+00:00')).timestamp()
    if not 0<=age<=600:return None
    return 'decline' if value.startswith('non') else 'deepen'


def declined():
    return [{'source':'state.followup','reference':'diagnostic-declined','state':'OBSERVED',
             'observed_at':datetime.now(timezone.utc).isoformat(),'text':'DEEP_DIAGNOSTIC_DECLINED'}]
