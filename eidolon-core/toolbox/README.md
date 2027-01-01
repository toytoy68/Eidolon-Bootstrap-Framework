# Boîte à outils Eidolon — cadrage du 1 janvier 2027

Demande de toytoy : un dossier où Eidolon retrouve les outils qu'il utilise et conserve ceux qu'il découvre. Premier raccordement actif : `system.inventory`, décrit dans `catalogue/system.inventory.json` et implémenté dans Core. Le reste du catalogue reste un cadrage.

## Architecture retenue pour le prochain lot

Un catalogue persistant dans Core, adossé aux registres existants (`tools.Registry`, services du profil et capacités des cibles). Memory conserve les expériences et résultats, sans devenir un chargeur de code.

- `catalogue/` : fiches générées depuis les outils réellement installés, version, paramètres, hôte, droits et disponibilité observée.
- `decouvertes/` : fiches proposées par l'agent, avec nom, utilité, URL/source, licence connue ou inconnue et date. Une fiche est une donnée ; elle n'installe ni n'exécute rien.
- `essais/` : code candidat, environnement isolé et résultats reproductibles.
- `valides/` : versions qualifiées, référence vers l'adaptateur chargé explicitement par Core, procédure de retour arrière.
- `usages/` : vues des reçus existants (succès, erreur, durée, version), sans dupliquer les secrets ni les journaux canoniques.

Une fiche peut être découverte sans être installée ; installée sans être disponible ; disponible sans être autorisée pour le profil. Le catalogue doit restituer ces états distinctement.

## Parcours à raccorder

`toolbox.search` retrouve un petit ensemble de fiches utiles à une mission. `toolbox.propose` enregistre une découverte sans exécuter son contenu. Les exécutions restent dans le registre Core et ses permissions actuelles, avec reçus existants. L'agent réutilise un outil validé plutôt que réécrire un script à chaque demande.

La fenêtre Windows pourra afficher outils disponibles, découvertes à essayer et derniers résultats. Les contenus trouvés sur Internet restent des données non fiables et ne modifient pas les droits de Core.

## État vérifié

Le projet possède déjà `Registry`, `Policy`, les vérificateurs, des reçus de missions et des services de profil (mémoire, recherche Web, lecture et import de documents). Les propositions du 8 octobre 2026 décrivaient ce même besoin ; elles sont conservées.

Le 1 janvier 2027, `system.inventory` est raccordé au dialogue pour le profil opérateur `toytoy` : lecture fixe de CPU, RAM, GPU et modèles Ollama chargés, reçus datés, sans commande arbitraire. Une question simple sur le matériel actuel utilise cet inventaire sans rappel historique ; une comparaison garde le rappel. Voir [validation et déploiement](../docs/studies/2027-01-01-system-inventory/README.md).

La découverte, l'installation autonome d'outils et l'interface de catalogue restent à réaliser. La fiche JSON décrit une capacité installée ; elle ne charge ni n'exécute du code à elle seule.
