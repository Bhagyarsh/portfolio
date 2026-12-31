---
title: AI agent architectures: workflow, single agent or multi-agent?
date: 2026-12-29
tags: ai agents, llm
series: Agent architectures
part: 1
updated: 2026-12-30
seo_title: AI agent architectures: workflow, single or multi-agent?
description: A short map of eleven ways to arrange model calls and agents, and how to choose between workflows, a single agent and several agents.
---

Most of the choice comes down to one question: **who decides what happens next?** This series has eleven patterns, and this page is the map. Start with the simplest thing that could work, and add more only when it fails.[^effective]

| Type | Who decides the next step |
|---|---|
| Workflow | Your code. The steps are fixed in advance |
| Single agent | The model, one step at a time |
| Multi-agent | Several agents, which share or pass on the work |

<figure class="fig"><div class="plate"><img src="types.svg" width="360" height="336" alt="A workflow is fixed steps in a line. A single agent is one model that calls tools and reads the results, in a loop. In multi-agent, one agent hands work to several others." loading="lazy"></div><figcaption>The three types side by side.</figcaption></figure>

## How to choose

<figure class="fig"><div class="plate"><img src="choose.svg" width="360" height="468" alt="Four questions in order. If rules or a trained model can do the job, you don't need an LLM. If one call is enough, use one-shot. If the steps are known, use a workflow. If one agent can do it, use a single agent. Otherwise use several agents." loading="lazy"></div><figcaption>Ask in this order, and stop at the first yes.</figcaption></figure>

