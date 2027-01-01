# Eidolon Windows — reprise du 1 janvier 2027

Demande de toytoy : installation propre, vraie fenêtre dans la barre des tâches,
connexion gérée par l'application. Base : 860a33e2ccbc63197424b8b21876d1027c565440.

Le compagnon, le lanceur natif et la fenêtre Tauri existants sont conservés.
Le lanceur possède le transport SSH local et sa reconnexion ; la personne n'ouvre
aucun terminal. Les API serveur restent en boucle locale. Il ne s'agit pas encore
du futur appairage HTTPS par code, ni d'une nouvelle qualification du vocal.

## Changements

- Identité Windows commune `ECT.Eidolon.Desktop` sur la fenêtre et les raccourcis.
- Épingler la fenêtre enregistre la relance du compagnon : celui-ci lance à son
  tour la connexion et le client. Le binaire Tauri seul ne devient pas la cible
  de relance. La fenêtre est rendue visible après définition de ses propriétés.
- Propriétés de relance nettoyées avant fermeture, selon le contrat Windows.
- Installateur par utilisateur, sans droits administrateur, version 0.2.0-preview.2.
- Import facultatif d'un dossier `connexion` adjacent au programme d'installation.
  Le paquet public et Git ne contiennent aucune identité privée. Le paquet personnel
  peut apporter une connexion existante ; la clé est protégée par DPAPI avant que
  la configuration soit enregistrée dans le dossier de l'application.
- Le démarrage Windows reste facultatif et sans capture micro en arrière-plan.

## Installation personnelle

Extraire le paquet complet, garder le dossier `connexion` à côté de l'installateur,
puis lancer `Eidolon-Setup-0.2.0-preview.2.exe`. Ouvrir Eidolon, faire un clic droit
sur son icône dans la barre des tâches et choisir « Épingler à la barre des tâches ».
Windows reste responsable de cette action utilisateur. Ne pas redistribuer le
paquet personnel. La désinstallation conserve l'appairage et les données utilisateur.

La configuration X399 est vérifiée séparément sur l'hôte, jamais déduite d'une
ancienne adresse de VM. Les fichiers personnels sont assemblés hors dépôt et CI.

## Qualification

Tests ajoutés : propriété de relance Windows et nettoyage sur fenêtre synthétique,
chemins avec espaces, refus des entrées d'import invalides, installation fraîche
avec un appairage synthétique, absence de clé en clair dans le dossier installé.
Le [workflow Windows 53153685427](https://github.com/toytoy68/Eidolon-Bootstrap-Framework/actions/runs/53153685427)
a réussi le 1 janvier 2027 sur le commit `4fbf7218d522d321a8de60c8d27eb34eed26eafc` :
9 tests Rust réussis, compilation release avec dépendances verrouillées,
tests du lanceur, du compagnon et de l'import protégé, installation/désinstallation
par utilisateur et installation fraîche avec configuration synthétique réussies.
L'artefact public est `eidolon-windows-candidate` (ID `18406788753`).

La vérification séparée sur le serveur a confirmé l'appairage SSH restreint et
les réponses HTTP 200 de `session_status` et `monitor/status` avec le jeton appairé.
Aucun service de production n'a été modifié. Le paquet personnel utilise la
connexion vérifiée et l'installateur issu de ce workflow.

La recette sur le PC reste nécessaire : épinglage, fermeture/réouverture,
serveur indisponible, reconnexion, tableau de bord et authentification. Ne pas
confondre tests du runner avec observation de la session Windows de toytoy.

Référence : [Microsoft — RelaunchCommand](https://learn.microsoft.com/en-us/windows/win32/properties/props-system-appusermodel-relaunchcommand),
[propriétés de fenêtre](https://learn.microsoft.com/en-us/windows/win32/api/shellapi/nf-shellapi-shgetpropertystoreforwindow).
