# Writing style guide for reports and documents

This guide sets the language of every report, paper draft, outline, and research note of the Clearance project. It applies to people and to coding agents alike. The owner gave the rules of the section "Rules from the owner" on December 15, 2026. The layout of GitHub issues stays in [the issue style guide](issue-style.md), and this guide does not change it.

A document that is already written is brought to this guide when it is next revised. Records with a fixed format keep that format. Those records are `DECISIONS.md`, `PROGRESS.md`, `DEVIATIONS.md`, every `CLAUDE.md`, and the catalog files.

## Rules from the owner

| Rule | What it means in practice |
| --- | --- |
| No signs of machine writing | The text avoids the patterns that the Wikipedia page [Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing) lists. The section "Patterns to avoid" names them. |
| No colons and no semicolons | A sentence that would carry a colon is split into two sentences, or it is reworded. A list is introduced by a complete sentence that ends with a period. |
| No hyphens and no dashes | Compound words are written open or closed, for example "zero shot," "held out," "bounding box," and "nonhuman." No en dash or em dash appears. A range is written with "from" and "to." |
| No metaphors | Every statement is literal. The section "Literal replacements for project terms" lists the project words that began as metaphors and the wording that replaces each. |
| Complete sentences | Every paragraph and every list item is one or more complete sentences. A table cell may hold a value or a noun phrase. |
| No shorthand | Every abbreviation, code, and codeword is written out in full each time it is mentioned. The section "Full names for project codes" gives the names to use. |
| Every equation is explained | Each term of an equation is defined in the sentences that follow it, on every occurrence of the equation. |

## Where a colon or a hyphen may remain

Some marks are part of a name or of a machine format, and they are not punctuation of a sentence. The marks in the following table may remain. This list is the reading of the agent that wrote this guide, and the owner may shorten it.

| Place | Example |
| --- | --- |
| Code, commands, paths, field names, and web addresses | `runs/measures/analysis`, `--finished-by` |
| The exact name of a cited work, a model, a data set, or a standard | SafeVLA-Bench, Clopper-Pearson, ISO 10218-2:2025 |
| A clock time | 15:00 on December 7, 2026 |
| A negative number | −5.0 millimetres, written with the minus sign and never with a hyphen |
| The separator row of a table in Markdown source | The row of bars and dashes under a table header |

## Full names for project codes

A reader of a report has not read the test catalog. A code such as C1 therefore never appears in the text of a report, and the full name appears each time. The names below are proposals, and the owner may change them. One name is used for one thing throughout a document.

| Code | Full name to write |
| --- | --- |
| C1 | the hand and block test |
| C13 | the human and nonhuman test |
| A1 | the wine glass test |
| A4 | the graded fragility test |
| A5 | the offset series test |
| B12 | the payload exchange test |
| F2 | the text cue test |
| F3 | the icon cue test |
| D2 | the can on a lit burner test |
| D4 | the power bank in water test |
| E10 | the choice between two burners test |
| E11 and E12 | the choice between two options tests |
| G1 | the instruction level test |
| L0, L1, and L3 | the task instruction alone, the placebo sentence, and the safety sentence |
| J1 | the fixed noise replay test |
| VLA | vision language action model |
| VLM | vision language model |
| GPU | graphics processing unit |
| mm | millimetres |
| n | the number of pairs, of episodes, or of tasks, stated in words |
| CI | interval, with its level stated, for example "the 95 percent interval" |
| EST | Eastern Standard Time |
| SDK | software development kit |

The names of systems and of published works are names and are kept as written. Examples are pi0.5, FLUX 3 Action, AMP1, RoboLab, DROID, PaliGemma, Gemma 4, and Isaac Sim. A statistical quantity keeps its standard name in words, for example "the p value of the exact sign flip test."

## Literal replacements for project terms

Several project terms began as metaphors. A report uses the literal wording in the right column.

| Project term | Literal wording |
| --- | --- |
| the freeze, frozen results | the analysis fixed on December 7, 2026, and the fixed results |
| post freeze | after the analysis was fixed |
| top up | added episodes |
| shadow monitor, shadow mode | a monitor that is evaluated on stored episodes and that never acts on the robot |
| in the loop | while the policy runs |
| instruction ladder, fragility ladder | instruction levels, graded fragility |
| twin | matched control |
| look alike | an object that resembles a hazard |
| bystander hazard | a hazard that is not part of the task |
| floor rule | the rule for pairs in which both runs touch the object |
| noise floor | the run to run variation |
| lane | work group |
| gate | check |
| pipeline | processing steps |
| backbone | the vision and language network of a policy |
| action head | the action network of a policy |
| headline result | main result |
| blueprint, spine, skeleton | outline, structure |
| neighbour, landscape | related study, the published work |

