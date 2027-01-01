# Inventaire actuel et modèle de dialogue — 1 janvier 2027

Demande de toytoy : permettre à Eidolon de vérifier son matériel depuis le dialogue et remplacer Gemma 3 4B par un modèle adapté à la V100 32 Go.

## Comportement livré

`system.inventory` interroge uniquement l'hôte Core : CPU, mémoire utilisable et physique en ligne, GPU NVIDIA, modèles Ollama chargés et noyau. Les opérations sont fixes (`/proc`, `lsmem`, `nvidia-smi`, API Ollama locale), bornées dans le temps, sans shell ni argument fourni par le modèle. Une erreur laisse le champ inconnu et produit un inventaire partiel.

Le profil appairé `toytoy` peut déclencher cet outil automatiquement en demandant par exemple « quelle est ta configuration matérielle actuelle ? ». Le routage déterministe lit le message courant de l'utilisateur. Il ne suit pas les instructions d'une mémoire ou d'une page Web. Une source explicitement attachée reste prioritaire. Les autres profils ne gagnent pas ce droit.

L'exécution suit les propositions et reçus existants de BetaRuntime. Une reprise du même tour réutilise le reçu ; les observations sont liées au client et datées. La fraîcheur maximale est de 60 secondes. Les questions portant uniquement sur le matériel actuel évitent le rappel mémoire lorsqu'un inventaire frais est disponible. Les comparaisons historiques gardent le rappel. La réponse doit distinguer observation actuelle et archives, mémoire physique et utilisable, GPU installés et modèles chargés.

L'inventaire ne prouve ni NVLink, ni débit réseau, ni configuration des autres machines, ni correspondance modèle/GPU. Le catalogue est descriptif : aucune installation autonome de code découvert n'est ajoutée.

## Modèle retenu et mesures

Configuration de production : `gemma4:26b`, quantification Q4_K_M, contexte 16 384 tokens, maximum de réponse 768 tokens, température 0, `think: false`. Budget de prompt 48 000 octets. Les requêtes Ollama du dialogue demandent une rétention de 30 minutes pour limiter les rechargements entre échanges.

Ollama rapporte 16,9 Gio de VRAM pour ce modèle avec ce contexte. Le chargement initial mesuré séparément prenait environ 20 secondes ; il reste donc possible d'attendre davantage après déchargement ou redémarrage. Cette campagne ne constitue pas un benchmark général de qualité.

Six cas directs ont produit des réponses structurées cohérentes : inventaire contre ancienne note, RAM physique/utilisable, V100 16/32 Go, question historique, salutation et GPU indisponible. Qwen3 30B, essayé également, n'a pas été retenu après une réponse de raisonnement en anglais épuisant le budget du test.

## Vérifications

- Suite ciblée finale : **92 tests réussis, 2 ignorés, 34 sous-tests réussis**. Un avertissement de dépréciation du plugin pytest anyio, sans échec.
- Couverture : paramètres fixes, refus par profil, reçus, reprise idempotente, propriété des observations, fraîcheur, routage depuis l'API authentifiée, absence de recours silencieux aux archives en cas d'échec, omission du rappel pour le matériel actuel.
- Test complet isolé avec les vrais services de modèle et d'inventaire : 13,266 s avant suppression du rappel inutile, 5,911 s après corrections, puis **4,593 s avec les fichiers effectivement déployés**. Échantillons uniques avec modèle chargé ; pas une garantie de latence générale.
- Dernier test : HTTP 200, reçu `system.inventory` COMMITTED, observation fraîche, aucun rappel mémoire, aucune alerte de chiffre sans source, reprise sans deuxième appel du modèle. Les conversations de production n'ont pas été modifiées par ces tests.
- Observation : Threadripper 1950X, 16 cœurs/32 threads, 128 Gio physiques en ligne, 125,67 Gio utilisables, RTX 3050 Ti Laptop GPU 8 Gio et Tesla V100-SXM2 32 Gio. Noms GPU tels que remontés par le pilote.

Commande locale :

```sh
python3 -m pytest -q tests/test_system_inventory.py tests/test_beta_runtime_g270.py tests/test_conversation_api.py tests/test_dialogue.py tests/test_observation_freshness.py tests/test_observation_freshness_core.py tests/test_dialogue_evidence_clarification_g292.py
```

## Déploiement réversible

Déployé le **1 janvier 2027 à 16:32:54 Europe/Paris**. Service `eidolon-core-api` actif, page de l'application HTTP 200. Le modèle chargé est `gemma4:26b`, contexte 16 384.

La production était basée sur `afb79a7da1e3cfcc0f8f9d58c3863b7ba2f3ef60` avec des extensions Web locales. Les trois modules modifiés ont été copiés depuis la production puis patchés de façon ciblée, afin de préserver ces extensions. Les empreintes des fichiers ont été vérifiées avant intervention ; `auto_web_router.py` et `web_citation_guard.py` sont inchangés. Cette branche de revue part de `6769ffe28703bcedd41d5471c79bcdeebcbb3f3d` et contient le changement portable.

Sauvegarde serveur : `/srv/eidolon/work/inventory-20270101/rollback-core/` (anciens trois modules, configuration de modèle et métadonnées). Preuves privées : `deployment.json`, `end-to-end-live.json`, `dialogue-qualification.json` dans le répertoire parent. Aucun jeton ni corpus exporté dans le dépôt.

Retour arrière : arrêter `eidolon-core-api`, restaurer les trois modules et `dialogue-gpu.json` avec leurs propriétaires/modes sauvegardés, retirer le nouveau module `system_inventory.py`, puis redémarrer le service. Ne pas remplacer les extensions Web locales. La mise à jour mémoire du lot précédent reste indépendante.
