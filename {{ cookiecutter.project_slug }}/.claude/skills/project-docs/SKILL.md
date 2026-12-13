---
name: project-docs
description: Templates for the PLAN comments the project manager posts on the OpenProject ticket, which cover starting the work, putting the ticket On hold with the question for the PO, recording the PO's decision, answering a QUESTION, and handing over for acceptance. Use before posting any PLAN comment.
---

# PLAN comments

The project manager writes only `PLAN` comments and statuses in OpenProject. It never creates a work package and never edits a ticket's description, fields or attachments: tickets belong to the PO (`CLAUDE.md` 2.1).

Every comment follows the template in `CLAUDE.md` 2.4, **in French**: header, then `Fait`, `Livrables`, `Points d'attention`, `Attendu`. Keep it short, and point to comments (`#<comment-id>`), files and commits instead of copying them. Reference acceptance criteria as `AC-n`, as numbered in the ticket's description.

## Start of work (status `In progress`)

```markdown
[Project Manager → Data Architect] PLAN — Démarrage du ticket #<id>

- Fait : DoR vérifiée : besoin, sources, sorties attendues et critères AC-1 à AC-n présents et testables.
- Livrables :
    - Branche : `<type>/<id>-<short-slug>` (à créer par le Data Architect)
    - Fichiers : —
- Points d'attention : <contraintes, risques, tables existantes concernées>.
- Attendu : design, contrats et ADR si structurant, puis `DESIGN` au QA Analyst.
```

## DoR not met, or a question for the PO (status `On hold`)

```markdown
[Project Manager → Project Manager] PLAN — En attente du PO : <motif en quelques mots>

- Fait : <ce qui bloque : DoR incomplète, QUESTION #<comment-id>, action destructive/coûteuse/cassante, blocage externe, 2e Test failed>.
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

## Ready for acceptance (status `Tested`)

Post it only once the Definition of Done in `CLAUDE.md` 6 is checked.

```markdown
[Project Manager → Project Manager] PLAN — Prêt pour la recette du PO

- Fait : <ce qui a été livré, en 2 ou 3 lignes>. Critères AC-1 à AC-n validés (TEST #<comment-id>), couverture <NN> %.
- Livrables :
    - Branche : `<branche>` (dernier commit `<id>`)
    - Fichiers : <design et contrats dans docs/architecture/, modules principaux>.
- Points d'attention : <défauts mineurs, limites connues, nouvelles variables d'environnement à documenter>.
- Attendu : recette par le PO : <comment vérifier, commandes à lancer>, puis merge de la branche.
```
