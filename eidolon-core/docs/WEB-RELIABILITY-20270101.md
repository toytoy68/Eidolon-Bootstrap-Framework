# Relances Web et preuves de lecture — 1 janvier 2027

Base : `43612c44fafd7782b3199f4de1b090e53c3b7a3a` (PR 34).

Le dialogue annonçait une relance sans appel d'outil après « recherche mieux »,
un lien Google et « relance une recherche ». Les reçus de ces tours étaient
absents. Le fournisseur actif combinait DuckDuckGo (CAPTCHA) et Google CSE
(résultats insuffisants pour le cas signalé). Cela ne prouvait aucune absence
sur le Web.

## Comportement

- Reprendre uniquement le sujet public explicitement fourni par l'utilisateur,
  dans la même conversation. Une correction mentionnant Amazon peut affiner
  ce sujet. Un changement de sujet, une négation ou des données privées
  interrompent cette reprise. Le parseur français reste volontairement borné.
- Extraire uniquement `q` des liens HTTPS `/search` Google/Bing reconnus.
  Ne pas transmettre les paramètres de suivi, ni prétendre avoir lu Google.
- Afficher les résultats d'une recherche depuis son reçu, sans inférence GPU.
  Un approfondissement effectue une recherche puis au plus deux lectures HTTPS,
  avec les protections réseau existantes. Les variantes régionales Amazon
  comptent comme une seule famille pour favoriser la diversité des sources.
- Conserver les erreurs, refuser les redirections CAPTCHA/login comme preuves
  documentaires, éviter les téléchargements PDF/EPUB et séparer extraits indexés
  et pages lues. Une requête bornée n'est jamais présentée comme exhaustive.
- Utiliser le LLM pour la synthèse seulement lorsque des pages ont été lues.
  Le contrôle des formulations n'est pas une preuve générale de véracité du LLM.
- Conserver les observations JSON complètes dans leur budget ; le reçu durable
  conserve le résultat complet. Le rejeu d'un tour terminé ne relance rien.

## Configuration opérateur

`SearxngProvider` conserve ses moteurs par défaut en l'absence de configuration.
La sélection est réservée à l'opérateur, jamais aux paramètres du modèle :

```ini
[Service]
Environment=EIDOLON_WEB_ENGINES=yahoo
Environment=EIDOLON_WEB_LANGUAGE=fr-FR
```

Sur l'installation examinée : drop-in `92-web-engines.conf` du service
`eidolon-core-api`. SearXNG reste local ; les recherches sortent vers le moteur
sélectionné. Aucun compte API supplémentaire ni changement du LLM local.
Les limites durables réservent trois opérations par approfondissement dans
la fenêtre de dix opérations par minute, même si certaines lectures échouent.

## Validation observée

177 tests passés, 2 ignorés, 49 sous-tests passés : recherche, dialogue,
capabilités, reçus/quota, conversations/rejeu et State Verifier.

Scénario complet exécuté avec le fournisseur réel dans un état isolé, puis sur
l'API appairée de production : cinq tours, cinq reçus, bons résultats Amazon,
requête Google nettoyée, approfondissement exécuté et rejeu idempotent.
Temps production côté serveur : 0,481 / 0,376 / 0,454 / 0,366 seconde pour les
recherches ; 1,192 seconde pour l'approfondissement partiel. Ce ne sont ni des
latences Windows mesurées ni des garanties pour tous les sites.

La recherche retrouve le livre signalé ; son titre et ses identifiants ne sont
pas injectés dans l'implémentation. Limites observées : Amazon dépasse la borne
actuelle du lecteur (`TOO_LARGE`) ; Chasse aux livres, lisible lors d'un premier
contrôle, a ensuite redirigé vers un CAPTCHA. La dernière qualification ne
confirme donc aucune lecture documentaire réussie de ces deux pages. Les
résultats du moteur restent présentés comme des extraits indexés.

Déploiement : sept modules appliqués après comparaison des empreintes, en
préservant les extensions présentes seulement en production (diagnostics
locaux, quotas et routes). Sauvegarde/manifestes et preuves sur l'hôte dans
`/srv/eidolon/work/web-reliability-20270101/`. Redémarrage de Core et vérification
sur l'API active. Aucun installateur Windows à remplacer pour ce correctif.
