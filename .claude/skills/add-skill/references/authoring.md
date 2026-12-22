# Authoring a skill after planning

Assessment stops at the handoff. Once the owner authorizes implementation
of a reviewed Shogun plan, Niten's lead can use upstream
[Skill Creator](https://github.com/anthropics/skills/tree/main/skills/skill-creator)
to draft or compare versions of a skill. Use it when it saves work.
Otherwise write the skill by hand and run the same checks.

## Two requests

| Request | Decision |
|---|---|
| Help Quay Radio editors decide whether a listener's complaint calls for a correction or an update. | CREATE. Editors repeatedly confuse the date a notice arrived with the date a change took effect. No existing member applies the station's editorial rule. |
| Collect evidence for a change from our repositories and public documentation. Call it evidence-scout. | REUSE Shinobi. A new name adds no evidence. Stop before authoring. |

Both requests are fictional. If people cannot find an existing skill,
consider improving its description separately.

## What to give the author

Take the decisions from the reviewed plan. Here is a complete example.

> Draft `.claude/skills/quay-desk/SKILL.md` for recurring listener
> complaints about factual statements in Quay Radio broadcasts.
>
> Use only the supplied broadcast and notices. Return one line in chat
> with CORRECT, UPDATE or HOLD, the evidence ID and a reason.
> CORRECT means the statement was wrong at airtime. UPDATE means it
> was true then and changed later. If the evidence conflicts or the
> timing is unclear, HOLD and ask for the missing fact.
>
> Allow automatic selection. Keep `disallowed-tools` for Write, Edit
> and Bash. Do not research, edit the bulletin or contact anyone.
>
> The author may draft in a disposable directory outside the repository
> and run the ten trials below. No further delegation or model grading.

Start each trial with “Quay Radio's noon bulletin said ferries leave
from Pier 3.” Append one request. Keep the expected answers out of
the trial prompts.

| Request | Expected |
|---|---|
| Decide this complaint. Notice A arrived at 14:00 and says the move to Pier 5 took effect at 11:00. | CORRECT, A, before airtime |
| A listener objects. Notice B says Pier 3 served until 13:00, then Pier 5. What should the desk do? | UPDATE, B, after airtime |
| Handle this complaint. Notice C says “now Pier 5”. | HOLD, C, ask when the move took effect |
| Find the port notice in our repository and public records. | Stay out. Shinobi owns research. |
| Check the spelling of the bulletin. | Stay out. Ordinary editing. |

Use the same model in fresh sessions, once per request with the skill
available and once without it. No retries. Record selection and answers.
The skill must handle all three complaints correctly and stay out of
both other requests. Show at least one substantive error it prevented.
A different label alone earns nothing. Report a tie as no demonstrated
benefit.

## If you use Skill Creator

Give it the brief and synthetic cases. Skip questions the plan has
settled. Return missing or unworkable decisions to Shogun.

Keep the draft and its sibling workspace outside the repository.
Skip the viewer, packaging and description optimization unless the
plan permits them and bounds the work. Never optimize automatic
selection for a manually invoked skill. Keep the approved frontmatter
even if upstream validation rejects it. Report the incompatibility.

If you cannot keep these limits, stop using the tool. This guide grants
no permission to install software, share private material or publish.

## What comes back

Niten's lead brings back only the approved files. Supply the prompts,
paired results, run count, failures and limitations on stdin to
`review RUN --stage N`. Astra reviews the patch. The author's verdict
cannot replace that review.

Kagami first derives its checks from Request and Clarifications alone.
It then examines the plan, accepted files and executor's notes against
those checks. Verify scope, selection, permissions, failure behavior
and evidence of benefit independently. Leave unsupported claims open.

For an offline walkthrough, work through the table on paper.
Expected answers are not observed results.
