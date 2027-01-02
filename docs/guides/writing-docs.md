# Writing docs

kiln generates repositories and checks that they keep to one standard. A page
about it is only useful if someone can read it and act on it. This guide shows
how kiln's pages should sound, so that every writer, person or agent, aims at
the same thing. Read it before you write or rewrite a page.

## Who we write for

Picture a developer who is good at their job and has never seen kiln. They
arrive with a question, often from a search or a link, and may read only the
page you are writing. So a page has to stand on its own: the reader should not
need to know kiln's words, its history or its other pages to follow it.

Agents read the same pages. They need the exact rules and they get them, after
the explanation and not instead of it.

## How it should sound

- **Say why before what.** Start with the problem or the question, then give the
  answer, then the rules. Finish the reason: say what would go wrong, not only
  that something is harder. If the reason sits in a note further down, such as
  a story's **Settled** note, open with it and do not say it twice.
- **Write as you would explain it to a colleague.** Use whole sentences that
  follow from one another. Keep lists for things that really are lists.
- **Say who does what.** Write "kiln rewrites the file", not "the file is
  rewritten".
- **Use ordinary words, and explain kiln's own.** Where a page first uses a word
  such as *archetype*, *drift* or *seeded*, say what it means in a few words,
  right there. You can also link to [kiln's words](terms.md), but a link alone
  makes the reader leave the page.
- **Call the reader "you"** when they are the one acting, and keep to it.
- **Show an example** where a rule is hard to picture, and the exact syntax
  where you first mention a command or an argument:
  `task kiln:upgrade -- <ref>`.
- **Draw it** when the reader must hold several connected parts in their head. A
  diagram supports the text and never replaces it.
- **Describe today.** What changed, and when, belongs in git, in a decision
  record's context or in a spec.
- **Put exceptions last.** The common case comes first and stands by itself.
- **Never let a summary promise more than the rules below it.** If a failed
  upgrade is undone unless you pass `--force`, the introduction says "by
  default" or names the exception.

Friendly does not mean chatty, and readable does not mean longer. There are no
jokes, no selling and no padding. If a sentence adds nothing the reader needs,
delete it. If a page is already clear, leave it alone.

## What each kind of page looks like

The reader meets the parts of a page in this order.

| Page | What the reader meets, in order |
| -- | -- |
| README | What kiln does for you, the shortest way to try it, then where to go next |
| Guide | The task, a worked example, then the variations |
| Architecture | The idea in a few paragraphs, a diagram where it helps, how it works, then the details and exceptions |
| Reference | A short plain summary at the top of each section, then the complete rules and tables |
| Runbook | When you need it, what you will have at the end, then the steps, each with what you should see |
| Decision | The situation and the problem, what we decided, what it costs us, and what else we considered |
| Epic | What this part of kiln is for and why it exists, then its features |
| Feature | The problem, what the feature does about it, then its stories |
| Story | Who needs what and why, in a few sentences, then the acceptance list |
| Release | What the release means for someone using kiln, then its scope and criteria |

On epic, feature and release pages the introduction comes first, then the
metadata table and the derived table, which kiln builds from the features or
stories below the page. Leave the tables, IDs, states, dates and keys exactly as
they are, because kiln builds the spec board, the status page in
[docs/specs/index.md](../specs/index.md), from them.

Each acceptance line is a whole sentence. It says who acts and what happens, and
it gives the order and the exceptions where they matter. Leave out internal
detail that changes nothing for the reader, both here and in introductions. A
`## Design` section and the architecture pages are where that detail belongs.

A story that is already closed is different, because its acceptance records what
was promised. You may make a line clearer, but it must not promise more or less
than it did. If the code does something the line never promised, say so in the
story's introduction.

A feature whose work is finished keeps its explanation. When you close it,
remove only the notes that served the person or agent who built it: build steps,
code and progress notes.

A rewrite keeps every rule, number, command, path and rejected alternative, or
moves it to a page you link to. It promises nothing new: where the page and the
code disagree, the code is right about what happens, and you report the
disagreement instead of fixing it in the text. Keep heading anchors, or update
every link to them, because other pages link to them.

## Before and after

Each "before" is text from one of kiln's own pages before its rewrite. Each
"after" says the same thing in the voice above.

### A decision

`docs/adr/ADR-0006.md`, under `## Decision`, before:

```text
Kiln generates and commits the workflows and local composite actions. CI runs
committed `task` entrypoints with locked dependencies and never applies a
generated change. It runs the kiln pinned by `[kiln] ref`, read-only, in its own
environment, outside the repository's lock. `[ci] release` selects the
[release mode](../reference/standard-repo.md#9-configuration).
```

After:

> **Context.** Every repository kiln makes needs CI, and kiln writes it. If CI
> produced the workflows while it ran, or ran whatever kiln was newest, one bad
> kiln release could break many repositories at once. If kiln were an ordinary
> locked dependency, it and the repository would have to agree on every shared
> library.
>
> **Decision.** kiln writes the workflows and local actions, and you commit
> them. CI only runs them: it calls the committed `task` commands with locked
> dependencies and never applies a change to a generated file. To check the
> repository, it runs the version of kiln named in `[kiln] ref`, read-only, in
> an environment of its own, so kiln's libraries never meet the repository's.
> The `[ci] release` key chooses the
> [release mode](../reference/standard-repo.md#9-configuration).

The "after" opens with the problem, so the choice has a reason.

### A feature

`docs/specs/epics/E31-E40/E35-ci/F35.1-one-workflow-and-its-stages.md`, the
paragraph under its derived table, before:

```text
Every generated repository has one workflow, `ci.yml`, with the same stages in
the same order and one required check, `ci-ok`. Only what runs under each `task`
differs between archetypes. [CI](../../../../architecture/ci.md) describes the
stages and the jobs.
```

After:

> Repositories of different kinds need different checks. If each had its own set
> of workflows, you would have to relearn CI in every one, and branch protection
> would need a list of job names that changes as packages come and go. So kiln
> gives every repository the same single workflow, `ci.yml`, with the same
> stages in the same order. You require one check, `ci-ok`, and nothing else.
> What differs between archetypes (kinds of repository) is only the work each
> `task` command does. [CI](../architecture/ci.md) describes the stages and the
> jobs.

### A story

Story S33.4.4, in
`docs/specs/epics/E31-E40/E33-generator-core/F33.4-ownership-and-drift.md`,
before:

```text
A second `[importlinter]` section breaks the file, so kiln does not append one.
```

After:

> A repository may already have its own `.importlinter` file. kiln needs to add
> rules to it, but the format allows only one `[importlinter]` section, and a
> second one would break the file. So when the file has content that kiln has
> not marked as its own, kiln writes nothing at all. Its `core.block-unfenced`
> error says how to mark kiln's part and how to approve the change.

It now says who has the problem and what happens to them, not only what breaks.

### A reference section

`docs/reference/standard-repo.md`, section 1, before:

```text
`sync` is in every archetype. It installs what the lock files list and prunes
the toolchain caches inside the repository; off CI it re-locks when a manifest
changed: `uv.lock` from `pyproject.toml`, `pnpm-lock.yaml` from `package.json`.
Run it after any pull or lock change, as often as you like. `setup` is `sync`
plus the repository's own `extra_refs.setup` steps. `clean` removes everything
the repository can regenerate: build outputs, tool caches, the docs site, and
the installed environments and their caches. It asks first (`--yes` skips the
question), and `task setup` or `task sync` restores the environments afterwards.
Nothing in CI calls `clean`; a script that does must pass `--yes`.
```

After:

> Three commands look after what is installed on your machine: `sync` brings it
> up to date, `setup` prepares a fresh checkout and `clean` throws it away.
> Every archetype has `sync`.
>
> - **`task sync`** installs what the lock files list and prunes the tool caches
>   inside the repository. Outside CI it first re-locks if a manifest changed
>   (`uv.lock` from `pyproject.toml`, `pnpm-lock.yaml` from `package.json`).
>   Run it after a pull or a lock change, as often as you like.
> - **`task setup`** is `sync` plus the repository's own `extra_refs.setup`
>   steps.
> - **`task clean`** removes everything you can regenerate: build outputs, tool
>   caches, the docs site, and the installed environments and their caches. It
>   asks first; `--yes` skips the question. `task setup` or `task sync` brings
>   the environments back. CI never calls `clean`, and a script that does must
>   pass `--yes`.

### A runbook step

`docs/runbooks/upgrading-a-repo.md`, step 2, before:

```text
1. Run `task kiln:upgrade -- <ref>`, where `<ref>` is a branch, a tag or a full
   commit SHA. Without one it follows the branch recorded as `track`. It moves
   the pin, applies, then runs `task setup`, `task format` and
   `task validate`.
```

After:

> 1. Run `task kiln:upgrade -- <ref>`. The `<ref>` is the kiln you want: a
>    branch, a tag or a full commit SHA. If you leave it out, kiln follows the
>    branch recorded as `track`. kiln moves the pin (the kiln version the
>    repository uses), applies that version's files, then runs `task setup`,
>    `task format` and `task validate`. You should see the old and new ref and
>    the list of changes. If nothing changed, you see `already up to date`.

## Words and habits to avoid

| Avoid | Write instead |
| -- | -- |
| "is rewritten", "is refused" with no one doing it | Name who does it: "kiln refuses the apply" |
| "leverage", "utilise", "facilitate" | "use", "help" |
| "robust", "seamless", "powerful", "comprehensive" | What it does, or nothing |
| "simply", "just", "obviously", "of course" | Delete the word |
| "Note that", "It is important to note" | The point itself |
| "in order to", "due to the fact that" | "to", "because" |
| "canonical", "normative" where a reader meets it first | "the one that counts", or "the rules" |
| A word of kiln's own, unexplained | A short explanation, or a link to [kiln's words](terms.md) |
| Two names for one thing | The one name in [kiln's words](terms.md) |
| Clauses strung together with semicolons | Separate sentences |
| "The old command is gone", "now", "previously" | What is true today |
| A list of fragments standing in for an explanation | Whole sentences |
| "See above", "as mentioned earlier" | A link to the section |
| A rule with no reason | The reason, in one sentence, then the rule |
| An exception before the common case | The common case first |

## Checking your page

1. Read it as the developer above. Can they say what the page is about, why it
   matters and what to do next, without opening another page?
1. For a feature or a command, answer three questions from the page alone. What
   problem does it solve? What happens to my work if it fails? What does each
   option change, and what does it leave alone? If you have to guess or read
   twice, revise the page.
1. Compare the introduction with the rules, one claim at a time. Does it leave
   out an exception?
1. If you rewrote a page, compare it with the old one. Is every rule, number,
   command and path still there or linked, and is nothing new promised?
1. Where you are unsure of a fact, check the code. If it is still unclear,
   report it instead of guessing.
1. Cut each sentence that adds nothing.
1. Run `task docs:build`. It fails on a broken link. After adding a page, run
   `task docs:generate` first so it appears in the navigation.
