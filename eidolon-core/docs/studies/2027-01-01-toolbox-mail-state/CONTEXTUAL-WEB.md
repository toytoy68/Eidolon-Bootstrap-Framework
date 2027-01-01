# Recherche contextuelle : exécution et restitution

Signalement toytoy, 1 janvier 2027 : après une demande d’information sur un livre,
« recherche sur internet » redemande le sujet, puis « recherche par rapport à ma
question précédente » annonce une recherche sans résultat ultérieur.

## Diagnostic établi

Les trois tours réels ont un `turn_sources.action_id` nul et zéro observation.
Le dernier tour avait pourtant reçu les six échanges précédents dans le contexte.
Le sujet était donc connu du modèle, mais le routeur déterministe ne reconnaissait
pas ces formulations. La réponse « Je lance une recherche » était du texte généré,
pas un traitement en arrière-plan. Les sources affichées étaient des notes mémoire.

## Correctif

- Reconnaître les demandes naturelles explicites (« peux-tu chercher des infos
  sur… ») et les commandes Web avec sujet.
- Pour les formulations de reprise, retrouver le sujet dans les huit messages
  utilisateur précédents au maximum, dans la même conversation. Arrêter au premier
  changement de sujet ; ne jamais utiliser un titre proposé par le modèle ou une
  note mémoire comme requête. « Oui » n’est résolu que juste après une proposition
  explicite de recherche Web et avec un sujet utilisateur extractible.
- Conserver les permissions du profil, le filtre des données privées, les quotas
  et l’idempotence. La requête publique extraite seule part vers le fournisseur,
  jamais l’ensemble de la conversation.
- Retourner une réponse déjà enregistrée avant tout nouveau routage, afin qu’une
  mise à jour ne déclenche pas une recherche en rejouant un ancien tour. Le texte
  et le lien de source restent contrôlés lors du rejeu.
- Fournir explicitement au modèle la requête résolue et le statut du reçu. La
  première qualification a montré que, même après exécution réelle, Gemma pouvait
  encore demander le sujet : cette restitution a également été corrigée.
- Détecter les formulations d’annonce Web prises en charge. Sans preuve fraîche,
  les remplacer par une indication explicite qu’aucune recherche n’a été exécutée.
  Avec preuve mais annonce future ou demande de sujet contradictoire, rendre les
  résultats du reçu. Ce contrôle par motifs n’est pas une garantie sémantique
  universelle sur toutes les formulations possibles du modèle.
- Ajouter au texte la requête réellement exécutée et les URL retournées, même si
  le modèle les omet. Limiter l’observation à trois résultats et conserver un JSON
  complet ; le reçu durable garde les résultats complets. La correspondance avec
  le sujet demandé reste explicitement à vérifier.

## Validation

Tests : 140 réussis, 2 ignorés, 49 sous-tests avant les derniers ajustements de
restitution ; puis 64 tests et 18 sous-tests réussis sur recherche/dialogue après
ces ajustements. Cas couverts : formulations naturelles, reprise de sujet,
refus des requêtes privées, changement de conversation ou de sujet, affirmation
sans reçu, refus contradictoire malgré reçu, URL ajoutées par Core, résultats
bornés, rejeux et tours anciens créés avant activation du routeur.

Qualification isolée puis API de production avec le moteur de recherche réel et
Gemma. Trois commandes successives, même sujet, trois reçus `web.search COMMITTED` :

| Demande | Durée serveur en production |
| --- | ---: |
| Demande naturelle d’informations sur le livre | 4,370 s |
| Recherche sur internet | 4,283 s |
| Recherche par rapport à ma question précédente | 5,058 s |

Chaque tour a reçu une observation Web, sans rappel mémoire. Rejeu de chaque tour
identique, sans nouvel appel au fournisseur. Aucune alerte de chiffre hors source.
Le résultat du moteur contient une expression ressemblant au titre demandé ; il
ne constitue pas une confirmation bibliographique. Le texte complet du PDF
retourné n’a pas été téléchargé. La qualification de pertinence des résultats
reste une limite distincte de l’exécution effective de la recherche.

## Installation et retour arrière

Sept modules mis à jour avec sauvegarde. Les extensions de production
`web.research` et le routeur local de diagnostic sont conservés ; la copie du
dépôt n’est pas un remplacement complet de cette installation étendue.

Sauvegarde : `/srv/eidolon/work/contextual-web-20270101/rollback`, permissions et
liste des fichiers dans `metadata.json`. Arrêter Core, restaurer les fichiers
existants, retirer seulement les nouveaux modules du lot, puis redémarrer Core.
Pas de nouvelle installation Windows ni de changement des anciens messages.
Envoyer un nouveau tour pour exécuter la recherche corrigée.
