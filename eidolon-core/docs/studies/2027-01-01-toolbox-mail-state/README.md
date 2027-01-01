# Boîte à outils, messageries et vérification d’état

Eidolon Core Technologies — qualification et déploiement du 1 janvier 2027.

## Résultat

Les demandes reconnues par Core peuvent découvrir et installer des extensions
depuis un catalogue qualifié, puis appeler leurs outils. Deux paquets sont livrés :
`mail-imap` v1.0.1 et `state-verifier` v1.0.0. Les recettes restent des documents ;
`skill.run` sélectionne un workflow enregistré compatible avec leurs dépendances,
et ne transforme pas du Markdown en commandes arbitraires.

Le propriétaire peut maintenant saisir ses comptes dans **Réglages → Comptes
email**, en dehors de la conversation. Free utilise IMAP TLS et le mot de passe de
la messagerie ; Gmail un mot de passe d’application Google ; Hotmail OAuth2 avec
une application cliente publique enregistrée chez Microsoft. Aucun compte réel
n’a encore été connecté. TLS et l’accueil IMAP ont répondu pour les trois
fournisseurs, ce qui ne prouve pas l’authentification d’une boîte.

## Connexion des comptes

1. Rouvrir l’application Windows pour charger les nouveaux fichiers servis par
   Core, puis ouvrir une conversation appairée et les réglages.
2. Saisir l’adresse et le secret dans le formulaire dédié, jamais dans le chat.
   L’enregistrement ne prétend pas avoir testé la connexion.
3. Afficher les comptes, sélectionner le compte, puis vérifier la connexion et
   lister ses dossiers. Créer le dossier factures chez le fournisseur si nécessaire.
   Recopier les noms IMAP exacts (ASCII ou représentation IMAP UTF-7 dans cette
   version), car les noms et délimiteurs varient selon le compte.
4. Commencer par « relève mes mails ». Les déplacements sont désactivés par défaut.
   Après vérification des dossiers, autoriser les déplacements par compte et
   demander « trie mes mails » pour les appliquer.

Gmail exige la validation en deux étapes pour les mots de passe d’application,
et certains comptes ne proposent pas cette option. Le connecteur Gmail OAuth
n’est pas inclus dans ce lot.

Pour Hotmail, enregistrer une application acceptant les comptes Microsoft
personnels, activer les flux clients publics et autoriser la permission déléguée
`https://outlook.office.com/IMAP.AccessAsUser.All` avec `offline_access`.
Saisir son **Application (client) ID** dans les réglages, ouvrir le lien Microsoft,
autoriser avec le code affiché puis vérifier l’autorisation. Aucun secret client
n’est nécessaire pour ce flux appareil. Activer aussi IMAP dans Outlook.com.
Le jeton de renouvellement évite une connexion interactive à chaque relevé ;
une révocation ou une politique Microsoft peut imposer une reconnexion.

Sources officielles consultées le 1 janvier 2027 :

