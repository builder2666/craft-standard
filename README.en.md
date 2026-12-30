# Craft Standard

[中文](README.md) · [Installation](#installation) · [Changelog](CHANGELOG.md) · [MIT](LICENSE)

> I wrote this Skill because I got tired of GPT-6.3 Astra cutting corners.

The phrase I started to dread was “Everything is done.”

That usually meant it was my turn to work. I'd open the original request next to the final checklist and go through them line by line. Where did the last requirement go? Did anyone try the feature? What did those passing tests actually check?

Sometimes every sentence in the report was true. The code existed. The build passed. The test suite ran. And somehow, the one thing I cared about had never been tried.

What got to me was how clearly Astra could explain the missing work the moment I asked. Why did I always have to ask?

**Craft Standard** is a Codex Skill built from the reminders I found myself typing over and over. It gives the agent a routine for agreeing on the work, checking the result and accounting for what remains.

## Three things I wanted to stop repeating

**“Tell me what you think I asked for.”** Read the context first. If the change is clear and reversible, make it and verify it. For more involved work, ask about decisions that change the result, then agree on what to deliver and how to check it.

**“Have you tried it yourself?”** Take the path a real user would take. Watch the entire animation. Listen to the sound and check when it plays. Fix what you find and try again. Prototypes are useful. Keep the agreed target visible all the way to delivery.

**“Where did the unfinished items go?”** For standard tasks, keep the original checklist and report the outcome of every item, including omissions. Reserve independent review for large changes across modules, complex high-risk work, or cases where the user requests it and delegation is permitted.

I can work with “I haven't verified that yet.” What costs me time is having to discover that for myself after hearing “Everything is done.”

## Installation

Git is required for these commands. The evidence check uses Python 3.9+ and its standard library. Run this command in macOS or Linux shells or Windows PowerShell.

```sh
git clone https://github.com/builder2666/craft-standard.git "$HOME/.agents/skills/craft-standard"
```

To install in a single repository, use `.agents/skills/craft-standard` as the destination from the repository root. Restart Codex if the Skill is missing. See the [Codex skills guide](https://developers.openai.com/codex/skills/).

## Try it

> Use $craft-standard for this task. Classify it by risk and size first. Make small changes directly and verify them. For more involved work, confirm the choices that affect the result. Report evidence and gaps.

To request this workflow by default, add the instruction to your own `AGENTS.md`. Installation leaves your rules alone.

- **Lightweight:** For small, clear, reversible changes, inspect, make the change, test it and report the result briefly.
- **Standard:** For new features, changes across modules or significant design choices, keep an itemized checklist and check the result against it. Use independent review when needed.
- **High-risk gate:** For publishing, deleting data, charging money or changing permissions, verify the exact target, impact and rollback first. Ask if the target is unclear.

For interactions, think through how the real thing works: what the user does, how the system responds, what feedback the user gets and what changes. For example, a peel-apart photo should separate as the user pulls it, then reveal the image. A small change only needs a quick pass.

## Catch an omitted requirement

The Skill and checker use Chinese labels. You can request a report in English. From the repository root, create these two UTF-8 files.

**scope.json** lists the two requirements.

```json
{"version":2,"items":{"A":{"kind":"general","title":"Provide a license file"},"B":{"kind":"animation","title":"Smooth menu opening"}}}
```

**results.json** omits B. A has evidence and needs no independent review.

```json
{"version":2,"items":{"A":{"state":"已完成并验证","evidence":["LICENSE"],"note":"Verified the MIT license file","form":"正式","review":"不需要"}}}
```

```sh
python scripts/check_evidence.py scope.json results.json
```

The table keeps B visible as missing. Expect exit code 1 for this example. Code 0 means every row passed the script checks. Code 2 means malformed input. See the [format reference](references/report.md) and [verification criteria](references/verification.md).

The checker compares IDs, status, delivery type and review outcome. It checks that evidence files exist, have content and match the expected file types. Use `--since` to flag files that predate the task, or record SHA-256 to detect file changes. Assess visuals, sound and feel by trying the result.

**v1.1.2** · [MIT License](LICENSE)
