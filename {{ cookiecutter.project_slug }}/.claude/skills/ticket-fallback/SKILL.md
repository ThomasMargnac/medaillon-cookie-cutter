---
name: ticket-fallback
description: How the team tracks a ticket in local files under docs/tickets/ when the OpenProject MCP server is unavailable, and how the project manager moves the ticket to fallback mode and back. Covers the folder and file formats, posting a comment, setting a status, resuming a ticket started in OpenProject, and copying the comments back once OpenProject responds and the PO agrees. Use when an OpenProject call fails or its tools are missing, when a comment ID starts with C (C7), or when a ticket has a docs/tickets/<id>/ folder.
---

# Ticket fallback mode

`CLAUDE.md` 2.7 holds the rules: what counts as unavailable, who switches, what doesn't change. This skill holds the file formats and the steps.

Only the place of the ticket changes. Roles, statuses, comment format, handoffs, stop cases and Definition of Done stay exactly the same.

## Files

```
docs/tickets/
├─ TEMPLATE.md          <- versioned: the ticket template the PO copies
└─ <id>/                <- git-ignored
    ├─ ticket.md        <- the description. Written by the PO only.
    └─ comments.md      <- status and comments. Written by the agents.
```

- `<id>` is the OpenProject number when the ticket exists there (`123`), otherwise a local ID chosen by the PO: `L1`, `L2`... A local ID is used everywhere the number would be: branch `feat/L1-<short-slug>`, `docs/architecture/L1-design.md`.
- The folder is git-ignored: never add it to a commit (no `git add -f`), and never cite it as a deliverable.
- **`Grep` on the folder skips ignored files without saying so.** Find the files with `Glob` (`docs/tickets/*/comments.md`), then open them by path with `Read`.
- Like OpenProject, the files hold no secret and no personal data, and their content is in French.

## `comments.md`

```markdown
# Ticket #<id> — suivi en mode de secours

Statut : `In progress`
Suivi actif : secours

## C1 — YYYY-MM-DD
OpenProject : à reporter

[Project Manager → Data Architect] PLAN — Démarrage du ticket #123

- Fait : ...
- Livrables : ...
- Points d'attention : ...
- Attendu : ...

<!-- prochain commentaire ici -->
```

- **Post a comment**: read the file, then use `Edit` to replace the last line, `<!-- prochain commentaire ici -->`, with the new comment followed by that same line. The ID is the next number: `C1`, `C2`... The content follows `CLAUDE.md` 2.4 and the templates of your skills, unchanged.
- **Set a status**: edit the `Statut` line, with the statuses and the roles of `CLAUDE.md` 2.3.
- **Never edit or delete a past comment.** The only lines that change are `Statut`, `Suivi actif` and, at copy-back, the `OpenProject` line of each comment.
- **Cite a comment** by its ID (`C4`) wherever a template says `#<comment-id>`. A comment read in OpenProject keeps its `#<comment-id>`.
- **Handoff**: `<TYPE> → <RECIPIENT>, comment C<n>, status <status>`.

## Subagents

- **You are launched with a `C<n>` comment ID**: the ticket is in fallback mode. Read `ticket.md` and `comments.md`, and don't call OpenProject. If `ticket.md` doesn't exist, the first `PLAN` quotes the description.
- **OpenProject fails before you could read the ticket**: change nothing, and hand back in one line: `BLOCKED, OpenProject unavailable: <error>`. The project-manager switches the ticket and relaunches you.
- **OpenProject fails once your work has started**: finish the work, post your comment and set the status in `comments.md` (create it with the header above if it doesn't exist), and hand off with the `C<n>` ID. Never drop a comment or redo finished work because it couldn't be posted.
- **The comment was posted but the status wasn't set**: create `comments.md` if needed, set the status there, and say so in the handoff.

## Project manager

### Switch a ticket to fallback mode

1. Tell the PO in one line: the cause and the folder, e.g. `#123 · OpenProject indisponible (connexion refusée) · suivi dans docs/tickets/123/`. Add once per session that the folder isn't versioned: in a cloud session it disappears with the container, unless the PO saves it.
2. Look at `docs/tickets/<id>/`:
   - **`ticket.md` exists**: use it. It is the ticket's description.
   - **It doesn't, but you read the description in OpenProject in this session and still have its exact text**: quote it word for word in the first `PLAN`, and go on without waiting. The PO may add `ticket.md` later; it then prevails.
   - **Neither**: ask the PO to copy `docs/tickets/TEMPLATE.md` to `docs/tickets/<id>/ticket.md` and fill it in, then stop. Never write it yourself, and never rebuild a description from memory, from the design or from the code.
3. Create `comments.md` with its header if a subagent hasn't already.
4. **New ticket**: check the DoR on `ticket.md` and start as usual. **Ticket already started**: post the "Resuming in fallback mode" `PLAN` (`project-docs`) first. If a subagent's `C<n>` handoff caused the switch, run the handoff check on it first; your `PLAN` comes after it.

"One ticket at a time" still holds: check the `Statut` of every `docs/tickets/*/comments.md` whose `Suivi actif` is `secours`, and ask the PO if a ticket you can't see in OpenProject may still be active.

### Rebuild the state of a started ticket

The earlier comments stay in OpenProject, so gather what is still known, in this order:
1. what you read in OpenProject in this session;
2. the files on the ticket branch: design, contracts, ADRs, tests, modules;
3. the PO, for what is still missing: last status, decisions `D<n>`, number of `REVIEW` KO and `Test failed`, last agent to have worked.

Write each fact with its source in the `PLAN`. Never guess one: a wrong iteration count or a forgotten decision skips a stop case. When the next step needs a comment nobody can read any more (the failing tests of a red `TEST`, the findings of a `REVIEW`), send the ticket back to the agent that wrote it, to post it again from the files.

### Return to OpenProject

Check whether OpenProject responds at the start of a session, when the PO names a ticket, and before handing over for acceptance. Never switch while a subagent is running.

1. **Compare** the OpenProject ticket with the files: description against `ticket.md`, status, comments added since the switch. Note every difference.
2. **Ask the PO** whether to copy the comments back: how many comments, the final status, the differences found and which version prevails. For a local ID (`L1`), the PO first creates the work package and gives you its number. Without a clear yes, write nothing in OpenProject and stay in fallback mode for this ticket; ask again in the next session, not before.
3. **Copy** each comment marked `OpenProject : à reporter`, in order, word for word, with this last line added:
   `_Reporté du mode de secours : ticket #<id>, commentaire C<n>, <date>._`
   After each one, replace its `OpenProject : à reporter` line with `OpenProject : #<comment-id>`. If the copy is interrupted, resume at the first comment still marked `à reporter`, after checking that OpenProject doesn't already have it.
4. **Set the status** in OpenProject to the `Statut` of the file.
5. **Close the fallback**: `Suivi actif : OpenProject #<number>`. From then on the ticket is read and written in OpenProject only, and the files stay as an archive. Don't delete them.

A ticket that started with a local ID keeps it in its branch and its files: don't rename them. New commits and comments stay on the same branch.

If OpenProject fails again later, use the same `comments.md`: set `Suivi actif : secours` again and continue the numbering.
