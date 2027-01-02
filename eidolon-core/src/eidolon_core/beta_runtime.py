# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : beta_runtime.py
# Description : Authenticated profile services, explicit actions and durable receipts
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
"""Optional server wiring. Profiles are operator bindings of paired client IDs.

Browser and model cannot choose a profile, path root, bridge credential or actor.
Each preview freezes the complete user-visible action. An exact digest authorizes
one execution. Internet attempts are reserved durably before I/O and never retried
implicitly; remembering may explicitly replay its identical journaled command.
"""
from contextlib import contextmanager, closing
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import sqlite3
import stat
import uuid
import base64
import hashlib

from .contracts import digest, encode, validate_context
from .runtime_json import read_json_snapshot, _open_directory
from .bridge_credentials import read_bridge_token
from .activity import Activity
from . import memory_bridge_client, profile_files
from . import documents


class ServiceError(ValueError):
    def __init__(self, code, status=400):
        self.code, self.status = code, status
        super().__init__(code)


def identifier(value):
    return type(value) is str and re.fullmatch(r"[A-Za-z0-9_-]{1,80}", value) is not None


def absolute(value):
    return type(value) is str and Path(value).is_absolute() and not any(p in (".", "..") for p in value.split("/"))


def validate_config(raw):
    fields = {"schema", "state_directory", "activity_source", "clients", "profiles", "searxng_url"}
    if (type(raw) is not dict or not fields <= set(raw) or set(raw) - fields - {"identity_config"} or raw["schema"] != "eidolon-beta-runtime/1"
            or not absolute(raw["state_directory"]) or (type(raw["activity_source"]) is not str or not re.fullmatch(r"[A-Za-z0-9_.-]{1,80}", raw["activity_source"]))
            or type(raw["profiles"]) is not dict or not 1 <= len(raw["profiles"]) <= 16
            or type(raw["clients"]) is not dict or not 1 <= len(raw["clients"]) <= 100):
        raise ValueError("invalid beta runtime")
    seen = set()
    for name, p in raw["profiles"].items():
        if (not identifier(name) or type(p) is not dict or set(p) != {
                "memory_port", "read_token_file", "write_token_file", "web_enabled", "daily_web_limit", "file_roots"}
                or type(p["memory_port"]) is not int or not 1024 <= p["memory_port"] <= 65535
                or not absolute(p["read_token_file"])
                or p["write_token_file"] is not None and not absolute(p["write_token_file"])
                or type(p["web_enabled"]) is not bool or type(p["daily_web_limit"]) is not int
                or not 1 <= p["daily_web_limit"] <= 1000 or type(p["file_roots"]) is not dict
                or len(p["file_roots"]) > 16
                or any(not identifier(k) or not absolute(v) for k, v in p["file_roots"].items())):
            raise ValueError("invalid profile service configuration")
        # Distinct endpoints and credentials: sharing is not inferred from names.
        identities = [p["memory_port"], p["read_token_file"]]
        if p["write_token_file"] is not None:
            identities.append(p["write_token_file"])
        if len(set(identities)) != len(identities) or any(v in seen for v in identities):
            raise ValueError("profile endpoints and credentials must be isolated")
        seen.update(identities)
    if any(not identifier(c) or type(p) is not str or p not in raw["profiles"] for c, p in raw["clients"].items()):
        raise ValueError("invalid client profile binding")
    from .web_search import SearxngProvider
    if raw["searxng_url"] is not None:
        SearxngProvider(raw["searxng_url"])  # validation only, no network
    if any(p["web_enabled"] for p in raw["profiles"].values()) and raw["searxng_url"] is None:
        raise ValueError("web permission requires an explicit provider")
    if "identity_config" in raw:
        from .profile_plan import PROFILE_ID
        if not absolute(raw["identity_config"]) or any(not PROFILE_ID.fullmatch(p) for p in raw["profiles"]):
            raise ValueError("invalid identity configuration or profile identifier")
    return json.loads(encode(raw))


