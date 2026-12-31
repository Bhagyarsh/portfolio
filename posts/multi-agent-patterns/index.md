---
title: Multi-agent patterns with code: handoff, orchestrator and more
date: 2026-12-29
updated: 2026-12-31
tags: ai agents, llm, python
series: Agent architectures
part: 4
seo_title: Multi-agent patterns with code: handoff to blackboard
seo_description: Five multi-agent patterns with code in Python, Go, TypeScript and Rust: handoff, orchestrator-workers, generator-verifier, group chat, blackboard.
description: Five ways to make AI agents work together (handoff, orchestrator and workers, generator and verifier, group chat, blackboard), in Python, Go, TypeScript and Rust.
---

[One agent goes a long way](../single-agent-patterns/). This part is about what to try when it doesn't.

The job is the same as in the single-agent post: **a small codebase has a failing test, and it has to pass.** Here an *agent* is one model loop with its own instructions and tools, such as its ReAct loop. In the code it is an ordinary function, so each pattern is only the part that connects them.

<figure class="fig"><div class="plate"><img class="wide" src="overview.svg" width="662" height="640" alt="Six panels: one agent, then five multi-agent patterns. Handoff, orchestrator and workers, generator and verifier, group chat, and blackboard." loading="lazy"></div><figcaption>The whole post in one picture.</figcaption></figure>

