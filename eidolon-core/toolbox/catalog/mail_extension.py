# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : mail_extension.py
# Description : Extension IMAP TLS multi-comptes, lecture et deplacements reversibles.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import email
from email import policy
import imaplib
import re
import ssl

HOSTS={'free':'imap.free.fr','gmail':'imap.gmail.com','hotmail':'outlook.office365.com'}


def clean(value,limit=500):
    return ''.join(c for c in str(value) if c.isprintable() or c in '\n\t')[:limit]


def mailbox(name):
    if type(name) is not str or not 1<=len(name)<=180 or any(ord(c)<32 for c in name):raise ValueError('INVALID_MAILBOX')
    # Deliberately ASCII mailbox names in v1; no silently incorrect UTF-7.
    name.encode('ascii')
    return '"'+name.replace('\\','\\\\').replace('"','\\"')+'"'


def parsed(raw):
    msg=email.message_from_bytes(raw,policy=policy.default);parts=[]
    for part in msg.walk():
        if part.get_content_type()=='text/plain' and part.get_content_disposition()!='attachment':
            value=part.get_payload(decode=True) or b''
            parts.append(value[:12000].decode(part.get_content_charset() or 'utf-8',errors='replace'))
    return {'subject':clean(msg.get('Subject',''),250),'from':clean(msg.get('From',''),250),
            'date':clean(msg.get('Date',''),100),'text':clean('\n'.join(parts),6000),'untrusted':True}


def ok(result):
    if result[0]!='OK':raise ValueError('IMAP_OPERATION_FAILED')
    return result[1]


def connect(account,context):
    imap=imaplib.IMAP4_SSL(HOSTS[account['provider']],993,ssl_context=ssl.create_default_context(),timeout=15)
    try:
        if account['provider']=='hotmail':
            token=context['access_token'](account)
            imap.authenticate('XOAUTH2',lambda _:('user='+account['address']+'\x01auth=Bearer '+token+'\x01\x01').encode())
        else:imap.login(account['address'],account['secret'])
        return imap
    except BaseException:
        try:imap.logout()
        except Exception:pass
        raise


def select(imap,folder,readonly=True):
    ok(imap.select(mailbox(folder),readonly=readonly));_,data=imap.response('UIDVALIDITY')
    if not data or not data[0] or not re.fullmatch(rb'[0-9]+',data[0]):raise ValueError('UIDVALIDITY_REQUIRED')
    return int(data[0])


def read(imap,uid,version):
    if type(uid) is not int or not 1<=uid<=4294967295:raise ValueError('INVALID_UID')
    data=ok(imap.uid('FETCH',str(uid),'(UID BODY.PEEK[]<0.16000>)'))
    parts=[r for r in data if isinstance(r,tuple) and len(r)==2 and re.search(rb'\bUID '+str(uid).encode()+rb'\b',r[0])]
    if len(parts)!=1 or not isinstance(parts[0][1],bytes):raise ValueError('MAIL_NOT_FOUND')
    raw=parts[0][1]
    return dict(parsed(raw),uid=uid,uidvalidity=version,truncated=len(raw)>=16000)


def listing(imap,limit):
    version=select(imap,'INBOX');data=ok(imap.uid('SEARCH',None,'UNSEEN'))
    raw=data[0] if data else b''
    if len(raw or b'')>1000000:raise ValueError('MAILBOX_TOO_LARGE')
    uids=[int(x) for x in (raw or b'').split() if x.isdigit()][-limit:]
    return [read(imap,u,version) for u in uids]


def move(imap,account,uid,version,destination):
    if not account.get('allow_moves'):raise ValueError('MAIL_MOVES_DISABLED')
    if destination not in ('trash','invoices'):raise ValueError('DESTINATION_NOT_ALLOWED')
    if type(uid) is not int or not 1<=uid<=4294967295 or type(version) is not int:raise ValueError('INVALID_UID')
    actual=select(imap,'INBOX',False)
    if actual!=version:raise ValueError('MAILBOX_CHANGED')
    if b'MOVE' not in imap.capabilities:raise ValueError('IMAP_MOVE_UNAVAILABLE')
    present=ok(imap.uid('SEARCH',None,'UID',str(uid)))
    if str(uid).encode() not in b' '.join(x for x in present if isinstance(x,bytes)).split():raise ValueError('MAIL_NOT_FOUND')
    # No EXPUNGE fallback: a bulk expunge could remove other deleted messages.
    ok(imap.uid('MOVE',str(uid),mailbox(account[destination])))
    try:
        after=ok(imap.uid('SEARCH',None,'UID',str(uid)))
        source='ABSENT' if str(uid).encode() not in b' '.join(x for x in after if isinstance(x,bytes)).split() else 'STILL_PRESENT'
    except Exception:source='UNKNOWN'
    return {'uid':uid,'uidvalidity':version,'destination':destination,'state':'MOVE_ACKNOWLEDGED',
            'source_after':source,'destination_verified':False}


