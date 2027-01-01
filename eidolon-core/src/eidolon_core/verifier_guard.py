# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : verifier_guard.py
# Description : Garde Darme independante pour diagnostics nommes, socket Unix locale.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
"""Companion service runs as eidolon-darme, never as the LLM/Core user.

Fixed policy: authorized OS peer, named read-only operations, rate limit. No shell,
URLs, arbitrary arguments, email credentials or authority to mutate machines.
"""
from collections import defaultdict,deque
from datetime import datetime,timezone
import json
import os
import re
import socket
import socketserver
import struct
import threading
import time

ALLOWED=frozenset(('network.check','gpu.status','state.quick','state.verify','diagnostics.deep'))


class Policy:
    def __init__(self,uid,clock=time.monotonic):self.uid=uid;self.clock=clock;self.calls=defaultdict(deque);self.lock=threading.Lock()
    def decide(self,uid,request):
        now=self.clock()
        valid=(type(request) is dict and set(request)=={'operation','nonce'} and type(request['nonce']) is str
               and re.fullmatch('[a-f0-9]{32}',request['nonce']) and request['operation'] in ALLOWED and uid==self.uid)
        with self.lock:
            history=self.calls[uid]
            while history and history[0]<now-60:history.popleft()
            allowed=bool(valid and len(history)<60)
            if allowed:history.append(now)
        return {'decision':'ALLOW' if allowed else 'DENY','operation':request.get('operation') if type(request) is dict else None,
            'nonce':request.get('nonce') if type(request) is dict else None,'observed_at':datetime.now(timezone.utc).isoformat(),
            'expires_at':time.time()+5,'policy':'darme-verifier-fixed-readonly/1','authority':'eidolon-darme companion guard'}


class Guard(socketserver.UnixStreamServer):
    def __init__(self,path,uid):
        self.policy=Policy(uid)
        super().__init__(path,Handler)


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(1)
        try:
            _,uid,_=struct.unpack('3i',self.connection.getsockopt(socket.SOL_SOCKET,socket.SO_PEERCRED,12))
            raw=self.rfile.readline(4097)
            if len(raw)>4096 or not raw.endswith(b'\n'):return
            answer=self.server.policy.decide(uid,json.loads(raw))
            self.wfile.write(json.dumps(answer).encode()+b'\n')
            print(json.dumps({'event':'verifier_authorization','uid':uid,'operation':answer['operation'],'decision':answer['decision'],'at':answer['observed_at']}),flush=True)
        except (OSError,ValueError,TypeError):return


def main():
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--socket',required=True);p.add_argument('--uid',type=int,required=True);args=p.parse_args()
    # RuntimeDirectory is private to this service; stale socket belongs to it.
    if os.path.lexists(args.socket):
        import stat
        st=os.lstat(args.socket)
        if st.st_uid!=os.geteuid() or not stat.S_ISSOCK(st.st_mode):raise ValueError('SOCKET_PATH_REFUSED')
        os.unlink(args.socket)
    with Guard(args.socket,args.uid) as server:
        os.chmod(args.socket,0o660);server.serve_forever(poll_interval=.2)

if __name__=='__main__':main()
