# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : test_veille_identity_20261207.py
# Description : Resource identities never substitute for revocable client credentials
# Standard    : Eidolon Presentation Standard v1
# ==========================================================

"""Uses temporary Stores and synthetic credentials only; no OAuth/live token changes."""
import hashlib
import pytest
from eidolon_core.store import Store
from eidolon_core.client_credentials import ClientCredentials, CredentialError
from eidolon_core.comm_credentials import ReadOnlyClientCredentials, ReadOnlyCredentialStore

@pytest.mark.parametrize("forgery",["client_id","store_id","digest","empty","missing","wrong","other_store"])
def test_identifiers_and_other_store_token_are_not_credentials(tmp_path,forgery):
    store=Store(tmp_path/"alpha")
    clients=ClientCredentials(store,create=True)
    paired=clients.pair(client_id="alpha-client",actor="synthetic-alpha")
    other=ClientCredentials(Store(tmp_path/"beta"),create=True)
    foreign=other.pair(client_id="alpha-client",actor="synthetic-alpha")["token"]
    fake={"client_id":paired["client_id"],"store_id":clients.store_id,
          "digest":hashlib.sha256(paired["token"].encode()).hexdigest(),
          "empty":"","missing":None,"wrong":"ecc_"+"A"*43,"other_store":foreign}[forgery]
    reader=ReadOnlyClientCredentials(ReadOnlyCredentialStore(store.directory))
    assert reader.authenticate(fake) is None
    assert reader.authenticate(paired["token"])["client_id"]=="alpha-client"

def test_revocation_is_seen_by_existing_and_reopened_reader(tmp_path):
    store=Store(tmp_path/"core");clients=ClientCredentials(store,create=True)
    token=clients.pair(client_id="alpha",actor="synthetic")["token"]
    reader=ReadOnlyClientCredentials(ReadOnlyCredentialStore(store.directory))
    assert reader.authenticate(token)
    clients.revoke("alpha")
    assert reader.authenticate(token) is None
    assert ReadOnlyClientCredentials(ReadOnlyCredentialStore(store.directory)).authenticate(token) is None
    assert token.encode() not in clients.path.read_bytes()

def test_missing_pairing_store_does_not_fall_back_to_identity(tmp_path):
    store=Store(tmp_path/"core");clients=ClientCredentials(store,create=True)
    clients.pair(client_id="known",actor="synthetic")
    clients.path.rename(clients.path.with_suffix(".offline"))
    with pytest.raises(CredentialError,match="MISSING"):
        ReadOnlyClientCredentials(ReadOnlyCredentialStore(store.directory))
    assert not clients.path.exists()

def test_two_clients_with_same_actor_remain_distinct(tmp_path):
    clients=ClientCredentials(Store(tmp_path/"core"),create=True)
    a=clients.pair(client_id="alpha",actor="same-display-name")
    b=clients.pair(client_id="beta",actor="same-display-name")
    assert a["token"]!=b["token"]
    assert clients.authenticate(a["token"])["client_id"]=="alpha"
    assert clients.authenticate(b["token"])["client_id"]=="beta"
    clients.revoke("alpha")
    assert clients.authenticate(a["token"]) is None
    assert clients.authenticate(b["token"])["client_id"]=="beta"
