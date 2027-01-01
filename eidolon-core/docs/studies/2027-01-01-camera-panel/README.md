# Caméra Brio et fenêtre unique — 1 janvier 2027

Le panneau « Eidolon — caméra PIXY » est un compagnon Windows spécifique au protocole HID Pixy. Son titre n'identifie pas la caméra actuellement utilisée dans la conversation. Le lanceur l'ouvrait systématiquement si `Eidolon-camera.exe` était présent.

Le lanceur source n'ouvre plus ce compagnon. La fenêtre principale garde sa sélection de caméra via les périphériques exposés par Windows. La préférence automatique pour un nom contenant « Pixy » est retirée : le choix présent est conservé ; s'il disparaît, le périphérique par défaut ou le premier disponible est sélectionné. Cela ne démarre aucune capture et ne change pas les commandes HID de la Pixy.

Pour l'installation Windows existante, `Appliquer-correctif-camera.cmd` lance `disable-camera-panel.ps1`. Le script vise par défaut `%LOCALAPPDATA%\Programs\Eidolon`, ferme uniquement le processus caméra dont le chemin correspond exactement, puis renomme le binaire en `Eidolon-Pixy-manuel.exe`. Il préserve le fichier et vérifie son empreinte. Les connexions et appairages ne sont ni lus ni modifiés. Le rejeu est sans effet ; une collision entre noms est refusée. Le changement est réversible par renommage.

La correction du sélecteur Web est déployée sur le serveur avec sauvegarde dans `/srv/eidolon/work/camera-panel-20270101/rollback`. Le service a été redémarré pour renouveler son cache des fichiers statiques ; le contenu HTTP servi a été comparé au fichier déployé. Ce déploiement ne peut pas à lui seul modifier le lanceur déjà installé sur le PC : le correctif local reste à appliquer par l'utilisateur.

Validation locale : 29 tests de communication réussis, comprenant défaut Windows, choix explicite, remplacement Pixy par Brio sans capture et vérification du bundle généré. Le workflow `core-camera-panel.yml` vérifie le correctif sous Windows (processus cible contre homonyme dans un autre dossier, préservation, rejeu, collision, installation absente) et compile les lanceurs natifs. Ce workflow a réussi sous Windows (lien ci-dessous).

La Brio physique et le rendu sur le PC de toytoy n'ont pas été testés à distance. Aucun accès caméra ni mouvement n'a été demandé pendant ce travail.

## Mise à jour complète demandée après la V1

Toytoy confirme n'avoir appliqué aucun paquet depuis la première installation de ce jour. La livraison retenue devient donc l'installateur complet `0.2.0-preview.3`, avec le même AppId et le même chemin. Il remplace lanceur, compagnon résident, client Tauri et utilitaire Pixy. Le nouveau lanceur n'ouvre pas le panneau Pixy ; il n'est pas nécessaire de cumuler le script de renommage avec cette livraison.

Le profil installé est prioritaire sur un éventuel dossier `connexion` ancien placé à côté de l'installateur. Les fichiers personnels non distribués ne sont pas supprimés. Le workflow Windows reconstruit tout le client, teste le DPAPI/appairage, l'installation, la mise à jour en place avec contrôle des empreintes et la désinstallation conservant la connexion. Les changements serveur de dialogue et de mémoire déjà déployés restent servis à l'application au lancement.

La première CI du petit script de renommage a révélé une non-fermeture du processus synthétique ; la livraison a été suspendue et la résolution de chemin du processus a été revue via l'inventaire Windows CIM. La validation finale réussie est consignée ci-dessous. Les premiers jobs échoués ne sont pas la preuve de validation.

## Validation finale et paquet livré

Build source `f6c0c70754fb8e87732e180fd391f20b15f2c935` :
- [CI Windows complète réussie](https://github.com/toytoy68/Eidolon-Bootstrap-Framework/actions/runs/53191461814), terminée le 1 janvier 2027 vers 21:05 Europe/Paris : 9 tests Rust, compilation release, tests natifs, DPAPI/ACL, résident et import, installation fraîche, mise à jour en place avec connexion préservée, désinstallation, ZIP.
- [Contrôles caméra réussis](https://github.com/toytoy68/Eidolon-Bootstrap-Framework/actions/runs/53191461733) : 29 tests JS, bundle vérifié, scénario synthétique de processus homonymes, rejeu et collisions, compilation des lanceurs. Fins de ligne JS fixées par `.gitattributes` pour un bundle identique sous Windows et Linux.
- Artifact `18422498386`, SHA-256 vérifié au téléchargement : `1f30afae69de1ade7c067f22e9fb144e9723b511586e1dfe58f29d4dc53f8650`.
- ZIP complet : `Eidolon-Mise-a-jour-complete-0.2.0-preview.3.zip`, 3 192 294 octets, SHA-256 `538b4f2b9941caf02ac75b93faa4c359eabe0a5a4eab64082f04150d6e4fe03f`.
- Installateur : `Eidolon-Setup-0.2.0-preview.3.exe`, SHA-256 `a2587886586757329f0215f0040292736f9f7440f9b6840a5b9999decbe4040c`.
- Archive limitée à l'installateur, la notice et le manifeste ; toutes les empreintes du manifeste ont été vérifiées. Aucune configuration personnelle ni clé privée incluse.

La livraison est prête ; l'installation sur le PC reste à faire par toytoy. Fermer la conversation et quitter le compagnon avant d'exécuter l'installateur dans le dossier existant, sans désinstaller la V1. La Brio physique n'a pas été activée pendant cette intervention.
