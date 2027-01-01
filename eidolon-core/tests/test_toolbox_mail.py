# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : test_toolbox_mail.py
# Description : Installation, secrets, OAuth et operations IMAP bornees.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import hashlib
import importlib.util
import json
from pathlib import Path
import sys
import types
import pytest
from eidolon_core.toolbox import Toolbox, private_read
from eidolon_core.mail_accounts import MailAccounts
from eidolon_core import mail_accounts as ma
from eidolon_core.toolbox_router import intent, execute

BUNDLE=Path(__file__).parents[1]/'toolbox/catalog/mail_extension.py'
spec=importlib.util.spec_from_file_location('test_mail_extension',BUNDLE)
mail=importlib.util.module_from_spec(spec);spec.loader.exec_module(mail)


@pytest.fixture
def catalog(tmp_path,monkeypatch):
    p=tmp_path/'catalog';p.mkdir()
    for name in ('mail-imap.json','mail_extension.py'):(p/name).write_bytes((BUNDLE.parent/name).read_bytes())
    monkeypatch.setenv('EIDOLON_TOOLBOX_CATALOG',str(p));monkeypatch.setenv('EIDOLON_TOOLBOX_AUTO_INSTALL','1')
    return p


def test_catalog_install_tamper_and_unknown(tmp_path,catalog,monkeypatch):
    box=Toolbox(tmp_path/'state','toytoy');assert box.discover('mails')['packages']==[]
    assert box.discover('email')['packages'][0]['installed'] is False
    calls=[]
    monkeypatch.setattr('eidolon_core.toolbox.shutil.which',lambda _: '/usr/bin/bwrap')
    def run(command,**kw):
        calls.append(command);assert '--unshare-all' in command and '--self-test' in command
        return types.SimpleNamespace(returncode=0,stdout=b'SELF_TEST_OK\n')
    monkeypatch.setattr('eidolon_core.toolbox.subprocess.run',run)
    assert box.install('mail-imap')['reused'] is False
    assert box.install('mail-imap')['reused'] is True and len(calls)==1
    assert box.invoke('email.accounts',{}, {'accounts':{}})=={'accounts':[]}
    manifest=box.manifests()[0]
    installed=box.root/(manifest['id']+'-'+manifest['version'])/manifest['file'];installed.write_text('broken')
    with pytest.raises(ValueError):box.install('mail-imap')
    with pytest.raises(ValueError):box.install('https://untrusted.invalid/run.py')


def test_failed_install_never_activates(tmp_path,catalog,monkeypatch):
    box=Toolbox(tmp_path/'state','toytoy')
    monkeypatch.setattr('eidolon_core.toolbox.shutil.which',lambda _: '/usr/bin/bwrap')
    monkeypatch.setattr('eidolon_core.toolbox.subprocess.run',lambda *a,**kw:types.SimpleNamespace(returncode=1,stdout=b''))
    with pytest.raises(ValueError,match='SELF_TEST'):box.install('mail-imap')
    assert not box.installed(box.manifests()[0])


def account(provider='free'):
    return {'provider':provider,'address':'test@example.invalid','secret':'test-secret','trash':'Trash','invoices':'Factures','allow_moves':False}


def test_credentials_never_returned_and_scoped(tmp_path):
    a=MailAccounts(tmp_path,'toytoy');r=a.add_password(account());assert 'secret' not in json.dumps(r)
    public=a.public();assert 'test-secret' not in json.dumps(public)
    assert a.path.stat().st_mode&0o077==0
    assert a.load()[r['account']]['secret']=='test-secret'
    with pytest.raises(ValueError):MailAccounts(tmp_path,'other')
    with pytest.raises(ValueError):a.add_password(account('hotmail'))
    with pytest.raises(ValueError):a.add_password(dict(account(),trash='Trash\r\nEXPUNGE'))


def test_secret_symlink_refused(tmp_path):
    a=MailAccounts(tmp_path,'toytoy');external=tmp_path/'external.json';external.write_text('{}');a.path.symlink_to(external)
    with pytest.raises(OSError):a.load()
    assert external.read_text()=='{}'


def test_microsoft_pending_and_refresh_secrets(tmp_path,monkeypatch):
    a=MailAccounts(tmp_path,'toytoy');params=dict(account('hotmail'),client_id='11111111-2222-3333-4444-555555555555');params.pop('secret')
    responses=[{'device_code':'private-device','user_code':'VISIBLE','verification_uri':'https://microsoft.com/devicelogin','expires_in':900,'interval':5},
        {'error':'authorization_pending'}, {'access_token':'private-access','refresh_token':'private-refresh','expires_in':3600}]
    calls=[];clock=[1000]
    monkeypatch.setattr(ma.time,'time',lambda:clock[0])
    monkeypatch.setattr(ma,'oauth_post',lambda endpoint,values:(calls.append((endpoint,values)) or responses.pop(0)))
    result=a.begin_microsoft(params);assert 'private-device' not in json.dumps(result)
    assert a.poll_microsoft(result['session'])['status']=='PENDING' and len(calls)==1
    clock[0]+=6;assert a.poll_microsoft(result['session'])['status']=='PENDING'
    clock[0]+=6;saved=a.poll_microsoft(result['session']);assert saved['status']=='CREDENTIALS_SAVED_CONNECTION_NOT_PROBED'
    assert 'private-access' not in json.dumps(a.public()) and len(a.load())==1
    assert not (a.root/(result['session']+'.json')).exists()


