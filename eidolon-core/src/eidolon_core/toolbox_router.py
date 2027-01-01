# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : toolbox_router.py
# Description : Routage explicite des extensions et des recettes executables.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import hashlib
import os
import re
import unicodedata
from .toolbox import Toolbox
from .mail_accounts import MailAccounts
from .skill_tools import ID, SkillStore

ACTIONS={'toolbox.search','toolbox.install','toolbox.prepare','toolbox.status','toolbox.call','skill.run',
         'email.accounts','email.list','email.read','email.move','email.folders','email.triage'}


def enabled():return os.environ.get('EIDOLON_TOOLBOX_AUTO_INSTALL')=='1'


def validate(action,p):
    if not enabled():raise ValueError('TOOLBOX_NOT_ENABLED')
    if type(p) is not dict:raise ValueError('INVALID_PARAMETERS')
    fields={'toolbox.search':{'query'},'toolbox.install':{'package'},'toolbox.prepare':{'id'},'toolbox.status':set(),
        'toolbox.call':{'tool','arguments'},'skill.run':{'id'},'email.accounts':set(),'email.list':{'account'},'email.read':{'account','uid','uidvalidity'},
        'email.move':{'account','uid','uidvalidity','destination'},'email.folders':{'account'},'email.triage':{'apply'}}
    if action not in fields or set(p)!=fields[action]:raise ValueError('INVALID_PARAMETERS')
    if action=='toolbox.call' and (type(p.get('tool')) is not str or not re.fullmatch(r'[a-z][a-z0-9_.-]{0,79}',p['tool']) or type(p.get('arguments')) is not dict):raise ValueError('INVALID_PARAMETERS')
    for key in ('id',):
        if key in p and (type(p[key]) is not str or not ID.fullmatch(p[key])):raise ValueError('INVALID_SKILL_ID')
    for key in ('query','package','account','destination'):
        if key in p and (type(p[key]) is not str or not 1<=len(p[key])<=300 or any(ord(c)<32 for c in p[key])):raise ValueError('INVALID_PARAMETERS')
    if 'apply' in p and type(p['apply']) is not bool:raise ValueError('INVALID_PARAMETERS')
    for key in ('uid','uidvalidity'):
        if key in p and (type(p[key]) is not int or not 1<=p[key]<=4294967295):raise ValueError('INVALID_PARAMETERS')


def execute(state,profile,action,p):
    validate(action,p);box=Toolbox(state,profile)
    if action=='toolbox.search':return box.discover(p['query'])
    if action=='toolbox.status':return box.discover()
    if action=='toolbox.install':return box.install(p['package'])
    if action=='toolbox.call':
        from .state_probe import context, authorize
        guarded=p['tool'] in ('network.check','gpu.status','state.quick','state.verify','diagnostics.deep')
        if guarded:
            try:permission=authorize(p['tool'])
            except Exception:return {'status':'DARME_GUARD_UNAVAILABLE_OR_DENIED','verified':False,'measurements':None}
        result=box.invoke(p['tool'],p['arguments'],context(state,profile))
        if guarded:
            result['authorization']=permission
        return result
    mail=MailAccounts(state,profile)
    if action in ('toolbox.prepare','skill.run'):
        recipe=SkillStore(state,profile).read(p['id'])
        native={'skill.read','skill.create','skill.list','system.inventory','system.status','service.status','web.search','web.fetch','file.read','document.read','document.import','remember'}
        required=set(recipe['required_tools'])-native;resolution=box.ensure(required)
        if action=='toolbox.prepare':return dict(resolution,skill_id=p['id'],accounts=mail.public(),executed=False)
        if resolution['missing']:return dict(resolution,status='MISSING_TOOLS',executed=False)
        candidates=[m for m in box.manifests() if required and required<=set(m['tools']) and m.get('skill_entry')]
        if len(candidates)!=1:return {'status':'SKILL_RUNNER_NOT_AVAILABLE','executed':False,'tools':resolution}
        return {'skill_id':p['id'],'workflow':candidates[0]['skill_entry'],
                'result':box.invoke(candidates[0]['skill_entry'],{'apply':True},mail.context()),'tools':resolution}
    return box.invoke(action,p,mail.context())


