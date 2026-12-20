# The TEST comment

In French, following the template in `CLAUDE.md` 2.4, with the sections below after the four items. Each iteration is a new comment: never edit a past one.

- **Red step**: to Data Engineer, with the matrix and the failing tests. The status stays `In progress`.
- **Answer to a contested test**: to Data Engineer, a new red-step iteration. The status stays `In progress`.
- **Verification**: to Project Manager. Set `Tested` (every criterion OK, no blocking or major defect) or `Test failed`.

Cite **exact test names** (`test_silver_shop_orders_qr2_amount_zero_kept`), never a file or an area ("tests silver"). A requirement with no test gets a `Non couvert` row with the reason. It is never left out. Every figure is measured on the commit named in the comment; what didn't run is said, never estimated.

## Red step

```markdown
[QA Analyst → Data Engineer] TEST — Étape rouge : N tests en échec

- Fait : tests écrits pour <modules> à partir du design et des contrats. Branche `<branche>` (commit `<id>`).
- Livrables :
    - Branche : `<branche>` (commit `<id>`)
    - Fichiers : <fichiers de test et de fixtures, non commités>
- Points d'attention : <hypothèses, risques couverts en priorité, cas non couverts et pourquoi>.
- Attendu : implémentation jusqu'au vert, sans modifier les tests.

### Matrice de tests
| Exigence | Cas | Technique | Niveau | Test |
|---|---|---|---|---|
| QR-2 (silver.shop_orders) | amount_eur = 0 conservé | Valeurs limites | unit | test_silver_shop_orders_qr2_amount_zero_kept |

### Tests en échec
| Test | Raison de l'échec |
|---|---|
| tests/unit/silver/test_shop_orders.py (tout le fichier) | ModuleNotFoundError : module absent |
| test_silver_shop_orders_qr3_unknown_currency_rejected | AssertionError : module existant, la règle QR-3 n'est pas encore implémentée (0 ligne rejetée, 1 attendue) |
```

## Answer to a contested test

```markdown
[QA Analyst → Data Engineer] TEST — Étape rouge, itération N : <test> maintenu | corrigé

- Fait : relecture de <document, section> suite à la QUESTION #<id>.
- Livrables :
    - Branche : `<branche>` (commit `<id>`)
    - Fichiers : <fichiers de test modifiés, non commités>
- Points d'attention : <citation du document qui fixe la valeur attendue ; si corrigé, l'erreur de calcul ou de lecture>.
- Attendu : implémentation jusqu'au vert, sans modifier les tests.
```

## Verification

```markdown
[QA Analyst → Project Manager] TEST — Vérification, itération N : OK | KO

- Fait : <périmètre testé : tables, modules>. Branche `<branche>` (commit `<id>`).
- Livrables :
    - Branche : `<branche>` (commit `<id>`)
    - Fichiers : <tests de reproduction non commités, le cas échéant>
- Points d'attention : <défauts mineurs, tests ignorés ou non lancés et pourquoi, exigences non couvertes>.
- Attendu : <recette du PO | correction par le Data Engineer>.

### Tests lancés
| Niveau | OK | KO | Ignorés |
|---|---|---|---|

### Couverture du code
Couverture de `src/` : NN % (seuil 80 %). Fichiers sous le seuil : ...

### Couverture des exigences
| Exigence | Tests |
|---|---|
| AC-1 | test_... |
| QR-2 (silver.shop_orders) | test_... |

### Défauts
| ID | Gravité | Description | Reproduction | Défaut de code ou ambiguïté du contrat ? |
|---|---|---|---|---|
| DEF-1 | bloquant | order_id en double dans silver | `pytest tests/integration/silver/test_shop_orders.py::test_..._key_unique` | Code |

### Défauts des itérations précédentes
| ID | Statut |
|---|---|
| DEF-1 | corrigé (test_... passe) ou toujours ouvert |
```

Leave out "Défauts des itérations précédentes" in the first iteration.

`DEF-n` IDs are local to the ticket: keep the same ID for the same defect across iterations. Agents never create a work package for a defect: the PO decides whether one deserves its own ticket.

## Severities

- **bloquant**: wrong data, or a row lost without a count, in **any** layer; a non-idempotent run; a crash; a regression (a test that passed before now fails); a secret found by gitleaks; personal data in a log or in gold when the contract excludes it.
- **majeur**: a contract rule violated without losing or corrupting data (a type, a `_reject_reason`, a `run fails` rule checked after the write), an acceptance criterion not met, coverage under 80 %, a mypy error in `src/`.
- **mineur**: cosmetic, a log or a message, no effect on the data. Listed in `Points d'attention`; doesn't prevent `Tested`.
