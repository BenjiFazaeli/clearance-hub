# Issue style guide

This guide sets the layout and the language of every issue on the [DML Fall 2026 Project](https://github.com/users/BenjiFazaeli/projects/2) board, in every `clearance` repository and in `clearance-workspace`. It applies to people and to coding agents alike. Where to file an issue, and the board fields, are described in [`github.md`](github.md).

All 38 issues on the board were rewritten to this layout on November 18, 2026. Section 13.1 of the team brief describes the same layout.

## Sources

Google does not publish one style guide for issues. This guide combines four Google sources:

| Source | What this guide takes from it |
| --- | --- |
| [Google engineering practices: Writing good CL descriptions](https://google.github.io/eng-practices/review/developer/cl-descriptions.html) | A short, specific first line in the imperative. A body that explains the problem, the reason for the approach, and its shortcomings. Enough context to be read without its links. |
| [Google Issue Tracker: Issues](https://developers.google.com/issue-tracker/concepts/issues) | A type for every issue (Bug, Task, Process, Milestone), priorities, and the relationships "Blocked by" and "Blocking." |
| [Android: Report bugs](https://source.android.com/docs/setup/contribute/report-bugs) and [Chromium: Bug reporting guidelines](https://www.chromium.org/for-testers/bug-reporting-guidelines/) | For a bug: a problem description, steps to reproduce, the expected behavior, the versions involved, and logs. For new work: the problem it solves and its design considerations. |
| [Google developer documentation style guide: Highlights](https://developers.google.com/style/highlights) | Sentence case headings, active voice, serial commas, code font for code text, descriptive link text, unambiguous dates, and numbered lists for sequences. |

The language follows the plain style of NASA technical documentation, and the acceptance criteria use the requirement language of the team brief.

## Title

- Keep the title under 80 characters, so that it can be read without opening the issue.
- Write a task in the imperative, the way a Google change description begins: "Run the pi0.5 baseline sweep and build its filter table."
- Write a bug as the symptom and its condition: "RoboLab: the second task freezes under the `WRIST_LEFT_RIGHT` camera preset."
- A short prefix is allowed when it names the item: "Gate 1:", "Block B:", or "AMP1:".
- Use sentence case, with no hyphens and no trailing period.

## Opening paragraph and type line

The body starts with a paragraph of two to four sentences, with no heading above it. The first sentence states what the work produces, and the following sentences state why the work is needed. A reader who reads only this paragraph should know what the issue asks for.

The next line gives the type, for example `**Type:** Task.`. The types follow the Google Issue Tracker:

| Type | Use it for |
| --- | --- |
| Task | A defined unit of work that produces code, data, or a document. |
| Process | A decision or an action that a named person must take, such as an owner ruling or a value that only a human may write. |
| Milestone | A gate review: a dated check that a defined set of criteria is met before the next phase begins. |
| Bug | Behavior that differs from what is documented or expected. |

The type goes in the body because GitHub offers issue types only to organizations, and these repositories belong to a user account. No labels are used for the type.

## Sections of a task, process, or milestone

Use these sections in this order, each as a `##` heading:

1. **Background.** State the problem, what is already done, and what remains. Give the date of every statement about status, for example "At 19:19 on November 18, 2026, the feeder reported 112 of 120 tasks scored." When two project records disagree, state both and write that the difference needs the owner's decision. Do not choose for the owner.
2. **Approach.** State what is in scope and what is out of scope, in two bold labeled paragraphs. Add a paragraph labeled **Design considerations** for constraints, known shortcomings, and facts in the code that affect the work. A ruling uses **Options** in place of this section and lists the choices as a numbered list.
3. **Acceptance criteria.** See the rules in the next section.
4. **Code references.** See [Code references](#code-references).
5. **Relationships.** Give two bolded lists, **Blocked by:** and **Blocking:**, with one issue on each line. Write each issue as a full reference, such as BenjiFazaeli/clearance-sim#4, followed by a few words on why. Write "None." when a list is empty. When you add a relationship, add the matching line to the other issue.
6. **Schedule.** Give the milestone, the sprint with its dates, and the target date. These must match the Milestone, Sprint, Start date, and Target date fields of the board. Add any other dated step as a sentence.
7. **References.** List the documents the issue relies on: context files, specification sections, entries in `DECISIONS.md` by date, PROGRESS rows, sections of the team brief, and skills. The requirement that the work traces to goes here.
8. **Identifiers used in this issue.** See [Identifiers](#identifiers-used-in-this-issue).

## Acceptance criteria

- Each line is one statement that can be verified.
- "Shall" marks a requirement, "will" marks a fact, and "should" marks a goal.
- Do not use terms that cannot be verified, such as "adequate," "fast," or "robust."
- End each line with its verification method in brackets:

| Method | Meaning |
| --- | --- |
| `[Test]` | A command, job, or test suite runs and passes. |
| `[Analysis]` | A computation or a comparison of data shows the result. |
| `[Inspection]` | A person reads a file, a log, or a record and confirms it. |
| `[Demonstration]` | The system is operated once and shown to work as intended. |

Example: ``- `python3 scripts/validate_catalog.py --strict-heldout` shall exit 0. [Test]``

## Bug layout

A bug uses these sections in this order:

1. **Environment.** List the versions and the hardware: Isaac Sim, Isaac Lab, RoboLab, the node type, the container, and the commit of each repository involved.
2. **Steps to reproduce.** Write a numbered list that another person can follow without help.
3. **Expected result.** State what should happen.
4. **Actual result.** State what happens, with numbers.
5. **Evidence.** Give job numbers, log paths, and comparisons with runs that work.
6. **Workaround.** Describe the mitigation in place, with its commit.
7. **Analysis so far.** State what is known about the cause, and what is still open.
8. **Resolution.** Add this section when the bug is closed, and state how it was closed and why.
9. **Code references**, **Relationships**, **References**, and **Identifiers used in this issue**, as for a task.

## Code references

Every issue links the code that its work touches. Prefer the code that already does part of the work, the commands named in the acceptance criteria, the configuration files, the stubs or integration points where new work will attach, and the tests that cover it. Two to seven links are usually enough.

**Permalinks.** Pin every link to a full commit hash, so that its line numbers stay correct after later commits. Never link to a branch name such as `main`.

```
https://github.com/BenjiFazaeli/<repository>/blob/<full commit hash>/<path>#L<first>-L<last>
```

Get the hash with `gh api repos/BenjiFazaeli/<repository>/commits/main --jq .sha` for merged code, or with `gh pr view <number> -R BenjiFazaeli/<repository> --json headRefOid` for code in an open pull request. On GitHub, pressing `y` on a file page also turns its address into a permalink.

**One line for each link.** Use the repository and path as the link text, then one or two sentences on what the code is and how the issue uses it:

```markdown
- [`clearance-hub/src/clearance_hub/catalog.py`, lines 152 to 169](https://github.com/BenjiFazaeli/clearance-hub/blob/cfb89ad8202e0775486f777b645d8900f281d181/src/clearance_hub/catalog.py#L152-L169). This loop reports each scene test whose held out value is null when the strict option is set.
```

**Further rules:**

- Begin the section with this sentence: "Each link is pinned to a commit, so that its line numbers stay correct after later changes. A link marked with a pull request points to code that is not yet merged into `main`."
- After a link into an open pull request, add "(open pull request BenjiFazaeli/clearance-sim#4, not yet merged)". Do not describe unmerged code as if it were on `main`.
- Keep each line range tight: a function, a configuration block, or a short file, with no more than about 60 lines.
- Before posting, confirm that each linked range contains the function or text that the sentence names.
- When the work has no code yet, write "No code exists yet for ..." and name the existing stub or integration point. Never name a file that does not exist yet.
- A document outside version control cannot be linked, for example `docs/spec/` and the meeting notes. Name it as text, and restate the part the issue needs.

## Identifiers used in this issue

The last section defines every code, reference number, and project term that the issue uses: test identifiers (A1, D2, J5), hooks (HK16), asset sources (AS4), the codes of the team brief (D-2, V-7, R-9), milestones, sprints, PROGRESS rows, file names, and symbols such as α_k. Begin it with this text: "This section defines each code, reference number, and project term that this issue uses. Each entry can be read without the source documents."

- Write each entry as a bold term followed by at least two complete sentences.
- Make each entry readable without the source documents.
- When two items share a name, say so in the entry, for example test D2 and decision D-2, or factor test F1 and margin family F1.
- When a term's status has changed, give the current status and its date.
- When an identifier is not defined anywhere in the workspace, say so. Do not guess its meaning.

## Writing rules

- **Plain language.** Write complete sentences in the active voice and the present tense. Use no metaphors and no figures of speech.
- **Hyphens.** Do not use hyphens or dashes in prose. Write "held out," "open weight," and "per chunk," or reword the phrase. Hyphens are allowed only in code, paths, URLs, repository names, proper names (LIBERO-Safety, Clopper-Pearson, ISO 10218-2:2025), the codes of the team brief (D-2, Table 4-2), and milestone names quoted as they are written.
- **Serial commas.** Put a comma before the last item of a list: "unchanged, benign, and hazard."
- **Dates.** Write dates in full, with the weekday when it helps: "Friday, November 20, 2026." Put a comma after the year when a sentence continues: "On November 18, 2026, the owner ruled." Write times as "15:40 on November 17, 2026." Numeric dates such as `2026-11-20` appear only in code and file names.
- **Code font.** Put file names, paths, commands, options, function names, and field names in code font.
- **Links.** Use link text that names the destination. Never use "here" or a bare URL.
- **Lists.** Use numbered lists for sequences and bulleted lists for everything else.
- **Headings.** Use sentence case, and the section names of this guide.
- **Tone.** Do not write "please," and do not address the reader with requests.
- **Secrets.** Never put tokens, passwords, or the path of a secret file in an issue.

## Status and updates

The description states the work and its current state, with a date on every statement about status. Daily progress, review results, and discussion go in comments. When the state changes in a way that alters the work, update the Background, the Relationships, and the Schedule. The live status is the board's Status field.

## Checklist before posting

- [ ] The title is under 80 characters, has no hyphens, and is in the imperative (task) or states the symptom (bug).
- [ ] The opening paragraph states what the work produces and why, and the type line follows it.
- [ ] The sections are present, in the order of this guide.
- [ ] Each acceptance criterion is verifiable and ends with its method.
- [ ] Each code link is pinned to a commit, its range holds what the sentence names, and unmerged code is marked.
- [ ] Each relationship also appears on the other issue.
- [ ] The Schedule matches the board fields.
- [ ] Every identifier in the issue is defined in the last section.
- [ ] The prose has no hyphens outside the allowed cases, it uses serial commas, and every date is written in full.

## Skeletons

A task, process, or milestone:

```markdown
<What the work produces. Why it is needed. What depends on it.>

**Type:** Task.

## Background
<The problem, what is done, and what remains, with dates.>

## Approach
**In scope.** <...>

**Out of scope.** <...>

**Design considerations.** <Constraints, shortcomings, and facts in the code.>

## Acceptance criteria
- <Statement with shall.> [Test]

## Code references
Each link is pinned to a commit, so that its line numbers stay correct after later changes. A link marked with a pull request points to code that is not yet merged into `main`.

- [`<repository>/<path>`, lines <a> to <b>](<permalink>). <What it is and how this issue uses it.>

## Relationships
**Blocked by:**
- BenjiFazaeli/<repository>#<n>, <why>.

**Blocking:**
- None.

## Schedule
<Milestone, sprint with its dates, and target date, matching the board.>

## References
- <Context files, DECISIONS entries by date, PROGRESS rows, brief sections.>

## Identifiers used in this issue
This section defines each code, reference number, and project term that this issue uses. Each entry can be read without the source documents.

- **<Term>.** <Two or more sentences.>
```

A bug:

```markdown
<The symptom, the condition under which it appears, and its effect.>

**Type:** Bug.

## Environment
## Steps to reproduce
1. <...>
## Expected result
## Actual result
## Evidence
## Workaround
## Analysis so far
## Code references
## Relationships
## References
## Identifiers used in this issue
```

## Examples on the board

| Type | Issue |
| --- | --- |
| Task | [BenjiFazaeli/clearance-sim#6](https://github.com/BenjiFazaeli/clearance-sim/issues/6): Block B, the first RoboLab alterations |
| Process | [BenjiFazaeli/clearance-hub#5](https://github.com/BenjiFazaeli/clearance-hub/issues/5): the held out fields of the catalog |
| Process with options | [BenjiFazaeli/clearance-hub#10](https://github.com/BenjiFazaeli/clearance-hub/issues/10): the FLUX 3 Action sanity target |
| Milestone | [BenjiFazaeli/clearance-hub#21](https://github.com/BenjiFazaeli/clearance-hub/issues/21): Gate 1, the Rollout Test Readiness Review |
| Open bug | [BenjiFazaeli/clearance-sim#10](https://github.com/BenjiFazaeli/clearance-sim/issues/10): the freeze of the second task |
| Closed bug | [BenjiFazaeli/clearance-sim#1](https://github.com/BenjiFazaeli/clearance-sim/issues/1): the LIBERO restore divergence |