def intent(text):
    if type(text) is not str or len(text)>2000:return None
    t=''.join(c for c in unicodedata.normalize('NFKD',text.lower()) if not unicodedata.combining(c)).strip()
    current=not re.search(r'\b(hier|ancien\w*|avant|comment fonctionne|explique|pourrait|devrait)\b',t)
    selected=None
    if current and re.search(r'\b(diagnostic|bilan|analyse) (?:systeme )?(complet|approfondi|detaille)\w*\b',t) and re.search(r'\b(systeme|eidolon|diagnostic)\b',t):selected='diagnostics.deep'
    elif current and re.search(r'\b(pourquoi|diagnostic approfondi)\b',t) and re.search(r'\b(lent\w*|latence|ralenti\w*)\b',t):selected='diagnostics.deep'
    elif current and (re.fullmatch(r"(?:quel est |c.est quoi |donne.moi )?(?:l.etat|ton etat|etat)(?: du systeme| d.eidolon)?\s*[?!.]*",t) or re.search(r'\b(operationnel\w*|tout fonctionne|systeme.*fonctionne)\b',t)):selected='state.quick'
    elif current and re.search(r'\b(operationnel\w*|bilan d.eidolon|etat d.eidolon|tout fonctionne|systeme.*fonctionne)\b',t):selected='state.verify'
    elif current and re.search(r'\b(internet|reseau|web)\b',t) and re.search(r'\b(connecte\w*|connexion|acces|disponible|fonctionne)\b',t):selected='network.check'
    elif current and re.search(r'\b(gpu|v100|cartes? graphiques?|cg)\b',t) and re.search(r'\b(libre\w*|occupe\w*|disponible\w*|charge\w*|etat|utilisation)\b',t):selected='gpu.status'
    if selected:return 'toolbox.call',{'tool':selected,'arguments':{}}
    m=re.fullmatch(r'(?:utilise|lance|execute|applique)\s+(?:le\s+)?skill\s+([a-z0-9-]+)\s*[.!]?',t)
    if m and ID.fullmatch(m[1]):return 'skill.run',{'id':m[1]}
    m=re.fullmatch(r'(?:prepare|installe) les outils (?:du|pour le) skill ([a-z0-9-]+)\s*[.!]?',t)
    if m and ID.fullmatch(m[1]):return 'toolbox.prepare',{'id':m[1]}
    if re.fullmatch(r'(?:liste|montre)(?:-moi)? (?:tes outils|ta boite a outils)[.!]?',t):return 'toolbox.status',{}
    if re.fullmatch(r'(?:liste|montre)(?:-moi)? (?:mes|les) comptes (?:mail|email)[.!]?',t):return 'email.accounts',{}
    if re.fullmatch(r'(?:releve|consulte|analyse|verifie|check)(?:-moi)? (?:mes|les) (?:mails|emails)[.!]?',t):return 'email.triage',{'apply':False}
    if re.fullmatch(r'(?:trie|classe)(?:-moi)? (?:mes|les) (?:mails|emails)[.!]?',t):return 'email.triage',{'apply':True}
    m=re.fullmatch(r'(?:cherche|trouve) (?:un |des |les )?outils? pour (.{1,300})',t)
    if m:return 'toolbox.search',{'query':m[1]}
    return None


def action_id(services,client,actor,conversation,key,text,selected=None):
    if not enabled() or services.profile(client)[0]!='toytoy':return None
    selected=selected or intent(text)
    if selected is None:return None
    action,p=selected
    request=hashlib.sha256(('toolbox/1\0'+client+'\0'+conversation+'\0'+key).encode()).hexdigest()
    preview=services.preview(client,actor,request,action,p);receipt=services.commit(client,preview['proposal']['id'],preview['sha256'])
    if receipt['state']!='COMMITTED':
        from .beta_runtime import ServiceError
        raise ServiceError('TOOLBOX_OPERATION_UNAVAILABLE',503)
    return receipt['proposal']['id']