- [Paramètres Outlook.com et exigence OAuth2](https://support.microsoft.com/en-us/outlook/pop-imap-and-smtp-settings-for-outlook-com)
- [Authentification IMAP OAuth Microsoft](https://learn.microsoft.com/en-us/exchange/client-developer/legacy-protocols/how-to-authenticate-an-imap-pop-smtp-application-by-using-oauth)
- [Flux appareil Microsoft](https://learn.microsoft.com/en-us/entra/identity-platform/v2-oauth2-device-code)
- [Mots de passe d’application Google](https://support.google.com/accounts/answer/185833)
- [Paramétrage Free](https://assistance.free.fr/articles/609)

## Périmètre mail et permissions

Le premier workflow examine **les trois derniers messages non lus par compte**,
sur huit comptes maximum. Il ne couvre pas encore une boîte entière, une relève
planifiée ou un suivi durable des messages déjà examinés. Les pièces jointes ne
sont pas analysées ; les extraits incomplets ou sans texte brut restent incertains.
La classification tourne sur Ollama local. Les catégories sont facture/paiement,
réponse attendue, publicité/spam, information et incertain.

La lecture utilise `BODY.PEEK` et ne marque pas les messages comme lus. Un
déplacement exige l’option du compte, un dossier autorisé, un UIDVALIDITY inchangé
et la capacité IMAP MOVE. La réponse distingue l’accusé serveur de la vérification
de disparition dans INBOX ; la présence dans le dossier destination n’est pas
encore vérifiée. Aucune suppression définitive, commande EXPUNGE ni fonction
d’envoi de réponse n’est exposée. Un classement automatique reste faillible,
même si le modèle annonce une confiance élevée.

Les secrets sont dans `private-mail/toytoy/accounts.json`, fichier 0600 sous
répertoire 0700, hors reçus, historique et contexte du modèle. Il s’agit d’une
protection par permissions du système, pas d’un coffre chiffré. Le formulaire
efface les champs sensibles ; les API refusent les autres profils. Le connecteur
IMAP utilise des hôtes fixes et la validation TLS habituelle.

## Catalogue et autorité

Chaque manifeste décrit un identifiant, une version, les outils fournis, un
workflow facultatif et le SHA-256 du module Python. L’installation copie le
module vérifié, lance son autotest **sans réseau dans bubblewrap**, puis l’active
atomiquement. Les outils inconnus restent manquants. Ajouter un paquet qualifié
au catalogue ne nécessite pas de changer le routeur de Core.

Ce mécanisme ne recherche ni n’installe du code arbitraire sur Internet. Le
catalogue doit être administré et qualifié par l’opérateur. À l’exécution, les
modules sont du code de confiance chargé dans Core ; la sandbox d’installation
ne constitue pas une isolation du runtime des extensions.

## State Verifier

Les demandes courantes déclenchent `network.check`, `gpu.status`, `state.verify`
ou `diagnostics.deep`. Les commandes et destinations sont fixes. Les contrôles
sont parallèles, avec une enveloppe de 7 s pour le bilan et 12 s pour le diagnostic
approfondi ; les dépassements et résultats absents restent indisponibles.

Le bilan observe l’hôte Core, les GPU, la charge et la RAM, des sondes thermiques
explicitement non étalonnées, l’API Ollama, le Memory Engine configuré, les
services locaux, l’espace disponible et DNS/HTTPS vers deux destinations fixes.
Les valeurs thermiques manifestement incohérentes sont écartées. SMART, erreurs
physiques des disques et toutes les machines du réseau ne sont pas contrôlés.
Le diagnostic approfondi ajoute une petite génération locale et ses durées ;
ce n’est pas un benchmark complet du dialogue ou du réseau vers Windows.

Chaque contrôle possède un horodatage. Les preuves sont valables 30 s dans le
contexte de réponse. Aucun cache intertour n’est ajouté ; le rejeu idempotent
d’un même tour conserve son reçu. Le rendu factuel est composé directement par
Core (`core/state-verifier-report/1`) et ne passe pas par une reformulation LLM.
Cela évite les confirmations globales et erreurs de chiffres observées lors des
essais Gemma. Les formulations non reconnues par le routeur ne bénéficient pas
automatiquement de cette garantie ; ce lot n’établit pas une garantie universelle
sur chaque phrase libre du modèle.

Une garde compagnon indépendante tourne sous l’utilisateur `eidolon-darme`,
liée au service Darme. Socket Unix, identité des deux pairs, opérations limitées,
nonce, expiration de décision et quota 60/minute encadrent l’admission des
diagnostics. Core ne mesure rien si la garde refuse ou ne répond pas. Cette
politique concerne ces quatre diagnostics, pas tous les outils de Core.

La VRAM allouée est distinguée du calcul observé. L’absence de réponse n’est
jamais traduite en preuve d’arrêt électrique. Le contrôle post-arrêt NAS avec
mesure Shelly reste à raccorder ; aucune action NAS n’a été exécutée dans ce lot.

## Validation et production

Suite ciblée avant les deux derniers cas mail : 181 tests réussis, 2 ignorés,
34 sous-tests ; 47 tests Node réussis pour conversation et formulaire mail.
Les tests navigateur Chromium ne sont pas disponibles dans cet environnement.
La correction finale mail vérifie aussi la séparation accusé/résultat et le
relevé des noms de dossiers ; sa suite comporte 14 tests.

Déploiement réversible à 22:22 Europe/Paris. Le chemin historique de production
contient un lien symbolique refusé par le lecteur sécurisé du catalogue : les
premiers appels ont échoué sans exécuter les diagnostics. Le catalogue actif est
donc installé dans `/opt/eidolon-toolbox/catalog`, appartenant à root, sans lien.
Les essais suivants utilisent l’API appairée réelle, avec les extensions locales
préexistantes conservées :

| Demande | Durée serveur | Résultat |
| --- | ---: | --- |
| Internet | 0,227 s | DNS et HTTPS vérifiés sur deux cibles |
| GPU libres | 0,079 s | Utilisation, VRAM, puissance, températures, processus |
| Eidolon opérationnel | 2,292 s | Bilan mesuré, aucune alerte de chiffre sans source |
| Préparer le skill mail | 4,618 s | Installation automatique, comptes absents explicités |
| Utiliser le skill mail | 3,573 s | ACCOUNTS_REQUIRED, aucun mail consulté |

Le bilan a observé une V100 32 GiB et une RTX 3050 Ti, pas deux V100. Ces valeurs
sont un relevé daté, jamais une description permanente de la plateforme. La garde
a accepté le processus Core et refusé une requête provenant de l’UID root non
autorisé par cette politique. Les nouveaux assets sont effectivement servis.

Services : `eidolon-core-api` et `eidolon-verifier-guard`. Code de la garde :
`/opt/eidolon-verifier-guard/guard.py`, propriété root. Activation dans
`90-toolbox.conf` : `EIDOLON_TOOLBOX_AUTO_INSTALL=1`, catalogue ci-dessus et
`EIDOLON_VERIFIER_GUARD_SOCKET=/run/eidolon-verifier-guard/guard.sock`.
Le service de qualification temporaire a été arrêté.

Sauvegarde : `/srv/eidolon/work/toolbox-mail-20270101/rollback`, avec fichiers et
métadonnées d’origine. Pour revenir en arrière : arrêter Core, restaurer les
fichiers présents dans metadata.json, retirer uniquement les nouveaux fichiers
de ce lot, désactiver la garde, retirer son unité et `90-toolbox.conf`, recharger
systemd puis démarrer Core. Conserver les données de comptes et de skills jusqu’à
une décision explicite de l’utilisateur. Ne pas écraser toute l’installation
avec le dépôt : elle contient des extensions locales absentes de Git.
