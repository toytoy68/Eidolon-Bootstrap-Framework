# Core / Darme — qualification du 7 décembre 2026

Base examinée : `42301959aa789862f378a84aaa8e5f2462de2454`, branche `research/veille-followup-2026-12-07`.
Autorisation : demande directe de toytoy de traiter les études. Copies dédiées, données synthétiques, aucun déploiement.

## Résultats exécutés

- Lot existant ciblé : **116 tests réussis, 5 ignorés**, 22 sous-tests réussis. Actions et approbations, pauses de recherche, sandbox, stockage conversationnel, lecture des identifiants, snapshots.
- Lot complémentaire : **45 tests réussis**, 18 sous-tests réussis : 10 nouveaux cas d'identité/jetons et 35 tests existants du registre de profils.
- Total ciblé Core : **161 réussites, 5 ignorés**. Les sous-tests ne sont pas ajoutés à ce total. Ce n'est pas la suite Core entière.
- Les nouveaux cas vérifient : identifiant client, identifiant Store, empreinte du jeton, jeton absent/incorrect/d'un autre Store ; révocation vue par un lecteur déjà ouvert puis rouvert ; absence de magasin refusée sans recréation ; deux clients de même nom d'affichage restent distincts.
- LIVA réel : deux GET de contrôle sur MCP, sans jeton puis avec un jeton synthétique invalide, renvoient **401**, avec annonce d'authentification. Aucun jeton réel n'a été affiché ou révoqué.

La révocation OAuth du LIVA, le changement de scopes, les accès entre profils via ce MCP et le rafraîchissement discovery ne sont **pas qualifiés par ces tests Core**. L'accès administrateur LIVA essayé ici exige un mot de passe ; aucun conteneur n'a été modifié. Les tests de registre vérifient sa persistance, pas son activation dans le runtime.

## DCGM 4.10.0

Comparaison des collecteurs officiels 4.9.0 et 4.10.0 : exactement quatre noms changent dans ce fichier. Le fichier `2026-12-07-dcgm-compatibility.json` conserve le mapping et les SHA des deux sources. Ce sont toujours des débits en octets/s, à traiter comme des gauges, **pas** des compteurs à dériver une seconde fois. PCIe est actif par défaut ; les deux champs de profiling NVLink sont optionnels.

Les changements d'exploitation concernent aussi le listener de santé séparé (`/healthz`, `/readyz`) et la compatibilité DCGM 4.8.0. Rien n'est installé sur X399 : `dcgmi` absent du PATH et service `nvidia-dcgm` inactif lors du contrôle. La surveillance NVML existante reste utilisée pour les essais GPU. Disponibilité des champs V100, coût CPU/RAM et dashboards avec DCGM réel : **restent à mesurer sur banc isolé**.

Sources : [release](https://github.com/NVIDIA/dcgm-exporter/releases/tag/4.10.0), [collecteur 4.9.0](https://github.com/NVIDIA/dcgm-exporter/blob/4.9.0/etc/default-counters.csv), [collecteur 4.10.0](https://github.com/NVIDIA/dcgm-exporter/blob/4.10.0/etc/default-counters.csv).

## Permissions, OpenHands, Hermes

Le correctif [agent-sandbox 0.8.9](https://github.com/agent-sandbox/agent-sandbox/releases/tag/0.8.9) sépare l'identifiant et le jeton des nouveaux sandboxes ; ses anciens sandboxes restent un cas de migration distinct. Eidolon n'intègre pas ce service : pas de raison d'ajouter un second gestionnaire pour obtenir un contrat déjà fourni par ClientCredentials.

[OpenHands 1.66.0](https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.66.0) motive les contrôles d'approbation et de pause. Les tests Eidolon concernés passent, mais cela ne valide ni le code OpenHands ni un compacteur de conversation futur. Aucun nouveau compacteur n'est activé.

[Hermes 0.23.6](https://github.com/NousResearch/hermes-agent/releases/tag/v0.23.6) couvre un lot très large ; cette release seule ne suffit pas à qualifier OAuth/discovery dans notre passerelle. Conserver le MCP existant ; préparer un test d'intégration isolé avec faux issuer et révocation, avant tout changement sur LIVA.

## AgentPerf : correction du périmètre

Le [README officiel](https://github.com/ArtificialAnalysis/aa-agentperf-local) décrit un **rejeu mesurant vitesse et latence, sans évaluation de qualité**. Il ne prouve donc pas la capacité d'Eidolon à achever une mission. Le replay synthétique `aa-mini-v1` est un test de fonctionnement, non comparable au benchmark complet. Les modes d'exécution de commandes et de publication restent désactivés. Le résultat de son essai local est suivi avec la campagne Volta dans le dépôt Eidolon.

## Reproduction et suite

Tests ajoutés : `eidolon-core/tests/test_veille_identity_20261207.py`. Commandes et compteurs dans `2026-12-07-core-proof.json`. Les fichiers temporaires et identifiants de test sont créés par pytest.

Les études ont maintenant une base testée. Restent l'intégration OAuth/MCP en environnement isolé, le profiling DCGM sur V100 et la qualification d'un éventuel compacteur. Aucune fusion dans main, mise à jour de modèle, modification de droits ou activation de service n'est effectuée par ce lot.
