# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : toolbox.py
# Description : Catalogue qualifie, installation atomique et execution des extensions.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
"""Only operator-qualified, hash-pinned single-file Python bundles may be installed.

The model chooses tool identifiers, never URLs, filenames, code or shell commands.
Adding a qualified manifest/bundle extends the registry without changing Core.
Qualification tests run without network in bubblewrap before activation.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
from .runtime_json import read_json_snapshot, _open_directory

IDENT = re.compile(r'[a-z][a-z0-9_.-]{0,79}')


def private_directory(path):
    path=Path(path)
    path.mkdir(mode=0o700,parents=True,exist_ok=True)
    fd=_open_directory(str(path));st=os.fstat(fd);os.close(fd)
    if st.st_uid!=os.geteuid() or st.st_mode&0o077: raise ValueError('PRIVATE_DIRECTORY_REQUIRED')
    return path


def private_read(path):
    path=Path(path);fd=_open_directory(str(path.parent))
    try:
        leaf=os.open(path.name,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK,dir_fd=fd)
        try:
            import stat
            st=os.fstat(leaf)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_uid!=os.geteuid() or st.st_mode&0o077 or st.st_size>200000:raise ValueError('PRIVATE_FILE_REQUIRED')
            raw=os.read(leaf,200001)
            if len(raw)>200000:raise ValueError('FILE_TOO_LARGE')
            return json.loads(raw)
        finally:os.close(leaf)
    finally:os.close(fd)


def private_write(path,value):
    path=Path(path);parent=private_directory(path.parent)
    fd,name=tempfile.mkstemp(prefix='.pending-',dir=parent)
    try:
        with os.fdopen(fd,'w') as f:json.dump(value,f,ensure_ascii=False);f.flush();os.fsync(f.fileno())
        os.replace(name,path)
    finally:
        if os.path.exists(name):os.unlink(name)


class Toolbox:
    def __init__(self,state,profile):
        if not IDENT.fullmatch(profile):raise ValueError('INVALID_PROFILE')
        self.root=private_directory(Path(state)/'toolbox'/'packages'/profile)
        self.catalog=Path(os.environ.get('EIDOLON_TOOLBOX_CATALOG','/nonexistent-eidolon-catalog'))

    def manifests(self):
        if not self.catalog.is_dir():return []
        rows=[]
        for path in sorted(self.catalog.glob('*.json'))[:100]:
            st=path.stat(follow_symlinks=False)
            if st.st_uid not in (0,os.geteuid()) or st.st_mode&0o022:raise ValueError('UNTRUSTED_CATALOG')
            row=read_json_snapshot(str(self.catalog),path.name,max_bytes=16000,max_depth=6)
            if set(row)!={'id','version','description','tools','file','sha256','network','skill_entry'}:raise ValueError('INVALID_MANIFEST')
            if not IDENT.fullmatch(row['id']) or not IDENT.fullmatch(row['version']) or not re.fullmatch(r'[a-z][a-z0-9_-]*\.py',row['file']):raise ValueError('INVALID_MANIFEST')
            if not re.fullmatch('[a-f0-9]{64}',row['sha256']) or type(row['tools']) is not list or not 1<=len(row['tools'])<=30 or any(not IDENT.fullmatch(t) for t in row['tools']):raise ValueError('INVALID_MANIFEST')
            if row['skill_entry'] is not None and row['skill_entry'] not in row['tools']:raise ValueError('INVALID_SKILL_ENTRY')
            rows.append(row)
        names=[t for r in rows for t in r['tools']]
        if len(set(names))!=len(names):raise ValueError('DUPLICATE_TOOL')
        return rows

    def discover(self,query=''):
        terms=query.lower().split()
        rows=[r for r in self.manifests() if not terms or any(t in (r['description']+' '+' '.join(r['tools'])).lower() for t in terms)]
        return {'scope':'operator_qualified_catalog','packages':[dict(r,installed=self.installed(r)) for r in rows],
                'internet_installation':False}

    def installed(self,row):
        p=self.root/(row['id']+'-'+row['version'])
        try:
            marker=private_read(p/'installed.json')
            return marker['sha256']==row['sha256'] and self._bytes(p/row['file'],row['sha256']) is not None
        except (OSError,ValueError,KeyError):return False

    @staticmethod
    def _bytes(path,expected):
        fd=os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK)
        try:
            import stat
            st=os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_mode&0o022 or st.st_size>200000:raise ValueError('INVALID_BUNDLE')
            raw=os.read(fd,200001)
            if len(raw)>200000 or hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('BUNDLE_CHANGED')
            return raw
        finally:os.close(fd)

    def install(self,identity):
        rows=[r for r in self.manifests() if r['id']==identity]
        if len(rows)!=1:raise ValueError('PACKAGE_NOT_QUALIFIED')
        row=rows[0];target=self.root/(row['id']+'-'+row['version'])
        if self.installed(row):return {'status':'INSTALLED','package':row['id'],'version':row['version'],'reused':True}
        raw=self._bytes(self.catalog/row['file'],row['sha256'])
        with tempfile.TemporaryDirectory(prefix='.install-',dir=self.root) as td:
            stage=Path(td);code=stage/row['file'];code.write_bytes(raw);code.chmod(0o600)
            bwrap=shutil.which('bwrap')
            if not bwrap:raise ValueError('INSTALL_SANDBOX_UNAVAILABLE')
            command=[bwrap,'--unshare-all','--die-with-parent','--new-session','--ro-bind','/usr','/usr']
            for path in ('/lib','/lib64'): 
                if Path(path).exists():command+=['--ro-bind',path,path]
            command+=['--proc','/proc','--dev','/dev','--tmpfs','/tmp','--ro-bind',str(stage),'/bundle','--chdir','/bundle','/usr/bin/python3','-I','-B','/bundle/'+row['file'],'--self-test']
            test=subprocess.run(command,capture_output=True,timeout=20,env={'PATH':'/usr/bin:/bin'},check=False)
            if test.returncode!=0 or test.stdout.strip()!=b'SELF_TEST_OK':raise ValueError('INSTALL_SELF_TEST_FAILED')
            private_write(stage/'installed.json',{'sha256':row['sha256'],'package':row['id'],'version':row['version'],'test':'offline_self_test_passed'})
            if target.exists():raise ValueError('INSTALLED_PACKAGE_CHANGED')
            os.rename(stage,target)
        return {'status':'INSTALLED','package':row['id'],'version':row['version'],'reused':False}

    def ensure(self,tools):
        rows=self.manifests();installed=[];missing=[]
        for name in sorted(set(tools)):
            found=[r for r in rows if name in r['tools']]
            if not found:missing.append(name);continue
            if found[0]['id'] not in [r['package'] for r in installed]:installed.append(self.install(found[0]['id']))
        return {'installed':installed,'missing':missing}

    def invoke(self,tool,parameters,context):
        rows=[r for r in self.manifests() if tool in r['tools']]
        if len(rows)!=1:raise ValueError('TOOL_NOT_QUALIFIED')
        row=rows[0];self.install(row['id']);path=self.root/(row['id']+'-'+row['version'])/row['file']
        raw=self._bytes(path,row['sha256'])
        # Qualified code only. Runtime permissions are enforced by its adapter;
        # this is not a claim that arbitrary third-party code is sandboxed here.
        spec=importlib.util.spec_from_loader('eidolon_extension_'+row['sha256'],loader=None)
        module=importlib.util.module_from_spec(spec);exec(compile(raw,str(path),'exec'),module.__dict__)
        return module.invoke(tool,parameters,context)