"Do the job" means often enough for your purpose. You only know that by trying it on real cases, so [measure before you move down](../single-agent-patterns/#how-to-measure-them).

## Do you need an LLM at all?

Ask this before picking a pattern. An LLM costs money on every call and can answer differently each time, so use something simpler when it does the job.

| Tool | Use it when | For example |
|---|---|---|
| Rules | You can write down the logic | Checking that an invoice total matches its lines |
| Classic ML | You have labelled rows and want a number or a label | Predicting which customers may leave |
| Deep learning | The input is images, sound or other raw data, and you have many examples | Spotting defects in product photos |
| LLM | The input is free text that rules can't cover, or you have to write text back | Answering questions from documents |

<figure class="fig"><div class="plate"><img src="tools.svg" width="360" height="298" alt="Start with rules. Move to classic ML when there are too many exceptions, to deep learning when the signals won't fit in columns, and to an LLM when the job is language." loading="lazy"></div><figcaption>Move down only for the reason on the arrow.</figcaption></figure>

On cost, speed and predictability they compare roughly like this:

| Tool | Cost to run | Speed | Predictability |
|---|---|---|---|
| Rules | Near zero | Fastest | Same answer every time, and you can see why |
| Classic ML | Very low | Fast | Same answer for the same input, sometimes wrong |
| Deep learning | Low to medium, often a GPU | Fast to medium | Same answer for the same input, hard to explain |
| LLM | Highest, paid per token or in GPUs | Slowest, often seconds | Can differ between runs |

These are typical cases, not measurements. A large model you train yourself can cost more than a small LLM, and building or training has its own cost.

Consider them in this order, and move to the next only for a reason you can point to:

1. **Start with rules.** Move on when the list of exceptions keeps growing, or you can't say what the rule is.
2. **Try classic ML** if you have past examples with the right answers. Move on when useful signals are hard to turn into columns, as with images or audio.
3. **Use deep learning** when the model has to learn those signals from raw data. It needs more data and compute.
4. **Use an LLM** when the job is language: varied wording, documents, or writing a reply. It also helps for a first version when you have no labelled data yet.

This is a rule of thumb, not a strict ladder. A text task can go straight to an LLM, and move to a small trained model later if cost or speed becomes a problem.

I didn't use an LLM to [predict chess puzzle difficulty](../chess-puzzle-difficulty/). Boosted trees and graph networks learned it from millions of rated puzzles. These can also sit inside an agent: a rule checks the model's output, or a small model picks the route.

## Prompt, RAG or fine-tuning?

If you do need an LLM, there are three ways to make it fit your job. Start with the prompt, and add the others for the problem they solve.

| Approach | Use it when | Cost | Watch out for |
|---|---|---|---|
| Better prompt | The model knows enough but answers the wrong way | Lowest | A long prompt is paid for on every call |
| RAG | It lacks facts: your documents, or data that changes | A search index, plus longer prompts | A bad search gives a bad answer |
| Fine-tuning | It has the facts but won't keep a format, tone or task, even with examples | Training data and training runs | Retraining when the job changes |

<figure class="fig"><div class="plate"><img src="adapt.svg" width="360" height="236" alt="RAG searches your documents and puts what it finds in the prompt, at every question. Fine-tuning trains the model on your examples once, before anyone asks." loading="lazy"></div><figcaption>RAG for what the model should know, fine-tuning for how it should behave.</figcaption></figure>

RAG (retrieval-augmented generation) searches your own material and puts what it finds in the prompt. Fine-tuning trains a model further on your examples. In short: **RAG for what the model should know, fine-tuning for how it should behave.** You can use both.

Before changing anything, collect some real questions with the answers you expect. Then you can tell whether a change [made it better](../single-agent-patterns/#how-to-measure-them).

## Workflows: your code decides

Use these when you can write the steps down. [Full post, with code](../workflow-patterns/).

| Pattern | What happens | Use when |
|---|---|---|
| [Chaining](../workflow-patterns/#chaining-one-step-feeds-the-next) | Each step feeds the next | Fixed stages |
| [Routing](../workflow-patterns/#routing-pick-one-path) | A label picks one path | Different kinds of input |
| [Parallel steps](../workflow-patterns/#parallel-steps-run-together-then-combine) | Calls run together and are combined | Independent checks |

## Single agent: the model decides

Use these when the next step depends on what the last one found. [Full post, with code](../single-agent-patterns/).

| Pattern | What happens | Use when |
|---|---|---|
| [ReAct](../single-agent-patterns/#react-act-look-repeat) | Act, look at the result, repeat | Short jobs that change as you go |
| [Plan-and-execute](../single-agent-patterns/#plan-and-execute-think-first) | Plan the steps, then carry them out | Longer jobs with clear steps |
| [Reflection](../single-agent-patterns/#reflection-try-criticise-retry) | Try, criticise, retry | Answers you can check |

## Multi-agent: agents share the work

Use these when you can name what one agent gets wrong that a second would fix. [Full post, with code](../multi-agent-patterns/).

| Pattern | What happens | Use when |
|---|---|---|
| [Handoff](../multi-agent-patterns/#handoff-pass-the-job-on) | One agent passes the job to another | Different kinds of request |
| [Orchestrator and workers](../multi-agent-patterns/#orchestrator-and-workers-split-the-work) | One splits the job, others do the parts | Independent things to look into |
| [Generator and verifier](../multi-agent-patterns/#generator-and-verifier-a-second-pair-of-eyes) | One writes, another checks | Work that can be checked |
| [Group chat](../multi-agent-patterns/#group-chat-everyone-talks) | Agents share one conversation | Roles that need to discuss |
| [Blackboard](../multi-agent-patterns/#blackboard-share-facts-not-messages) | Agents add to shared facts | Order not known in advance |

## Autonomy, cost and drawbacks

Autonomy is how much the model decides about what happens next. More of it lets a pattern handle jobs you couldn't write down in advance, and makes the cost and the path harder to predict.

| Pattern | Autonomy, calls | Drawback |
|---|---|---|
| One-shot | None. One call | No second chance |
| Chaining | Low. One per step | An early mistake carries through |
| Routing | Low. 1 to label, plus the chosen path | A wrong label |
| Parallel steps | Low. One per branch | Every branch costs, even when one would do |
| ReAct | High. One per step, up to a limit | Can wander, and the history grows |
| Plan-and-execute | High. Planning, plus a loop for each step | A bad first plan |
| Reflection | Medium. An attempt and a review each round | It may repeat its own blind spot |
| Handoff | High. Each agent's loop, up to a hop limit | Passing back and forth |
| Orchestrator and workers | High. Split, a loop per worker, combine | Parts that overlap or go missing |
| Generator and verifier | Medium. At least 2 per round | It can reject good work or accept bad |
| Group chat | High. One or more per turn, over a growing chat | Long, expensive chats |
| Blackboard | Medium. One per specialist that runs | Hard to follow what happened |

The levels are my own rough grouping. The actual cost depends on your model, prompts and step limits.

## They combine

These are building blocks. A workflow can call an agent in one of its steps, and an agent can use a workflow as a tool. There is [a short example of mixing them](../workflow-patterns/#mixing-them).

The "use when" column is a rule of thumb, not a measured result.

## Add-ons

These work with any of the patterns. They don't change who decides the next step.

| Add-on | What it does | Add it when |
|---|---|---|
| Evaluation | Measures whether it works | Always, from the start |
| Safety | Limits what an agent can touch and spend | It runs code or changes things |
| Human approval | A person checks before it acts | A mistake is hard to undo |
| Memory | Keeps facts between runs | It keeps relearning the same things |

For evaluation, there is [a script and a list of what to measure](../single-agent-patterns/#how-to-measure-them).

[^effective]: Anthropic makes the same point about starting simple in [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents).