def folders(imap):
    names=[]
    for row in ok(imap.list())[:50]:
        if not isinstance(row,bytes):continue
        match=re.fullmatch(rb'\([^\r\n]*\) (?:NIL|"(?:[^"\\]|\\.)*") (.+)',row)
        if not match:continue
        name=match[1]
        if name.startswith(b'"') and name.endswith(b'"'):
            name=re.sub(rb'\\(.)',rb'\1',name[1:-1])
        elif not re.fullmatch(rb'[^\s(){}"]+',name):continue
        names.append(clean(name.decode('ascii'),180))
    return names


def invoke(tool,params,context):
    accounts=context['accounts']
    if tool=='email.accounts':
        return {'accounts':[{'id':k,'provider':a['provider'],'address':a['address'],'allow_moves':a.get('allow_moves',False)} for k,a in accounts.items()]}
    if tool=='email.triage':
        if not accounts:return {'status':'ACCOUNTS_REQUIRED','accounts':[],'messages':[],'executed':False}
        reports=[]
        for identity,account in list(accounts.items())[:8]:
            imap=None
            try:
                imap=connect(account,context);messages=listing(imap,3)
                decisions=context['classify'](messages) if messages else []
                by_uid={m['uid']:m for m in messages};seen=set();rows=[]
                if type(decisions) is not list or len(decisions)!=len(messages):raise ValueError('INCOMPLETE_CLASSIFICATION')
                decision_ids=[d.get('uid') for d in decisions if type(d) is dict]
                if len(decision_ids)!=len(decisions) or any(type(u) is not int for u in decision_ids) or set(decision_ids)!=set(by_uid):raise ValueError('CLASSIFICATION_MISMATCH')
                for d in decisions:
                    if d.get('category') not in ('spam','invoice','reply','keep','uncertain') or type(d.get('confidence')) not in (int,float) or not 0<=d['confidence']<=1:raise ValueError('INVALID_CLASSIFICATION')
                for d in decisions:
                    uid=d['uid']
                    if type(uid) is not int or uid not in by_uid or uid in seen:raise ValueError('CLASSIFICATION_MISMATCH')
                    seen.add(uid);m=by_uid[uid];cat=d['category'];confidence=d['confidence']
                    if cat not in ('spam','invoice','reply','keep','uncertain') or type(confidence) not in (int,float) or not 0<=confidence<=1:raise ValueError('INVALID_CLASSIFICATION')
                    if m['truncated'] or not m['text'].strip() or confidence<0.98:cat='uncertain'
                    row={'uid':uid,'subject':m['subject'],'from':m['from'],'category':cat,'reason':clean(d.get('reason',''),180),'state':'KEPT'}
                    if params.get('apply') and account.get('allow_moves') and cat in ('spam','invoice'):
                        row['move']=move(imap,account,uid,m['uidvalidity'],'trash' if cat=='spam' else 'invoices');row['state']=row['move']['state']
                    elif cat in ('spam','invoice'):row['state']='MOVE_NOT_ENABLED'
                    rows.append(row)
                if seen!=set(by_uid):raise ValueError('INCOMPLETE_CLASSIFICATION')
                reports.append({'account':identity,'status':'OK','messages':rows})
            except Exception:
                # Nothing from a provider exception (potentially containing credentials) is exposed.
                reports.append({'account':identity,'status':'UNAVAILABLE_OR_PARTIAL','effects':'UNKNOWN' if params.get('apply') else 'READ_ONLY'})
            finally:
                if imap:
                    try:imap.logout()
                    except Exception:pass
        return {'status':'REPORT','scope':'latest_3_unread_per_account_max_8_accounts','accounts':reports,
                'sent_replies':False,'permanent_delete':False}
    identity=params.get('account')
    if identity not in accounts:raise ValueError('ACCOUNT_NOT_CONFIGURED')
    account=accounts[identity];imap=connect(account,context)
    try:
        if tool=='email.list':return {'account':identity,'messages':listing(imap,5)}
        if tool=='email.read':
            version=select(imap,'INBOX')
            if version!=params.get('uidvalidity'):raise ValueError('MAILBOX_CHANGED')
            return read(imap,params['uid'],version)
        if tool=='email.move':return move(imap,account,params['uid'],params['uidvalidity'],params['destination'])
        if tool=='email.folders':return {'folders':folders(imap)}
        raise ValueError('TOOL_NOT_SUPPORTED')
    finally:
        try:imap.logout()
        except Exception:pass


def self_test():
    m=parsed(b'From: a@example.invalid\r\nSubject: Facture\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nMontant 10 euros')
    assert m['subject']=='Facture' and '10 euros' in m['text'] and m['untrusted']
    assert mailbox('INBOX.Factures')=='"INBOX.Factures"'
    try:mailbox('INBOX\r\nEXPUNGE')
    except ValueError:pass
    else:raise AssertionError('unsafe mailbox')
    print('SELF_TEST_OK')

if __name__=='__main__':
    import sys
    if sys.argv[1:]==['--self-test']:self_test()
    else:raise SystemExit(2)
