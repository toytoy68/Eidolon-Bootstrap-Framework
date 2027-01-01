# Eidolon Core — connaissance du projet et recettes persistantes

Demande de toytoy : connaître les capacités de gestion et de travail prévues, puis créer des skills selon ses demandes. Base : b68b972a7c5252ac75e4e27ae7952bb8501889ba.

## Comportement livré

Le contexte fiable contient une fiche versionnée du rôle de la plateforme : Core, mémoire, travaux, supervision, agents, outils, autonomie et interfaces. Les objectifs prévus restent distincts des outils réellement raccordés au profil. Les capacités des assistants externes ne deviennent pas implicitement celles d’Eidolon. Le parcours des salutations reste court.

Trois outils du profil toytoy : `skill.create`, `skill.list`, `skill.read`. Les formulations explicitement raccordées comprennent :

- « crée un skill pour préparer un diagnostic du serveur » ;
- « liste tes skills » ;
- « lis le skill IDENTIFIANT » ;
- « utilise le skill IDENTIFIANT pour ma demande » (lecture de référence uniquement).

La génération utilise Ollama local, sans thinking, avec schéma JSON borné. Chaque recette produit un SKILL.md et un manifest.json privés, écrits par répertoire temporaire puis renommage. Le manifeste conserve les dépendances, les outils manquants, l’empreinte du contenu et le statut DRAFT_UNTESTED. Le rejeu d’un même tour réutilise le reçu et ne regénère pas le fichier. Les identifiants, profils, permissions des fichiers et chemins sont contrôlés ; les liens symboliques sont refusés.

Ce lot ne fournit pas d’exécuteur automatique de recettes, d’installation de scripts, de mise à jour des skills existants ou de découverte automatique par similarité. La liste montre au plus 20 recettes (tri par identifiant), avec le total ; quota 128 entrées. Les échecs de génération restent des échecs d’action, sans fausse confirmation. La boîte à outils reste une donnée locale à sauvegarder avec l’état des services.

## Configuration et installation vérifiées

Variable opérateur : EIDOLON_SKILL_MODEL_CONFIG=/home/toytoy/eidolon-beta/dialogue-gpu.json, via /etc/systemd/system/eidolon-core-api.service.d/85-skills.conf.

Répertoire réel : /home/toytoy/eidolon-beta/profile-services/toolbox/skills/toytoy/.

Six modules déployés sur Core après qualification d’une copie isolée de la version de production. Les extensions locales Web, web.research, system.status et service.status ont été conservées par modifications ciblées. Redémarrage de eidolon-core-api réussi. Aucun changement de modèle, de keep_alive=-1, du préchargement ni de client Windows.

Sauvegarde : /srv/eidolon/work/project-awareness-20270101/rollback/. Le manifest.json décrit les modules existants, modes, propriétaires et empreintes. Pour revenir en arrière : arrêter Core, restaurer les quatre modules existants avec leurs propriétaires/modes, retirer les deux nouveaux modules, retirer 85-skills.conf, daemon-reload puis redémarrer Core. Conserver les recettes et reçus persistants. Aucun retour arrière effectué.

## Vérifications

116 tests et 18 sous-tests réussis ; 2 tests ignorés par leur condition existante. Couverture : isolation des profils, contenus invalides, refus des chemins et liens symboliques, intégrité, création/relecture/liste, rejeu, absence de rappel mémoire inutile, schéma du générateur et maintien de résidence, contexte du projet et parcours social.

Qualification isolée avec le véritable Gemma4:26b : création, relecture et liste réussies. Après correction du prompt, il n’offre plus de lancer une recette sans exécuteur. Une question de projet distingue les objectifs et les raccordements actuels. La formulation du modèle reste probabiliste : un « vos équipements » a été observé malgré le tutoiement demandé.

API de production après déploiement :

| Demande | Résultat | Durée serveur |
| --- | --- | --- |
| Création diagnostic serveur | HTTP 200, fichier constaté (1181 octets), DRAFT_UNTESTED, aucune dépendance manquante déclarée | 10,415 s |
| Liste dans la même conversation | HTTP 200, identifiant exact retrouvé | 11,831 s |
| Salut | HTTP 200 | 3,740 s |

Premier fichier : diagnostic-serveur-inventaire-7f6697c347ac/SKILL.md. La procédure n’a pas été exécutée ni validée métier. Création et liste ont été vérifiées en production ; relecture vérifiée dans la copie isolée. La tentative supplémentaire de relecture en production a été bloquée par l’expiration de l’authentification du connecteur, avant résultat : elle n’est pas déclarée réussie. Les preuves précédentes restent dans /srv/eidolon/work/project-awareness-20270101/.

La génération puis la confirmation utilisent deux appels modèle. Les durées de liste dépendent du contexte et restent à optimiser ; ce lot ne promet pas une latence uniforme de 3 secondes.
