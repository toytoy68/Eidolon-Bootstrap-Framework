# Latence après inactivité — 1 janvier 2027

## Diagnostic observé

Toytoy rapporte 11 s pour « salut » après la mise à jour Windows. Le tour réel enregistré à 20:12:13.762 UTC a reçu sa réponse à 20:12:27.410 UTC : **13,647 s dans Core**. Le journal Ollama indique **13,619 s pour `/api/chat`**, dont un démarrage du runner en **10,05 s** ; évaluation du prompt 1,744 s puis génération 0,377 s. Le thinking est explicitement désactivé et le contexte confirme qu'aucune recherche mémoire n'a été effectuée.

Les deux essais de diagnostic suivants ont pris 0,932 s et 1,446 s : ils utilisaient déjà le modèle chargé, donc ne reproduisaient pas le démarrage à froid vécu par l'utilisateur. La fenêtre et le réseau ne sont pas la cause du délai de ce tour retrouvé. Le parcours dialogue envoyait `keep_alive: "30m"`, puis la conversation avait été inactive plusieurs heures.

## Correction

- Champ opérateur Ollama `keep_alive`, entier entre -1 et 86400 secondes (ou absent). `-1` demande le maintien sans expiration d'inactivité ; 0 demande le déchargement. Chaînes, booléens et valeurs hors domaine sont refusés.
- Champ inclus dans le manifeste et transmis par le dialogue et le planificateur. En son absence, leurs comportements précédents sont conservés (30 min pour le dialogue ; défaut Ollama pour le planificateur).
- Configuration privée du dialogue Gemma 4 26B : `keep_alive: -1`, même modèle, contexte 16384, `think: false`.
- Nouveau module opérateur `eidolon_core.model_warmup` : requête locale avec messages vides, options identiques et maintien explicite, délai plafonné à 60 s. Aucun message utilisateur, corpus, conversation ou réponse fictive. Échec explicite sans faux succès.
- Core demande le démarrage préalable d'Ollama et exécute ce préchargement en `ExecStartPost`. L'échec du préchargement est journalisé sans empêcher le service conversation de démarrer. Aucune modification globale du maintien des autres modèles.

Le modèle conserve environ 18,14 Go décimaux de VRAM selon `/api/ps`, soit environ 16,90 Gio, entre les échanges. Un arrêt d'Ollama, une éviction due à une autre charge ou une demande explicite de déchargement peuvent encore imposer un rechargement. Le préchargement a été vérifié au redémarrage du service, pas par redémarrage complet de la machine.

Référence de la sémantique API : [FAQ officielle Ollama](https://docs.ollama.com/faq), section maintien des modèles en mémoire, consultée le 1 janvier 2027.

## Validation

Suite ciblée locale : **96 tests réussis, 21 sous-tests**, couvrant configuration, adaptateur Ollama, dialogue, salutations et préchargement. Un avertissement de dépréciation du plugin pytest anyio, sans échec.

Déployé le **1 janvier 2027 à 21:17:39 Europe/Paris** avec sauvegarde des octets, propriétaires et modes. Seules les modifications ciblées ont été appliquées aux trois modules existants ; les extensions Web locales sont conservées. Nouveau module de préchargement, configuration privée et complément systemd ajoutés.

Le journal du service confirme `WARMUP_COMPLETED`, `keep_alive: -1`, `conversation_created: false`. Deux appels appairés réels après redémarrage : « salut » **3,436 s**, puis « bonjour » **2,119 s** ; HTTP 200, aucune source mémoire et contexte complet pour ces salutations. `/api/ps` après ces appels indique une expiration en 2319, représentation par Ollama du maintien demandé, au lieu de maintenant +30 min.

Ce contrôle ne constitue pas un essai d'inactivité de 30 minutes ni une mesure de rendu sur le PC. Les questions nécessitant mémoire ou outils restent des parcours distincts ; aucune promesse globale de deux secondes.

Preuves privées et retour arrière : `/srv/eidolon/work/latency-e2e-20270101/`, `deployment.json`, `after.json`, `rollback/metadata.json`. Arrêter Core ; restaurer les fichiers existants depuis les sauvegardes avec modes/propriétaires, retirer les nouveaux fichiers et le complément systemd listés comme absents avant déploiement ; recharger systemd puis relancer Core. Les dialogues et le corpus ne sont pas modifiés par le retour arrière.

Aucune nouvelle installation Windows n'est nécessaire pour cette correction.