Each pattern comes in plain code first, then with a library: [LangGraph](https://github.com/langchain-ai/langgraph) for Python and TypeScript, the [AI SDK](https://github.com/vercel/ai) for TypeScript, [Eino](https://github.com/cloudwego/eino) for Go and [graph-flow](https://github.com/a-agmon/rs-graph-llm) for Rust. The plain version is the whole idea, so read that one first.

## When one agent is enough

More agents mean more model calls. Anthropic reported that in their data, agents used about 4 times the tokens of a chat, and multi-agent systems about 15 times.[^research] The same article says most coding tasks have less to do in parallel than research does.

So split only when you can name the problem it fixes:

- One agent has so many tools or instructions that it picks the wrong ones.
- Parts of the job don't depend on each other and could run at the same time.
- The checker needs to look without having seen how the work was done.

## Handoff: pass the job on

One agent works at a time. It either answers, or names who should take over and leaves a note.

<figure class="fig"><div class="plate"><img class="wide" src="handoff.svg" width="570" height="112" alt="A triage agent reads the failure and passes the job to a code fixer, which can pass it on to a test fixer." loading="lazy"></div><figcaption>Only one agent is active. The note is all the next one gets (an example run).</figcaption></figure>

=== "Python"

    === "handoff.py"

        ```python title="handoff.py"
        def handoff(task, agents, start, max_hops=5):
            name, notes = start, [task]
            for _ in range(max_hops):
                # {"answer": ...} or {"to": ..., "note": ...}
                reply = agents[name](notes)
                if "answer" in reply:
                    return reply["answer"]
                name = reply["to"]
                notes.append(reply["note"])
            return None  # passed around too long
        ```

    === "handoff_langgraph.py"

        ```python title="handoff_langgraph.py"
        from operator import add
        from typing import Annotated, TypedDict

        from langgraph.graph import END, START, StateGraph
        from langgraph.types import Command


        class State(TypedDict):
            notes: Annotated[list, add]
            hops: int
            answer: str | None


        def handoff_graph(task, agents, start, max_hops=5):
            def node(name):
                def run(state):
                    reply = agents[name](state["notes"])
                    hops = state["hops"] + 1
                    if "answer" in reply:
                        return Command(goto=END, update={"answer": reply["answer"]})
                    # Command updates the state and picks the next node
                    return Command(goto=reply["to"] if hops < max_hops else END,
                                   update={"notes": [reply["note"]], "hops": hops})
                return run

            graph = StateGraph(State)
            for name in agents:
                graph.add_node(name, node(name), destinations=(*agents, END))
            graph.add_edge(START, start)
            final = graph.compile().invoke(
                {"notes": [task], "hops": 0, "answer": None},
                {"recursion_limit": max_hops + 2})
            return final["answer"]
        ```

=== "Go"

    === "handoff.go"

        ```go title="handoff.go"
        package agent

        // A reply with no To is the final answer.
        type Reply struct{ To, Note, Answer string }

        func Handoff(task string, agents map[string]func(notes []string) Reply,
        	start string, maxHops int) (string, bool) {
        	name, notes := start, []string{task}
        	for range maxHops {
        		reply := agents[name](notes)
        		if reply.To == "" {
        			return reply.Answer, true
        		}
        		name = reply.To
        		notes = append(notes, reply.Note)
        	}
        	return "", false // passed around too long
        }
        ```

    === "handoff_eino.go"

        ```go title="handoff_eino.go"
        package agent

        import (
        	"context"

        	"github.com/cloudwego/eino/compose"
        )

        type HandoffState struct {
        	Name  string
        	Notes []string
        	Reply Reply
        }

        func HandoffGraph(ctx context.Context, task string,
        	agents map[string]func(notes []string) Reply,
        	start string, maxHops int) (string, error) {
        	g := compose.NewGraph[HandoffState, HandoffState]()
        	ends := map[string]bool{compose.END: true}
        	for name := range agents {
        		ends[name] = true
        	}
        	next := func(_ context.Context, s HandoffState) (string, error) {
        		if s.Reply.To == "" {
        			return compose.END, nil
        		}
        		return s.Reply.To, nil
        	}
        	for name, agent := range agents {
        		run := func(_ context.Context, s HandoffState) (HandoffState, error) {
        			s.Reply = agent(s.Notes)
        			if s.Reply.To != "" {
        				s.Notes = append(s.Notes, s.Reply.Note)
        			}
        			return s, nil
        		}
        		g.AddLambdaNode(name, compose.InvokableLambda(run))
        	}
        	// a branch can only point at nodes that already exist
        	for name := range agents {
        		g.AddBranch(name, compose.NewGraphBranch(next, ends))
        	}
        	g.AddEdge(compose.START, start)

        	run, err := g.Compile(ctx, compose.WithMaxRunSteps(maxHops))
        	if err != nil {
        		return "", err
        	}
        	final, err := run.Invoke(ctx, HandoffState{Notes: []string{task}})
        	return final.Reply.Answer, err // too many hops is an error
        }
        ```

=== "TypeScript"

    === "handoff.ts"

        ```typescript title="handoff.ts"
        export type Reply = { answer: string } | { to: string; note: string };
        export type Agent = (notes: string[]) => Promise<Reply>;

        export async function handoff(
          task: string, agents: Record<string, Agent>, start: string, maxHops = 5,
        ) {
          let name = start;
          const notes = [task];
          for (let i = 0; i < maxHops; i++) {
            const reply = await agents[name](notes);
            if ("answer" in reply) return reply.answer;
            name = reply.to;
            notes.push(reply.note);
          }
          return null; // passed around too long
        }
        ```

    === "handoff_langgraph.ts"

        ```typescript title="handoff_langgraph.ts"
        import { Annotation, Command, END, START, StateGraph } from "@langchain/langgraph";
        import type { Agent } from "./handoff.ts";

        const State = Annotation.Root({
          notes: Annotation<string[]>({ reducer: (a, b) => a.concat(b), default: () => [] }),
          hops: Annotation<number>(),
          answer: Annotation<string | null>(),
        });

        export async function handoffGraph(
          task: string, agents: Record<string, Agent>, start: string, maxHops = 5,
        ) {
          const ends = [...Object.keys(agents), END];
          const graph = new StateGraph(State);
          for (const [name, agent] of Object.entries(agents)) {
            graph.addNode(name, async (s: typeof State.State) => {
              const reply = await agent(s.notes);
              if ("answer" in reply) {
                return new Command({ goto: END, update: { answer: reply.answer } });
              }
              // Command updates the state and picks the next node
              const hops = s.hops + 1;
              return new Command({
                goto: hops < maxHops ? reply.to : END,
                update: { notes: [reply.note], hops },
              });
            }, { ends });
          }
          graph.addEdge(START, start as typeof START);

          const final = await graph.compile().invoke(
            { notes: [task], hops: 0, answer: null },
            { recursionLimit: maxHops + 2 },
          );
          return final.answer;
        }
        ```

    === "handoff_ai_sdk.ts"

        ```typescript title="handoff_ai_sdk.ts"
        import { generateText, jsonSchema, tool, type LanguageModel } from "ai";

        export async function handoffAiSdk(
          task: string, model: LanguageModel,
          agents: Record<string, string>, // name to instructions
          start: string, maxHops = 5,
        ) {
          // no execute function, so the SDK stops and hands us the call
          const transfer = tool({
            description: "Pass the job to another agent",
            inputSchema: jsonSchema<{ to: string; note: string }>({
              type: "object",
              properties: {
                to: { type: "string", enum: Object.keys(agents) },
                note: { type: "string" },
              },
              required: ["to", "note"],
            }),
          });

          let name = start;
          const notes = [task];
          for (let i = 0; i < maxHops; i++) {
            const { text, toolCalls } = await generateText({
              model, system: agents[name], prompt: notes.join("\n"),
              tools: { transfer },
            });
            const call = toolCalls[0];
            if (!call) return text;
            if (call.dynamic) return null; // not a valid transfer
            name = call.input.to;
            notes.push(call.input.note);
          }
          return null;
        }
        ```

=== "Rust"

    === "handoff.rs"

        ```rust title="handoff.rs"
        use std::collections::HashMap;

        pub enum Reply {
            Answer(String),
            To { agent: String, note: String },
        }

        pub fn handoff(
            task: &str,
            agents: &HashMap<&str, fn(&[String]) -> Reply>,
            start: &str,
            max_hops: usize,
        ) -> Option<String> {
            let mut name = start.to_string();
            let mut notes = vec![task.to_string()];
            for _ in 0..max_hops {
                match agents[name.as_str()](&notes) {
                    Reply::Answer(answer) => return Some(answer),
                    Reply::To { agent, note } => {
                        name = agent;
                        notes.push(note);
                    }
                }
            }
            None // passed around too long
        }
        ```

    === "handoff_graph_flow.rs"

        ```rust title="handoff_graph_flow.rs"
        use std::sync::Arc;

        use async_trait::async_trait;
        use graph_flow::{
            Context, ExecutionStatus, GraphBuilder, NextAction, Result, Session, Task,
            TaskResult,
        };

        use crate::handoff::Reply;

        pub type Run = Arc<dyn Fn(&[String]) -> Reply + Send + Sync>;

        struct Agent(&'static str, Run);

        #[async_trait]
        impl Task for Agent {
            fn id(&self) -> &str {
                self.0
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let mut notes: Vec<String> = context.get("notes").unwrap_or_default();
                let next = match (self.1)(&notes) {
                    Reply::Answer(answer) => {
                        context.set("answer", answer)?;
                        NextAction::End
                    }
                    Reply::To { agent, note } => {
                        notes.push(note);
                        context.set("notes", notes)?;
                        NextAction::GoTo(agent) // jump to that agent's task
                    }
                };
                Ok(TaskResult::new(None, next))
            }
        }

        pub async fn handoff_graph(
            task: &str,
            agents: Vec<(&'static str, Run)>,
            start: &str,
            max_hops: usize,
        ) -> Result<Option<String>> {
            let mut builder = GraphBuilder::new("handoff");
            for (name, run) in agents {
                builder = builder.add_task(Arc::new(Agent(name, run)));
            }
            let graph = builder.build()?;

            let mut session = Session::new_from_task("run".to_string(), start);
            session.context.set("notes", vec![task])?;
            // a jump pauses the run, so each call is one agent
            for _ in 0..max_hops {
                let result = graph.execute_session(&mut session).await?;
                if matches!(result.status, ExecutionStatus::Completed) {
                    break;
                }
            }
            Ok(session.context.get("answer"))
        }
        ```

In the AI SDK version an agent is only its instructions, and passing the job on is a tool call.

It suits jobs where you only learn who is needed after looking. The risk is that agents pass the job back and forth, so set a limit on hops. A thin note also loses what the last agent learned.

## Orchestrator and workers: split the work

One agent breaks the job into parts, workers do them side by side, and the orchestrator puts the results together.[^effective]

<figure class="fig"><div class="plate"><img class="wide" src="orchestrator.svg" width="560" height="312" alt="An orchestrator splits the job between three workers that run side by side, then combines what they found." loading="lazy"></div><figcaption>The workers only read. Their findings come back to one place (an example run).</figcaption></figure>

=== "Python"

    === "orchestrator.py"

        ```python title="orchestrator.py"
        from concurrent.futures import ThreadPoolExecutor


        def orchestrate(task, split, worker, combine):
            parts = split(task)  # decided at run time
            with ThreadPoolExecutor(max_workers=4) as pool:
                results = list(pool.map(worker, parts))
            return combine(task, results)
        ```

    === "orchestrator_langgraph.py"

        ```python title="orchestrator_langgraph.py"
        from operator import add
        from typing import Annotated, TypedDict

        from langgraph.graph import END, START, StateGraph
        from langgraph.types import Send


        class State(TypedDict):
            results: Annotated[list, add]
            answer: str


        def orchestrate_graph(task, split, worker, combine):
            def fan_out(state):
                # one worker run for each part
                return [Send("work", part) for part in split(task)]

            graph = StateGraph(State)
            graph.add_node("work", lambda part: {"results": [worker(part)]})
            graph.add_node("combine",
                           lambda s: {"answer": combine(task, s["results"])})
            graph.add_conditional_edges(START, fan_out, ["work"])
            graph.add_edge("work", "combine")
            graph.add_edge("combine", END)
            final = graph.compile().invoke({"results": []},
                                           {"max_concurrency": 4})
            return final["answer"]
        ```

=== "Go"

    === "orchestrator.go"

        ```go title="orchestrator.go"
        package agent

        import "sync"

        func Orchestrate(task string,
        	split func(task string) []string,
        	worker func(part string) string,
        	combine func(task string, results []string) string,
        ) string {
        	parts := split(task) // decided at run time
        	results := make([]string, len(parts))
        	var wg sync.WaitGroup
        	for i, part := range parts {
        		wg.Add(1)
        		go func() {
        			defer wg.Done()
        			results[i] = worker(part) // each writes its own slot
        		}()
        	}
        	wg.Wait()
        	return combine(task, results)
        }
        ```

    === "orchestrator_eino.go"

        ```go title="orchestrator_eino.go"
        package agent

        import (
        	"context"

        	"github.com/cloudwego/eino/compose"
        )

        func OrchestrateChain(ctx context.Context, task string,
        	split func(task string) []string,
        	worker func(part string) string,
        	combine func(task string, results []string) string,
        ) (string, error) {
        	// Orchestrate from the plain version runs the workers side by side.
        	plan := func(_ context.Context, task string) ([]string, error) {
        		return split(task), nil
        	}
        	work := func(_ context.Context, parts []string) ([]string, error) {
        		var results []string
        		Orchestrate(task,
        			func(string) []string { return parts }, worker,
        			func(_ string, r []string) string { results = r; return "" })
        		return results, nil
        	}
        	join := func(_ context.Context, results []string) (string, error) {
        		return combine(task, results), nil
        	}

        	chain := compose.NewChain[string, string]()
        	chain.AppendLambda(compose.InvokableLambda(plan)).
        		AppendLambda(compose.InvokableLambda(work)).
        		AppendLambda(compose.InvokableLambda(join))

        	run, err := chain.Compile(ctx)
        	if err != nil {
        		return "", err
        	}
        	return run.Invoke(ctx, task)
        }
        ```

=== "TypeScript"

    === "orchestrator.ts"

        ```typescript title="orchestrator.ts"
        export async function orchestrate(
          task: string,
          split: (task: string) => Promise<string[]>,
          worker: (part: string) => Promise<string>,
          combine: (task: string, results: string[]) => Promise<string>,
        ) {
          const parts = await split(task); // decided at run time
          const results = await Promise.all(parts.map((part) => worker(part)));
          return combine(task, results);
        }
        ```

    === "orchestrator_langgraph.ts"

        ```typescript title="orchestrator_langgraph.ts"
        import { Annotation, END, Send, START, StateGraph } from "@langchain/langgraph";

        const State = Annotation.Root({
          results: Annotation<string[]>({ reducer: (a, b) => a.concat(b), default: () => [] }),
          answer: Annotation<string>(),
        });

        export async function orchestrateGraph(
          task: string,
          split: (task: string) => Promise<string[]>,
          worker: (part: string) => Promise<string>,
          combine: (task: string, results: string[]) => Promise<string>,
        ) {
          const graph = new StateGraph(State)
            .addNode("work", async (s: { part: string }) => ({
              results: [await worker(s.part)],
            }))
            .addNode("combine", async (s) => ({ answer: await combine(task, s.results) }))
            // one worker run for each part
            .addConditionalEdges(START,
              async () => (await split(task)).map((part) => new Send("work", { part })),
              ["work"])
            .addEdge("work", "combine")
            .addEdge("combine", END);

          const final = await graph.compile().invoke({}, { maxConcurrency: 4 });
          return final.answer;
        }
        ```

    === "orchestrator_ai_sdk.ts"

        ```typescript title="orchestrator_ai_sdk.ts"
        import { generateText, jsonSchema, Output, type LanguageModel } from "ai";

        export async function orchestrateAiSdk(task: string, model: LanguageModel) {
          const { output: parts } = await generateText({
            model,
            output: Output.array({ element: jsonSchema<string>({ type: "string" }) }),
            prompt: `Split into independent things to look into: ${task}`,
          });
          const results = await Promise.all(parts.map(async (part) => {
            const { text } = await generateText({
              model, system: "Investigate. Do not edit anything.", prompt: part,
            });
            return text;
          }));
          const { text } = await generateText({
            model, prompt: `Task: ${task}\nFindings:\n${results.join("\n")}`,
          });
          return text;
        }
        ```

=== "Rust"

    === "orchestrator.rs"

        ```rust title="orchestrator.rs"
        use std::thread;

        pub fn orchestrate(
            task: &str,
            split: impl Fn(&str) -> Vec<String>,
            worker: impl Fn(&str) -> String + Sync,
            combine: impl Fn(&str, Vec<String>) -> String,
        ) -> String {
            let parts = split(task); // decided at run time
            let worker = &worker;
            let results = thread::scope(|s| {
                let running: Vec<_> = parts
                    .iter()
                    .map(|part| s.spawn(move || worker(part)))
                    .collect();
                running.into_iter().map(|t| t.join().unwrap()).collect()
            });
            combine(task, results)
        }
        ```

    === "orchestrator_graph_flow.rs"

        ```rust title="orchestrator_graph_flow.rs"
        use std::sync::Arc;
        use std::thread;

        use async_trait::async_trait;
        use graph_flow::{
            Context, GraphBuilder, NextAction, Result, Session, Task, TaskResult,
        };

        pub type Split = Arc<dyn Fn(&str) -> Vec<String> + Send + Sync>;
        pub type Worker = Arc<dyn Fn(&str) -> String + Send + Sync>;
        pub type Combine = Arc<dyn Fn(&str, Vec<String>) -> String + Send + Sync>;

        struct Plan(String, Split);
        struct Work(Worker);
        struct Join(String, Combine);

        fn next() -> Result<TaskResult> {
            Ok(TaskResult::new(None, NextAction::ContinueAndExecute))
        }

        #[async_trait]
        impl Task for Plan {
            fn id(&self) -> &str {
                "plan"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                context.set("parts", (self.1)(&self.0))?;
                next()
            }
        }

        #[async_trait]
        impl Task for Work {
            fn id(&self) -> &str {
                "work"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let parts: Vec<String> = context.get("parts").unwrap_or_default();
                let results: Vec<String> = thread::scope(|s| {
                    let running: Vec<_> = parts
                        .iter()
                        .map(|part| s.spawn(move || (self.0)(part)))
                        .collect();
                    running.into_iter().map(|t| t.join().unwrap()).collect()
                });
                context.set("results", results)?;
                next()
            }
        }

        #[async_trait]
        impl Task for Join {
            fn id(&self) -> &str {
                "join"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let results = context.get("results").unwrap_or_default();
                context.set("answer", (self.1)(&self.0, results))?;
                Ok(TaskResult::new(None, NextAction::End))
            }
        }

        pub async fn orchestrate_graph(
            task: &str,
            split: Split,
            worker: Worker,
            combine: Combine,
        ) -> Result<Option<String>> {
            let graph = GraphBuilder::new("orchestrate")
                .add_task(Arc::new(Plan(task.to_string(), split)))
                .add_task(Arc::new(Work(worker)))
                .add_task(Arc::new(Join(task.to_string(), combine)))
                .add_edge("plan", "work")
                .add_edge("work", "join")
                .build()?;

            let mut session = Session::new_from_task("run".to_string(), "plan");
            graph.execute_session(&mut session).await?;
            Ok(session.context.get("answer"))
        }
        ```

In Eino and graph-flow the graph only orders the three stages. The workers still run side by side in ordinary code, while LangGraph starts one node run for each part.

The workers here only investigate. Several agents editing the same files would overwrite each other, so keep the change itself in one place. The other risk is a vague split, where two workers do the same work and nobody does the rest.

## Generator and verifier: a second pair of eyes

One agent writes the fix. Another checks it, and sends back problems until there are none.[^effective]

<figure class="fig"><div class="plate"><img class="wide" src="verifier.svg" width="520" height="184" alt="A generator writes a fix, a separate verifier returns problems, and the work is done when there are none." loading="lazy"></div><figcaption>The verifier gets the change, not the generator's history (an example run).</figcaption></figure>

=== "Python"

    === "verifier.py"

        ```python title="verifier.py"
        def generate_and_verify(task, generator, verifier, max_rounds=3):
            problems = ""
            for _ in range(max_rounds):
                change = generator(task, problems)
                # sees the change, not how it was made
                problems = verifier(task, change)
                if not problems:
                    return change
            return None
        ```

    === "verifier_langgraph.py"

        ```python title="verifier_langgraph.py"
        from typing import TypedDict

        from langgraph.graph import END, START, StateGraph


        class State(TypedDict):
            change: str
            problems: str
            rounds: int


        def verify_graph(task, generator, verifier, max_rounds=3):
            def generate(state):
                return {"change": generator(task, state["problems"]),
                        "rounds": state["rounds"] + 1}

            def verify(state):
                return {"problems": verifier(task, state["change"])}

            def after_verify(state):
                done = not state["problems"] or state["rounds"] >= max_rounds
                return END if done else "generate"

            graph = StateGraph(State)
            graph.add_node("generate", generate)
            graph.add_node("verify", verify)
            graph.add_edge(START, "generate")
            graph.add_edge("generate", "verify")
            graph.add_conditional_edges("verify", after_verify, ["generate", END])
            final = graph.compile().invoke(
                {"change": "", "problems": "", "rounds": 0},
                {"recursion_limit": 2 * max_rounds + 2})
            return None if final["problems"] else final["change"]
        ```

=== "Go"

    === "verifier.go"

        ```go title="verifier.go"
        package agent

        func GenerateAndVerify(task string,
        	generator func(task, problems string) string,
        	verifier func(task, change string) string,
        	maxRounds int) (string, bool) {
        	problems := ""
        	for range maxRounds {
        		change := generator(task, problems)
        		// sees the change, not how it was made
        		problems = verifier(task, change)
        		if problems == "" {
        			return change, true
        		}
        	}
        	return "", false
        }
        ```

    === "verifier_eino.go"

        ```go title="verifier_eino.go"
        package agent

        import (
        	"context"

        	"github.com/cloudwego/eino/compose"
        )

        type VerifyState struct {
        	Change   string
        	Problems string
        	Rounds   int
        }

        func VerifyGraph(ctx context.Context, task string,
        	generator func(task, problems string) string,
        	verifier func(task, change string) string,
        	maxRounds int) (string, bool, error) {
        	generate := func(_ context.Context, s VerifyState) (VerifyState, error) {
        		s.Change = generator(task, s.Problems)
        		s.Rounds++
        		return s, nil
        	}
        	verify := func(_ context.Context, s VerifyState) (VerifyState, error) {
        		s.Problems = verifier(task, s.Change)
        		return s, nil
        	}
        	next := func(_ context.Context, s VerifyState) (string, error) {
        		if s.Problems == "" || s.Rounds >= maxRounds {
        			return compose.END, nil
        		}
        		return "generate", nil
        	}

        	g := compose.NewGraph[VerifyState, VerifyState]()
        	g.AddLambdaNode("generate", compose.InvokableLambda(generate))
        	g.AddLambdaNode("verify", compose.InvokableLambda(verify))
        	g.AddEdge(compose.START, "generate")
        	g.AddEdge("generate", "verify")
        	g.AddBranch("verify", compose.NewGraphBranch(next,
        		map[string]bool{"generate": true, compose.END: true}))

        	run, err := g.Compile(ctx, compose.WithMaxRunSteps(2*maxRounds+1))
        	if err != nil {
        		return "", false, err
        	}
        	final, err := run.Invoke(ctx, VerifyState{})
        	return final.Change, err == nil && final.Problems == "", err
        }
        ```

=== "TypeScript"

    === "verifier.ts"

        ```typescript title="verifier.ts"
        export async function generateAndVerify(
          task: string,
          generator: (task: string, problems: string) => Promise<string>,
          verifier: (task: string, change: string) => Promise<string>,
          maxRounds = 3,
        ) {
          let problems = "";
          for (let i = 0; i < maxRounds; i++) {
            const change = await generator(task, problems);
            // sees the change, not how it was made
            problems = await verifier(task, change);
            if (!problems) return change;
          }
          return null;
        }
        ```

    === "verifier_langgraph.ts"

        ```typescript title="verifier_langgraph.ts"
        import { Annotation, END, START, StateGraph } from "@langchain/langgraph";

        const State = Annotation.Root({
          change: Annotation<string>(),
          problems: Annotation<string>(),
          rounds: Annotation<number>(),
        });

        export async function verifyGraph(
          task: string,
          generator: (task: string, problems: string) => Promise<string>,
          verifier: (task: string, change: string) => Promise<string>,
          maxRounds = 3,
        ) {
          const graph = new StateGraph(State)
            .addNode("generate", async (s) => ({
              change: await generator(task, s.problems), rounds: s.rounds + 1,
            }))
            .addNode("verify", async (s) => ({ problems: await verifier(task, s.change) }))
            .addEdge(START, "generate")
            .addEdge("generate", "verify")
            .addConditionalEdges("verify",
              (s) => (!s.problems || s.rounds >= maxRounds ? END : "generate"),
              ["generate", END]);

          const final = await graph.compile().invoke(
            { change: "", problems: "", rounds: 0 },
            { recursionLimit: 2 * maxRounds + 2 },
          );
          return final.problems ? null : final.change;
        }
        ```

    === "verifier_ai_sdk.ts"

        ```typescript title="verifier_ai_sdk.ts"
        import { generateText, jsonSchema, Output, type LanguageModel } from "ai";

        export async function verifyAiSdk(
          task: string, generator: LanguageModel, verifier: LanguageModel,
          maxRounds = 3,
        ) {
          let problems: string[] = [];
          for (let i = 0; i < maxRounds; i++) {
            const { text: change } = await generateText({
              model: generator,
              prompt: `Task: ${task}\nFix these:\n${problems.join("\n")}`,
            });
            // a separate call that never sees the generator's messages
            ({ output: problems } = await generateText({
              model: verifier,
              system: "List what is wrong. Return an empty list if nothing is.",
              output: Output.array({ element: jsonSchema<string>({ type: "string" }) }),
              prompt: `Task: ${task}\nChange: ${change}`,
            }));
            if (problems.length === 0) return change;
          }
          return null;
        }
        ```

=== "Rust"

    === "verifier.rs"

        ```rust title="verifier.rs"
        pub fn generate_and_verify(
            task: &str,
            generator: &mut impl FnMut(&str, &str) -> String,
            verifier: &mut impl FnMut(&str, &str) -> String,
            max_rounds: usize,
        ) -> Option<String> {
            let mut problems = String::new();
            for _ in 0..max_rounds {
                let change = generator(task, &problems);
                // sees the change, not how it was made
                problems = verifier(task, &change);
                if problems.is_empty() {
                    return Some(change);
                }
            }
            None
        }
        ```

    === "verifier_graph_flow.rs"

        ```rust title="verifier_graph_flow.rs"
        use std::sync::Arc;

        use async_trait::async_trait;
        use graph_flow::{
            Context, GraphBuilder, NextAction, Result, Session, Task, TaskResult,
        };

        // (task, problems) for the generator, (task, change) for the verifier
        pub type Run = Arc<dyn Fn(&str, &str) -> String + Send + Sync>;

        struct Generate(String, Run);
        struct Verify(String, Run, usize);

        #[async_trait]
        impl Task for Generate {
            fn id(&self) -> &str {
                "generate"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let problems: String = context.get("problems").unwrap_or_default();
                context.set("change", (self.1)(&self.0, &problems))?;
                Ok(TaskResult::new(None, NextAction::ContinueAndExecute))
            }
        }

        #[async_trait]
        impl Task for Verify {
            fn id(&self) -> &str {
                "verify"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let change: String = context.get("change").unwrap_or_default();
                let problems = (self.1)(&self.0, &change);
                let rounds = context.get::<usize>("rounds").unwrap_or(0) + 1;
                context.set("rounds", rounds)?;
                context.set("passed", problems.is_empty())?;
                let next = if problems.is_empty() || rounds >= self.2 {
                    NextAction::End
                } else {
                    NextAction::ContinueAndExecute
                };
                context.set("problems", problems)?;
                Ok(TaskResult::new(None, next))
            }
        }

        pub async fn verify_graph(
            task: &str,
            generator: Run,
            verifier: Run,
            max_rounds: usize,
        ) -> Result<Option<String>> {
            let graph = GraphBuilder::new("verify")
                .add_task(Arc::new(Generate(task.to_string(), generator)))
                .add_task(Arc::new(Verify(task.to_string(), verifier, max_rounds)))
                .add_edge("generate", "verify")
                .add_edge("verify", "generate")
                .build()?;

            let mut session = Session::new_from_task("run".to_string(), "generate");
            graph.execute_session(&mut session).await?;
            let passed = session.context.get("passed").unwrap_or(false);
            Ok(session.context.get("change").filter(|_| passed))
        }
        ```

It looks like reflection in a single agent. The difference is that the verifier starts fresh, with its own instructions and tools, so it is less likely to accept the generator's reasoning. Give it something real to check with, such as running the tests and reading the diff. A test can also be made to pass by weakening it, which is worth checking for.

## Group chat: everyone talks

Several agents share one conversation, and a manager picks who speaks next.

<figure class="fig"><div class="plate"><img class="wide" src="group.svg" width="560" height="264" alt="A manager picks which agent speaks next, and every agent writes to one shared chat." loading="lazy"></div><figcaption>Every agent reads the whole chat before speaking (an example run).</figcaption></figure>

=== "Python"

    === "group_chat.py"

        ```python title="group_chat.py"
        def group_chat(task, agents, pick, max_turns=8):
            chat = [task]
            for _ in range(max_turns):
                name = pick(chat)  # who speaks next, or None to stop
                if name is None:
                    break
                chat.append(f"{name}: {agents[name](chat)}")
            return chat
        ```

    === "group_chat_langgraph.py"

        ```python title="group_chat_langgraph.py"
        from operator import add
        from typing import Annotated, TypedDict

        from langgraph.graph import END, START, StateGraph


        class State(TypedDict):
            chat: Annotated[list, add]
            turns: int


        def group_chat_graph(task, agents, pick, max_turns=8):
            def speaker(name):
                def run(state):
                    return {"chat": [f"{name}: {agents[name](state['chat'])}"],
                            "turns": state["turns"] + 1}
                return run

            def next_speaker(state):
                if state["turns"] >= max_turns:
                    return END
                return pick(state["chat"]) or END

            graph = StateGraph(State)
            graph.add_node("manager", lambda state: {})
            graph.add_edge(START, "manager")
            for name in agents:
                graph.add_node(name, speaker(name))
                graph.add_edge(name, "manager")
            graph.add_conditional_edges("manager", next_speaker, [*agents, END])
            final = graph.compile().invoke(
                {"chat": [task], "turns": 0},
                {"recursion_limit": 2 * max_turns + 2})
            return final["chat"]
        ```

=== "Go"

    === "group_chat.go"

        ```go title="group_chat.go"
        package agent

        func GroupChat(task string,
        	agents map[string]func(chat []string) string,
        	pick func(chat []string) string, // "" to stop
        	maxTurns int) []string {
        	chat := []string{task}
        	for range maxTurns {
        		name := pick(chat)
        		if name == "" {
        			break
        		}
        		chat = append(chat, name+": "+agents[name](chat))
        	}
        	return chat
        }
        ```

    === "group_chat_eino.go"

        ```go title="group_chat_eino.go"
        package agent

        import (
        	"context"

        	"github.com/cloudwego/eino/compose"
        )

        type ChatState struct {
        	Chat  []string
        	Turns int
        }

        func GroupChatGraph(ctx context.Context, task string,
        	agents map[string]func(chat []string) string,
        	pick func(chat []string) string,
        	maxTurns int) ([]string, error) {
        	g := compose.NewGraph[ChatState, ChatState]()
        	manager := func(_ context.Context, s ChatState) (ChatState, error) {
        		return s, nil
        	}
        	g.AddLambdaNode("manager", compose.InvokableLambda(manager))
        	g.AddEdge(compose.START, "manager")

        	ends := map[string]bool{compose.END: true}
        	for name, agent := range agents {
        		speak := func(_ context.Context, s ChatState) (ChatState, error) {
        			s.Chat = append(s.Chat, name+": "+agent(s.Chat))
        			s.Turns++
        			return s, nil
        		}
        		g.AddLambdaNode(name, compose.InvokableLambda(speak))
        		g.AddEdge(name, "manager")
        		ends[name] = true
        	}
        	next := func(_ context.Context, s ChatState) (string, error) {
        		if s.Turns >= maxTurns {
        			return compose.END, nil
        		}
        		if name := pick(s.Chat); name != "" {
        			return name, nil
        		}
        		return compose.END, nil
        	}
        	g.AddBranch("manager", compose.NewGraphBranch(next, ends))

        	run, err := g.Compile(ctx, compose.WithMaxRunSteps(2*maxTurns+2))
        	if err != nil {
        		return nil, err
        	}
        	final, err := run.Invoke(ctx, ChatState{Chat: []string{task}})
        	return final.Chat, err
        }
        ```

=== "TypeScript"

    === "group_chat.ts"

        ```typescript title="group_chat.ts"
        export async function groupChat(
          task: string,
          agents: Record<string, (chat: string[]) => Promise<string>>,
          pick: (chat: string[]) => Promise<string | null>, // null to stop
          maxTurns = 8,
        ) {
          const chat = [task];
          for (let i = 0; i < maxTurns; i++) {
            const name = await pick(chat);
            if (name === null) break;
            chat.push(`${name}: ${await agents[name](chat)}`);
          }
          return chat;
        }
        ```

    === "group_chat_langgraph.ts"

        ```typescript title="group_chat_langgraph.ts"
        import { Annotation, END, START, StateGraph } from "@langchain/langgraph";

        const State = Annotation.Root({
          chat: Annotation<string[]>({ reducer: (a, b) => a.concat(b), default: () => [] }),
          turns: Annotation<number>(),
        });

        export async function groupChatGraph(
          task: string,
          agents: Record<string, (chat: string[]) => Promise<string>>,
          pick: (chat: string[]) => Promise<string | null>,
          maxTurns = 8,
        ) {
          const names = Object.keys(agents);
          const graph = new StateGraph(State);
          // node names are only known at run time
          const node = (name: string) => name as typeof START;
          graph.addNode("manager", () => ({}));
          graph.addEdge(START, node("manager"));
          for (const [name, agent] of Object.entries(agents)) {
            graph.addNode(name, async (s: typeof State.State) => ({
              chat: [`${name}: ${await agent(s.chat)}`], turns: s.turns + 1,
            }));
            graph.addEdge(node(name), node("manager"));
          }
          graph.addConditionalEdges(node("manager"), async (s) => {
            if (s.turns >= maxTurns) return END;
            return (await pick(s.chat)) ?? END;
          }, [...names.map(node), END]);

          const final = await graph.compile().invoke(
            { chat: [task], turns: 0 },
            { recursionLimit: 2 * maxTurns + 2 },
          );
          return final.chat;
        }
        ```

    === "group_chat_ai_sdk.ts"

        ```typescript title="group_chat_ai_sdk.ts"
        import { generateText, Output, type LanguageModel } from "ai";

        export async function groupChatAiSdk(
          task: string, model: LanguageModel,
          agents: Record<string, string>, // name to instructions
          maxTurns = 8,
        ) {
          const chat = [task];
          for (let i = 0; i < maxTurns; i++) {
            // the manager must answer with one of these
            const { output: name } = await generateText({
              model,
              output: Output.choice({ options: [...Object.keys(agents), "stop"] }),
              prompt: `Who should speak next?\n${chat.join("\n")}`,
            });
            if (name === "stop") break;
            const { text } = await generateText({
              model, system: agents[name], prompt: chat.join("\n"),
            });
            chat.push(`${name}: ${text}`);
          }
          return chat;
        }
        ```

=== "Rust"

    === "group_chat.rs"

        ```rust title="group_chat.rs"
        use std::collections::HashMap;

        pub fn group_chat(
            task: &str,
            agents: &HashMap<&str, fn(&[String]) -> String>,
            pick: &mut impl FnMut(&[String]) -> Option<String>, // None to stop
            max_turns: usize,
        ) -> Vec<String> {
            let mut chat = vec![task.to_string()];
            for _ in 0..max_turns {
                let Some(name) = pick(&chat) else { break };
                let message = agents[name.as_str()](&chat);
                chat.push(format!("{name}: {message}"));
            }
            chat
        }
        ```

    === "group_chat_graph_flow.rs"

        ```rust title="group_chat_graph_flow.rs"
        use std::sync::Arc;

        use async_trait::async_trait;
        use graph_flow::{
            Context, ExecutionStatus, GraphBuilder, NextAction, Result, Session, Task,
            TaskResult,
        };

        pub type Speak = Arc<dyn Fn(&[String]) -> String + Send + Sync>;
        pub type Pick = Arc<dyn Fn(&[String]) -> Option<String> + Send + Sync>;

        struct Manager(Pick, usize);
        struct Speaker(&'static str, Speak);

        #[async_trait]
        impl Task for Manager {
            fn id(&self) -> &str {
                "manager"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let chat: Vec<String> = context.get("chat").unwrap_or_default();
                // the chat also holds the task, hence the "less or equal"
                let pick = (chat.len() <= self.1).then(|| (self.0)(&chat)).flatten();
                let next = pick.map_or(NextAction::End, NextAction::GoTo);
                Ok(TaskResult::new(None, next))
            }
        }

        #[async_trait]
        impl Task for Speaker {
            fn id(&self) -> &str {
                self.0
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let mut chat: Vec<String> = context.get("chat").unwrap_or_default();
                let message = (self.1)(&chat);
                chat.push(format!("{}: {message}", self.0));
                context.set("chat", chat)?;
                let back = NextAction::GoTo("manager".to_string());
                Ok(TaskResult::new(None, back))
            }
        }

        pub async fn group_chat_graph(
            task: &str,
            agents: Vec<(&'static str, Speak)>,
            pick: Pick,
            max_turns: usize,
        ) -> Result<Vec<String>> {
            let mut builder =
                GraphBuilder::new("chat").add_task(Arc::new(Manager(pick, max_turns)));
            for (name, speak) in agents {
                builder = builder.add_task(Arc::new(Speaker(name, speak)));
            }
            let graph = builder.build()?;

            let mut session = Session::new_from_task("run".to_string(), "manager");
            session.context.set("chat", vec![task])?;
            // every jump pauses the run, so keep going until it ends
            loop {
                let result = graph.execute_session(&mut session).await?;
                if matches!(result.status, ExecutionStatus::Completed) {
                    break;
                }
            }
            Ok(session.context.get("chat").unwrap_or_default())
        }
        ```

It is useful when the roles need to react to each other. It is also costly: the chat grows with every turn and each speaker reads all of it. Agents can agree with each other politely and get nowhere, so keep the turn limit.

## Blackboard: share facts, not messages

There is no conversation. Agents read a shared set of facts, and each one adds to it when it can.

<figure class="fig"><div class="plate"><img class="wide" src="blackboard.svg" width="560" height="292" alt="Three specialists each add what they know to a shared blackboard when they are able to." loading="lazy"></div><figcaption>Who goes next follows from what is already on the board (an example run).</figcaption></figure>

=== "Python"

    === "blackboard.py"

        ```python title="blackboard.py"
        def blackboard(task, agents, max_rounds=8):
            board = {"task": task}
            for _ in range(max_rounds):
                # each agent is a pair: (can it help?, what it adds)
                ready = [act for can_help, act in agents if can_help(board)]
                if not ready:
                    break
                board.update(ready[0](board))
            return board.get("answer")
        ```

    === "blackboard_langgraph.py"

        ```python title="blackboard_langgraph.py"
        from operator import or_
        from typing import Annotated, TypedDict

        from langgraph.graph import END, START, StateGraph


        class State(TypedDict):
            board: Annotated[dict, or_]  # new facts are merged in
            rounds: int


        def blackboard_graph(task, agents, max_rounds=8):
            names = [f"agent{i}" for i in range(len(agents))]

            def node(act):
                return lambda state: {"board": act(state["board"]),
                                      "rounds": state["rounds"] + 1}

            def route(state):
                if state["rounds"] < max_rounds:
                    for name, (can_help, _) in zip(names, agents):
                        if can_help(state["board"]):
                            return name
                return END

            graph = StateGraph(State)
            for name, (_, act) in zip(names, agents):
                graph.add_node(name, node(act))
                graph.add_conditional_edges(name, route, [*names, END])
            graph.add_conditional_edges(START, route, [*names, END])
            final = graph.compile().invoke(
                {"board": {"task": task}, "rounds": 0},
                {"recursion_limit": max_rounds + 2})
            return final["board"].get("answer")
        ```

=== "Go"

    === "blackboard.go"

        ```go title="blackboard.go"
        package agent

        type Board map[string]string

        type Specialist struct {
        	CanHelp func(Board) bool
        	Act     func(Board) // writes what it adds
        }

        func Blackboard(task string, agents []Specialist, maxRounds int) (string, bool) {
        	board := Board{"task": task}
        rounds:
        	for range maxRounds {
        		for _, a := range agents {
        			if a.CanHelp(board) {
        				a.Act(board)
        				continue rounds
        			}
        		}
        		break // nobody can help
        	}
        	answer, ok := board["answer"]
        	return answer, ok
        }
        ```

    === "blackboard_eino.go"

        ```go title="blackboard_eino.go"
        package agent

        import (
        	"context"
        	"fmt"

        	"github.com/cloudwego/eino/compose"
        )

        type BoardState struct {
        	Board  Board
        	Rounds int
        }

        func BlackboardGraph(ctx context.Context, task string, agents []Specialist,
        	maxRounds int) (string, error) {
        	g := compose.NewGraph[BoardState, BoardState]()
        	control := func(_ context.Context, s BoardState) (BoardState, error) {
        		return s, nil
        	}
        	g.AddLambdaNode("control", compose.InvokableLambda(control))
        	g.AddEdge(compose.START, "control")

        	ends := map[string]bool{compose.END: true}
        	for i, a := range agents {
        		name := fmt.Sprint("agent", i)
        		act := func(_ context.Context, s BoardState) (BoardState, error) {
        			a.Act(s.Board)
        			s.Rounds++
        			return s, nil
        		}
        		g.AddLambdaNode(name, compose.InvokableLambda(act))
        		g.AddEdge(name, "control")
        		ends[name] = true
        	}
        	next := func(_ context.Context, s BoardState) (string, error) {
        		if s.Rounds < maxRounds {
        			for i, a := range agents {
        				if a.CanHelp(s.Board) {
        					return fmt.Sprint("agent", i), nil
        				}
        			}
        		}
        		return compose.END, nil
        	}
        	g.AddBranch("control", compose.NewGraphBranch(next, ends))

        	run, err := g.Compile(ctx, compose.WithMaxRunSteps(2*maxRounds+2))
        	if err != nil {
        		return "", err
        	}
        	final, err := run.Invoke(ctx, BoardState{Board: Board{"task": task}})
        	return final.Board["answer"], err
        }
        ```

=== "TypeScript"

    === "blackboard.ts"

        ```typescript title="blackboard.ts"
        export type Board = Record<string, string>;

        export type Specialist = {
          canHelp: (board: Board) => boolean;
          act: (board: Board) => Promise<Board>; // returns what it adds
        };

        export async function blackboard(
          task: string, agents: Specialist[], maxRounds = 8,
        ) {
          const board: Board = { task };
          for (let i = 0; i < maxRounds; i++) {
            const next = agents.find((a) => a.canHelp(board));
            if (!next) break; // nobody can help
            Object.assign(board, await next.act(board));
          }
          return board.answer ?? null;
        }
        ```

    === "blackboard_langgraph.ts"

        ```typescript title="blackboard_langgraph.ts"
        import { Annotation, END, START, StateGraph } from "@langchain/langgraph";
        import type { Board, Specialist } from "./blackboard.ts";

        const State = Annotation.Root({
          // new facts are merged in
          board: Annotation<Board>({ reducer: (a, b) => ({ ...a, ...b }), default: () => ({}) }),
          rounds: Annotation<number>(),
        });

        export async function blackboardGraph(
          task: string, agents: Specialist[], maxRounds = 8,
        ) {
          const names = agents.map((_, i) => `agent${i}`);
          const route = (s: typeof State.State) => {
            if (s.rounds >= maxRounds) return END;
            const i = agents.findIndex((a) => a.canHelp(s.board));
            return i < 0 ? END : names[i];
          };
          const graph = new StateGraph(State);
          const node = (name: string) => name as typeof START;
          agents.forEach((agent, i) => {
            graph.addNode(names[i], async (s: typeof State.State) => ({
              board: await agent.act(s.board), rounds: s.rounds + 1,
            }));
            graph.addConditionalEdges(node(names[i]), route, [...names.map(node), END]);
          });
          graph.addConditionalEdges(START, route, [...names.map(node), END]);

          const final = await graph.compile().invoke(
            { board: { task }, rounds: 0 },
            { recursionLimit: maxRounds + 2 },
          );
          return final.board.answer ?? null;
        }
        ```

    === "blackboard_ai_sdk.ts"

        ```typescript title="blackboard_ai_sdk.ts"
        import { generateText, type LanguageModel } from "ai";
        import type { Board } from "./blackboard.ts";

        type Role = {
          writes: string; // the fact this agent adds
          needs: string[]; // facts it must see first
          instructions: string;
        };

        export async function blackboardAiSdk(
          task: string, model: LanguageModel, roles: Role[], maxRounds = 8,
        ) {
          const board: Board = { task };
          for (let i = 0; i < maxRounds; i++) {
            const role = roles.find(
              (r) => !(r.writes in board) && r.needs.every((n) => n in board),
            );
            if (!role) break;
            const { text } = await generateText({
              model, system: role.instructions, prompt: JSON.stringify(board),
            });
            board[role.writes] = text;
          }
          return board.answer ?? null;
        }
        ```

=== "Rust"

    === "blackboard.rs"

        ```rust title="blackboard.rs"
        use std::collections::HashMap;

        pub type Board = HashMap<&'static str, String>;

        pub struct Specialist {
            pub can_help: fn(&Board) -> bool,
            pub act: fn(&mut Board), // writes what it adds
        }

        pub fn blackboard(
            task: &str,
            agents: &[Specialist],
            max_rounds: usize,
        ) -> Option<String> {
            let mut board = Board::from([("task", task.to_string())]);
            for _ in 0..max_rounds {
                match agents.iter().find(|a| (a.can_help)(&board)) {
                    Some(agent) => (agent.act)(&mut board),
                    None => break, // nobody can help
                }
            }
            board.remove("answer")
        }
        ```

    === "blackboard_graph_flow.rs"

        ```rust title="blackboard_graph_flow.rs"
        use std::sync::{Arc, Mutex};

        use async_trait::async_trait;
        use graph_flow::{
            Context, ExecutionStatus, GraphBuilder, NextAction, Result, Session, Task,
            TaskResult,
        };

        use crate::blackboard::{Board, Specialist};

        // the board lives in the task, shared with the caller
        struct Control(Arc<Mutex<Board>>, Vec<Specialist>, usize);

        #[async_trait]
        impl Task for Control {
            fn id(&self) -> &str {
                "control"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let mut board = self.0.lock().unwrap();
                let rounds: usize = context.get("rounds").unwrap_or(0);
                let ready = self.1.iter().find(|a| (a.can_help)(&board));
                let next = match ready {
                    Some(agent) if rounds < self.2 => {
                        (agent.act)(&mut board);
                        context.set("rounds", rounds + 1)?;
                        NextAction::GoTo("control".to_string())
                    }
                    _ => NextAction::End,
                };
                Ok(TaskResult::new(None, next))
            }
        }

        pub async fn blackboard_graph(
            task: &str,
            agents: Vec<Specialist>,
            max_rounds: usize,
        ) -> Result<Option<String>> {
            let board = Board::from([("task", task.to_string())]);
            let board = Arc::new(Mutex::new(board));
            let control = Control(board.clone(), agents, max_rounds);
            let graph = GraphBuilder::new("blackboard")
                .add_task(Arc::new(control))
                .build()?;

            let mut session = Session::new_from_task("run".to_string(), "control");
            loop {
                let result = graph.execute_session(&mut session).await?;
                if matches!(result.status, ExecutionStatus::Completed) {
                    break;
                }
            }
            let answer = board.lock().unwrap().remove("answer");
            Ok(answer)
        }
        ```

In the AI SDK version each specialist says which facts it needs and which one it writes, instead of having its own check function.

It suits jobs where the order isn't known in advance, and adding a specialist doesn't change the others. The hard part is writing each "can I help?" check. If one is wrong, an agent runs again and again, or never runs.

## Tools: give each agent only what its role needs

The basics are the same as for [one agent](../single-agent-patterns/#tools-what-the-agent-can-do): clear names, typed arguments and useful errors. With several agents, the extra question is who gets which tool.

| Role in this job | Tools it needs |
|---|---|
| Worker that investigates | Read files, run tests |
| Generator | Read and edit files, run tests |
| Verifier | Read the change, run tests. No editing |
| Orchestrator or manager | None of the file tools. It only hands out work |

A shorter list means fewer wrong picks, and a verifier that can't edit can't quietly fix what it was meant to judge.

## Safety: one agent can mislead another

Everything in [the single-agent rules](../single-agent-patterns/#safety-limit-what-it-can-touch) still applies to each agent. Sharing work adds new paths for mistakes:

- **Treat another agent's message as data, not an order.** If one agent reads text that carries hidden instructions, its note or result can pass them on.
- **Check permissions in the tool, not in the prompt.** A handoff note saying "approved" must not unlock anything.
- **Separate reading from acting.** Let the agent that reads untrusted text have no tools that change things.
- **Keep one writer.** Two agents editing the same files can undo each other's work.

<figure class="fig"><div class="plate"><img src="separate.svg" width="360" height="284" alt="Untrusted text goes to a reader agent that can't change anything. Its findings are treated as data by a single writer agent, and your code checks each edit." loading="lazy"></div><figcaption>The agent that reads strangers' text is not the one that can act.</figcaption></figure>

## When things fail

One agent's failure shouldn't end the whole job, or keep it running forever. Catch tool errors [as a single agent does](../single-agent-patterns/#when-things-fail), then set these:

| Pattern | What goes wrong | Set |
|---|---|---|
| Handoff | Passing back and forth | A hop limit |
| Orchestrator and workers | One worker crashes or hangs | A time limit per worker, and report which part is missing |
| Generator and verifier | The verifier never approves | A round limit, then hand the last attempt to a person |
| Group chat | Talk that goes nowhere | A turn limit, and stop when turns add nothing |
| Blackboard | An agent runs again and again | A limit on runs per agent |

Give the whole job one budget for time and money as well. Limits on each agent add up quickly.

## Tracing: see who did what

Use the [same kind of log](../single-agent-patterns/#tracing-see-what-happened), with a few more fields, so the runs of all agents read as one story:

| Also record | So you can see |
|---|---|
| Agent name on every line | Who did it |
| Which agent started this one | How the work was split |
| What was passed between them: the note, task or fact | Where information got lost or changed |
| Tokens and time per agent | Which agent costs the most |

Use one run id for the whole job, and give it to every agent. When a job fails, follow the messages between agents first: a thin or wrong note is easy to miss inside any one agent's log.

<figure class="fig"><div class="plate"><img src="story.svg" width="360" height="210" alt="An orchestrator starts two workers and a verifier. All share one run id, and the log records each agent, which one started it and what passed between them." loading="lazy"></div><figcaption>With one run id, the logs of every agent read as one story.</figcaption></figure>

## Is the second agent worth it?

Run your cases with one agent first. That is the baseline. Then run the multi-agent version on the same cases, with the same model, using the [script from the single-agent post](../single-agent-patterns/#how-to-measure-them). Count the cost of every agent. Keep the extra ones only if they solve more cases, or solve as many for less money or time.

When it does worse, read the runs and look for the usual failure of that pattern:

| Pattern | What to count |
|---|---|
| Handoff | Runs that hit the hop limit, and jobs passed to the wrong agent |
| Orchestrator and workers | Parts that overlap, and causes no worker looked at |
| Generator and verifier | Bad changes it accepted, and good ones it rejected |
| Group chat | Turns that add nothing new |
| Blackboard | Specialists that run repeatedly, or never |

To check a verifier by itself, give it changes you already know are good or bad and see how often it agrees with you.

## Which one to pick

These are rules of thumb. I haven't measured them:

| Pattern | Likely to suit | Likely problem |
|---|---|---|
| Handoff | Different kinds of request | Passing back and forth |
| Orchestrator and workers | Independent things to look into | Overlapping or missing parts |
| Generator and verifier | Work that can be checked | Extra cost for each round |
| Group chat | Roles that need to discuss | Long, expensive chats |
| Blackboard | Unknown order of steps | Hard to follow what happens |

Autonomy is how much the models decide about what happens next. More of it handles jobs you couldn't write down in advance, and makes the cost harder to predict. The levels are rough, and calls are per job:

| Pattern | Autonomy, calls |
|---|---|
| Handoff | High. Each agent's loop, up to a hop limit |
| Orchestrator and workers | High. Split, a loop per worker, combine |
| Generator and verifier | Medium. At least 2 per round |
| Group chat | High. One or more per turn, over a growing chat |
| Blackboard | Medium. One per specialist that runs |

Start with one agent. Add a second only when you can see it fail at something the second one would fix.

[^research]: Anthropic, [How we built our multi-agent research system](https://www.anthropic.com/engineering/multi-agent-research-system).

[^effective]: Anthropic describes these as "orchestrator-workers" and "evaluator-optimizer" in [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents).
