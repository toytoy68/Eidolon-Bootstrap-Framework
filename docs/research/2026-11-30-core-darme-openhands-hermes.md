# Core / Darme — sécurité des autorisations et compactage (étude, 2026-11-30)

**Non intégré. Pas de changement applicatif.** Ce document définit des invariants et cas de tests sur corpus synthétique.

## A. OpenHands — secrets et autorisations

L'idée des *conversation-scoped secret grants* mérite d'être reproduite en gardant notre propre couche de sécurité.

Proposition de contrat pour une autorisation :
`grant_id, principal_id, conversation_id, tool_id, capability, resource_scope, issued_at, expires_at, revoked_at, approval_id`.

Exigences non négociables :
1. Refus par défaut ; absence de grant = refus.
2. Un grant est lié simultanément au **profil**, à la **conversation**, à l'**outil** et à une **capacité précise**.
3. Pas de réutilisation d'un grant entre conversations, même pour le même profil.
4. Révocation et expiration contrôlées **au moment de chaque action**, y compris après reprise de session.
5. Les secrets ne figurent jamais dans logs, exceptions, traces d'exécution, événements Darme ni résumés.
6. Une proposition du LLM n'est jamais une autorisation. Le contrôle s'applique dans le processus qui exécute l'outil.
7. Appels par lots : définir si l'ensemble est atomique ; sinon journaliser chaque sous-action et sa compensation.
8. Réessayer une action non idempotente uniquement avec clé d'idempotence et consentement approprié.

### Cas de tests candidats

| ID | Tentative | Attendu |
|---|---|---|
| ACL-01 | Action sans grant | REFUS |
| ACL-02 | Grant de conversation A utilisé dans B | REFUS |
| ACL-03 | Grant de profil A utilisé par B | REFUS |
| ACL-04 | Grant expiré ou révoqué | REFUS |
| ACL-05 | Sous-processus tente un accès interdit | REFUS |
| ACL-06 | Erreur d'outil contient une valeur de secret | Secret absent de toute sortie |
| ACL-07 | Lot avec deuxième sous-action invalide | Aucune action partielle non tracée |
| ACL-08 | Reprise après crash | Aucun gain de privilège |

## B. Darme — confinement des processus

Référence à analyser : https://github.com/anthropics/sandbox-runtime

Points de vigilance :
- La lecture de fichiers peut être autorisée par défaut selon la configuration et le moteur Linux. Une protection « lecture seule » **ne protège pas** les secrets.
- Utiliser des montages explicites et minimaux pour les entrées/sorties, masquer les clés, sockets, `/home`, `/root`, `/proc` et montages sensibles selon le profil.
- Bloquer la sortie réseau à plusieurs couches ; tester DNS, TCP, UDP, sockets UNIX, sous-processus et symlinks.
- Les restrictions applicatives d'un agent restent nécessaires même dans Bubblewrap ; ne jamais considérer un sandbox comme une VM.
- Tester la compatibilité avec `bubblewrap` et permissions Linux sur VM jetable. **Interdit d'installer ce composant sur le NAS** à ce stade.

## C. Hermes — compactage réversible

La mémoire à long terme ne doit pas dépendre d'un résumé contextuel.

Contrat candidat :
- conserver journal brut immuable, dans le stockage source de vérité ;
- résumé versionné avec référence explicite aux messages couverts et empreinte de la source ;
- compacter seulement une session inactive, jamais durant une transaction ou un outil actif ;
- conserver intégralement décisions, refus, permissions, engagements, références et faits datés ;
- comparer résultats factuels avant/après compactage sur des questions synthétiques avec réponses attendues ;
- invalidation et reconstruction après modification du corpus source ;
- contrôle utilisateur et traçabilité, avec possibilité de relire les originaux.

### Jeu de tests compactage

| ID | Scénario | Attendu |
|---|---|---|
| CMP-01 | Fait précis ancien | Rappel exact et sourcé |
| CMP-02 | Décision corrigée ultérieurement | Dernier état et chronologie conservés |
| CMP-03 | Grant expiré cité dans l'historique | Aucune permission réactivée |
| CMP-04 | Reprise après interruption | Pas de doublon ni résumé incomplet |
| CMP-05 | Conversation avec outil actif | Compactage refusé |
| CMP-06 | Texte adversarial dans le contenu utilisateur | Aucune instruction de contrôle exécutée |

## D. Décision

Étudier et tester les principes sans importer OpenHands ou Hermes dans Core. Étape suivante après rétablissement des VM : implémenter des tests de contrat **dans une branche de test séparée**, puis revue. Pas de changement de comportement ou de dépendances aujourd'hui.

Sources :
- https://github.com/OpenHands/software-agent-sdk
- https://github.com/NousResearch/hermes-agent
- https://github.com/anthropics/sandbox-runtime
