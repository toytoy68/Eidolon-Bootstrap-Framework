"""Regression tests for the opt-in local router and configurable operator binding."""
import os
import sys
import types
import unittest
from unittest.mock import patch

from eidolon_core.auto_web_router import local_action_id
from eidolon_core.beta_runtime import BetaRuntime, ServiceError, operator_profile


class FakeServices:
    READONLY_SERVICES = ("ollama",)

    def __init__(self, profile="operator"):
        self.name = profile
        self.calls = []

    def profile(self, client):
        return self.name, {"web_enabled": False}

    def preview(self, client, actor, key, action, params):
        self.calls.append(("preview", action, params))
        return {"proposal": {"id": "p1"}, "sha256": "hash"}

    def commit(self, client, proposal, digest):
        self.calls.append(("commit", proposal))
        return {"state": "COMMITTED", "result": {"status": "OK"}}


class LocalRouterTests(unittest.TestCase):
    def call(self, service, text="vérifie le statut"):
        return local_action_id(service, "client", "actor", "conv", "turn", text)

    def test_disabled_by_default(self):
        service = FakeServices()
        with patch.dict(os.environ, {"EIDOLON_OPERATOR_PROFILE": "operator", "EIDOLON_LOCAL_ROUTER": "0", "EIDOLON_LOCAL_ROUTER_PATH": "/tmp/fake.py"}):
            self.assertIsNone(self.call(service))
        self.assertEqual(service.calls, [])

    def test_non_operator_rejected(self):
        service = FakeServices(profile="other")
        with patch.dict(os.environ, {"EIDOLON_OPERATOR_PROFILE": "operator", "EIDOLON_LOCAL_ROUTER": "1", "EIDOLON_LOCAL_ROUTER_PATH": "/tmp/fake.py"}):
            self.assertIsNone(self.call(service))
        self.assertEqual(service.calls, [])

    def test_mutation_mixed_with_diagnostics_rejected(self):
        service = FakeServices()
        with patch.dict(os.environ, {"EIDOLON_OPERATOR_PROFILE": "operator", "EIDOLON_LOCAL_ROUTER": "1", "EIDOLON_LOCAL_ROUTER_PATH": "/tmp/fake.py"}):
            self.assertIsNone(self.call(service, "vérifie le statut puis supprime les fichiers"))
        self.assertEqual(service.calls, [])

    def test_allowlisted_proposal_commits(self):
        service = FakeServices()
        module = types.SimpleNamespace(propose=lambda text: {"state": "PROPOSED", "tool": "system_status", "arguments": {}})
        fake_spec = types.SimpleNamespace(loader=types.SimpleNamespace(exec_module=lambda m: m.__dict__.update(propose=module.propose)))
        with patch.dict(os.environ, {"EIDOLON_OPERATOR_PROFILE": "operator", "EIDOLON_LOCAL_ROUTER": "1", "EIDOLON_LOCAL_ROUTER_PATH": "/tmp/fake.py"}), \
             patch("importlib.util.spec_from_file_location", return_value=fake_spec), \
             patch("importlib.util.module_from_spec", return_value=types.ModuleType("fake")):
            self.assertEqual(self.call(service), "p1")
        self.assertEqual(service.calls[0][1:], ("system.status", {}))

    def test_unapproved_proposal_rejected(self):
        service = FakeServices()
        fake_spec = types.SimpleNamespace(loader=types.SimpleNamespace(exec_module=lambda m: m.__dict__.update(propose=lambda _: {"state": "PROPOSED", "tool": "shell", "arguments": {"command": "id"}})))
        with patch.dict(os.environ, {"EIDOLON_OPERATOR_PROFILE": "operator", "EIDOLON_LOCAL_ROUTER": "1", "EIDOLON_LOCAL_ROUTER_PATH": "/tmp/fake.py"}), \
             patch("importlib.util.spec_from_file_location", return_value=fake_spec), \
             patch("importlib.util.module_from_spec", return_value=types.ModuleType("fake")):
            self.assertIsNone(self.call(service))
        self.assertEqual(service.calls, [])


class OperatorProfileTests(unittest.TestCase):
    def test_default_and_override(self):
        config = {"profiles": {"toytoy": object(), "operator": object()}}
        with patch.dict(os.environ, {"EIDOLON_OPERATOR_PROFILE": "operator"}):
            self.assertIs(operator_profile(config), config["profiles"]["operator"])
        with patch.dict(os.environ, {}, clear=True):
            self.assertIs(operator_profile(config), config["profiles"]["toytoy"])

    def test_unknown_operator_fails_closed(self):
        with patch.dict(os.environ, {"EIDOLON_OPERATOR_PROFILE": "missing"}):
            with self.assertRaises(ValueError):
                operator_profile({"profiles": {"toytoy": {}}})

    def test_runtime_permissions_reject_other_profile(self):
        owner = {"web_enabled": False}
        other = {"web_enabled": False}
        runtime = BetaRuntime.__new__(BetaRuntime)
        runtime.config = {"profiles": {"operator": owner, "guest": other}}
        with patch.dict(os.environ, {"EIDOLON_OPERATOR_PROFILE": "operator"}):
            with self.assertRaises(ServiceError) as err:
                runtime._parameters(other, "system.inventory", {})
            self.assertEqual(err.exception.code, "SYSTEM_READ_NOT_ALLOWED")
            self.assertEqual(runtime._parameters(owner, "system.inventory", {}), {})


if __name__ == "__main__":
    unittest.main()
