# ==========================================================
# Projet      : Eidolon Core
# Organisation: Eidolon Core Technologies (ECT)
# Fichier     : model_warmup.py
# Description : Prechargement explicite Ollama, sans tour de conversation.
# Standard    : Eidolon Presentation Standard v1
# ==========================================================
"""Operator-only startup warmup; no corpus, user message or fabricated reply."""
import argparse
import json
from .model_config import load_model
from .ollama_model import OllamaModel


def warmup(adapter):
    if not isinstance(adapter, OllamaModel) or adapter.config.keep_alive is None or adapter.config.keep_alive == 0:
        raise ValueError('WARMUP_CONFIGURATION_INVALID')
    config = adapter.config
    body = json.dumps({'model': config.model, 'messages': [], 'stream': False,
                       'options': dict(config.options), 'keep_alive': config.keep_alive}).encode()
    status, _, raw = adapter.transport.post(config.url(), body, timeout=min(config.timeout_seconds, 60), max_bytes=64000)
    response = json.loads(raw)
    if status != 200 or response.get('done') is not True or response.get('error'):
        raise ValueError('WARMUP_FAILED')
    return {'status': 'WARMUP_COMPLETED', 'model': config.model, 'keep_alive': config.keep_alive,
            'conversation_created': False}


def main():
    parser = argparse.ArgumentParser(description='Prechargement du modele local Eidolon Core')
    parser.add_argument('--config', required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(warmup(load_model(args.config))))
        return 0
    except Exception:
        print(json.dumps({'status': 'WARMUP_FAILED', 'conversation_created': False}))
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
