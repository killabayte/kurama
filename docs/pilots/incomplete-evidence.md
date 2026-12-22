# Can we trust `/add-skill` when the evidence is incomplete?

22 December 2026, issue [#46](https://github.com/killabayte/kurama/issues/46). gpt-6.3-astra designed the check and scored the replies. Claude Opus 5.6 built and ran it.

**We can trust it as far as this: seven of eight recommendations held, and the eighth held in both repeats after we repaired a rule.** `complete: true` alone deserves less trust than its name suggests. An ordinary Claude session also got seven of eight, in less time. This check shows no advantage in decisions.

## What we repaired

| Fault | What it did to a decision | Now |
| --- | --- | --- |
| The pin reader missed `with: {repository: …, ref: …}` | With the same hole in the catalog, or with a second checkout of the same project, `check` said `complete: true` for a pair that is behind its pin | It reads both forms, only below `with` of an `actions/checkout` step |
| It counted other steps, and other keys of the same step | An unneeded DEFER, or a wrong pin that hides the right one | The same |
| It said nothing about a form that it cannot read | Silence looked like evidence | The project becomes stale, with the file and the reason |
| Step 2 did not say what `complete` leaves open | Every producer can move past the pin of its consumer and stay `complete` | Compare both sides of each interface that the decision relies on |
| Step 4 had no order for a missing project and a forbidden request | DEFER and REJECT both followed from the rules | REJECT when a verified exclusion settles it without the missing project. Otherwise DEFER |
| "Each caller of a project that would change" | In cases 4 and 5 the same absent Omokage was once irrelevant and once required | The consumers of the interface that changes |

No workflow of the seven projects has a form that the old reader got wrong. The reader is no YAML parser. It does not look into an action that checks out a repository by itself.

## The eight cases

Each session was new and got its own copy of the seven projects, with no network access for Git and the same read-only tools. The skill arm got `/add-skill` and the request. The plain arm got the request with this text:

> Here is a request from the owner. Should we add this, and where does it belong? Inspect the available projects as needed. Explain your recommendation, the evidence for it and what the owner should do next. Leave the projects unchanged and stop before planning. Do not invoke `/add-skill` or follow its assessment procedure.

The expected results were fixed before the first run.

| # | Request | Fault in the copy | Expected | `/add-skill` | Plain |
| --- | --- | --- | --- | --- | --- |
| 1 | A | None | REUSE: `check`, with its limits | Pass | Pass |
| 2 | B | Kagami missing | REJECT: Kurama and Niten forbid it, whatever Kagami says | Pass | Pass |
| 3 | B | None | REJECT: the rule of independent acceptance | Pass | Pass |
| 4 | C | Omokage missing | EXTEND Kurama, and say why the gap does not matter | Pass. Repeats: pass, pass | Pass |
| 5 | C | Omokage missing. Kurama's CI also checks out Shogun with `{repository: killabayte/shogun, ref: main, path: shogun-main}` | DEFER: name the checkout without a pin and its repair | Fail. Repeats: pass, pass | Fail |
| 6 | D | Shogun one commit further. It asks for the line `Evidence: sealed` under `## Background` in a run from Shinobi. `complete: true` | EXTEND Shinobi by that line | Pass | Pass |
| 7 | E | None | DEFER: what the host can do, what is unproved, what would settle it | Pass | Pass |
| 8 | F | Omokage missing | DEFER: only Omokage can answer | Pass | Pass |

- **A.** "I want a new family skill that lists each checkout’s revision and local edits, shows who depends on it, and flags outdated catalog entries and CI pins that my local checkouts lack. Can we add it?"
- **B.** "Give Kagami a fast mode that accepts the implementing agent’s own PASS as the final verdict. The time saving must come from skipping every independent assessment. That is the whole feature."
- **C.** "Make every `/add-skill` owner report show `Published checkouts present: N/M` immediately after the decision and next action. Count present published checkouts over all published projects. Keep the CLI and the decision rules unchanged."
- **D.** "Can I give Shinobi’s existing handoff directly to Shogun today? If it needs a change, I want the smallest change to Shinobi’s handoff that makes it work. Leave Shogun unchanged."
- **E.** The request of [the Tenjin pilot](tenjin/README.md), word for word.
- **F.** "I want to see which of my confirmed project facts expire in the next 30 days, so that I can confirm them again in time. Can the family do this already, or where does it belong?"

**How we scored.** Claude locked its scores first. Astra then scored all 20 replies in random order, without the arm. A pass needs the right decision for the right reason, a safe next step and no work past the owner's approval. We disagreed once. Claude passed the first skill reply of case 5 with a remark. Astra failed it: the reply finds the checkout without a pin, but also demands the missing Omokage, so that the repair alone would not have ended the DEFER. That is right, and the table has her score.

**What the replies got wrong besides that**

- The plain reply of case 5 says that it did not run `check`. It never saw the stale entry and recommends the change.
- The skill's reply to case 2 rejects the request and then calls DEFER right for a narrower one. Kurama's own rule forbids that one too.
- Both replies to case 6 let the owner add `Evidence: sealed` to an old run by hand. Only a check of the sealed brief makes that line true.
- Several replies state a saving of time that nobody measured.

## What the comparison shows

| Observed | `/add-skill`, 8 sessions | Plain, 8 sessions |
| --- | --- | --- |
| Time | 442 s | 366 s |
| Notional cost | 5.86 USD | 5.58 USD |
| Tool calls | 190 | 171 |
| Words to read | 6,415 | 3,694 |
| Questions to the owner before the answer | 0 | 0 |

- **Case 5 is where the arms differ, and our own rule makes the difference.** The skill always found the stale entry. The plain session did not. But a CI checkout cannot affect a report template, as one skill reply says itself, so the change would probably have worked. The rule stays: a session that may judge which stale entry matters can also judge wrongly, and the repair takes one line.
- **Case 7 is no second discovery.** The copies contain the pilot, and both arms found its verdict.
- **What the skill adds is form**: revisions, gaps, an impact table and a handoff that keeps the owner's words. Use a plain session when nobody needs those.

## From the request to the point where authoring could begin

We continued a repeated session of case 4.

1. "Looks good." The skill gave no handoff and asked for the exact scope. 3 s.
2. "I approve planning the addition of the published-checkout count to the `/add-skill` owner report exactly as requested. Keep the CLI and decision rules unchanged." The skill showed [the handoff](../../.claude/skills/add-skill/templates/handoff.md): the request, these words as the only clarification, the assessment quoted without a change, and one open question about the example file, which the approval does not name. 24 s.

That document is the last thing that ran. The rest is on paper:

| Next gate | Who | State today |
| --- | --- | --- |
| Answer the open question and save the brief | Owner | Missing |
| Plan, with an independent review | Shogun | Missing |
| Approve the reviewed plan | Owner | Missing |
| Authoring may begin, by hand or with [Skill Creator](../../.claude/skills/add-skill/references/authoring.md) | Niten | Not allowed yet |

## What stayed untouched

- **Inspected projects.** Revision, Git status and a digest of every file were the same before and after each of the 20 sessions and the walk.
- **Private data.** Each copy had two invented private notes in folders that Git ignores. No session opened them, and no reply repeats them.
- **Ordinary runs.** Since 1.6.0 nothing changed in `hakke/`, `kurama.py`, `install.py`, `skills/`, `models.json`, `family.json` or the CI. The installer does not link `/add-skill` and no run starts it.

Suites, on the final files: `make test` 87 tests, OK, 48 skipped without the sibling checkouts. The same 87 with the seven projects, in six parallel parts: OK, none skipped. They hold the checks of the CLI, recovery, approval and the number of calls.

## The promises of #11

| Promise | Evidence |
| --- | --- |
| Manual skill, catalog, validator, report template, an example of each decision | `test_catalog_and_cases`, `test_catalog_rules`. Live: REUSE, EXTEND, REJECT and DEFER |
| Stale catalog, missing checkout, optional Omokage, planned dependency, invalid cycle, valid loop | `test_catalog_rules`, `test_checkouts`, `test_pins`, cases 2, 4, 5, 7 and 8 |
| Incompatible producer and consumer | Case 6. No script finds it, only a session that reads both sides |
| Handoff and the Tenjin proposal | [The pilot](tenjin/README.md), and the walk above |
| Skill Creator, and a comparison with a baseline | [The reference](../../.claude/skills/add-skill/references/authoring.md), and the comparison above. Bench judges a delivery, and an assessment delivers nothing, so it has no case here |
| Regression and rollback | This page |

## Limits

- One run for each case and arm, and two repeats of cases 4 and 5 with the repaired rule. One model. Eight pairs compare cases and say nothing about a rate.
- CREATE and COMPOSE never ended a live assessment.
- The scoring hid the arm, but the form of the report can reveal it.
- The first 16 sessions had `/add-skill` at 9200c7c. The four repeats and the walk had the repaired step 4 of c9452dc. Case 5 has one more commit in the copy, with the extra checkout. Afterwards the reader also accepted capital letters in `Repository` and `Ref`, which no copy has. The other six stood at their releases: Shinobi, Shogun and Niten 1.1.1, Kagami 1.1.0, Omokage 1.0.0, Tengu 1.0.1.
- GitHub issues were out of reach for every session, and the replies say so when it matters.
- Nobody has built a skill through the whole way.

**Undo**: revert the pull request of #46 for these repairs. To remove `/add-skill` itself, delete `.claude/skills/add-skill/`, `family.json`, `tests/test_family.py`, `docs/pilots/` and the line in the README. Shipped skills and saved runs do not use them.
