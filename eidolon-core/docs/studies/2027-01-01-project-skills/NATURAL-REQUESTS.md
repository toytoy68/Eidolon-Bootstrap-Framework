# Correction des demandes naturelles de création

Base : 078d36f45cd33a2d61d35c579b4eba0ef0d311d7. Signalement : « très bien ! j’ai besoin que tu créer un skill pour relever mes mails… ».

## Diagnostic vérifié

Le routeur exigeait une commande commençant directement par un verbe de création, avec éventuellement « Eidolon ». Il ne reconnaissait pas l’introduction conversationnelle et la demande explicite « j’ai besoin que tu… ». Le tour réel enregistré a donc envoyé cinq extraits mémoire et aucune observation d’outil. Un seul skill, celui du diagnostic précédent, était présent. La réponse inachevée figure telle quelle dans le stockage serveur : ce n’est pas une simple coupure de l’affichage Windows. La cause exacte de cette terminaison textuelle n’est pas établie ; aucune augmentation arbitraire du budget modèle n’a été faite.

## Correction

Reconnaissance bornée des demandes directes avec introduction courte, interrogations « peux-tu / pourrais-tu », « j’ai besoin que tu », « je voudrais / souhaite / veux », et variantes usuelles de conjugaison. La demande complète conserve ses accents et toutes ses exigences. Les négations, citations, exemples et questions sur la façon de créer ne déclenchent pas de création. Cela reste une grammaire explicite, pas une compréhension universelle de toutes les formulations.

Le générateur privilégie les opérations réversibles : corbeille plutôt que suppression définitive, conservation des cas incertains, texte des emails traité comme donnée, signalement distinct de l’envoi de réponses. La classification de texte n’exige pas un outil imaginaire. Ces consignes guident la recette ; aucun exécuteur ni connecteur email n’est ajouté dans ce lot.

## Validation

132 tests et 18 sous-tests réussis, 2 ignorés ; la demande complète est exercée via ConversationAPI avec vérification du reçu, du rejeu et de l’absence de rappel mémoire. Cas positifs et négatifs du routeur inclus.

Qualification isolée avec Gemma4:26b, puis déploiement d’un seul module skill_tools.py avec vérification des empreintes, sauvegarde et redémarrage réussi. Les autres extensions de production sont conservées.

Sur l’API de production, la demande exacte crée le skill relevage-et-tri-emails-11448a1e2190 en 11,498 s. Réponse complète, aucune mémoire inutile, une observation d’outil. Le rejeu confirme le même reçu sans fichier supplémentaire. Le SKILL.md est présent, son empreinte correspond au manifeste. Il prévoit plusieurs boîtes, tri spam/publicité vers la corbeille, classement factures/paiements, traitement des cas incertains et liste des messages nécessitant une réponse. Les dépendances email.list, email.read et email.move sont déclarées manquantes ; statut DRAFT_UNTESTED, executed=false.

La relecture réelle a réussi en 4,696 s et récupéré le bon fichier. Limite observée : le modèle a omis un chiffre dans l’identifiant qu’il répétait dans sa formulation, alors que l’appel et l’observation portaient l’identifiant exact. Cette couche de reformulation reste probabiliste ; le manifeste fait foi. Ce lot ne prétend pas résoudre toute erreur de reformulation ni toute phrase inachevée.

Aucune boîte mail consultée, aucun message supprimé, déplacé ou envoyé. Aucun nouvel installateur Windows.

## Retour arrière

Sauvegarde : /srv/eidolon/work/skill-natural-requests-20270101/rollback/skill_tools.py ; empreintes, propriétaire et mode dans manifest.json. Arrêter eidolon-core-api, restaurer le module avec son propriétaire/mode, redémarrer. Les recettes restent conservées. Preuves de qualification et de production dans le répertoire parent. Aucun retour arrière effectué.
