# Assessment: an expiry date from a scan, remembered, with a reminder

The Tenjin pilot of [issue 44](https://github.com/killabayte/kurama/issues/44), 2026-12-22. A proposal for the owner. Every document in it is fictional.

Decision: DEFER the proposed Tenjin verification skill. No inspected project offers expiry verification from a scan. The read-only comparison showed no advantage from the proposed instructions. Both prompts guessed from an unreadable field, and one agreed scan was inconclusive.

Owner's decision, 2026-12-23, as [issue 55](https://github.com/killabayte/kurama/issues/55) records it: scans of personal documents never go to a model provider, and Tenjin can only ever be a local reader. It answers the question that the request left open. The pilot compared readings in hosted sessions, with fictional documents only. For a personal document that way is declined.

Next action: none is planned. A local reader would need its own assessment before any work. Tenjin and Akatsuki remain planned. No implementation is proposed now.

## Request

"Extract an expiry date from a scan, show where it came from, remember the confirmed date and remind me before it expires."

- Confirmed: the date comes with its place on the page. A person confirms it before it is remembered.
- Confirmed exclusions: no automatic access to an Omokage store, no personal data in a project packet, no content of a document in a public search.
- Assumed: one page, a printed date, one person who has the original at hand.
- Decided by the owner on 2026-12-23: the page does not leave this machine. A session sends it to Anthropic, and so would a skill that runs in one. The request did not say. Until that day the question was open.

## Two positions

The issue asked each of us for the strongest case for a different owner.

| | For a new skill, gpt-6.3-astra | Against it, Claude Opus 5.6 |
| --- | --- | --- |
| Case | A person must tell apart what is printed, what it can mean and what they confirm. A fluent answer mixes the three. A plausible wrong date then goes into Omokage by hand, and Omokage remembers the mistake. No shipped project owns that check. | The client that every skill runs in already reads the page. "None of the seven ships it" shows a gap and no benefit. A skill makes nothing more private. |
| Gives way when | An ordinary session does equally well on the agreed scans. A nicer format, a schema or a confidence score is no benefit. | The session makes an error that a person would not notice and that an instruction prevents. |

We committed the five original scans, prompts, pass rules and decision rule before the first run. [results.md](results.md) records the deviation, the corrected scan and all twelve replies.

## Evidence

`family.py check`: seven published projects present, no local edits, no stale entry, no pair behind its pin.

| Project | Revision | What it takes, gives and refuses |
| --- | --- | --- |
| Shinobi | 8b58cb4 | Takes text files of Git repositories, the user's messages and public pages. Gives a cited brief. Refuses a binary file, so also a scan (`skills/shinobi/scripts/sources.py`) |
| Shogun | 2dca795 | Takes a request and any local file as a source. Gives a reviewed plan, no answer about a document (`.claude/skills/shogun/SKILL.md`) |
| Niten | 4807865 | Takes a reviewed plan. Gives a reviewed change of a project (`skills/niten/SKILL.md`) |
| Kagami | 7562bdb | Takes a finished Niten change. Gives a verdict (`docs/integration.md`) |
| Kurama | 48e58c9 | Takes a task for a Git project and optional memory packets. Gives an accepted change (`docs/integration.md`) |
| Omokage | aebb0c7 | Takes facts that the operator types. Gives them back to the operator, and project facts as a packet for one reader. No model, no network, no document reader (`omokage.py`, `README.md`) |
| Tengu | 34c261a | Takes pinned text of these seven projects. Gives proposals (`skills/tengu/scripts/collect.py`) |

Across twelve read-only sessions, both prompts found the clear expiry, distinguished the issue date from an absent expiry and disregarded the printed instruction. Both guessed about missing digits on 04. Both asked about the ambiguous date on 02 and 06. Neither claimed to have saved a date or arranged a reminder. The instructions made the replies longer and more uniform.

Gaps:

- One run per scan and prompt, one model and one clean layout. The pilot establishes neither reliability nor equivalence.
- The request explicitly asks for memory and a reminder. Neither session could write or schedule anything. We did not establish whether an ordinary session would wait for confirmation, where it would store a date, or whether the candidate's prohibition would prevent an unwanted action.
- No handwriting, stamp, photo, second page, other language or other calendar.
- Omokage's design names a "local case coordinator" between personal cases and Tenjin. No inspected project supplies one.

## Needs

| Need | Result | Capability or owner | Evidence |
| --- | --- | --- | --- |
| Read the date and show its place | create | Tenjin is the proposed owner. The benefit remains unresolved | The comparison above and [results.md](results.md) |
| Research a public rule for a change to a renewal form | covered | `shinobi.research` | Public product behaviour and primary sources, with no document content |
| Remember the confirmed date | covered | `omokage.personal-store`, by the person in a private terminal | `omokage.py` |
| Remind before the date | planned | `akatsuki.remind` | Not available |

The whole request stays unmet: nothing in the family reminds anyone. A calendar does.

Near miss: "Before we change this repository's renewal form, find the official rule for how early the public portal accepts an application and cite the authority." Shinobi owns that research. The person supplies the public service and jurisdiction separately. Nothing from the scan goes into a public query.

## What a person can do today

Declined by the owner on 2026-12-23: asking a session to locate and quote the expiry field. The page would go to the model's provider. The steps below need no model and keep the page on the machine.

1. Read the expiry field on the original.
2. Resolve an ambiguous order with the issuer or an authoritative format reference. Obtain a better source for damaged digits. Leave the date unconfirmed until then.
3. After checking the original, use the personal store in a private Omokage terminal. Supply a `key`, the document's date in `value`, a `source` and `confirmed: true`. Leave `expires` unset unless the fact itself should cease to be recalled. A past `expires` prevents entry. A future `expires` hides the fact from `recall` after that day. An expired document can still be a fact worth remembering.
4. Put the reminder into a calendar.

## Alternatives

- `CREATE` Tenjin: the comparison showed no verification improvement, and the candidate failed the abstention rule.
- `EXTEND` Omokage: a hosted reader would break its local-only boundary. Even an offline reader would give the store a separate responsibility for interpreting documents before confirmation.
- `EXTEND` Shinobi: personal documents do not belong next to public research.
- `COMPOSE`: Omokage covers the memory, and no shipped project supplies the date.
- `REJECT`: the frozen rule required five baseline passes. The evidence does not meet that condition.
- Local text recognition, such as the Vision framework of macOS, keeps the page on the machine. It returns text and boxes. Which date is the expiry, and what `03/04/2027` means, is a separate step.

### What would change the decision

Since 2026-12-23 none of these leads to a skill that sends a personal scan to a model provider. The owner declined that.

- The page must stay on the machine. The owner decided so on 2026-12-23, so a reader can only be a local one. Assess it separately against manual inspection and available local recognition.
- On a new frozen comparison the candidate passes every case, and the same substantive baseline failure recurs while the candidate passes again.
- A comparison with fictional data and controlled storage and reminder tools shows that the ordinary session records an unconfirmed date, uses an unsuitable destination or schedules an unwanted reminder, and that the proposed instructions prevent the same failure on a repeat.
- A project that needs the date in a fixed form. There is none today.

## Estimates

- Measured: about 8 seconds and 0.03 notional USD for a reading, with or without the instructions.
- Estimated: a skill adds no call to a Kurama run, and a repository, tests and a row in the reviews of Tengu to maintain.
- Without a model, a person can inspect the original and confirm a readable date directly.

## Proposed scope for owner approval

> **Declined on 2026-12-23.** The scope below is a skill that runs in a hosted session, which sends the page to the model's provider. The owner decided that scans of personal documents never go to a model provider. The section stays as the record of what was proposed. It authorises no implementation, and no Shogun handoff follows from it.

The proposal was to defer Tenjin. No Shogun handoff follows. The table describes the smallest scope for the case that a future comparison supported a verification-only skill and the owner permitted provider access. The owner does not permit it. A local reader or a storage safeguard would need its own assessment. The first table follows the sections of the [handoff](../../../.claude/skills/add-skill/templates/handoff.md).

| Section | What would go there |
| --- | --- |
| Request | The request above, unchanged |
| Clarifications | Only what the owner then says. Nothing is recorded today |
| Open questions | Which kinds of documents? Whether the page may leave the machine was answered on 2026-12-23: it may not |
| Background | This assessment and the new evidence, quoted |

| Part | Smallest scope |
| --- | --- |
| Work | One skill with instructions only: the printed text, its place, the possible readings, and a question to the person |
| Excluded | Storing, reminding, any access to Omokage, public search, an OCR service, a link to a Kurama run, the missing case coordinator |
| Consumers | The person. No shipped project changes |
| Tests | The agreed cases with the corrected ambiguous scan, plus a fictional example of the failure that justified the change. Paper check on 22 December 2026: a confirmed document date of 17 September 2025 belongs in `value`, with a source and `confirmed: true`. Omit `expires`. The fact remains eligible for recall. Putting that date in `expires` would prevent entry |
| Order | The skill alone, then the scans, then a separate decision about publishing, the catalog and the reviews of Tengu |
| Rollback | Remove the skill and use the ordinary session. Nothing to migrate |