class IMAP:
    capabilities=(b'IMAP4REV1',b'MOVE')
    def __init__(self):self.calls=[];self.logged_out=False
    def select(self,name,readonly=True):self.calls.append(('select',name,readonly));return 'OK',[b'1']
    def response(self,name):return name,[b'12']
    def uid(self,*args):
        self.calls.append(args)
        if args[0]=='SEARCH':return 'OK',[b'7']
        if args[0]=='FETCH':return 'OK',[(b'1 (UID 7 BODY[] {100}',b'From: sender@example.invalid\r\nSubject: Facture\r\nContent-Type: text/plain\r\n\r\nFacture a classer'),b')']
        if args[0]=='MOVE':return 'OK',[b'moved']
        raise AssertionError(args)
    def logout(self):self.logged_out=True


def test_readonly_peek_and_uid_guard():
    imap=IMAP();messages=mail.listing(imap,3);assert messages[0]['uid']==7
    assert ('select','"INBOX"',True) in imap.calls
    assert any('BODY.PEEK' in str(c) for c in imap.calls)
    a=dict(account(),allow_moves=True)
    with pytest.raises(ValueError,match='MAILBOX_CHANGED'):mail.move(imap,a,7,13,'trash')
    assert not any(c[0]=='MOVE' for c in imap.calls)
    mail.move(imap,a,7,12,'invoices');assert ('MOVE','7','"Factures"') in imap.calls
    assert not any('EXPUNGE' in str(c) for c in imap.calls)


def test_move_acknowledgement_is_not_destination_proof():
    imap=IMAP()
    result=mail.move(imap,dict(account(),allow_moves=True),7,12,'invoices')
    assert result['state']=='MOVE_ACKNOWLEDGED'
    assert result['source_after']=='STILL_PRESENT' and result['destination_verified'] is False


def test_folder_names_exclude_imap_flags_and_delimiters():
    imap=IMAP()
    imap.list=lambda:('OK',[b'(\\HasNoChildren) "/" "[Gmail]/Trash"',b'(\\HasNoChildren) "." INBOX.Factures'])
    assert mail.folders(imap)==['[Gmail]/Trash','INBOX.Factures']


@pytest.mark.parametrize('moves,confidence,expected',[(False,1,False),(True,.7,False),(True,1,True)])
def test_triage_permission_and_uncertainty(monkeypatch,moves,confidence,expected):
    imap=IMAP();monkeypatch.setattr(mail,'connect',lambda *a:imap)
    context={'accounts':{'mail-test':dict(account(),allow_moves=moves)},'classify':lambda _: [{'uid':7,'category':'invoice','confidence':confidence,'reason':'facture'}]}
    result=mail.invoke('email.triage',{'apply':True},context)
    assert result['accounts'][0]['status']=='OK' and imap.logged_out
    assert any(c[0]=='MOVE' for c in imap.calls)==expected


def test_invalid_classification_causes_no_move(monkeypatch):
    imap=IMAP();monkeypatch.setattr(mail,'connect',lambda *a:imap)
    context={'accounts':{'mail-test':dict(account(),allow_moves=True)},'classify':lambda _: [{'uid':8,'category':'spam','confidence':1}]}
    r=mail.invoke('email.triage',{'apply':True},context)
    assert r['accounts'][0]['status']=='UNAVAILABLE_OR_PARTIAL'
    assert not any(c[0]=='MOVE' for c in imap.calls)


def test_route_and_no_accounts():
    assert intent('relève mes mails')==('email.triage',{'apply':False})
    assert intent('trie mes mails')==('email.triage',{'apply':True})
    assert intent('ne trie pas mes mails') is None
    assert mail.invoke('email.triage',{'apply':True},{'accounts':{}})['status']=='ACCOUNTS_REQUIRED'


def test_paired_api_keeps_secrets_out_of_receipts_and_denies_other_profile(tmp_path,catalog,monkeypatch):
    from eidolon_core.beta_runtime import BetaRuntime
    from eidolon_core.client_credentials import ClientCredentials
    from eidolon_core.conversation_api import ConversationAPI
    from eidolon_core.conversation_store import ConversationStore
    from eidolon_core.diagnostics import synthetic_runtime
    from eidolon_core.store import Store
    from eidolon_core.dialogue import SimulatedDialogueModel
    from test_beta_runtime_g270 import config,Provider
    cfg=config(tmp_path);cfg['profiles']['toytoy']=cfg['profiles'].pop('user0');cfg['clients']['pc0']='toytoy'
    service=BetaRuntime(cfg,provider=Provider());runtime=synthetic_runtime(Store(tmp_path/'core'));ConversationStore(runtime.store,create=True)
    credentials=ClientCredentials(runtime.store,create=True)
    token=credentials.pair(client_id='pc0',actor='owner')['token'];other=credentials.pair(client_id='pc1',actor='other')['token']
    api=ConversationAPI(runtime,dialogue_model=SimulatedDialogueModel(runtime.catalog),services=service)
    def call(route,body,key=token):return api.handle('POST','/v1/conversations/'+route,{'Authorization':['Bearer '+key],'Content-Type':['application/json']},json.dumps(body).encode())
    try:
        assert call('mail_configure',account())[0]==200
        status,body=call('mail_status',{});assert status==200 and 'test-secret' not in json.dumps(body)
        assert call('mail_status',{},other)[0]==403
        assert call('mail_configure',account(),other)[0]!=200
        assert service.receipts('pc0')==[]
        status,body=call('mail_oauth_begin',dict(account('hotmail'),client_id='not-an-app'));assert status==400
        assert 'test-secret' not in json.dumps(body)
    finally:api.close()