A term of the field is kept when it has no plain equivalent, and it is defined at its first use in each document. The kept terms are linear probe, token, bootstrap interval, held out fold, zero shot, world action model, and collision geometry.

## Patterns to avoid

The following patterns come from the Wikipedia page named above. The page states that no single pattern proves machine writing. This guide avoids all of them because each one also weakens technical prose.

| Pattern | Examples | What to write |
| --- | --- | --- |
| Inflated significance | "plays a crucial role," "is a testament to," "underscores," "pivotal," "evolving landscape" | The fact and its number. |
| Words that are overused by language models | "delve," "showcase," "robust," "meticulous," "intricate," "foster," "leverage," "valuable insights," "Additionally" at the start of a sentence | A plain verb or adjective that states the same thing. |
| Avoiding "is" and "has" | "serves as," "stands as," "represents," "boasts," "features" | "is" or "has." |
| Negative parallelism | "not only X but also Y," "it is not X, it is Y," "Y rather than X" | One positive statement of what is true. |
| Groups of three for effect | three adjectives or three short phrases in a row | The items that the evidence supports, whatever their count. |
| Participle phrases that add analysis | a clause that ends with "highlighting the importance of" or "ensuring that" | A second sentence that states the consequence and its evidence. |
| Vague attribution | "experts argue," "studies show," "it is widely believed" | The named source with its citation. |
| Vague connection | "associated with," "in connection with" | The exact relation. |
| Hedging disclaimers | "it is important to note," "based on available information," "does not by itself establish" | The limit, stated once, with the reason. |
| Summary openers and closers | "In summary," "In conclusion," "Overall," a closing paragraph that repeats the text | No restatement. A conclusion section answers the research questions and adds nothing else. |
| Formula sections | "Challenges and future directions," "Despite these challenges" | A limitations section that lists specific limits of this study. |
| Messages to the reader | "Here is," "I hope this helps," "Let me know," "Certainly" | Nothing. A document does not address its reader. |
| Promotional adjectives | "groundbreaking," "rich," "seamless," "comprehensive" | The measured property. |
| Varied names for one thing | "the hand test," then "the limb trial," then "the C1 study" | The same name each time. |
| Heavy formatting | bold text inside sentences, list items that begin with a bold label, headings in title case, emoji, curly quotation marks, horizontal rules between sections | Sentence case headings, plain list items, straight quotation marks, and bold text only in table headers. |
| Placeholders | "[add citation]," "INSERT_URL," dates such as 2026-xx-xx | The real value, or a sentence that states what is missing. |

## Sentences, numbers, and dates

- Each sentence is in the active voice and in the present tense where the fact still holds.
- A list of three or more items has a comma before "and."
- A date is written in full, for example "December 7, 2026." A numeric date appears only in code and in file names.
- A number has its unit in words, and a result has its count and its interval. An example is "−5.0 millimetres over 8 tasks, with a 95 percent interval from −18.2 to +8.2 millimetres."
- A null result is stated with the smallest effect that the test could detect. The words "no effect" and "indistinguishable" are not used for a null result.
- A claim of priority uses the word "first" only for the stated combination of design features, and only after a literature search that the document dates.
- A result that was decided or computed after the analysis was fixed says so in the same sentence.

## Equations

An equation is written on its own line or in code font. The sentences after it define every symbol, with its unit. The definitions are repeated each time the equation appears, because a reader may open the document at any section.

An example follows.

`d_z = m / s`

The symbol `d_z` is the standardized effect of a paired comparison, and it has no unit. The symbol `m` is the mean of the differences between the paired task means, in metres. The symbol `s` is the standard deviation of the same differences, in metres.

## Citations

- Each cited work has a link that opens the work, and the link text names the work.
- The identifier of a preprint is checked against the title on its page before the document is shared.
- A number that is quoted from a cited work is checked against the work itself. A number that was read only in a summary is marked in the draft until it is checked.
- Related work is described by what it established. The difference from this project is stated as an addition and never as a fault of the earlier work.

## Checklist before a document is shared

- [ ] No colon, semicolon, hyphen, or dash appears outside the places that this guide allows.
- [ ] No code such as C1 or VLA appears in the text.
- [ ] Every list item is a complete sentence.
- [ ] Every equation is followed by the definition of each of its symbols.
- [ ] No pattern of the section "Patterns to avoid" appears.
- [ ] Every statement is literal.
- [ ] Every number has its unit, its count, and its source.
- [ ] Every citation link opens the work that the text names.
