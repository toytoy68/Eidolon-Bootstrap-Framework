# Revue ciblée du code existant — Core / Darme (30 novembre 2026)

**Périmètre : lecture des sources GitHub, sans exécution des services ni tests sur VM.** Base étudiée : `feat/eidolon-core-v0.1` au moment de la consultation, pas de prétention à l'exhaustivité.

## Constat 1 — autorisations d'actions déjà implémentées

Source : `eidolon-core/src/eidolon_core/approvals.py`.

- `action_binding()` lie une proposition à la mission, à l'appel, à la tentative, à l'étape, et à des empreintes de configuration/objectif/plan/contexte/observation.
- `decide()` exige l'empreinte exacte de la proposition, avec transitions `PENDING -> APPROVED/REJECTED` et révocation après approbation.
- `consume()` exige une proposition `APPROVED` et marque `USED` ; le commentaire exige persistance atomique avec `CALL_STARTED`.
- **Limite explicite du module : les libellés `actor` sont des éléments d'audit, pas une authentification.** Ne pas attribuer à ce code un contrôle d'identité à lui seul.

**Conséquence de l'étude OpenHands** : pas de remplacement de cette mécanique. Vérifier plutôt la chaîne d'authentification amont, le lien entre `principal / conversation / capability / resource`, la révocation après reprise et la non-divulgation des secrets.

## Constat 2 — sandbox Bubblewrap déjà présent

Source : `eidolon-core/src/eidolon_core/sandbox_tools.py`.

- Le module ne propose qu'une capacité pure `text.stats` ; aucun appel de commande arbitraire n'est exposé.
- `bwrap --unshare-all`, `--cap-drop ALL`, environnement vidé, système /usr monté en lecture seule et `/tmp` temporaire.
- Interpréteur isolé en `python3 -I -S`; limites CPU, mémoire, taille de fichiers et entrée ; timeout externe.
- **Échec fermé : aucune exécution sans confinement si Bubblewrap échoue.**
- Le résultat est vérifié par recalcul côté Core avant acceptation.

**Conséquence de l'étude Sandbox Runtime** : un changement de runtime n'est pas nécessaire pour `text.stats` actuellement. Tester sur VM jetable uniquement les cas d'usage nouveaux qui justifient un exécuteur plus général ; vérifier surtout la politique des chemins/sockets et l'absence de fuite de données. Le module existant et ses tests constituent une référence solide à préserver.

## Constat 3 — conversations durables séparées des missions

Source : `eidolon-core/src/eidolon_core/conversation_store.py`.

- Conversations conservées dans une base SQLite distincte, liée à l'identité du magasin de missions.
- Réservation préalable à la création de mission ; si une coupure laisse une création incertaine, le code indique une résolution `UNCERTAIN` plutôt qu'une soumission en double.
- Le module déclare explicitement qu'il **n'écrit pas de faits dans Memory Engine**.
- Schéma `eidolon-conversation-store/6`, migrations explicites et gestion d'états historiques.

**Conséquence de l'étude Hermes** : un compactage éventuel doit être une projection dérivée des messages, jamais une migration destructive du stockage conversationnel. Contrôler les versions et la reprise avant toute branche applicative.

## Constat 4 — audit Darme sans enregistrement des arguments bruts

Source : `eidolon-core/src/eidolon_core/darme_tool_audit.py`.

L'adaptateur construit un événement à partir d'identifiants validés et d'une empreinte SHA-256 des paramètres, plutôt que d'insérer les paramètres complets dans le message d'alerte. C'est un bon principe de minimisation, **pas** une preuve d'absence de fuite dans toute la chaîne des journaux.

## Décisions proposées

1. **Conserver** les composants existants `approvals.py`, `sandbox_tools.py` et `conversation_store.py` : pas de refonte motivée par les versions GitHub externes.
2. **Étendre la couverture de tests**, pas les privilèges : portée de conversation, refus inter-profils, expiration/révocation, fuite par erreur et reprise après coupure.
3. **Reporter** l'essai d'un runtime de confinement général à une VM jetable, après qualification des besoins fonctionnels et accord explicite.
4. **Réaliser** le compactage comme index/résumé reconstructible avec provenance ; aucun effacement des originaux.

**Limites** : lecture de quatre fichiers et documents de backlog ; aucune analyse de flux bout en bout, aucune preuve d'intégration ni de non-régression. Aucun test exécuté sur Core.
