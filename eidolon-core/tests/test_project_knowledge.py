# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : test_project_knowledge.py
# Description : Vision du projet sans promotion de droits ni ralentissement social.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
import json
import pytest
from eidolon_core.dialogue import trusted_catalog, build_messages, ChatDialogueModel
from eidolon_core.dialogue_context import profile_context, capability_question
from eidolon_core.diagnostics import demo_catalog
from eidolon_core.project_knowledge import project_context
from eidolon_core.ollama_model import OllamaConfig, OllamaModel
from eidolon_core import conversation as cv


def test_roadmap_is_not_an_executable_template_or_target():
    catalog=demo_catalog(); before=catalog.manifest()
    result=trusted_catalog(catalog)
    assert {t['template'] for t in result['templates']} == set(cv.TEMPLATES)
    assert result['project']['current_dialogue']['mission_targets']=='synthetic_only'
    assert result['project']['current_dialogue']['media']=='not_connected_to_this_dialogue'
    assert set(result['project']['roadmap'])=={'plateforme','travaux','agents','memoire','outils','autonomie','interfaces'}
    assert catalog.manifest()==before
    assert 'destination' not in result['targets'][0]
    result['project']['roadmap']['outils']='corrupted caller copy'
    assert 'corrupted' not in json.dumps(trusted_catalog(catalog))


def test_media_connection_is_pipeline_not_claim_of_running_engines():
    result=trusted_catalog(demo_catalog(),media={'attachments':[]})
    assert result['project']['current_dialogue']['media']=='proposal_pipeline_connected_engines_not_probed'
    assert 'media_templates' in result


def test_project_brief_in_substantive_prompt_but_not_greeting():
    cat=demo_catalog()
    normal=build_messages('Quel est ton rôle dans le projet ?',[],None,cat)
    assert 'coordonn' in normal[0]['content']
    social=build_messages('salut',[],None,cat)
    assert 'core_reviewed_project_brief' not in social[0]['content']
    assert 'TRUSTED CAPABILITIES' not in social[0]['content']


def test_permissions_still_come_from_paired_profile(monkeypatch):
    monkeypatch.setenv('EIDOLON_LOCAL_ROUTER','1')
    settings={'web_enabled':False,'write_token_file':None,'file_roots':{}}
    owner=profile_context('toytoy',settings,provider_configured=False,local_diagnostics_available=True)
    other=profile_context('other',settings,provider_configured=False,local_diagnostics_available=True)
    assert owner['local_diagnostics']['in_dialogue']
    assert not other['local_diagnostics']['configured'] and not other['system_inventory']
    for context in [owner,other]:
        assert not context['web']['search_enabled']
        assert not context['memory_write_after_confirmation']
        assert not context['scoped_file_reading'] and not context['arbitrary_shell']
    assert not profile_context('toytoy',settings,provider_configured=False)['local_diagnostics']['configured']


@pytest.mark.parametrize('text',['Quel est ton rôle ?', 'Que peux-tu faire ?',
 'Quelles capacités de gestion sont prévues pour toi ?', 'Quels agents sont prévus pour Eidolon ?',
 'Quelle autonomie est prévue pour toi ?'])
def test_own_project_questions_use_reviewed_context(text):
    assert capability_question(text)


@pytest.mark.parametrize('text',['Quels agents avais-tu en 2026 ?', 'Compare tes capacités avec mes anciennes notes',
 'Développe un outil pour le NAS', 'Quelle est la gestion des fichiers Linux ?'])
def test_history_and_actual_work_do_not_become_self_description(text):
    assert not capability_question(text)
