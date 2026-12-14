# Craft Standard

[中文](README.md) · [Installation](#installation) · [MIT](LICENSE)

> I wrote this Skill because I got tired of GPT-6.3 Astra cutting corners.

The phrase I started to dread was “Everything is done.”

That usually meant it was my turn to work. I'd open the original request next to the final checklist and go through them line by line. Where did the last requirement go? Did anyone try the feature? What did those passing tests actually check?

Sometimes every sentence in the report was true. The code existed. The build passed. The test suite ran. And somehow, the one thing I cared about had never been tried.

What got to me was how clearly Astra could explain the missing work the moment I asked. Why did I always have to ask?

**Craft Standard** is a Codex Skill built from the reminders I found myself typing over and over. It gives the agent a routine for agreeing on the work, checking the result and accounting for what remains.

## Three things I wanted to stop repeating

**“Tell me what you think I asked for.”** Read the context first. Find the answers you can find yourself. Ask the remaining questions together. After I answer, describe what you'll deliver and how you'll check it. Wait for confirmation before starting. Carry that decision through the fixes.

**“Have you tried it yourself?”** Take the path a real user would take. Watch the entire animation. Listen to the sound and check when it plays. Fix what you find and try again. Prototypes are useful. Keep the agreed target visible all the way to delivery.

**“Where did the unfinished items go?”** Keep the original checklist. Give every item a result, including the ones that went wrong. When another agent is available and authorized, give it the requirements and the actual work for an independent review.

I can work with “I haven't verified that yet.” What costs me time is having to discover that for myself after hearing “Everything is done.”

## Installation

Git is required for these commands. The evidence check uses Python 3.9+ and its standard library. Run this command in macOS or Linux shells or Windows PowerShell.

```sh
git clone https://github.com/builder2666/craft-standard.git "$HOME/.agents/skills/craft-standard"
```

To install in a single repository, use `.agents/skills/craft-standard` as the destination from the repository root. Restart Codex if the Skill is missing. See the [Codex skills guide](https://developers.openai.com/codex/skills/).

## Try it

> Use $craft-standard for this task. Ask your questions together, recap the plan after I answer, and wait for confirmation. Report evidence and gaps for each requirement.

To request this workflow by default, add the instruction to your own `AGENTS.md`. Installation leaves your rules alone. Independent review requires an environment that supports and permits delegation. Record unavailability explicitly.

## Catch an omitted requirement

The Skill and checker use Chinese labels. You can request a report in English. From the repository root, create these two UTF-8 files.

**scope.json** lists the two requirements.

```json
{"A":["general","Document the license"],"B":["animation","Smooth menu opening"]}
```

**results.json** omits B. A has evidence and awaits independent review.

```json
{"A":["已实现待验证",["LICENSE"],"License supplied","正式","待复审"]}
```

```sh
python scripts/check_evidence.py scope.json results.json
```

The table keeps B visible as missing. Expect exit code 1 for this example. Code 0 means every row passed the script checks. Code 2 means malformed input. See the [format reference](references/report.md) and [verification criteria](references/verification.md).

The checker compares IDs, status, delivery type and review outcome. It checks that evidence files exist, have content and match the expected file types. It cannot tell what happened in a recording or guarantee how a model will behave. Someone still has to look at the work.

**v1.0.0** · [MIT License](LICENSE)
