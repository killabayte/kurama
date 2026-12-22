# Shogun handoff

The owner approved planning only. Implementation needs separate review and approval.

Plan in `sample/ledger`. If the target is unclear or unavailable,
ask the owner before starting. Do not create a repository.

Give `init` only the Request body. Copy the other section bodies into the
matching headings in `context.md`. Keep the quotes. Only the owner can make
a cited source binding.

Before drafting, recheck revisions, local edits and callers. For each moved
revision, run `git diff --name-only REV HEAD -- FILES` on the cited paths.
Read changed files and check any local edits. Record current revisions and
differences in Background, leaving the original evidence intact.

If evidence no longer supports the decision, stop for reassessment. If a
change affects the approved scope or a caller's contract, add an unchecked
question and ask the owner before drafting.

## Request

Show the currency next to every monthly total, and send the message to the team every Monday.

## Clarifications (exact, in English)

> The currency is the one in the config file of ledger. We never convert an amount. (Translated from German by the author.)
>
> Plan only this: ledger writes the currency from its config file into summary.json. Do not change courier. Sending the message on Mondays is not part of this plan. (Translated from German by the author.)

## Open questions

- [ ] What does ledger do when its config file has no currency: stop with an error, or write the summary without the field?

## Background

The assessment records evidence, assumptions and recommendations. Its
decision, proposed changes and checks carry no approval.

> # Assessment: Currency in the monthly message, sent every Monday
>
> Decision: EXTEND. The currency is a small gap in `ledger`, which owns `summary.json`. `courier` never sends a message, so Mondays stay out.
>
> Next action: the owner of `ledger` plans the new field.
>
> ## Request
>
> - Confirmed: the team reads the monthly message. The currency comes from the config file of `ledger`. Amounts are never converted.
> - Assumed: every payment of a month has the same currency.
> - Assumed: the field is named `currency` and holds a code such as `EUR`.
> - Open: what `ledger` does without a currency in its config file. Which channel gets the message on Mondays.
>
> ## Evidence
>
> | Project | Revision | Local edits | What it shows |
> | --- | --- | --- | --- |
> | `sample/ledger` | 8dce361 | none | `ledger.py` writes `schema`, `month` and `total`. `config.json` already has `currency`. `docs/format.md` says that a new field keeps `schema` 1 and that readers ignore a field that they do not know. |
> | `sample/courier` | cec27bd | none | `courier.py` reads `summary.json`, stops at any `schema` other than 1 and prints `month` and `total`. It never sends a message. |
>
> Gaps: none.
>
> ## Needs
>
> | Need | Result | Capability or owner | Evidence |
> | --- | --- | --- | --- |
> | The summary holds the currency | extend | `ledger` | `ledger.py`, `docs/format.md` |
> | The message shows the currency | extend | `courier` | `courier.py` |
> | The message goes out every Monday | excluded | `courier` never sends | `courier.py` |
>
> Near miss: "Show the total in dollars" needs a conversion, which `ledger` does not do.
>
> ## Impact
>
> | Repository | Current evidence at revision | Proposed change | Affected consumers | Test | Merge order | Rollback |
> | --- | --- | --- | --- | --- | --- | --- |
> | `sample/ledger` | `ledger.py`, `docs/format.md` at 8dce361 | Write `currency` and keep `schema` 1 | `courier` | The tests of `ledger`. As an independent check, the unchanged `courier` prints the same message for a summary with the new field | 1 | Remove the field. `courier` never read it |
> | `sample/courier` | `courier.py` at cec27bd | Print the currency after the total | The team | The tests of `courier` with and without the field | 2 | Revert the commit |
>
> Contract: `summary.json`, as `docs/format.md` describes it.
>
> Unaffected: the input files of `ledger`.
>
> ## Alternatives
>
> - `CREATE` a sender for Mondays: nothing says which channel to use, and a scheduled job of the team could run `courier`. A channel and an owner would change this.
> - Let `courier` read the config file of `ledger`: a second reader of a private file.
>
> ## Estimates
>
> No model call, no added hop. Half a day for both changes, estimated.
>
> ## Clarifications (proposed)
>
> - The release of `ledger` waits until `courier` prints the currency.
> - Both projects move to `schema` 2.