def operator_profile(config):
    """Trusted deployment setting; never selected by a model or request payload."""
    name = os.environ.get("EIDOLON_OPERATOR_PROFILE", "toytoy")
    if not identifier(name) or name not in config["profiles"]:
        raise ValueError("invalid operator profile binding")
    return config["profiles"][name]


class BetaRuntime:
    @classmethod
    def load(cls, filename):
        path = Path(filename).absolute()
        fd = _open_directory(str(path.parent))
        try:
            info = os.stat(path.name, dir_fd=fd, follow_symlinks=False)
            if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o600:
                raise ValueError("private operator configuration required")
        finally:
            os.close(fd)
        return cls(read_json_snapshot(str(path.parent), path.name, max_bytes=65536, max_depth=6))

    def __init__(self, config, *, bridge=None, provider=None, reader=None, clock=None):
        self.config = validate_config(config)
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.path = Path(config["state_directory"]) / "actions.sqlite3"
        self.bridge = bridge or memory_bridge_client.request
        self.identity = None
        self.activity = Activity(config["state_directory"], config["activity_source"], clock=self.clock)
        try:
            with self._db() as db:
                db.execute("CREATE TABLE IF NOT EXISTS binding (id INTEGER PRIMARY KEY, fingerprint TEXT NOT NULL)")
                fingerprint = digest(self.config)
                old = db.execute("SELECT fingerprint FROM binding WHERE id=1").fetchone()
                if old is not None and old[0] != fingerprint:
                    raise ValueError("profile bindings changed; explicit migration required")
                db.execute("INSERT OR IGNORE INTO binding VALUES (1,?)", (fingerprint,))
                db.execute("CREATE TABLE IF NOT EXISTS actions (id TEXT PRIMARY KEY, client TEXT NOT NULL, request_key TEXT NOT NULL, profile TEXT NOT NULL, action TEXT NOT NULL, proposal TEXT NOT NULL, state TEXT NOT NULL, result TEXT, day TEXT, UNIQUE(client,request_key))")
                db.execute("CREATE TABLE IF NOT EXISTS turn_sources (client TEXT NOT NULL, conversation TEXT NOT NULL, turn_key TEXT NOT NULL, action_id TEXT, text_sha TEXT NOT NULL, PRIMARY KEY(client,conversation,turn_key))")
                db.execute("CREATE TABLE IF NOT EXISTS web_attempts (action_id TEXT PRIMARY KEY, profile TEXT NOT NULL, attempted_at REAL NOT NULL)")
                db.execute("CREATE INDEX IF NOT EXISTS web_attempts_profile_time ON web_attempts(profile,attempted_at)")
                # Sole exporter lock also excludes a second service instance using this state.
                db.execute("UPDATE actions SET state='UNKNOWN' WHERE state='INFLIGHT'")
            from .web_search import SearxngProvider
            from .web_reader import WebReader
            from .egress import system_resolver
            from .html_extract import ExtractLimits
            self.provider = provider or (SearxngProvider(config["searxng_url"], engines=os.environ.get("EIDOLON_WEB_ENGINES") or None, language=os.environ.get("EIDOLON_WEB_LANGUAGE", "fr")) if config["searxng_url"] else None)
            self.reader = reader or WebReader(system_resolver, html_limits=ExtractLimits())
            if config.get("identity_config"):
                from .identity_runtime import IdentityRuntime, load
                self.identity = IdentityRuntime(load(config["identity_config"]), self._db, self.profile, clock=self.clock)
        except BaseException:
            self.activity.close()
            raise

    @contextmanager
    def _db(self):
        fd = _open_directory(str(self.path.parent))
        try:
            info = os.fstat(fd)
            if info.st_uid != os.geteuid() or stat.S_IMODE(info.st_mode) != 0o700:
                raise ValueError("private state required")
            leaf = os.open(self.path.name, os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                           0o600, dir_fd=fd)
            try:
                info = os.fstat(leaf)
                if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_mode & 0o077:
                    raise ValueError("private regular state required")
            finally:
                os.close(leaf)
            with closing(sqlite3.connect(f"/proc/self/fd/{fd}/{self.path.name}", timeout=10)) as db:
                db.row_factory = sqlite3.Row
                db.execute("PRAGMA synchronous=FULL")
                with db:
                    db.execute("BEGIN IMMEDIATE")
                    yield db
        finally:
            os.close(fd)

    def close(self):
        self.activity.close()

    def profile(self, client):
        name = self.config["clients"].get(client)
        if name is None:
            raise ServiceError("PROFILE_NOT_BOUND", 403)
        return name, self.config["profiles"][name]

    def capabilities(self, client):
        name, p = self.profile(client)
        return {"profile_id": name, "remember": p["write_token_file"] is not None,
                "web": p["web_enabled"], "daily_web_limit": p["daily_web_limit"],
                "file_roots": sorted(p["file_roots"]), "document_formats": list(documents.FORMATS),
                "document_upload_bytes": documents.UPLOAD_BYTES, "identity_enrolment": self.identity is not None}

    def dialogue_context(self, client):
        from .dialogue_context import profile_context
        name, settings = self.profile(client)
        return profile_context(name, settings, provider_configured=self.provider is not None,
                               local_diagnostics_available=bool(getattr(self, "READONLY_SERVICES", ())))

    @staticmethod
    def _upload(parameters):
        if (type(parameters) is not dict or set(parameters) != {"name", "data_base64"}
                or type(parameters["data_base64"]) is not str
                or len(parameters["data_base64"]) > 4 * ((documents.UPLOAD_BYTES + 2) // 3)):
            raise ServiceError("INVALID_DOCUMENT_UPLOAD")
        documents.extension(parameters["name"])
        try:
            raw = base64.b64decode(parameters["data_base64"], validate=True)
        except ValueError:
            raise ServiceError("INVALID_DOCUMENT_UPLOAD") from None
        if not 0 < len(raw) <= documents.UPLOAD_BYTES:
            raise ServiceError("INVALID_DOCUMENT_UPLOAD")
        return raw

    def recall_for(self, client, text):
        name, p = self.profile(client)
        payload = {"query": text, "mode": "operational", "max_items": 5, "max_chars": 4000, "max_item_chars": 800}
        result = self.bridge("/v1/recall", payload, token=read_bridge_token(p["read_token_file"]),
            port=p["memory_port"], schema="eidolon-memory-recall/1", expected_profile=name)
        return validate_context(result)

    def _parameters(self, p, action, parameters):
        if type(parameters) is not dict:
            raise ServiceError("INVALID_PARAMETERS")
        from .toolbox_router import ACTIONS, validate
        if action in ACTIONS:
            if p is not operator_profile(self.config):
                raise ServiceError("TOOLBOX_NOT_ALLOWED", 403)
            validate(action, parameters)
        elif action in ("skill.create", "skill.list", "skill.read"):
            if p is not operator_profile(self.config):
                raise ServiceError("SKILL_NOT_ALLOWED", 403)
            if action == "skill.create":
                if not os.environ.get("EIDOLON_SKILL_MODEL_CONFIG") and not getattr(self, "skill_generator", None):
                    raise ServiceError("SKILL_CREATOR_NOT_CONFIGURED", 503)
                if set(parameters) != {"request"} or type(parameters["request"]) is not str or not 5 <= len(parameters["request"]) <= 1500 or "\0" in parameters["request"]:
                    raise ServiceError("INVALID_SKILL_REQUEST")
            elif action == "skill.list" and parameters != {}:
                raise ServiceError("INVALID_SKILL_REQUEST")
            elif action == "skill.read":
                from .skill_tools import ID
                if set(parameters) != {"id"} or type(parameters["id"]) is not str or not ID.fullmatch(parameters["id"]):
                    raise ServiceError("INVALID_SKILL_REQUEST")
        elif action == "system.inventory":
            if p is not operator_profile(self.config):
                raise ServiceError("SYSTEM_READ_NOT_ALLOWED", 403)
            if parameters != {}:
                raise ServiceError("INVALID_SYSTEM_PARAMETERS")
        elif action == "remember":
            if not p["write_token_file"]:
                raise ServiceError("REMEMBER_NOT_ALLOWED", 403)
            if (set(parameters) != {"text"} or type(parameters["text"]) is not str
                    or not parameters["text"].strip() or len(parameters["text"]) > 16000 or "\0" in parameters["text"]):
                raise ServiceError("INVALID_REMEMBER_TEXT")
        elif action in ("web.search", "web.fetch", "web.research"):
            key, maximum = ("url", 2000) if action == "web.fetch" else ("query", 400)
            if not p["web_enabled"]:
                raise ServiceError("WEB_NOT_ALLOWED", 403)
            if (set(parameters) != {key} or type(parameters[key]) is not str
                    or not parameters[key].strip() or len(parameters[key]) > maximum
                    or any(ord(c) < 32 for c in parameters[key])):
                raise ServiceError("INVALID_WEB_REQUEST")
            if action == "web.fetch":
                from urllib.parse import urlsplit
                u = urlsplit(parameters[key])
                if u.scheme != "https" or not u.hostname or u.username or u.password or u.fragment:
                    raise ServiceError("HTTPS_URL_REQUIRED")
        elif action == "document.import":
            raw = self._upload(parameters)
            parameters = documents.extract(raw, parameters["name"])
        elif action in ("file.read", "document.read"):
            if set(parameters) != {"root", "path"} or parameters["root"] not in p["file_roots"]:
                raise ServiceError("FILE_ROOT_NOT_ALLOWED", 403)
            if action == "file.read":
                observed = profile_files.read(p["file_roots"][parameters["root"]], parameters["path"])
                parameters = dict(parameters, sha256=observed["sha256"], bytes=observed["bytes"])
            else:
                raw = profile_files.read_bytes(p["file_roots"][parameters["root"]], parameters["path"], max_bytes=documents.MAX_BYTES)
                observed = documents.extract(raw, parameters["path"].split("/")[-1])
                parameters = dict(parameters, document=observed)
        else:
            raise ServiceError("ACTION_NOT_ALLOWED", 403)
        return parameters

    def preview(self, client, actor, key, action, parameters):
        if not identifier(key):
            raise ServiceError("INVALID_REQUEST_KEY")
        name, p = self.profile(client)
        with self._db() as db:
            old = db.execute("SELECT * FROM actions WHERE client=? AND request_key=?", (client, key)).fetchone()
            if old is not None:
                proposal = json.loads(old["proposal"])
                if proposal["action"] != action or proposal["actor"] != actor:
                    raise ServiceError("ACTION_KEY_REUSED", 409)
                old_parameters = dict(proposal["parameters"])
                if action == "file.read":
                    old_parameters.pop("sha256", None); old_parameters.pop("bytes", None)
                if action == "document.read":
                    old_parameters.pop("document", None)
                if action == "document.import":
                    raw = self._upload(parameters)
                    old_parameters = {"name": old_parameters["name"], "sha256": old_parameters["sha256"]}
                    parameters = {"name": parameters["name"], "sha256": hashlib.sha256(raw).hexdigest()}
                if proposal["action"] != action or old_parameters != parameters or proposal["actor"] != actor:
                    raise ServiceError("ACTION_KEY_REUSED", 409)
                return self._view(old)
            parameters = self._parameters(p, action, parameters)
            proposal = {"id": uuid.uuid4().hex, "profile_id": name, "client_id": client, "actor": actor,
                        "action": action, "parameters": parameters, "created_at": self.clock().isoformat()}
            db.execute("INSERT INTO actions VALUES (?,?,?,?,?,?,'PREVIEW',NULL,NULL)",
                       (proposal["id"], client, key, name, action, encode(proposal)))
            return {"proposal": proposal, "sha256": digest(proposal), "state": "PREVIEW", "result": None}

    @staticmethod
    def _view(row):
        proposal = json.loads(row["proposal"])
        return {"proposal": proposal, "sha256": digest(proposal),
                "state": "UNKNOWN" if row["state"] == "INFLIGHT" else row["state"],
                "result": json.loads(row["result"]) if row["result"] else None}

    def receipts(self, client):
        self.profile(client)
        with self._db() as db:
            return [self._view(r) for r in db.execute(
                "SELECT * FROM actions WHERE client=? ORDER BY rowid DESC LIMIT 20", (client,))]

    def receipt_page(self, client, before=None):
        self.profile(client)
        if before is not None and (type(before) is not int or not 1 <= before <= 2**63-1):
            raise ServiceError("INVALID_RECEIPT_CURSOR")
        result, size, last = [], 0, None
        with self._db() as db:
            rows = db.execute("SELECT rowid AS sequence,* FROM actions WHERE client=? AND rowid<? ORDER BY rowid DESC LIMIT 20",
                              (client, before if before is not None else 2**63-1))
            for row in rows:
                value = self._view(row)
                length = len(encode(value).encode("utf-8"))
                if size + length > 200000:
                    if not result: raise ServiceError("RECEIPT_TOO_LARGE", 503)
                    break
                result.append(value); size += length; last = row["sequence"]
            more = last is not None and db.execute("SELECT 1 FROM actions WHERE client=? AND rowid<? LIMIT 1", (client,last)).fetchone() is not None
        return {"receipts":result, "next_before":last if more else None}

    def commit(self, client, identity, approved):
        name, p = self.profile(client)
        with self._db() as db:
            row = db.execute("SELECT * FROM actions WHERE id=? AND client=?", (identity, client)).fetchone()
            if row is None:
                raise ServiceError("ACTION_NOT_FOUND", 404)
            view = self._view(row)
            if type(approved) is not str or approved != view["sha256"]:
                raise ServiceError("APPROVAL_MISMATCH", 409)
            if row["state"] != "PREVIEW" and not (row["state"] == "UNKNOWN" and row["action"] == "remember"):
                return view
            if row["action"].startswith("web."):
                day = self.clock().date().isoformat()
                used = db.execute("SELECT count(*) FROM actions WHERE profile=? AND day=?", (name, day)).fetchone()[0]
                if used >= p["daily_web_limit"]:
                    raise ServiceError("WEB_DAILY_QUOTA", 429)
                # Durable rolling 60-second window, reserved atomically before network I/O.
                # Includes both web.search and web.fetch, including failed attempts.
                now_seconds = self.clock().timestamp()
                recent = db.execute("SELECT count(*) FROM web_attempts WHERE profile=? AND attempted_at>? AND attempted_at<=?",
                                    (name, now_seconds - 60, now_seconds)).fetchone()[0]
                # Reserve the maximum number of outbound requests (one search + up to two page reads).
                # Thus 10/min limits actual network operations, not just top-level actions.
                request_weight = 3 if row["action"] == "web.research" else 1
                if recent + request_weight > 10:
                    raise ServiceError("WEB_MINUTE_QUOTA", 429)
                # A backwards clock never opens an older day's budget again.
                latest = db.execute("SELECT max(day) FROM actions WHERE profile=?", (name,)).fetchone()[0]
                if latest is not None and day < latest:
                    raise ServiceError("WEB_CLOCK_REVERSED", 503)
            else:
                day = None
            if day is not None:
                for slot in range(request_weight):
                    db.execute("INSERT INTO web_attempts(action_id,profile,attempted_at) VALUES (?,?,?)",
                               (identity + ":" + str(slot), name, now_seconds))
            db.execute("UPDATE actions SET state='INFLIGHT',day=? WHERE id=?", (day, identity))
        try:
            result = dict(self._execute(p, view["proposal"]), observed_at=self.clock().isoformat())
            state = "COMMITTED"
        except Exception:
            # No guesses about whether remote I/O happened; no provider exceptions/private paths leak.
            result, state = {"error": "ACTION_UNAVAILABLE", "effects": "UNKNOWN"}, "UNKNOWN"
        with self._db() as db:
            db.execute("UPDATE actions SET state=?,result=? WHERE id=?", (state, encode(result), identity))
            return self._view(db.execute("SELECT * FROM actions WHERE id=?", (identity,)).fetchone())

    def _execute(self, p, proposal):
        action, parameters = proposal["action"], proposal["parameters"]
        from .toolbox_router import ACTIONS, execute
        if action in ACTIONS:
            self._parameters(p, action, parameters)
            from .state_probe import register
            register(self.path.parent, proposal["profile_id"], p)
            return execute(self.path.parent, proposal["profile_id"], action, parameters)
        if action in ("skill.create", "skill.list", "skill.read"):
            self._parameters(p, action, parameters)
            from .skill_tools import SkillStore, generate
            store = SkillStore(self.path.parent, proposal["profile_id"])
            if action == "skill.list": return store.listing()
            if action == "skill.read": return store.read(parameters["id"])
            available = ["system.inventory", "skill.create", "skill.list", "skill.read", "document.import"]
            if getattr(self, "READONLY_SERVICES", ()): available += ["system.status", "service.status"]
            if p["web_enabled"] and self.provider: available += ["web.search", "web.fetch", "web.research"]
            if p["file_roots"]: available += ["file.read", "document.read"]
            if p["write_token_file"]: available += ["remember"]
            result = store.create(parameters["request"], proposal["id"], getattr(self, "skill_generator", None) or generate, available)
            from .toolbox_router import enabled
            if enabled():
                from .toolbox import Toolbox
                result["tool_resolution"] = Toolbox(self.path.parent, proposal["profile_id"]).ensure(result["missing_tools"])
                result["tools_installed_not_accounts_connected"] = True
            return result
        if action == "system.inventory":
            self._parameters(p, action, parameters)
            from .system_inventory import collect
            return collect()
        if action == "document.import":
            return dict(parameters, status="EXTRACTED_NOT_REMEMBERED")
        if action == "document.read":
            raw = profile_files.read_bytes(p["file_roots"][parameters["root"]], parameters["path"], max_bytes=documents.MAX_BYTES)
            if hashlib.sha256(raw).hexdigest() != parameters["document"]["sha256"]:
                raise ValueError("document changed after preview")
            return dict(parameters["document"], status="EXTRACTED_NOT_REMEMBERED")
        if action == "remember":
            command = {"schema": "eidolon-remember/1", "request_id": proposal["id"],
                       "actor": proposal["profile_id"], "timestamp": proposal["created_at"], "text": parameters["text"]}
            expected = digest(command)
            result = self.bridge("/v1/remember", {"command": command, "approved_sha256": expected},
                token=read_bridge_token(p["write_token_file"]), port=p["memory_port"],
                schema="eidolon-memory-write/1", expected_profile=proposal["profile_id"])
            if (result.get("state") != "COMMITTED" or result.get("sha256") != expected
                    or type(result.get("receipt")) is not dict
                    or result["receipt"].get("information_id") != "remember-" + proposal["id"]
                    or result["receipt"].get("revision") != 1):
                raise ValueError("remember receipt mismatch")
            return result
        if action == "web.search":
            results, unavailable = self.provider.query(parameters["query"], 5)
            return {"status": "OK" if results else "EMPTY", "results": results,
                    "unresponsive_engines": unavailable, "provider": self.provider.provider_id,
                    "fetched_at": self.clock().isoformat(), "untrusted": True, "quota_scope": "profile_UTC_day_durable"}
        if action == "web.research":
            from .web_research import execute
            return dict(execute(self.provider, self.reader, parameters["query"]), fetched_at=self.clock().isoformat())
        if action == "web.fetch":
            from .egress import WebPolicy
            from .research import _classify_page, ResearchLimits
            page = self.reader.read(parameters["url"], WebPolicy())
            status, text, details = _classify_page(page, ResearchLimits())
            return {"status": status, "text": text, "url": page.url, "http_status": page.status,
                    "retrieval": page.retrieval, "untrusted": True, "extraction": details}
        observed = profile_files.read(p["file_roots"][parameters["root"]], parameters["path"])
        if observed["sha256"] != parameters["sha256"]:
            raise ValueError("file changed after preview")
        return dict(observed, untrusted=True)

    def turn_observations(self, client, conversation, turn_key, text, action_id=None):
        """Freeze a selected receipt with the turn; retries retain its original source.

        No network, filesystem reread, automatic remembering or new approval.
        A model cannot select another person's receipt or reinterpret a changed
        source as a retry of the original turn.
        """
        from . import conversation as cv
        cv._text(text, cv.MAX_TURN_TEXT, "text")
        cv._text(turn_key, 200, "client_turn_key")
        self.profile(client)
        if action_id is not None and (type(action_id) is not str or not re.fullmatch(r"[0-9a-f]{32}", action_id)):
            raise ServiceError("INVALID_SOURCE_ACTION")
        with self._db() as db:
            old = db.execute("SELECT action_id,text_sha FROM turn_sources WHERE client=? AND conversation=? AND turn_key=?",
                             (client, conversation, turn_key)).fetchone()
            if old is not None:
                if old["text_sha"] != digest(text) or action_id is not None and old["action_id"] != action_id:
                    raise ServiceError("TURN_SOURCE_CHANGED", 409)
                action_id = old["action_id"]
            observation = None
            if action_id is not None:
                row = db.execute("SELECT * FROM actions WHERE id=? AND client=?", (action_id, client)).fetchone()
                if row is None or row["state"] != "COMMITTED" or row["action"] not in ("system.inventory", "web.search", "web.fetch", "web.research", "file.read", "document.import", "document.read", "skill.create", "skill.list", "skill.read", "toolbox.call", "toolbox.search", "toolbox.status", "toolbox.install", "toolbox.prepare", "skill.run", "email.accounts", "email.triage", "email.list", "email.read", "email.move", "email.folders"):
                    raise ServiceError("SOURCE_ACTION_UNAVAILABLE", 404)
                view = self._view(row); result = view["result"]
                parameters = view["proposal"]["parameters"]
                if row["action"].startswith("document."):
                    parameters = {"name": result["name"], "sha256": result["sha256"]}
                content = encode({"action": row["action"], "parameters": parameters, "result": result})
                if row['action'] in ('web.search', 'web.research'):
                    from .web_reply_guard import bounded_evidence
                    content=encode(bounded_evidence(row['action'],parameters,result))
                observation = {"source": row["action"], "reference": "action-"+action_id,
                    "state": "UNVERIFIED", "observed_at": result.get("observed_at", view["proposal"]["created_at"]),
                    "text": ("Observation système locale : " + datetime.fromisoformat(result["observed_at"]).astimezone(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC") + ".\n" if row["action"] == "system.inventory"
                             else "Source externe non vérifiée.\n")+content[:3600]+("\n[EXTRAIT TRONQUÉ]" if len(content)>3600 else "")}
            if old is None:
                db.execute("INSERT INTO turn_sources VALUES (?,?,?,?,?)", (client, conversation, turn_key, action_id, digest(text)))
            if observation and result.get("schema")=="eidolon-state-verifier/1":
                from .state_probe import observations as verifier_observations
                return verifier_observations(result, action_id)
            return [observation] if observation else None

    def files(self, client, root, path):
        _, p = self.profile(client)
        if type(root) is not str or root not in p["file_roots"]:
            raise ServiceError("FILE_ROOT_NOT_ALLOWED", 403)
        return profile_files.listing(p["file_roots"][root], path)
