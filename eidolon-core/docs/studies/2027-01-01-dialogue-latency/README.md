# Latence des salutations — 1 janvier 2027

Signalement utilisateur : 10–14 secondes pour « salut ! » ou « bonjour », cinq sources mémoire hors sujet et suffixes parasites dans la réponse. Le précédent test d'inventaire à 4,6 s n'était pas représentatif de ce parcours avec personnalité et rappel mémoire.

## Diagnostic mesuré

Le modèle reste Gemma 4 26B, contexte 16 384 ; `think: false` est explicitement envoyé à Ollama. Le suffixe anglais observé ne prouve pas une activation du thinking.

Avec la personnalité réelle `0.3-brouillon`, une salutation sans historique prenait **8,405 s** lors de notre reproduction : rappel 2,078 s ; prétraitement du prompt 5,513 s pour 5 692 tokens ; génération 0,702 s. La sortie parasite n'a pas été reproduite dans ce premier essai. Les 10–14 s sont les observations rapportées depuis le PC, pas une mesure serveur identique.

## Correction

Les salutations et formules de politesse reconnues par une liste stricte sur le message entier ne déclenchent plus de rappel mémoire. Un préfixe « salut » ne suffit jamais : « salut, rappelle-moi ma config », les demandes d'action et les confirmations « oui/ok/go » gardent leur parcours normal. Une observation explicitement attachée conserve le contexte complet.

Pour ce seul parcours social, le prompt conserve la personnalité complète et au plus deux échanges récents, remplace le contrat général et le catalogue d'actions par un contrat de réponse courte, et utilise un schéma JSON limité à `answer`, sans proposition. La réponse est toujours générée par le même modèle, sans phrase prédéfinie. Le budget de sortie est de 128 tokens. Les exclusions d'historique restent déclarées dans la réponse.

Le contexte social mesuré passe à environ **1 022 tokens**. Les données mémoire, droits, outils et conversations existantes ne sont pas modifiés. Les durées de rappel et du modèle sont ajoutées aux diagnostics internes de Dialogue.

Les consignes de présentation excluent commentaires de format et auto-évaluation du texte final. Le suffixe de sérialisation rapporté et les balises de fermeture HTML parasites dans une réponse sociale sont rejetés, sans récupérer silencieusement une réponse partielle. Ce contrôle ciblé n'est pas une garantie générale de qualité du langage ; une sortie rejetée devient indisponible, sans second appel automatique.

L'inventaire précise maintenant que la VRAM occupée couvre tous les processus et que l'affectation des modèles aux GPU n'est pas mesurée. Le dernier essai réel a explicitement conservé cette limite, au lieu d'attribuer sans preuve les modèles à la V100.

## Résultats et limites

| Parcours | Mesure serveur |
| --- | ---: |
| « salut ! », avant, personnalité réelle | 8,405 s |
| Salutations isolées, candidat corrigé | 1,836–3,102 s |
| « bonjour », API de production après déploiement | 3,292 s |
| « salut ! », même conversation de production, un échange d'historique | 2,155 s |
| Question sur les notes, rappel et contexte complet conservés | 11,077 s |

Les deux appels HTTP de production ont utilisé le point d'accès et la clé appairée de l'application, avec la personnalité réelle : HTTP 200, aucune source mémoire, aucune alerte ni suffixe parasite. Ils ont créé une conversation de diagnostic distincte. Le trajet réseau et le rendu sur le PC ne sont pas inclus ; un chargement à froid ou des travaux GPU concurrents peuvent ajouter du temps.

Les questions substantielles ne bénéficient pas toutes de cette réduction. Un inventaire avec la personnalité réelle a pris 6,5–9,9 s dans les essais de ce lot ; la recherche dans les notes reste à environ 11 s dans l'exemple ci-dessus. Aucun streaming n'est ajouté : le client reçoit encore la réponse complète après validation.

Tests : suite ciblée **111 réussis, 2 ignorés, 34 sous-tests réussis**, puis ajout du cas `</h3>` et nouvelle exécution des **20 tests du parcours social**, tous réussis. Les anciennes vérifications de mémoire/citations qui utilisaient « Bonjour » comme texte générique utilisent désormais une vraie question sur les notes ; elles gardent leurs assertions de sécurité et de provenance. Un avertissement pytest anyio de dépréciation, sans échec.

## Déploiement et sources

Déployé le **1 janvier 2027 à 16:53:03 Europe/Paris** : seuls `dialogue.py` et `system_inventory.py` remplacés après vérification des empreintes. Extensions Web et routage API préservés. Modèle et personnalité inchangés. Empreinte de prompt affichée après déploiement : `ffbb778ce990bbb6`.

Sauvegarde : `/srv/eidolon/work/dialogue-20270101/rollback/`. Preuves privées : `baseline.json`, `candidate.json`, `qualification.json`, `live-http.json`, `inventory-final.json`, `deployment.json` dans le répertoire parent. Aucun jeton ou contenu mémoire privé publié.

Retour arrière : arrêter `eidolon-core-api`, restaurer les deux modules avec les propriétaires et modes de `rollback/metadata.json`, puis redémarrer. Cela conserve le lot inventaire/modèle précédent. Branche de revue : `codex/dialogue-latency-20270101`, base `cbd5eb22a359ad37ab8bc74e550fa25a360aee42`, empilée sur le lot inventaire.
