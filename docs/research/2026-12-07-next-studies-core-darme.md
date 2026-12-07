# Veille semaine 50 — études Core / Darme (7 décembre 2026)

**Statut : étude et préparation documentaire. Aucun changement de code applicatif, privilège, configuration système ou déploiement.** Conserver les mécanismes Core déjà en place (approvals, conversation_store, sandbox_tools, darme_tool_audit) comme baseline.

| Priorité | Sujet | Étude sans machine de production | Validation future et décision |
|---|---|---|---|
| P1 | NVIDIA/dcgm-exporter 4.10.0 | Comparer noms des métriques PCIe/NVLink; concevoir compatibilité de dashboards | Sur banc GPU isolé, sonder disponibilité réelle des champs sur V100 et mesurer surcoût CPU/RAM. Aucune présomption de support de tous les profils SM70 |
| P1 | Hermes Agent v0.23.6 / évolution MCP | Examiner uniquement discovery/refresh, OAuth et révocation, évaluer risques de dépendances | Tests d'authentification LIVA et refus entre profils, sans remplacer serveur MCP existant |
| P1 | agent-sandbox 0.8.9 | Étudier séparation sandbox-ID et jeton aléatoire; audit des échanges des identifiants | Vérifier les outils Darme et Core, identifiant seul toujours insuffisant pour accéder aux ressources |
| P2 | OpenHands SDK v1.66.0 | Étudier compactage avec actions non confirmées, pauses pendant run(), réglages illisibles fail-closed | Tests sur snapshots isolés : refus de contourner approbations et absence d'appel d'outil avant approbation |
| P2 | Hermes compactage | Résumés dérivés non destructifs, provenance et permissions immuables | Tests de reprise après coupure et refus d'extension de capacités par résumé |
| P2 | AA-AgentPerf-Local | Protocoles d'agents synthétiques, métriques bout en bout, politique réseau fermée | Planification après clôture du cycle GPU Qwen4 ; ne pas démarrer en concurrence |

## Exigences de sécurité

- Les outils de Darme et Core ne deviennent pas exécutables par possession d'une ressource ou d'un UUID ; l'identité authentifiée et la permission doivent être validées à l'exécution.
- Déploiement interdit sur NAS/LIVA/production. Contrôler dans VM jetable uniquement, et après autorisation.
- Aucune mise à jour de modèle, CUDA, pilote ou runtime sur X399 pendant le cycle Qwen4.
- Poursuivre la protection anti-exfiltration : journaliser empreintes plutôt que secrets; vérifier canaux d'erreur, traces et métriques.
- Sur DCGM 4.10.0, les métriques renommées sont `DCGM_FI_PROF_PCIE_TX_BYTES_PER_SECOND`, `DCGM_FI_PROF_PCIE_RX_BYTES_PER_SECOND`, `DCGM_FI_PROF_NVLINK_TX_BYTES_PER_SECOND`, `DCGM_FI_PROF_NVLINK_RX_BYTES_PER_SECOND`. PCIe par défaut, NVLink optionnel; vérifier collectors, dashboards, règles avant activation.

## Critères d'acceptation

1. Reproductibilité sur snapshot sans fuite de secrets ni accès à la production.
2. Tests négatifs obligatoires : jeton manquant, jeton erroné, autre profil, autre conversation, jeton révoqué, reprise après interruption, ressource accessible par ID seul.
3. Pas de nouveau service permanent si le bénéfice est reproductible avec l'existant.
4. Documenter versions, licences, charge de maintenance et rollback avant toute décision d'intégration.

Sources :
- https://github.com/NVIDIA/dcgm-exporter/releases/tag/4.10.0
- https://github.com/agent-sandbox/agent-sandbox/releases/tag/0.8.9
- https://github.com/OpenHands/software-agent-sdk/releases/tag/v1.66.0
- https://github.com/NousResearch/hermes-agent/releases/tag/v0.23.6
- https://github.com/ArtificialAnalysis/aa-agentperf-local

État : **À ÉTUDIER**, et non testé ni intégré.


## Exécution du lot autorisé le 7 décembre

Voir [les résultats et limites](2026-12-07-executed-core-darme.md) : 161 tests Core ciblés réussis, 5 ignorés ; contrôles MCP sans jeton et jeton invalide à 401 ; comparaison des collecteurs DCGM. Les intégrations non exécutées restent explicitement à qualifier.
