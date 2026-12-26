---
name: project-docs
description: Templates for the PLAN comments the project manager posts on the ticket (in OpenProject, or in its local files in fallback mode), which cover starting the work with its scope, resuming a started ticket in fallback mode, putting the ticket On hold with the question for the PO, recording the PO's decision, answering a QUESTION, reframing a loop that doesn't converge, and handing over for acceptance. Use before posting any PLAN comment.
---

# PLAN comments

The project manager writes only `PLAN` comments and statuses, in OpenProject or, when it is unavailable, in `docs/tickets/<id>/comments.md` (`CLAUDE.md` 2.7). The templates are the same in both; in fallback mode, cite a comment as `C<n>` instead of `#<comment-id>`. It never creates a work package and never edits a ticket's description, fields or attachments: tickets belong to the PO (`CLAUDE.md` 2.1).

Every comment follows the template in `CLAUDE.md` 2.4, **in French**: header, then `Fait`, `Livrables`, `Points d'attention`, `Attendu`. Keep it short, and point to comments (`#<comment-id>`), files and commits instead of copying them. Reference acceptance criteria as `AC-n`, as numbered in the ticket's description.

## Start of work (status `In progress`)

```markdown
[Project Manager → Data Architect] PLAN — Démarrage du ticket #<id>

- Fait : DoR vérifiée : besoin, sources, sorties attendues et critères AC-1 à AC-n présents et testables.
- Livrables :
    - Branche : `<type>/<id>-<short-slug>` (à créer par le Data Architect)
    - Fichiers : —
- Points d'attention :
    - Périmètre : <couches et tables à créer ou modifier>.
    - Hors périmètre : <ce que le ticket ne couvre pas>.
    - Existant concerné : <contrats, ADR et modules existants à lire, avec leur `Downstream`> ou —
    - Risques : <par AC-n : clé, dédoublonnage, incrémental, données personnelles, changement cassant possible>.
- Attendu : design, contrats et ADR si structurant, puis `DESIGN` au QA Analyst.
```

Fill `Existant concerné` from what you found in `docs/architecture/` and `src/`, and the decisions `D<n>` of earlier tickets that bear on this one: the data-architect starts from it.

## Resuming in fallback mode (status unchanged)

Post it as soon as a ticket already started in OpenProject moves to local files (`ticket-fallback` skill). The subagents can no longer read the earlier comments: everything they need from them is here, each fact with its source.

```markdown
[Project Manager → <agent de la prochaine étape>] PLAN — Reprise en mode de secours

- Fait : OpenProject indisponible (<cause>), suivi repris dans `docs/tickets/<id>/`. État repris :
    - Statut : `<statut>`. Dernier commentaire : <type, expéditeur, destinataire, #<comment-id>>.
    - Décisions du PO : D1 : <...> ; D2 : <...> ou aucune.
    - Itérations : <n> `REVIEW` KO, <n> `Test failed`.
    - Questions en attente : <...> ou aucune.
- Livrables :
    - Branche : `<branche>` (dernier commit `<id>`) ou —
    - Fichiers : <design, contrats, tests et modules déjà présents>.
- Points d'attention : source de chaque information : <OpenProject lu dans cette session, fichiers de la branche, PO>. Informations perdues : <...> ou aucune.
- Attendu : <prochaine étape, avec ce que le commentaire d'origine demandait>.
```

When `ticket.md` doesn't exist, add the description quoted word for word after the four items, under `### Description du ticket (copie d'OpenProject)`.

## DoR not met, or a question for the PO (status `On hold`)

```markdown
[Project Manager → Project Manager] PLAN — En attente du PO : <motif en quelques mots>

- Fait : <ce qui bloque : DoR incomplète, QUESTION #<comment-id>, action destructive/coûteuse/cassante, blocage externe, 2e Test failed, 3e REVIEW KO (avec l'historique des itérations)>.
- Livrables :
    - Branche : `<branche>` (commit `<id>`) ou —
    - Fichiers : —
- Points d'attention : statut précédent : `<statut>`. Personne ne travaille sur le ticket.
- Attendu : réponse du PO à : <la question, avec les options et la recommandation>.
```

## The PO's answer (previous status restored)

Every answer from the PO is recorded here, numbered `D1`, `D2`... in the ticket. Read the earlier `PLAN` comments to number it. Never edit a past decision: record a new one that replaces it.

```markdown
[Project Manager → <agent qui a posé la question>] PLAN — Décision D<n> du PO

- Fait : décision D<n> : <la décision>. Question : <la question> (#<comment-id>).
- Livrables :
    - Branche : `<branche>` ou —
    - Fichiers : —
- Points d'attention : <ce que la décision change ; remplace D<m> le cas échéant>.
- Attendu : <reprise : ce que l'agent fait ensuite>. Statut rétabli : `<statut>`.
```

## Answer to a QUESTION already settled by the documents

```markdown
[Project Manager → <agent>] PLAN — Réponse à la question #<comment-id>

- Fait : réponse : <réponse>. Source : <description du ticket, D<n>, contrat, ADR>.
- Livrables : —
- Points d'attention : —
- Attendu : <reprise>.
```

## Reframing a loop that doesn't converge (status unchanged)

Post it on the 2nd `REVIEW` KO, or when the same point or the same `QUESTION` comes back. List only the recurring points, each with the document that defines the expected behaviour: the agent fixes those, nothing else.

```markdown
[Project Manager → <agent>] PLAN — Recadrage : <motif en quelques mots>

- Fait : itération <n>. Points récurrents :
    1. <point> — attendu : <comportement attendu>. Source : <contrat, design, ADR, D<n>>. Vu dans : REVIEW #<comment-id>, REVIEW #<comment-id>.
    2. …
- Livrables :
    - Branche : `<branche>` (dernier commit `<id>`)
    - Fichiers : <fichiers concernés>.
- Points d'attention : déjà tenté : <corrections des itérations précédentes et pourquoi elles n'ont pas suffi>. Prochaine itération KO → `On hold` et question au PO.
- Attendu : <corriger ces points uniquement>, puis `DELIVERY` au <destinataire>.
```

## Ready for acceptance (status `Tested`)

Post it only once the Definition of Done in `CLAUDE.md` 6 is checked.

```markdown
[Project Manager → Project Manager] PLAN — Prêt pour la recette du PO

- Fait : <ce qui a été livré, en 2 ou 3 lignes>. Critères AC-1 à AC-n validés (TEST #<comment-id>), couverture <NN> %.
- Livrables :
    - Branche : `<branche>` (dernier commit `<id>`)
    - Fichiers : <design et contrats dans docs/architecture/, modules principaux>.
- Points d'attention : <défauts mineurs, limites connues, nouvelles variables d'environnement à documenter>. Déroulé : <n> REVIEW (dont <n> KO), <n> TEST de vérification, décisions D1 à D<n>. Risques résiduels : <…> ou aucun.
- Attendu : recette par le PO : <comment vérifier, commandes à lancer>, puis merge de la branche.
```
