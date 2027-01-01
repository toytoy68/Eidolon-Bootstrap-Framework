# Boîte à outils Eidolon — cadrage du 1 janvier 2027

Demande de toytoy : un dossier où Eidolon retrouve les outils qu'il utilise et conserve ceux qu'il découvre. Ce document prépare le raccordement ; il ne signifie pas que le chat possède déjà de nouveaux outils.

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

Le projet possède déjà `Registry`, `Policy`, les vérificateurs, des reçus de missions et des services de profil (mémoire, recherche Web, lecture et import de documents). Les propositions du 8 octobre 2026 décrivaient ce même besoin ; elles sont conservées. Aucune nouvelle capacité d'exécution ou route d'écriture n'est activée par ce cadrage. Le raccordement au dialogue et l'interface font partie du prochain lot, distinct de l'optimisation mémoire.
