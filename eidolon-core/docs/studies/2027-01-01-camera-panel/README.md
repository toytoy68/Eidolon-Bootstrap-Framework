# Caméra Brio et fenêtre unique — 1 janvier 2027

Le panneau « Eidolon — caméra PIXY » est un compagnon Windows spécifique au protocole HID Pixy. Son titre n'identifie pas la caméra actuellement utilisée dans la conversation. Le lanceur l'ouvrait systématiquement si `Eidolon-camera.exe` était présent.

Le lanceur source n'ouvre plus ce compagnon. La fenêtre principale garde sa sélection de caméra via les périphériques exposés par Windows. La préférence automatique pour un nom contenant « Pixy » est retirée : le choix présent est conservé ; s'il disparaît, le périphérique par défaut ou le premier disponible est sélectionné. Cela ne démarre aucune capture et ne change pas les commandes HID de la Pixy.

Pour l'installation Windows existante, `Appliquer-correctif-camera.cmd` lance `disable-camera-panel.ps1`. Le script vise par défaut `%LOCALAPPDATA%\Programs\Eidolon`, ferme uniquement le processus caméra dont le chemin correspond exactement, puis renomme le binaire en `Eidolon-Pixy-manuel.exe`. Il préserve le fichier et vérifie son empreinte. Les connexions et appairages ne sont ni lus ni modifiés. Le rejeu est sans effet ; une collision entre noms est refusée. Le changement est réversible par renommage.

La correction du sélecteur Web est déployée sur le serveur avec sauvegarde dans `/srv/eidolon/work/camera-panel-20270101/rollback`. Le service a été redémarré pour renouveler son cache des fichiers statiques ; le contenu HTTP servi a été comparé au fichier déployé. Ce déploiement ne peut pas à lui seul modifier le lanceur déjà installé sur le PC : le correctif local reste à appliquer par l'utilisateur.

Validation locale : 29 tests de communication réussis, comprenant défaut Windows, choix explicite, remplacement Pixy par Brio sans capture et vérification du bundle généré. Le workflow `core-camera-panel.yml` vérifie le correctif sous Windows (processus cible contre homonyme dans un autre dossier, préservation, rejeu, collision, installation absente) et compile les lanceurs natifs. Son résultat doit être confirmé avant livraison du correctif.

La Brio physique et le rendu sur le PC de toytoy n'ont pas été testés à distance. Aucun accès caméra ni mouvement n'a été demandé pendant ce travail.
