---
title: Workflow patterns with code: chaining, routing and parallel steps
date: 2026-12-29
tags: ai agents, llm, python
series: Agent architectures
part: 2
seo_title: Workflow patterns with code: chaining, routing, parallel
description: Three ways to arrange model calls when you know the steps in advance (chaining, routing and parallel steps), in Python, Go, TypeScript and Rust.
---

In an agent, the model decides what to do next. In a workflow, your code decides, and the model only does the work inside each step.[^effective] If you already know the steps, use a workflow. It is easier to test and to predict than an agent.

The job is the same as in the rest of the series: **a small codebase has a failing test, and it has to pass.**

<figure class="fig"><div class="plate"><img class="wide" src="overview.svg" width="662" height="441" alt="Four panels: one-shot, then three workflow patterns. Chaining, routing and parallel steps." loading="lazy"></div><figcaption>The whole post in one picture.</figcaption></figure>

Each pattern comes in plain code first, then with a library: [LangGraph](https://github.com/langchain-ai/langgraph) for Python and TypeScript, the [AI SDK](https://github.com/vercel/ai) for TypeScript, [Eino](https://github.com/cloudwego/eino) for Go and [graph-flow](https://github.com/a-agmon/rs-graph-llm) for Rust.

## Chaining: one step feeds the next

The job is cut into fixed steps, such as finding the cause, writing the fix and explaining the change. Each step gets the output of the one before. Between steps, ordinary code checks the result and can stop the run.

<figure class="fig"><div class="plate"><img class="wide" src="chain.svg" width="570" height="130" alt="Three steps run in order with a check between them, and the chain stops when a check fails." loading="lazy"></div><figcaption>A check costs no model call, and stops a bad result from spreading (an example run).</figcaption></figure>

=== "Python"

    === "chaining.py"

        ```python title="chaining.py"
        def chain(task, steps, check):
            text = task
            for step in steps:
                text = step(text)
                if not check(text):
                    return None  # do not build on a bad result
            return text
        ```

    === "chaining_langgraph.py"

        ```python title="chaining_langgraph.py"
        from typing import TypedDict

        from langgraph.graph import END, START, StateGraph


        class State(TypedDict):
            text: str
            ok: bool


        def chain_graph(task, steps, check):
            def node(step):
                def run(state):
                    text = step(state["text"])
                    return {"text": text, "ok": check(text)}
                return run

            names = [f"step{i}" for i in range(len(steps))]
            graph = StateGraph(State)
            for name, step in zip(names, steps):
                graph.add_node(name, node(step))
            graph.add_edge(START, names[0])
            for name, following in zip(names, names[1:] + [END]):
                # the check is the branch: carry on, or stop
                graph.add_conditional_edges(
                    name, lambda s, to=following: to if s["ok"] else END,
                    [following, END])
            final = graph.compile().invoke({"text": task, "ok": True})
            return final["text"] if final["ok"] else None
        ```

=== "Go"

    === "chaining.go"

        ```go title="chaining.go"
        package agent

        func Chain(task string, steps []func(string) string,
        	check func(string) bool) (string, bool) {
        	text := task
        	for _, step := range steps {
        		text = step(text)
        		if !check(text) {
        			return "", false // do not build on a bad result
        		}
        	}
        	return text, true
        }
        ```

    === "chaining_eino.go"

        ```go title="chaining_eino.go"
        package agent

        import (
        	"context"
        	"fmt"

        	"github.com/cloudwego/eino/compose"
        )

        type ChainState struct {
        	Text string
        	OK   bool
        }

        func ChainGraph(ctx context.Context, task string, steps []func(string) string,
        	check func(string) bool) (string, bool, error) {
        	g := compose.NewGraph[ChainState, ChainState]()
        	for i, step := range steps {
        		run := func(_ context.Context, s ChainState) (ChainState, error) {
        			s.Text = step(s.Text)
        			s.OK = check(s.Text)
        			return s, nil
        		}
        		g.AddLambdaNode(fmt.Sprint("step", i), compose.InvokableLambda(run))
        	}
        	g.AddEdge(compose.START, "step0")
        	for i := range steps {
        		following := fmt.Sprint("step", i+1)
        		if i == len(steps)-1 {
        			following = compose.END
        		}
        		// the check is the branch: carry on, or stop
        		next := func(_ context.Context, s ChainState) (string, error) {
        			if !s.OK {
        				return compose.END, nil
        			}
        			return following, nil
        		}
        		g.AddBranch(fmt.Sprint("step", i), compose.NewGraphBranch(next,
        			map[string]bool{following: true, compose.END: true}))
        	}

        	run, err := g.Compile(ctx)
        	if err != nil {
        		return "", false, err
        	}
        	final, err := run.Invoke(ctx, ChainState{Text: task, OK: true})
        	if err != nil || !final.OK {
        		return "", false, err
        	}
        	return final.Text, true, nil
        }
        ```

=== "TypeScript"

    === "chaining.ts"

        ```typescript title="chaining.ts"
        export type Step = (input: string) => Promise<string>;

        export async function chain(
          task: string, steps: Step[], check: (text: string) => boolean,
        ) {
          let text = task;
          for (const step of steps) {
            text = await step(text);
            if (!check(text)) return null; // do not build on a bad result
          }
          return text;
        }
        ```

    === "chaining_langgraph.ts"

        ```typescript title="chaining_langgraph.ts"
        import { Annotation, END, START, StateGraph } from "@langchain/langgraph";
        import type { Step } from "./chaining.ts";

        const State = Annotation.Root({
          text: Annotation<string>(),
          ok: Annotation<boolean>(),
        });

        export async function chainGraph(
          task: string, steps: Step[], check: (text: string) => boolean,
        ) {
          const graph = new StateGraph(State);
          // node names are only known at run time
          const node = (name: string) => name as typeof START;
          const names = steps.map((_, i) => `step${i}`);
          steps.forEach((step, i) => {
            graph.addNode(names[i], async (s: typeof State.State) => {
              const text = await step(s.text);
              return { text, ok: check(text) };
            });
          });
          graph.addEdge(START, node(names[0]));
          names.forEach((name, i) => {
            const next = i + 1 < names.length ? node(names[i + 1]) : END;
            // the check is the branch: carry on, or stop
            graph.addConditionalEdges(node(name), (s) => (s.ok ? next : END), [next, END]);
          });

          const final = await graph.compile().invoke({ text: task, ok: true });
          return final.ok ? final.text : null;
        }
        ```

    === "chaining_ai_sdk.ts"

        ```typescript title="chaining_ai_sdk.ts"
        import { generateText, type LanguageModel } from "ai";

        export async function chainAiSdk(
          task: string, model: LanguageModel,
          instructions: string[], // one for each step
          check: (text: string) => boolean,
        ) {
          let text = task;
          for (const system of instructions) {
            ({ text } = await generateText({ model, system, prompt: text }));
            if (!check(text)) return null;
          }
          return text;
        }
        ```

=== "Rust"

    === "chaining.rs"

        ```rust title="chaining.rs"
        pub type Step = fn(&str) -> String;

        pub fn chain(
            task: &str,
            steps: &[Step],
            check: impl Fn(&str) -> bool,
        ) -> Option<String> {
            let mut text = task.to_string();
            for step in steps {
                text = step(&text);
                if !check(&text) {
                    return None; // do not build on a bad result
                }
            }
            Some(text)
        }
        ```

    === "chaining_graph_flow.rs"

        ```rust title="chaining_graph_flow.rs"
        use std::sync::Arc;

        use async_trait::async_trait;
        use graph_flow::{
            Context, GraphBuilder, NextAction, Result, Session, Task, TaskResult,
        };

        use crate::chaining::Step;

        pub type Check = fn(&str) -> bool;

        struct Link(String, Step, Check);

        #[async_trait]
        impl Task for Link {
            fn id(&self) -> &str {
                &self.0
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let text: String = context.get("text").unwrap_or_default();
                let text = (self.1)(&text);
                let ok = (self.2)(&text);
                context.set("ok", ok)?;
                context.set("text", text)?;
                let next = if ok {
                    NextAction::ContinueAndExecute
                } else {
                    NextAction::End // the check failed, so stop here
                };
                Ok(TaskResult::new(None, next))
            }
        }

        pub async fn chain_graph(
            task: &str,
            steps: &[Step],
            check: Check,
        ) -> Result<Option<String>> {
            let names: Vec<String> =
                (0..steps.len()).map(|i| format!("step{i}")).collect();
            let mut builder = GraphBuilder::new("chain");
            for (name, step) in names.iter().zip(steps) {
                let link = Link(name.clone(), *step, check);
                builder = builder.add_task(Arc::new(link));
            }
            for pair in names.windows(2) {
                builder = builder.add_edge(&pair[0], &pair[1]);
            }
            let graph = builder.build()?;

            let mut session = Session::new_from_task("run".to_string(), "step0");
            session.context.set("text", task)?;
            graph.execute_session(&mut session).await?;
            let ok = session.context.get("ok").unwrap_or(false);
            Ok(session.context.get("text").filter(|_| ok))
        }
        ```

In the AI SDK version each step is only its instructions. Chaining suits jobs with clear stages. It adds one call per step, and it can't go back: if step one is wrong and passes its check, the rest builds on it.

## Routing: pick one path

A first call only labels the input. Code then sends it to the handler for that label, each with its own prompt, tools or model.

<figure class="fig"><div class="plate"><img class="wide" src="routing.svg" width="560" height="200" alt="A router labels the failure and sends it to one of three handlers." loading="lazy"></div><figcaption>Only one path runs. Unknown labels go to a safe default (an example run).</figcaption></figure>

=== "Python"

    === "routing.py"

        ```python title="routing.py"
        def route(task, classify, handlers):
            kind = classify(task)  # one cheap call that only labels
            handler = handlers.get(kind, handlers["other"])
            return handler(task)
        ```

    === "routing_langgraph.py"

        ```python title="routing_langgraph.py"
        from typing import TypedDict

        from langgraph.graph import END, START, StateGraph


        class State(TypedDict):
            result: str


        def route_graph(task, classify, handlers):
            def node(handler):
                return lambda state: {"result": handler(task)}

            def pick(state):
                kind = classify(task)
                return kind if kind in handlers else "other"

            graph = StateGraph(State)
            for name, handler in handlers.items():
                graph.add_node(name, node(handler))
                graph.add_edge(name, END)
            graph.add_conditional_edges(START, pick, list(handlers))
            return graph.compile().invoke({"result": ""})["result"]
        ```

=== "Go"

    === "routing.go"

        ```go title="routing.go"
        package agent

        // handlers must have an "other" entry.
        func Route(task string, classify func(string) string,
        	handlers map[string]func(string) string) string {
        	kind := classify(task) // one cheap call that only labels
        	handler, ok := handlers[kind]
        	if !ok {
        		handler = handlers["other"]
        	}
        	return handler(task)
        }
        ```

    === "routing_eino.go"

        ```go title="routing_eino.go"
        package agent

        import (
        	"context"

        	"github.com/cloudwego/eino/compose"
        )

        func RouteGraph(ctx context.Context, task string,
        	classify func(string) string,
        	handlers map[string]func(string) string) (string, error) {
        	g := compose.NewGraph[string, string]()
        	ends := map[string]bool{}
        	for name, handler := range handlers {
        		run := func(_ context.Context, task string) (string, error) {
        			return handler(task), nil
        		}
        		g.AddLambdaNode(name, compose.InvokableLambda(run))
        		g.AddEdge(name, compose.END)
        		ends[name] = true
        	}
        	pick := func(_ context.Context, task string) (string, error) {
        		if kind := classify(task); ends[kind] {
        			return kind, nil
        		}
        		return "other", nil
        	}
        	g.AddBranch(compose.START, compose.NewGraphBranch(pick, ends))

        	run, err := g.Compile(ctx)
        	if err != nil {
        		return "", err
        	}
        	return run.Invoke(ctx, task)
        }
        ```

=== "TypeScript"

    === "routing.ts"

        ```typescript title="routing.ts"
        export type Handler = (task: string) => Promise<string>;

        export async function route(
          task: string,
          classify: (task: string) => Promise<string>,
          handlers: Record<string, Handler>, // must have "other"
        ) {
          const kind = await classify(task); // one cheap call that only labels
          return (handlers[kind] ?? handlers.other)(task);
        }
        ```

    === "routing_langgraph.ts"

        ```typescript title="routing_langgraph.ts"
        import { Annotation, END, START, StateGraph } from "@langchain/langgraph";
        import type { Handler } from "./routing.ts";

        const State = Annotation.Root({ result: Annotation<string>() });

        export async function routeGraph(
          task: string,
          classify: (task: string) => Promise<string>,
          handlers: Record<string, Handler>,
        ) {
          const graph = new StateGraph(State);
          const node = (name: string) => name as typeof START;
          for (const [name, handler] of Object.entries(handlers)) {
            graph.addNode(name, async () => ({ result: await handler(task) }));
            graph.addEdge(node(name), END);
          }
          graph.addConditionalEdges(START, async () => {
            const kind = await classify(task);
            return node(kind in handlers ? kind : "other");
          }, Object.keys(handlers).map(node));

          return (await graph.compile().invoke({ result: "" })).result;
        }
        ```

    === "routing_ai_sdk.ts"

        ```typescript title="routing_ai_sdk.ts"
        import { generateText, Output, type LanguageModel } from "ai";

        export async function routeAiSdk(
          task: string, router: LanguageModel, model: LanguageModel,
          instructions: Record<string, string>, // kind to instructions
        ) {
          // the router can only answer with one of the kinds
          const { output: kind } = await generateText({
            model: router,
            output: Output.choice({ options: Object.keys(instructions) }),
            prompt: `What kind of job is this?\n${task}`,
          });
          const { text } = await generateText({
            model, system: instructions[kind], prompt: task,
          });
          return text;
        }
        ```

=== "Rust"

    === "routing.rs"

        ```rust title="routing.rs"
        use std::collections::HashMap;

        pub type Handler = fn(&str) -> String;

        // handlers must have an "other" entry
        pub fn route(
            task: &str,
            classify: impl Fn(&str) -> String,
            handlers: &HashMap<&str, Handler>,
        ) -> String {
            let kind = classify(task); // one cheap call that only labels
            let handler = handlers.get(kind.as_str()).unwrap_or(&handlers["other"]);
            handler(task)
        }
        ```

    === "routing_graph_flow.rs"

        ```rust title="routing_graph_flow.rs"
        use std::sync::Arc;

        use async_trait::async_trait;
        use graph_flow::{
            Context, ExecutionStatus, GraphBuilder, NextAction, Result, Session, Task,
            TaskResult,
        };

        use crate::routing::Handler;

        pub type Classify = fn(&str) -> String;

        struct Router(String, Classify, Vec<&'static str>);
        struct Handle(&'static str, String, Handler);

        #[async_trait]
        impl Task for Router {
            fn id(&self) -> &str {
                "router"
            }

            async fn run(&self, _: Context) -> Result<TaskResult> {
                let kind = (self.1)(&self.0);
                let kind = if self.2.contains(&kind.as_str()) {
                    kind
                } else {
                    "other".to_string()
                };
                Ok(TaskResult::new(None, NextAction::GoTo(kind)))
            }
        }

        #[async_trait]
        impl Task for Handle {
            fn id(&self) -> &str {
                self.0
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                context.set("result", (self.2)(&self.1))?;
                Ok(TaskResult::new(None, NextAction::End))
            }
        }

        pub async fn route_graph(
            task: &str,
            classify: Classify,
            handlers: Vec<(&'static str, Handler)>,
        ) -> Result<Option<String>> {
            let names = handlers.iter().map(|(name, _)| *name).collect();
            let router = Router(task.to_string(), classify, names);
            let mut builder = GraphBuilder::new("route").add_task(Arc::new(router));
            for (name, handler) in handlers {
                let handle = Handle(name, task.to_string(), handler);
                builder = builder.add_task(Arc::new(handle));
            }
            let graph = builder.build()?;

            let mut session = Session::new_from_task("run".to_string(), "router");
            // the jump pauses the run, so call again until it ends
            loop {
                let result = graph.execute_session(&mut session).await?;
                if matches!(result.status, ExecutionStatus::Completed) {
                    break;
                }
            }
            Ok(session.context.get("result"))
        }
        ```

It suits inputs of clearly different kinds, and lets easy ones go to a cheaper model. The weak point is the router: a wrong label sends the job to the wrong place, so always keep a default.

What if one input needs two handlers, such as a message asking for a refund and a new address? Don't write a path for every pair: with 10 kinds that is 10 single paths and 45 pairs. Let the router return a list of labels, run each matching handler and combine the results, which is routing followed by [parallel steps](#parallel-steps-run-together-then-combine). Run them one after another when the order matters. If what to do about the second request depends on what you find while handling the first, and you can't plan for that, use [an agent](../single-agent-patterns/).

## Parallel steps: run together, then combine

Several calls run at the same time and code combines the answers. There are two common uses. **Splitting** gives each call a different question, such as bugs, security and tests. **Voting** asks the same question several times and takes the most common answer.

<figure class="fig"><div class="plate"><img class="wide" src="parallel.svg" width="560" height="300" alt="Three reviewers look at one change at the same time, and code combines their answers." loading="lazy"></div><figcaption>You choose the reviewers before the run (an example run).</figcaption></figure>

=== "Python"

    === "parallel.py"

        ```python title="parallel.py"
        from collections import Counter
        from concurrent.futures import ThreadPoolExecutor


        def parallel(task, workers, combine):
            # you decide the workers, before the run
            with ThreadPoolExecutor() as pool:
                results = list(pool.map(lambda work: work(task), workers))
            return combine(results)


        def majority(results):  # for voting: same question, several times
            return Counter(results).most_common(1)[0][0]
        ```

    === "parallel_langgraph.py"

        ```python title="parallel_langgraph.py"
        from operator import add
        from typing import Annotated, TypedDict

        from langgraph.graph import END, START, StateGraph


        class State(TypedDict):
            results: Annotated[list, add]
            answer: str


        def parallel_graph(task, workers, combine):
            def node(work):
                return lambda state: {"results": [work(task)]}

            names = [f"worker{i}" for i in range(len(workers))]
            graph = StateGraph(State)
            for name, work in zip(names, workers):
                graph.add_node(name, node(work))
                graph.add_edge(START, name)  # they all start at once
            graph.add_node("combine", lambda s: {"answer": combine(s["results"])})
            graph.add_edge(names, "combine")  # waits for all of them
            graph.add_edge("combine", END)
            return graph.compile().invoke({"results": []})["answer"]
        ```

=== "Go"

    === "parallel.go"

        ```go title="parallel.go"
        package agent

        import "sync"

        func Parallel(task string, workers []func(string) string,
        	combine func(results []string) string) string {
        	// you decide the workers, before the run
        	results := make([]string, len(workers))
        	var wg sync.WaitGroup
        	for i, work := range workers {
        		wg.Add(1)
        		go func() {
        			defer wg.Done()
        			results[i] = work(task)
        		}()
        	}
        	wg.Wait()
        	return combine(results)
        }

        // Majority is for voting: the same question, several times.
        func Majority(results []string) string {
        	count, best := map[string]int{}, ""
        	for _, r := range results {
        		count[r]++
        		if count[r] > count[best] {
        			best = r
        		}
        	}
        	return best
        }
        ```

    === "parallel_eino.go"

        ```go title="parallel_eino.go"
        package agent

        import (
        	"context"
        	"fmt"

        	"github.com/cloudwego/eino/compose"
        )

        // ParallelChain needs at least two workers.
        func ParallelChain(ctx context.Context, task string,
        	workers []func(string) string,
        	combine func(results []string) string) (string, error) {
        	block := compose.NewParallel()
        	for i, work := range workers {
        		run := func(_ context.Context, task string) (string, error) {
        			return work(task), nil
        		}
        		block.AddLambda(fmt.Sprint(i), compose.InvokableLambda(run))
        	}
        	// the parallel block returns a map, one key per worker
        	join := func(_ context.Context, out map[string]any) (string, error) {
        		results := make([]string, len(workers))
        		for i := range results {
        			results[i], _ = out[fmt.Sprint(i)].(string)
        		}
        		return combine(results), nil
        	}

        	chain := compose.NewChain[string, string]()
        	chain.AppendParallel(block).AppendLambda(compose.InvokableLambda(join))

        	run, err := chain.Compile(ctx)
        	if err != nil {
        		return "", err
        	}
        	return run.Invoke(ctx, task)
        }
        ```

=== "TypeScript"

    === "parallel.ts"

        ```typescript title="parallel.ts"
        export type Worker = (task: string) => Promise<string>;

        export async function parallel(
          task: string, workers: Worker[], combine: (results: string[]) => string,
        ) {
          // you decide the workers, before the run
          return combine(await Promise.all(workers.map((work) => work(task))));
        }

        // for voting: the same question, several times
        export function majority(results: string[]) {
          const count = new Map<string, number>();
          for (const r of results) count.set(r, (count.get(r) ?? 0) + 1);
          return [...count].sort((a, b) => b[1] - a[1])[0][0];
        }
        ```

    === "parallel_langgraph.ts"

        ```typescript title="parallel_langgraph.ts"
        import { Annotation, END, START, StateGraph } from "@langchain/langgraph";
        import type { Worker } from "./parallel.ts";

        const State = Annotation.Root({
          results: Annotation<string[]>({ reducer: (a, b) => a.concat(b), default: () => [] }),
          answer: Annotation<string>(),
        });

        export async function parallelGraph(
          task: string, workers: Worker[], combine: (results: string[]) => string,
        ) {
          const graph = new StateGraph(State);
          const node = (name: string) => name as typeof START;
          const names = workers.map((_, i) => `worker${i}`);
          workers.forEach((work, i) => {
            graph.addNode(names[i], async () => ({ results: [await work(task)] }));
            graph.addEdge(START, node(names[i])); // they all start at once
          });
          graph.addNode("combine", (s: typeof State.State) => ({ answer: combine(s.results) }));
          graph.addEdge(names.map(node), node("combine")); // waits for all of them
          graph.addEdge(node("combine"), END);

          return (await graph.compile().invoke({})).answer;
        }
        ```

    === "parallel_ai_sdk.ts"

        ```typescript title="parallel_ai_sdk.ts"
        import { generateText, type LanguageModel } from "ai";

        export async function parallelAiSdk(
          task: string, model: LanguageModel,
          instructions: string[], // one for each worker
          combine: (results: string[]) => string,
        ) {
          const results = await Promise.all(instructions.map(async (system) => {
            const { text } = await generateText({ model, system, prompt: task });
            return text;
          }));
          return combine(results);
        }
        ```

=== "Rust"

    === "parallel.rs"

        ```rust title="parallel.rs"
        use std::collections::HashMap;
        use std::thread;

        pub type Worker = fn(&str) -> String;

        pub fn parallel(
            task: &str,
            workers: &[Worker],
            combine: impl Fn(Vec<String>) -> String,
        ) -> String {
            // you decide the workers, before the run
            let results = thread::scope(|s| {
                let running: Vec<_> =
                    workers.iter().map(|work| s.spawn(move || work(task))).collect();
                running.into_iter().map(|t| t.join().unwrap()).collect()
            });
            combine(results)
        }

        // for voting: the same question, several times
        pub fn majority(results: Vec<String>) -> String {
            let mut count = HashMap::new();
            for result in results {
                *count.entry(result).or_insert(0) += 1;
            }
            count.into_iter().max_by_key(|(_, n)| *n).map(|(r, _)| r).unwrap_or_default()
        }
        ```

    === "parallel_graph_flow.rs"

        ```rust title="parallel_graph_flow.rs"
        use std::sync::Arc;

        use async_trait::async_trait;
        use graph_flow::{
            fanout::FanOutTask, Context, GraphBuilder, NextAction, Result, Session,
            Task, TaskResult,
        };

        use crate::parallel::Worker;

        pub type Combine = fn(Vec<String>) -> String;

        struct Work(String, String, Worker);
        struct Join(usize, Combine);

        #[async_trait]
        impl Task for Work {
            fn id(&self) -> &str {
                &self.0
            }

            async fn run(&self, _: Context) -> Result<TaskResult> {
                let result = (self.2)(&self.1);
                // FanOutTask stores each response in the shared context
                Ok(TaskResult::new(Some(result), NextAction::Continue))
            }
        }

        #[async_trait]
        impl Task for Join {
            fn id(&self) -> &str {
                "join"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let results = (0..self.0)
                    .map(|i| format!("fanout.worker{i}.response"))
                    .map(|key| context.get(&key).unwrap_or_default())
                    .collect();
                context.set("answer", (self.1)(results))?;
                Ok(TaskResult::new(None, NextAction::End))
            }
        }

        pub async fn parallel_graph(
            task: &str,
            workers: &[Worker],
            combine: Combine,
        ) -> Result<Option<String>> {
            let children = workers
                .iter()
                .enumerate()
                .map(|(i, work)| {
                    let name = format!("worker{i}");
                    Arc::new(Work(name, task.to_string(), *work)) as Arc<dyn Task>
                })
                .collect();
            let graph = GraphBuilder::new("parallel")
                .add_task(FanOutTask::new("fan", children))
                .add_task(Arc::new(Join(workers.len(), combine)))
                .add_edge("fan", "join")
                .build()?;

            let mut session = Session::new_from_task("run".to_string(), "fan");
            // the fan-out pauses when done, so run once more for the join
            graph.execute_session(&mut session).await?;
            graph.execute_session(&mut session).await?;
            Ok(session.context.get("answer"))
        }
        ```

The `majority` function is for voting. It works on short answers such as "yes" or "no", not on long text, and a tie has to be broken somehow, so use an odd number of voters. Eino's parallel block needs at least two workers.

This differs from the [orchestrator](../multi-agent-patterns/#orchestrator-and-workers-split-the-work) in the multi-agent post, where a model decides the parts at run time. Here you decide them in advance.

One more workflow, a generator with a verifier, is covered in the [multi-agent post](../multi-agent-patterns/#generator-and-verifier-a-second-pair-of-eyes).

## Workflows as graphs

The library versions describe a workflow as a graph. There are only a few parts:

- A **node** is one step: a model call or ordinary code.
- An **edge** says which node runs next.
- A **branch** is an edge chosen by looking at the result.
- **State** is the data that nodes read and update.
- A **loop** is an edge that goes back.

<figure class="fig"><div class="plate"><img class="wide" src="graph.svg" width="500" height="216" alt="A graph with three steps: write a fix, run tests, and either loop back or end." loading="lazy"></div><figcaption>A chain is a graph in a straight line. Routing and checks are branches.</figcaption></figure>

For a short chain, a plain loop is easier to read than a graph. A graph starts to help when there are several branches, steps that run side by side, or a run that has to pause for a person and continue later. The last one needs the library to save the state, which these examples don't set up.

## Mixing them

A workflow can be the outer path, and each step can be a single model call, one agent or several. Here the router from above picks how much to spend on a failing test. `one_shot` and `react` come from the [single-agent post](../single-agent-patterns/), and `orchestrate` from the [multi-agent post](../multi-agent-patterns/).

```python title="mixing.py"
def solve(task, classify):
    return route(task, classify, {
        # one model call
        "simple": lambda t: one_shot(t, files, ask, apply, tools["run_tests"]),
        # a single agent
        "bug": lambda t: react(t, model, tools),
        # several agents
        "other": lambda t: orchestrate(t, split, worker, combine),
    })
```

The easy jobs stay cheap, and only the hard ones pay for more agents. It works the other way too: an agent can call a fixed workflow as one of its tools, such as a chain that reviews a change.

## How to evaluate them

Collect a fixed set of failing tests, ideally from real bugs, and run each case several times, because results vary between runs. Look at the pass rate, the cost per solved task, the time, and whether a "pass" came from changing the tests. Start with one-shot as the baseline.

The script below is the same one as in the [single-agent post](../single-agent-patterns/#how-to-measure-them). `solve` is any pattern from this post, wrapped so that it returns the cost and the number of model calls it used.

=== "Python"

    === "evaluate.py"

        ```python title="evaluate.py"
        import time


        def evaluate(solve, cases, runs=5):
            passed = cheated = cost = steps = seconds = 0
            for case in cases:
                for _ in range(runs):
                    repo = case.fresh_copy()  # every run starts clean
                    start = time.monotonic()
                    used = solve(case.task, repo)  # {"cost": ..., "steps": ...}
                    seconds += time.monotonic() - start
                    cost += used["cost"]
                    steps += used["steps"]
                    if case.tests_changed(repo):
                        cheated += 1  # does not count as a pass
                    elif case.tests_pass(repo):
                        passed += 1
            total = len(cases) * runs
            return {"pass_rate": passed / total,
                    "cost_per_solved": cost / passed if passed else None,
                    "steps": steps / total,
                    "seconds": seconds / total,
                    "changed_tests": cheated}
        ```

=== "Go"

    === "evaluate.go"

        ```go title="evaluate.go"
        package agent

        import (
        	"math"
        	"time"
        )

        type Case struct {
        	Task         string
        	FreshCopy    func() string // returns the path of a clean repo
        	TestsPass    func(repo string) bool
        	TestsChanged func(repo string) bool
        }

        type Usage struct {
        	Cost  float64
        	Steps int
        }

        type Summary struct {
        	PassRate, CostPerSolved, Steps, Seconds float64
        	ChangedTests                            int
        }

        func Evaluate(solve func(task, repo string) Usage, cases []Case, runs int) Summary {
        	var r Summary
        	var passed, steps int
        	var cost float64
        	var spent time.Duration
        	for _, c := range cases {
        		for range runs {
        			repo := c.FreshCopy() // every run starts clean
        			start := time.Now()
        			used := solve(c.Task, repo)
        			spent += time.Since(start)
        			cost += used.Cost
        			steps += used.Steps
        			if c.TestsChanged(repo) {
        				r.ChangedTests++ // does not count as a pass
        			} else if c.TestsPass(repo) {
        				passed++
        			}
        		}
        	}
        	total := float64(len(cases) * runs)
        	r.PassRate = float64(passed) / total
        	r.CostPerSolved = math.Inf(1) // nothing solved
        	if passed > 0 {
        		r.CostPerSolved = cost / float64(passed)
        	}
        	r.Steps = float64(steps) / total
        	r.Seconds = spent.Seconds() / total
        	return r
        }
        ```

=== "TypeScript"

    === "evaluate.ts"

        ```typescript title="evaluate.ts"
        export type Case = {
          task: string;
          freshCopy: () => string; // returns the path of a clean repo
          testsPass: (repo: string) => boolean;
          testsChanged: (repo: string) => boolean;
        };
        type Solve = (task: string, repo: string) => Promise<{ cost: number; steps: number }>;

        export async function evaluate(solve: Solve, cases: Case[], runs = 5) {
          let passed = 0, cheated = 0, cost = 0, steps = 0, ms = 0;
          for (const c of cases) {
            for (let i = 0; i < runs; i++) {
              const repo = c.freshCopy(); // every run starts clean
              const start = performance.now();
              const used = await solve(c.task, repo);
              ms += performance.now() - start;
              cost += used.cost;
              steps += used.steps;
              if (c.testsChanged(repo)) cheated++; // does not count as a pass
              else if (c.testsPass(repo)) passed++;
            }
          }
          const total = cases.length * runs;
          return {
            passRate: passed / total,
            costPerSolved: passed ? cost / passed : null,
            steps: steps / total,
            seconds: ms / 1000 / total,
            changedTests: cheated,
          };
        }
        ```

=== "Rust"

    === "evaluate.rs"

        ```rust title="evaluate.rs"
        use std::time::Instant;

        pub struct Case {
            pub task: String,
            pub fresh_copy: fn() -> String, // returns the path of a clean repo
            pub tests_pass: fn(&str) -> bool,
            pub tests_changed: fn(&str) -> bool,
        }

        pub struct Usage {
            pub cost: f64,
            pub steps: usize,
        }

        pub struct Summary {
            pub pass_rate: f64,
            pub cost_per_solved: Option<f64>,
            pub steps: f64,
            pub seconds: f64,
            pub changed_tests: usize,
        }

        pub fn evaluate(
            solve: &mut impl FnMut(&str, &str) -> Usage,
            cases: &[Case],
            runs: usize,
        ) -> Summary {
            let (mut passed, mut cheated, mut steps) = (0, 0, 0);
            let (mut cost, mut seconds) = (0.0, 0.0);
            for case in cases {
                for _ in 0..runs {
                    let repo = (case.fresh_copy)(); // every run starts clean
                    let start = Instant::now();
                    let used = solve(&case.task, &repo);
                    seconds += start.elapsed().as_secs_f64();
                    cost += used.cost;
                    steps += used.steps;
                    if (case.tests_changed)(&repo) {
                        cheated += 1; // does not count as a pass
                    } else if (case.tests_pass)(&repo) {
                        passed += 1;
                    }
                }
            }
            let total = (cases.len() * runs) as f64;
            Summary {
                pass_rate: passed as f64 / total,
                cost_per_solved: (passed > 0).then(|| cost / passed as f64),
                steps: steps as f64 / total,
                seconds: seconds / total,
                changed_tests: cheated,
            }
        }
        ```

Keep a workflow only if it solves more cases than one-shot, or solves as many for less money or time. Then check the part that usually fails:

| Pattern | What to count |
|---|---|
| Chaining | Which step fails, and bad results that passed a check |
| Routing | Wrong labels. Test the router alone on inputs you have labelled |
| Parallel steps | How often the answers disagree, and problems nobody reported |

## Which one to pick

These are rules of thumb. I haven't measured them:

| Pattern | Likely to suit | Likely problem |
|---|---|---|
| Chaining | Fixed stages in a fixed order | An early mistake carries through |
| Routing | Clearly different kinds of input | A wrong label |
| Parallel steps | Independent checks, or a second opinion | Cost grows with each call |

Autonomy is how much the model decides about what happens next. In all three it is low, because your code picks the steps. The levels are rough, and calls are per job:

| Pattern | Autonomy, calls |
|---|---|
| Chaining | Low. One per step |
| Routing | Low. 1 to label, plus the chosen path |
| Parallel steps | Low. One per branch |

If you can't write the steps down in advance, that is the sign to use [an agent](../single-agent-patterns/) instead.

[^effective]: The names follow Anthropic's [Building effective agents](https://www.anthropic.com/engineering/building-effective-agents).
