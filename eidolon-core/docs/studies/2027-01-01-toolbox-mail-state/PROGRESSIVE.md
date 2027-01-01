# Réponse rapide puis approfondissement

Demande toytoy du 1 janvier 2027 : obtenir un état rapide, puis accepter ou refuser
un diagnostic plus long. Le principe peut aussi servir d’autres demandes lorsque
l’approfondissement est utile.

## Comportement livré

- « Quel est l’état ? » / « Eidolon est-il opérationnel ? » appelle `state.quick` :
  CPU, RAM et GPU seulement, délai global de 2 s. Réponse composée par Core avec
  mesures horodatées et périmètre explicite ; pas de garantie globale de santé.
- Core demande « Veux-tu que j’approfondisse le diagnostic système ? ».
- « Non » / « non merci » termine cette proposition sans sonde supplémentaire ni
  appel au LLM. « Oui », « oui merci », « oui stp », « oui vas-y » ou « vas-y »
  appelle `diagnostics.deep`, sous contrôle Darme.
- Le client affiche « J’interroge le système en profondeur… » pendant l’envoi de
  la demande issue de cette proposition, puis affiche le résultat reçu. Il s’agit
  d’un indicateur d’attente, pas d’un journal de progression des sondes.
- Une demande explicite de diagnostic complet ou approfondi lance directement le
  diagnostic, sans imposer un tour de confirmation supplémentaire.

La décision s’appuie sur la réponse Core immédiatement précédente dans la même
conversation, pas sur une simple occurrence de « oui » dans le texte. La
proposition expire après 10 minutes ; une nouvelle conversation, un refus ou un
autre échange ne réutilise pas cette proposition. Le tour précédent est retrouvé
par séquence y compris lors du rejeu d’une requête. Le reçu d’action conserve
l’idempotence : aucun deuxième diagnostic au rejeu du même tour.

La consigne générale de dialogue favorise également une réponse initiale concise
avec approfondissement facultatif pour les explications et synthèses, lorsque
cela apporte une valeur réelle. Une demande déjà complète est traitée directement.
Cette consigne au modèle n’est pas une machine à états universelle : le parcours
outillé oui/non est raccordé au diagnostic système dans ce lot. Un accord pour
approfondir n’élargit pas les permissions d’envoi, suppression ou modification.

## Vérification

117 tests Python réussis et 49 sous-tests ; 46 tests Node réussis. Cas couverts :
absence des sondes réseau/mémoire/inférence dans le mode rapide, refus sans action,
acceptation dans la bonne conversation, absence d’accord implicite après un autre
échange, rejeux sans nouvelle exécution et affichage d’attente côté client.

Qualification isolée : rapide 0,162 s, refus 0,015 s, approfondissement 2,797 s.
Le fichier de résultat de cet essai n’a pas été écrit faute de permission du
répertoire temporaire ; les réponses ont été obtenues et inspectées. Après
déploiement, la vérification API réelle a été sauvegardée avec succès :

| Étape | Durée serveur |
| --- | ---: |
| Premier contrôle rapide, installation du nouveau paquet incluse | 0,481 s |
| Non | 0,020 s |
| Nouveau contrôle rapide | 0,148 s |
| Oui, diagnostic approfondi | 1,299 s |

Les chiffres retranscrits n’ont déclenché aucune alerte de valeur hors source.
Rejeux de « oui » et « non » identiques aux réponses enregistrées. Les durées
excluent le trajet vers Windows. Pas de validation visuelle sur le PC physique.

## Déploiement

Paquet `state-verifier` v1.1.0, nouvelle opération `state.quick` autorisée dans la
garde indépendante. Modules et assets servis par Core mis à jour en préservant
les extensions locales. Pas de nouvel installateur Windows : rouvrir l’application.
La garde de qualification temporaire a été arrêtée.

Sauvegarde du lot : `/srv/eidolon/work/state-dialogue-20270101/rollback`.
`metadata.json` contient les fichiers applicatifs et leurs permissions d’origine ;
`guard`, `manifest` et `extension` sont les anciennes copies externes de la garde
et du catalogue. Arrêter Core et sa garde avant restauration, puis les redémarrer.
Ne pas restaurer l’intégralité du dépôt sur l’installation locale.
