# Capacités du profil et recherche Web — 1 janvier 2027

## Problème reproduit

Eidolon affirmait ne pas disposer du Web alors que le profil `toytoy` avait déjà `web_enabled: true`, un moteur SearXNG configuré et le routage explicite actif. Le modèle recevait le catalogue de missions, mais pas les services de son profil. Il recherchait aussi ses propres capacités dans d'anciennes notes.

Une recherche réelle avant correction a produit une observation Web mais une réponse `OUT_OF_SCOPE` : « cette capacité n'est pas incluse dans mes fonctions autorisées ». Temps mesuré : 12,712 s, avec cinq notes mémoire et une observation. Le moteur de recherche n'était donc pas le blocage de ce cas.

## Changement

`BetaRuntime.dialogue_context(client)` dérive une description limitée des permissions depuis le profil authentifié : recherche Web et lecture HTTPS, routage explicite, inventaire système, lecture mémoire/documents/fichiers autorisés et absence de shell arbitraire. Aucun chemin, jeton ou profil tiers n'est envoyé au modèle. Ce contexte provient de Core, dans `TRUSTED CAPABILITIES.current_profile`, et n'est accepté ni dans une requête HTTP du client ni depuis les notes rappelées.

Le contrat distingue permission configurée et disponibilité réelle du service. Une réponse Web déjà obtenue doit être traitée comme le résultat d'une action de lecture accomplie par Core ; elle n'est pas une nouvelle proposition de mission. Les résultats de recherche restent des extraits candidats, et non des pages nécessairement lues ou des instructions fiables.

Les questions sur les capacités actuelles, ainsi que l'exploitation d'un résultat Web frais, évitent le rappel mémoire inutile. Les demandes historiques ou comparatives le conservent. Les modèles anciens sans prise en charge du contexte optionnel restent compatibles. Le contexte est fourni à chaque appel du modèle compatible et son empreinte figure dans les diagnostics internes.

Le tutoiement est le style par défaut du profil opérateur `toytoy`, transmis par ce même contexte, y compris dans le prompt court de salutation. La personnalité globale et les autres profils restent inchangés.

La branche publie aussi le raccordement portable `web.search` : demande explicite « cherche sur internet … », requête extraite du message utilisateur seul, permissions et quotas existants, reçu idempotent. Aucun modèle ne choisit une requête à transmettre sur Internet. Le routeur étendu déjà présent en production, dont `web.research` et les diagnostics locaux, a été conservé sans remplacement.

## Validation

Suite ciblée : **118 tests réussis, 2 ignorés, 34 sous-tests réussis**. Après retrait d'un import redondant, les 16 tests du nouveau lot passent encore. Avertissement de dépréciation pytest anyio sans échec.

Le test HTTP a aussi révélé une fausse alerte numérique sur l'heure : une date d'observation ISO, rendue fidèlement en français, n'était pas reconnue. Le contrôle retire désormais uniquement une représentation complète exacte de cette date avant comparaison ; il ne valide pas ses chiffres utilisés ailleurs. Vérification complémentaire : **58 tests et 18 sous-tests réussis**, incluant heure exacte, heure modifiée et chiffre sans rapport.

Couverture : séparation des profils, absence de secrets dans le contexte, Web désactivé, prise en compte du drapeau de routage, rejet d'une injection de capacités par le client, refus de requêtes privées usuelles, absence de rappel pour les capacités actuelles et résultats Web frais, maintien du rappel historique, un seul appel au moteur en cas de rejeu.

Essais avec Gemma 4 26B et la personnalité réelle dans un état isolé : capacité Web reconnue (5,183 s), salutation en tutoiement (3,537 s), présentation des capacités (6,501 s), recherche Python avec liens retournés (3,811 s). Ce sont des mesures serveur, pas des garanties de latence depuis le PC.

## Déploiement

Déployé le **1 janvier 2027 à 17:03:20 Europe/Paris** : ajout de `dialogue_context.py`, modifications ciblées de `dialogue.py` et `beta_runtime.py`. Empreintes contrôlées avant intervention. Le routeur Web, le contrôleur d'API et le contrôle de citations installés restent inchangés. Modèle Gemma 4 26B et `think: false` conservés.

Après déploiement, l'API de production appairée a été testée dans la conversation de diagnostic contenant le refus antérieur. La réponse reconnaît désormais le Web (3,305 s) et la salutation utilise le tutoiement (3,739 s), sans rappel mémoire. Empreinte de prompt : `9587afc9d78cd4bc`.

La recherche dans cette conversation a retourné des liens (7,590 s). Après correction du contrôle d'heure à 17:06:12 Europe/Paris, un dernier appel HTTP de recherche Python a réussi en **4,510 s**, avec une observation Web fraîche, sans rappel mémoire et sans alerte (`core_note: null`). La dernière mesure utilise une nouvelle conversation de diagnostic ; elle ne constitue pas un gain mesuré à historique constant. Les extraits de recherche n'ont pas fait l'objet d'une vérification sémantique indépendante.

Preuves privées serveur : `/srv/eidolon/work/capabilities-20270101/` (`web-before.json`, `candidate.json`, `live-http.json`, `live-web-final.json`, `deployment.json`). Sauvegarde : sous-dossier `rollback/`. Retour arrière : arrêter `eidolon-core-api`, restaurer les deux modules avec les propriétaires/modes sauvegardés, retirer `dialogue_context.py`, puis redémarrer. Les permissions Web préexistantes restent inchangées.

Branche de revue : `codex/capabilities-web-20270101`, base `4bd3c9c1be83c5ad069b6edf3f2dfc0e2d3ac9db`, empilée sur le lot latence. L'accès Web ne donne ni navigateur interactif, ni accès à des comptes connectés, ni exécution de commandes arbitraires.
