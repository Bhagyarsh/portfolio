---
title: ReAct vs plan-and-execute vs reflection, with code
date: 2026-12-27
updated: 2026-12-31
tags: ai agents, llm, python
series: Agent architectures
part: 3
description: Three ways to run a single AI agent, in Python, Go, TypeScript and Rust, using the same task for all three.
---

Before adding a second agent, see how far one can go.

Everything here gets the same job: **a small codebase has a failing test, and the model has to make it pass.** It is a useful job because nobody has to judge the answer. The tests pass or they don't.

All the code comes in Python, Go, TypeScript and Rust. The three agent patterns also have versions built with a library. In all the code, `model` is a function that calls a language model, and `tools` is a dictionary of functions such as reading a file or running the tests.

<figure class="fig"><div class="plate"><img class="wide" src="overview.svg" width="662" height="441" alt="Four panels: one-shot, a single model call, then three single-agent patterns. ReAct, plan-and-execute and reflection." loading="lazy"></div><figcaption>The whole post in one picture.</figcaption></figure>

## One-shot: just ask

Try this before any agent. Put the task and the files in one prompt, apply what comes back, and run the tests. Here `model` takes a prompt and returns text.

=== "Python"

    === "one_shot.py"

        ```python title="one_shot.py"
        def one_shot(task, files, model, apply, run_tests):
            # everything the model needs goes in up front
            change = model(f"{task}\n\n{files}")
            apply(change)
            return run_tests()
        ```

=== "Go"

    === "one_shot.go"

        ```go title="one_shot.go"
        package agent

        func OneShot(task, files string, model func(prompt string) string,
        	apply func(change string), runTests func() bool) bool {
        	// everything the model needs goes in up front
        	apply(model(task + "\n\n" + files))
        	return runTests()
        }
        ```

=== "TypeScript"

    === "one_shot.ts"

        ```typescript title="one_shot.ts"
        export async function oneShot(
          task: string, files: string,
          model: (prompt: string) => Promise<string>,
          apply: (change: string) => void,
          runTests: () => boolean,
        ) {
          // everything the model needs goes in up front
          apply(await model(`${task}\n\n${files}`));
          return runTests();
        }
        ```

=== "Rust"

    === "one_shot.rs"

        ```rust title="one_shot.rs"
        pub fn one_shot(
            task: &str,
            files: &str,
            model: impl Fn(&str) -> String,
            apply: impl FnOnce(&str),
            run_tests: impl FnOnce() -> bool,
        ) -> bool {
            // everything the model needs goes in up front
            apply(&model(&format!("{task}\n\n{files}")));
            run_tests()
        }
        ```

It is the cheapest and fastest option, and enough when everything the model needs fits in the prompt. It can't look for more or react to a failed test. When that matters, you need a loop.

## ReAct: act, look, repeat

The model picks one action, sees the result, and picks the next one. The name is short for "reasoning and acting".[^react]

<figure class="fig"><div class="plate"><img src="react.svg" width="520" height="302" alt="A model picks an action, a tool runs it and returns the result. This repeats until the model answers." loading="lazy"></div><figcaption>The model sees each result before choosing what to do next. The history grows with every step (an example run).</figcaption></figure>

=== "Python"

    === "react.py"

        ```python title="react.py"
        def react(task, model, tools, max_steps=10):
            history = [task]
            for _ in range(max_steps):
                # {"tool": ..., "args": ...} or {"answer": ...}
                step = model(history)
                if "answer" in step:
                    return step["answer"]
                result = tools[step["tool"]](**step["args"])
                history += [step, result]
            return None  # ran out of steps
        ```

    === "react_langgraph.py"

        ```python title="react_langgraph.py"
        from operator import add
        from typing import Annotated, TypedDict

        from langgraph.graph import END, START, StateGraph


        class State(TypedDict):
            history: Annotated[list, add]  # new items are appended
            steps: int


        def react_graph(task, model, tools, max_steps=10):
            def think(state):
                return {"history": [model(state["history"])],
                        "steps": state["steps"] + 1}

            def act(state):
                step = state["history"][-1]
                return {"history": [tools[step["tool"]](**step["args"])]}

            def after_think(state):
                return END if "answer" in state["history"][-1] else "act"

            def after_act(state):
                return "think" if state["steps"] < max_steps else END

            graph = StateGraph(State)
            graph.add_node("think", think)
            graph.add_node("act", act)
            graph.add_edge(START, "think")
            graph.add_conditional_edges("think", after_think, ["act", END])
            graph.add_conditional_edges("act", after_act, ["think", END])
            final = graph.compile().invoke({"history": [task], "steps": 0},
                                           {"recursion_limit": 2 * max_steps + 2})
            last = final["history"][-1]
            return last.get("answer") if isinstance(last, dict) else None
        ```

=== "Go"

    === "react.go"

        ```go title="react.go"
        package agent

        import "fmt"

        // A step with no tool is the final answer.
        type Step struct{ Tool, Args, Answer string }

        type Model func(history []string) Step

        type Tools map[string]func(args string) string

        func React(task string, model Model, tools Tools, maxSteps int) (string, bool) {
        	history := []string{task}
        	for range maxSteps {
        		step := model(history)
        		if step.Tool == "" {
        			return step.Answer, true
        		}
        		result := tools[step.Tool](step.Args)
        		history = append(history, fmt.Sprint(step), result)
        	}
        	return "", false // ran out of steps
        }
        ```

    === "react_eino.go"

        ```go title="react_eino.go"
        package agent

        import (
        	"context"
        	"fmt"

        	"github.com/cloudwego/eino/compose"
        )

        // Step, Model and Tools are the same as in the plain version.
        type State struct {
        	History []string
        	Step    Step
        }

        func ReactGraph(ctx context.Context, task string, model Model,
        	tools Tools, maxSteps int) (string, error) {
        	think := func(_ context.Context, s State) (State, error) {
        		s.Step = model(s.History)
        		return s, nil
        	}
        	act := func(_ context.Context, s State) (State, error) {
        		s.History = append(s.History,
        			fmt.Sprint(s.Step), tools[s.Step.Tool](s.Step.Args))
        		return s, nil
        	}
        	next := func(_ context.Context, s State) (string, error) {
        		if s.Step.Tool == "" {
        			return compose.END, nil
        		}
        		return "act", nil
        	}

        	g := compose.NewGraph[State, State]()
        	g.AddLambdaNode("think", compose.InvokableLambda(think))
        	g.AddLambdaNode("act", compose.InvokableLambda(act))
        	g.AddEdge(compose.START, "think")
        	g.AddBranch("think", compose.NewGraphBranch(next,
        		map[string]bool{"act": true, compose.END: true}))
        	g.AddEdge("act", "think")

        	// Compile also reports mistakes made while adding nodes and edges.
        	run, err := g.Compile(ctx, compose.WithMaxRunSteps(2*maxSteps))
        	if err != nil {
        		return "", err
        	}
        	final, err := run.Invoke(ctx, State{History: []string{task}})
        	return final.Step.Answer, err // running out of steps is an error
        }
        ```

=== "TypeScript"

    === "react.ts"

        ```typescript title="react.ts"
        export type Step = { tool: string; args: string } | { answer: string };
        export type Model = (history: string[]) => Promise<Step>;
        export type Tools = Record<string, (args: string) => string>;

        export async function react(
          task: string, model: Model, tools: Tools, maxSteps = 10,
        ) {
          const history = [task];
          for (let i = 0; i < maxSteps; i++) {
            const step = await model(history);
            if ("answer" in step) return step.answer;
            const result = tools[step.tool](step.args);
            history.push(JSON.stringify(step), result);
          }
          return null; // ran out of steps
        }
        ```

    === "react_langgraph.ts"

        ```typescript title="react_langgraph.ts"
        import { Annotation, END, START, StateGraph } from "@langchain/langgraph";
        import type { Model, Step, Tools } from "./react.ts";

        const State = Annotation.Root({
          history: Annotation<string[]>({
            reducer: (a, b) => a.concat(b), default: () => [],
          }),
          step: Annotation<Step>(),
          steps: Annotation<number>(),
        });

        export async function reactGraph(
          task: string, model: Model, tools: Tools, maxSteps = 10,
        ) {
          const graph = new StateGraph(State)
            .addNode("think", async (s) => ({
              step: await model(s.history), steps: s.steps + 1,
            }))
            .addNode("act", async (s) => {
              const step = s.step as { tool: string; args: string };
              return { history: [JSON.stringify(step), tools[step.tool](step.args)] };
            })
            .addEdge(START, "think")
            .addConditionalEdges("think",
              (s) => ("answer" in s.step ? END : "act"), ["act", END])
            .addConditionalEdges("act",
              (s) => (s.steps < maxSteps ? "think" : END), ["think", END]);

          const final = await graph
            .compile()
            .invoke(
              { history: [task], steps: 0 },
              { recursionLimit: 2 * maxSteps + 2 },
            );
          return "answer" in final.step ? final.step.answer : null;
        }
        ```

    === "react_ai_sdk.ts"

        ```typescript title="react_ai_sdk.ts"
        import {
          generateText, isStepCount, jsonSchema, tool, type LanguageModel,
        } from "ai";
        import type { Tools } from "./react.ts";

        const input = jsonSchema<{ args: string }>({
          type: "object",
          properties: { args: { type: "string" } },
          required: ["args"],
        });

        export async function reactAiSdk(
          task: string, model: LanguageModel, tools: Tools, maxSteps = 10,
        ) {
          const sdkTools = Object.fromEntries(
            Object.entries(tools).map(([name, run]) => [
              name,
              tool({ inputSchema: input, execute: async ({ args }) => run(args) }),
            ]),
          );
          // the SDK runs the loop: call the model, run its tools, repeat
          const { text, finishReason } = await generateText({
            model,
            tools: sdkTools,
            prompt: task,
            stopWhen: isStepCount(maxSteps),
          });
          return finishReason === "stop" ? text : null; // null: ran out of steps
        }
        ```

=== "Rust"

    === "react.rs"

        ```rust title="react.rs"
        use std::collections::HashMap;

        #[derive(Debug)]
        pub enum Step {
            Tool { name: String, args: String },
            Answer(String),
        }

        pub type Tools = HashMap<&'static str, fn(&str) -> String>;

        pub fn react(
            task: &str,
            model: &mut impl FnMut(&[String]) -> Step,
            tools: &Tools,
            max_steps: usize,
        ) -> Option<String> {
            let mut history = vec![task.to_string()];
            for _ in 0..max_steps {
                match model(&history) {
                    Step::Answer(answer) => return Some(answer),
                    Step::Tool { name, args } => {
                        let result = tools[name.as_str()](&args);
                        history.push(format!("{name}({args})"));
                        history.push(result);
                    }
                }
            }
            None // ran out of steps
        }
        ```

    === "react_graph_flow.rs"

        ```rust title="react_graph_flow.rs"
        // cargo add graph-flow --no-default-features   (skips Postgres)
        use std::sync::Arc;

        use async_trait::async_trait;
        use graph_flow::{
            Context, GraphBuilder, NextAction, Result, Session, Task, TaskResult,
        };

        use crate::react::{Step, Tools};

        pub type Model = Arc<dyn Fn(&[String]) -> Step + Send + Sync>;

        struct Think(Model);
        struct Act(Tools, usize);

        #[async_trait]
        impl Task for Think {
            fn id(&self) -> &str {
                "think"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let history: Vec<String> = context.get("history").unwrap_or_default();
                context.set("steps", context.get::<usize>("steps").unwrap_or(0) + 1)?;
                let next = match (self.0)(&history) {
                    Step::Answer(answer) => {
                        context.set("answer", answer)?;
                        NextAction::End
                    }
                    Step::Tool { name, args } => {
                        context.set("call", (name, args))?;
                        NextAction::ContinueAndExecute
                    }
                };
                Ok(TaskResult::new(None, next))
            }
        }

        #[async_trait]
        impl Task for Act {
            fn id(&self) -> &str {
                "act"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let (name, args): (String, String) =
                    context.get("call").unwrap_or_default();
                let mut history: Vec<String> =
                    context.get("history").unwrap_or_default();
                history.push(format!("{name}({args})"));
                history.push(self.0[name.as_str()](&args));
                context.set("history", history)?;
                let steps: usize = context.get("steps").unwrap_or(0);
                let next = if steps < self.1 {
                    NextAction::ContinueAndExecute
                } else {
                    NextAction::End // ran out of steps
                };
                Ok(TaskResult::new(None, next))
            }
        }

        pub async fn react_graph(
            task: &str,
            model: Model,
            tools: Tools,
            max_steps: usize,
        ) -> Result<Option<String>> {
            let graph = GraphBuilder::new("react")
                .add_task(Arc::new(Think(model)))
                .add_task(Arc::new(Act(tools, max_steps)))
                .add_edge("think", "act")
                .add_edge("act", "think")
                .build()?;

            let mut session = Session::new_from_task("run".to_string(), "think");
            session.context.set("history", vec![task])?;
            graph.execute_session(&mut session).await?;
            Ok(session.context.get("answer"))
        }
        ```

The plain version is the whole pattern. [LangGraph](https://github.com/langchain-ai/langgraph) and [Eino](https://github.com/cloudwego/eino) express the same loop as a graph of two nodes. LangGraph also has a TypeScript version, used here. TypeScript also has the [AI SDK](https://github.com/vercel/ai), which works differently: it runs the loop itself, so you only hand it the model, the tools and a step limit. For Rust it is [graph-flow](https://github.com/a-agmon/rs-graph-llm), a much smaller project inspired by LangGraph.

It adapts well, because every choice uses the latest result. The cost is that the history grows with each step, and the model can wander.

## Plan-and-execute: think first

One call writes the steps. Then each step is carried out, and if the tests still fail, the model plans again.

<figure class="fig"><div class="plate"><img class="wide" src="plan.svg" width="540" height="226" alt="A planner writes steps, an executor does them, and if tests fail the planner plans again." loading="lazy"></div><figcaption>The plan only changes after a failed test run. Notes carry over to the next plan (an example run).</figcaption></figure>

=== "Python"

    === "plan_execute.py"

        ```python title="plan_execute.py"
        def plan_and_execute(task, planner, model, tools,
                             max_plans=3):
            notes = []
            for _ in range(max_plans):
                # the plan is a list of short instructions
                for step in planner(task, notes):
                    answer = react(step, model, tools, max_steps=4)
                    notes.append((step, answer))
                if tools["run_tests"]():
                    return True
            return False
        ```

    === "plan_langgraph.py"

        ```python title="plan_langgraph.py"
        from typing import TypedDict

        from langgraph.graph import END, START, StateGraph


        class PlanState(TypedDict):
            notes: list
            plans: int
            passed: bool


        def plan_graph(task, planner, model, tools, max_plans=3):
            def plan_and_run(state):
                notes = list(state["notes"])
                for step in planner(task, notes):
                    notes.append((step, react_graph(step, model, tools, max_steps=4)))
                return {"notes": notes, "plans": state["plans"] + 1}

            def check(state):
                return {"passed": tools["run_tests"]()}

            def after_check(state):
                done = state["passed"] or state["plans"] >= max_plans
                return END if done else "plan_and_run"

            graph = StateGraph(PlanState)
            graph.add_node("plan_and_run", plan_and_run)
            graph.add_node("check", check)
            graph.add_edge(START, "plan_and_run")
            graph.add_edge("plan_and_run", "check")
            graph.add_conditional_edges("check", after_check, ["plan_and_run", END])
            final = graph.compile().invoke(
                {"notes": [], "plans": 0, "passed": False},
                {"recursion_limit": 2 * max_plans + 2})
            return final["passed"]
        ```

=== "Go"

    === "plan_execute.go"

        ```go title="plan_execute.go"
        package agent

        // Planner returns a list of short instructions.
        type Planner func(task string, notes []string) []string

        func PlanAndExecute(task string, planner Planner, model Model, tools Tools,
        	runTests func() bool, maxPlans int) bool {
        	var notes []string
        	for range maxPlans {
        		for _, step := range planner(task, notes) {
        			answer, _ := React(step, model, tools, 4)
        			notes = append(notes, step+": "+answer)
        		}
        		if runTests() {
        			return true
        		}
        	}
        	return false
        }
        ```

    === "plan_eino.go"

        ```go title="plan_eino.go"
        package agent

        import (
        	"context"

        	"github.com/cloudwego/eino/compose"
        )

        type PlanState struct {
        	Notes  []string
        	Plans  int
        	Passed bool
        }

        func PlanGraph(ctx context.Context, task string, planner Planner,
        	model Model, tools Tools, runTests func() bool,
        	maxPlans int) (bool, error) {
        	planAndRun := func(ctx context.Context, s PlanState) (PlanState, error) {
        		for _, step := range planner(task, s.Notes) {
        			// running out of steps leaves the answer empty
        			answer, _ := ReactGraph(ctx, step, model, tools, 4)
        			s.Notes = append(s.Notes, step+": "+answer)
        		}
        		s.Plans++
        		return s, nil
        	}
        	check := func(_ context.Context, s PlanState) (PlanState, error) {
        		s.Passed = runTests()
        		return s, nil
        	}
        	next := func(_ context.Context, s PlanState) (string, error) {
        		if s.Passed || s.Plans >= maxPlans {
        			return compose.END, nil
        		}
        		return "planAndRun", nil
        	}

        	g := compose.NewGraph[PlanState, PlanState]()
        	g.AddLambdaNode("planAndRun", compose.InvokableLambda(planAndRun))
        	g.AddLambdaNode("check", compose.InvokableLambda(check))
        	g.AddEdge(compose.START, "planAndRun")
        	g.AddEdge("planAndRun", "check")
        	g.AddBranch("check", compose.NewGraphBranch(next,
        		map[string]bool{"planAndRun": true, compose.END: true}))

        	run, err := g.Compile(ctx, compose.WithMaxRunSteps(2*maxPlans+1))
        	if err != nil {
        		return false, err
        	}
        	final, err := run.Invoke(ctx, PlanState{})
        	return final.Passed, err
        }
        ```

=== "TypeScript"

    === "plan_execute.ts"

        ```typescript title="plan_execute.ts"
        import { react, type Model, type Tools } from "./react.ts";

        // returns short instructions
        type Planner = (task: string, notes: string[]) => Promise<string[]>;

        export async function planAndExecute(
          task: string, planner: Planner, model: Model, tools: Tools,
          runTests: () => boolean, maxPlans = 3,
        ) {
          const notes: string[] = [];
          for (let i = 0; i < maxPlans; i++) {
            for (const step of await planner(task, notes)) {
              notes.push(`${step}: ${await react(step, model, tools, 4)}`);
            }
            if (runTests()) return true;
          }
          return false;
        }
        ```

    === "plan_langgraph.ts"

        ```typescript title="plan_langgraph.ts"
        import { Annotation, END, START, StateGraph } from "@langchain/langgraph";
        import { reactGraph } from "./react_langgraph.ts";
        import type { Model, Tools } from "./react.ts";

        type Planner = (task: string, notes: string[]) => Promise<string[]>;

        const State = Annotation.Root({
          notes: Annotation<string[]>(),
          plans: Annotation<number>(),
          passed: Annotation<boolean>(),
        });

        export async function planGraph(
          task: string, planner: Planner, model: Model, tools: Tools,
          runTests: () => boolean, maxPlans = 3,
        ) {
          const graph = new StateGraph(State)
            .addNode("planAndRun", async (s) => {
              const notes = [...s.notes];
              for (const step of await planner(task, notes)) {
                notes.push(`${step}: ${await reactGraph(step, model, tools, 4)}`);
              }
              return { notes, plans: s.plans + 1 };
            })
            .addNode("check", () => ({ passed: runTests() }))
            .addEdge(START, "planAndRun")
            .addEdge("planAndRun", "check")
            .addConditionalEdges("check",
              (s) => (s.passed || s.plans >= maxPlans ? END : "planAndRun"),
              ["planAndRun", END]);

          const final = await graph
            .compile()
            .invoke(
              { notes: [], plans: 0, passed: false },
              { recursionLimit: 2 * maxPlans + 2 },
            );
          return final.passed;
        }
        ```

    === "plan_ai_sdk.ts"

        ```typescript title="plan_ai_sdk.ts"
        import {
          generateText, jsonSchema, Output, type LanguageModel,
        } from "ai";
        import { reactAiSdk } from "./react_ai_sdk.ts";
        import type { Tools } from "./react.ts";

        export async function planAiSdk(
          task: string, model: LanguageModel, tools: Tools,
          runTests: () => boolean, maxPlans = 3,
        ) {
          const notes: string[] = [];
          for (let i = 0; i < maxPlans; i++) {
            // the SDK checks that the reply is a list of strings
            const { output: steps } = await generateText({
              model,
              output: Output.array({ element: jsonSchema<string>({ type: "string" }) }),
              prompt: `List short steps for: ${task}\nNotes: ${notes.join("\n")}`,
            });
            for (const step of steps) {
              notes.push(`${step}: ${await reactAiSdk(step, model, tools, 4)}`);
            }
            if (runTests()) return true;
          }
          return false;
        }
        ```

=== "Rust"

    === "plan_execute.rs"

        ```rust title="plan_execute.rs"
        use crate::react::{react, Step, Tools};

        pub fn plan_and_execute(
            task: &str,
            planner: &mut impl FnMut(&str, &[String]) -> Vec<String>,
            model: &mut impl FnMut(&[String]) -> Step,
            tools: &Tools,
            run_tests: &mut impl FnMut() -> bool,
            max_plans: usize,
        ) -> bool {
            let mut notes = Vec::new();
            for _ in 0..max_plans {
                for step in planner(task, &notes) {
                    let answer = react(&step, model, tools, 4);
                    notes.push(format!("{step}: {answer:?}"));
                }
                if run_tests() {
                    return true;
                }
            }
            false
        }
        ```

    === "plan_graph_flow.rs"

        ```rust title="plan_graph_flow.rs"
        use std::sync::Arc;

        use async_trait::async_trait;
        use graph_flow::{
            Context, GraphBuilder, NextAction, Result, Session, Task, TaskResult,
        };

        use crate::react::Tools;
        use crate::react_graph_flow::{react_graph, Model};

        pub type Planner = Arc<dyn Fn(&str, &[String]) -> Vec<String> + Send + Sync>;
        pub type RunTests = Arc<dyn Fn() -> bool + Send + Sync>;

        struct PlanAndRun(String, Planner, Model, Tools);
        struct Check(RunTests, usize);

        #[async_trait]
        impl Task for PlanAndRun {
            fn id(&self) -> &str {
                "plan_and_run"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let Self(task, planner, model, tools) = self;
                let mut notes: Vec<String> = context.get("notes").unwrap_or_default();
                for step in planner(task, &notes) {
                    let answer =
                        react_graph(&step, model.clone(), tools.clone(), 4).await?;
                    notes.push(format!("{step}: {answer:?}"));
                }
                context.set("notes", notes)?;
                Ok(TaskResult::new(None, NextAction::ContinueAndExecute))
            }
        }

        #[async_trait]
        impl Task for Check {
            fn id(&self) -> &str {
                "check"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let passed = (self.0)();
                let plans = context.get::<usize>("plans").unwrap_or(0) + 1;
                context.set("passed", passed)?;
                context.set("plans", plans)?;
                let next = if passed || plans >= self.1 {
                    NextAction::End
                } else {
                    NextAction::ContinueAndExecute
                };
                Ok(TaskResult::new(None, next))
            }
        }

        pub async fn plan_graph(
            task: &str,
            planner: Planner,
            model: Model,
            tools: Tools,
            run_tests: RunTests,
            max_plans: usize,
        ) -> Result<bool> {
            let first = PlanAndRun(task.to_string(), planner, model, tools);
            let graph = GraphBuilder::new("plan")
                .add_task(Arc::new(first))
                .add_task(Arc::new(Check(run_tests, max_plans)))
                .add_edge("plan_and_run", "check")
                .add_edge("check", "plan_and_run")
                .build()?;

            let mut session =
                Session::new_from_task("plan".to_string(), "plan_and_run");
            graph.execute_session(&mut session).await?;
            Ok(session.context.get("passed").unwrap_or(false))
        }
        ```

The library versions are built on their ReAct versions above. The AI SDK has no graph, so there the outer loop stays ordinary code. It also gets the plan as a checked list, and takes no `planner` function.

The plan keeps the agent on track. The weak point is a bad first plan: the agent follows it to the end before it gets to think again.

## Reflection: try, criticise, retry

The agent makes an attempt. Then the same model is asked what is wrong with it, and that feedback goes into the next attempt.[^reflexion]

<figure class="fig"><div class="plate"><img class="wide" src="reflect.svg" width="520" height="142" alt="A worker makes a fix, a critic says what is wrong, and the worker tries again." loading="lazy"></div><figcaption>The same model plays both parts, with different instructions. The feedback goes into the next try (an example run).</figcaption></figure>

=== "Python"

    === "reflection.py"

        ```python title="reflection.py"
        def reflection(task, critic, model, tools,
                       max_tries=3):
            feedback = ""
            for _ in range(max_tries):
                prompt = f"{task}\n{feedback}"
                attempt = react(prompt, model, tools)
                if tools["run_tests"]():
                    return True
                feedback = critic(task, attempt)
            return False
        ```

    === "reflect_langgraph.py"

        ```python title="reflect_langgraph.py"
        from typing import TypedDict

        from langgraph.graph import END, START, StateGraph


        class ReflectState(TypedDict):
            attempt: str
            feedback: str
            tries: int
            passed: bool


        def reflection_graph(task, critic, model, tools, max_tries=3):
            def attempt(state):
                answer = react_graph(f"{task}\n{state['feedback']}", model, tools)
                return {"attempt": answer, "tries": state["tries"] + 1,
                        "passed": tools["run_tests"]()}

            def criticise(state):
                return {"feedback": critic(task, state["attempt"])}

            def after_attempt(state):
                return END if state["passed"] else "criticise"

            def after_criticise(state):
                return "attempt" if state["tries"] < max_tries else END

            graph = StateGraph(ReflectState)
            graph.add_node("attempt", attempt)
            graph.add_node("criticise", criticise)
            graph.add_edge(START, "attempt")
            graph.add_conditional_edges("attempt", after_attempt, ["criticise", END])
            graph.add_conditional_edges("criticise", after_criticise,
                                        ["attempt", END])
            final = graph.compile().invoke(
                {"attempt": "", "feedback": "", "tries": 0, "passed": False},
                {"recursion_limit": 2 * max_tries + 2})
            return final["passed"]
        ```

=== "Go"

    === "reflection.go"

        ```go title="reflection.go"
        package agent

        type Critic func(task, attempt string) string

        func Reflection(task string, critic Critic, model Model, tools Tools,
        	runTests func() bool, maxTries int) bool {
        	feedback := ""
        	for range maxTries {
        		attempt, _ := React(task+"\n"+feedback, model, tools, 10)
        		if runTests() {
        			return true
        		}
        		feedback = critic(task, attempt)
        	}
        	return false
        }
        ```

    === "reflect_eino.go"

        ```go title="reflect_eino.go"
        package agent

        import (
        	"context"

        	"github.com/cloudwego/eino/compose"
        )

        type ReflectState struct {
        	Attempt  string
        	Feedback string
        	Tries    int
        	Passed   bool
        }

        func ReflectionGraph(ctx context.Context, task string, critic Critic,
        	model Model, tools Tools, runTests func() bool,
        	maxTries int) (bool, error) {
        	attempt := func(ctx context.Context, s ReflectState) (ReflectState, error) {
        		// running out of steps leaves the attempt empty
        		s.Attempt, _ = ReactGraph(ctx, task+"\n"+s.Feedback, model, tools, 10)
        		s.Tries++
        		s.Passed = runTests()
        		return s, nil
        	}
        	criticise := func(_ context.Context, s ReflectState) (ReflectState, error) {
        		s.Feedback = critic(task, s.Attempt)
        		return s, nil
        	}
        	afterAttempt := func(_ context.Context, s ReflectState) (string, error) {
        		if s.Passed {
        			return compose.END, nil
        		}
        		return "criticise", nil
        	}
        	afterCriticise := func(_ context.Context, s ReflectState) (string, error) {
        		if s.Tries >= maxTries {
        			return compose.END, nil
        		}
        		return "attempt", nil
        	}

        	g := compose.NewGraph[ReflectState, ReflectState]()
        	g.AddLambdaNode("attempt", compose.InvokableLambda(attempt))
        	g.AddLambdaNode("criticise", compose.InvokableLambda(criticise))
        	g.AddEdge(compose.START, "attempt")
        	g.AddBranch("attempt", compose.NewGraphBranch(afterAttempt,
        		map[string]bool{"criticise": true, compose.END: true}))
        	g.AddBranch("criticise", compose.NewGraphBranch(afterCriticise,
        		map[string]bool{"attempt": true, compose.END: true}))

        	run, err := g.Compile(ctx, compose.WithMaxRunSteps(2*maxTries+1))
        	if err != nil {
        		return false, err
        	}
        	final, err := run.Invoke(ctx, ReflectState{})
        	return final.Passed, err
        }
        ```

=== "TypeScript"

    === "reflection.ts"

        ```typescript title="reflection.ts"
        import { react, type Model, type Tools } from "./react.ts";

        type Critic = (task: string, attempt: string | null) => Promise<string>;

        export async function reflection(
          task: string, critic: Critic, model: Model, tools: Tools,
          runTests: () => boolean, maxTries = 3,
        ) {
          let feedback = "";
          for (let i = 0; i < maxTries; i++) {
            const attempt = await react(`${task}\n${feedback}`, model, tools);
            if (runTests()) return true;
            feedback = await critic(task, attempt);
          }
          return false;
        }
        ```

    === "reflect_langgraph.ts"

        ```typescript title="reflect_langgraph.ts"
        import { Annotation, END, START, StateGraph } from "@langchain/langgraph";
        import { reactGraph } from "./react_langgraph.ts";
        import type { Model, Tools } from "./react.ts";

        type Critic = (task: string, attempt: string | null) => Promise<string>;

        const State = Annotation.Root({
          attempt: Annotation<string | null>(),
          feedback: Annotation<string>(),
          tries: Annotation<number>(),
          passed: Annotation<boolean>(),
        });

        export async function reflectionGraph(
          task: string, critic: Critic, model: Model, tools: Tools,
          runTests: () => boolean, maxTries = 3,
        ) {
          const graph = new StateGraph(State)
            .addNode("tryOnce", async (s) => ({
              attempt: await reactGraph(`${task}\n${s.feedback}`, model, tools),
              tries: s.tries + 1,
              passed: runTests(),
            }))
            .addNode("criticise", async (s) => ({
              feedback: await critic(task, s.attempt),
            }))
            .addEdge(START, "tryOnce")
            .addConditionalEdges("tryOnce",
              (s) => (s.passed ? END : "criticise"), ["criticise", END])
            .addConditionalEdges("criticise",
              (s) => (s.tries < maxTries ? "tryOnce" : END), ["tryOnce", END]);

          const final = await graph
            .compile()
            .invoke(
              { attempt: null, feedback: "", tries: 0, passed: false },
              { recursionLimit: 2 * maxTries + 2 },
            );
          return final.passed;
        }
        ```

    === "reflect_ai_sdk.ts"

        ```typescript title="reflect_ai_sdk.ts"
        import { generateText, type LanguageModel } from "ai";
        import { reactAiSdk } from "./react_ai_sdk.ts";
        import type { Tools } from "./react.ts";

        export async function reflectionAiSdk(
          task: string, model: LanguageModel, tools: Tools,
          runTests: () => boolean, maxTries = 3,
        ) {
          let feedback = "";
          for (let i = 0; i < maxTries; i++) {
            const attempt = await reactAiSdk(`${task}\n${feedback}`, model, tools);
            if (runTests()) return true;
            // same model, different instructions: now it is the critic
            const critic = await generateText({
              model,
              system: "Say what is wrong with this attempt. Do not fix it.",
              prompt: `Task: ${task}\nAttempt: ${attempt}`,
            });
            feedback = critic.text;
          }
          return false;
        }
        ```

=== "Rust"

    === "reflection.rs"

        ```rust title="reflection.rs"
        use crate::react::{react, Step, Tools};

        pub fn reflection(
            task: &str,
            critic: &mut impl FnMut(&str, Option<String>) -> String,
            model: &mut impl FnMut(&[String]) -> Step,
            tools: &Tools,
            run_tests: &mut impl FnMut() -> bool,
            max_tries: usize,
        ) -> bool {
            let mut feedback = String::new();
            for _ in 0..max_tries {
                let attempt = react(&format!("{task}\n{feedback}"), model, tools, 10);
                if run_tests() {
                    return true;
                }
                feedback = critic(task, attempt);
            }
            false
        }
        ```

    === "reflect_graph_flow.rs"

        ```rust title="reflect_graph_flow.rs"
        use std::sync::Arc;

        use async_trait::async_trait;
        use graph_flow::{
            Context, GraphBuilder, NextAction, Result, Session, Task, TaskResult,
        };

        use crate::react::Tools;
        use crate::react_graph_flow::{react_graph, Model};

        pub type Critic = Arc<dyn Fn(&str, Option<String>) -> String + Send + Sync>;
        pub type RunTests = Arc<dyn Fn() -> bool + Send + Sync>;

        struct Attempt(String, Model, Tools, RunTests);
        struct Criticise(String, Critic, usize);

        #[async_trait]
        impl Task for Attempt {
            fn id(&self) -> &str {
                "attempt"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let Self(task, model, tools, run_tests) = self;
                let feedback: String = context.get("feedback").unwrap_or_default();
                let prompt = format!("{task}\n{feedback}");
                let answer =
                    react_graph(&prompt, model.clone(), tools.clone(), 10).await?;
                context.set("attempt", answer)?;
                let passed = run_tests();
                context.set("passed", passed)?;
                let next = if passed {
                    NextAction::End
                } else {
                    NextAction::ContinueAndExecute
                };
                Ok(TaskResult::new(None, next))
            }
        }

        #[async_trait]
        impl Task for Criticise {
            fn id(&self) -> &str {
                "criticise"
            }

            async fn run(&self, context: Context) -> Result<TaskResult> {
                let Self(task, critic, max_tries) = self;
                let attempt = context.get("attempt").unwrap_or_default();
                context.set("feedback", critic(task, attempt))?;
                let tries = context.get::<usize>("tries").unwrap_or(0) + 1;
                context.set("tries", tries)?;
                let next = if tries < *max_tries {
                    NextAction::ContinueAndExecute
                } else {
                    NextAction::End
                };
                Ok(TaskResult::new(None, next))
            }
        }

        pub async fn reflection_graph(
            task: &str,
            critic: Critic,
            model: Model,
            tools: Tools,
            run_tests: RunTests,
            max_tries: usize,
        ) -> Result<bool> {
            let attempt = Attempt(task.to_string(), model, tools, run_tests);
            let criticise = Criticise(task.to_string(), critic, max_tries);
            let graph = GraphBuilder::new("reflection")
                .add_task(Arc::new(attempt))
                .add_task(Arc::new(criticise))
                .add_edge("attempt", "criticise")
                .add_edge("criticise", "attempt")
                .build()?;

            let mut session = Session::new_from_task("reflect".to_string(), "attempt");
            graph.execute_session(&mut session).await?;
            Ok(session.context.get("passed").unwrap_or(false))
        }
        ```

In the AI SDK version there is no `critic` function either: the same model is called again with different instructions.

It can rescue a near miss. But a model reviewing its own work may repeat its own blind spot.

## Tools: what the agent can do

A tool is a function the model may ask for. The model never runs anything itself: it returns a name and arguments, and your code decides what to do with them. For this job, three are enough: read a file, edit a file and run the tests.

- **Give each tool a clear name, one sentence on what it does, and typed arguments.** The description is all the model has to choose by. Model providers have a tool-calling feature that takes these and returns the choice in a fixed shape.
- **Keep the list short.** Every extra tool is more text to send and more ways to pick the wrong one.
- **Return something the model can act on.** "File not found: src/app.py" helps it recover. A bare "error" doesn't.

The [Model Context Protocol](https://modelcontextprotocol.io/) (MCP) is an open standard for offering tools to many agents from one server. You don't need it when the tools are functions in your own program.

## Safety: limit what it can touch

Assume the model will one day ask for the wrong thing. It may misread the task, or a file or test log may contain text that reads like an instruction, which is called prompt injection. A prompt that says "never do this" is not a lock, so put the limits in code.

- **Keep file tools inside the project.** Check every path before using it.
- **Run the tests in a sandbox**, such as a container with no network and no secrets. Running tests means running code the model wrote.
- **Protect the tests.** An agent told to make a test pass may edit the test. Make those files read-only, or reject changes to them.
- **Ask a person first** for anything you can't undo, such as deleting data, sending mail or deploying.

=== "Python"

    === "safe_path.py"
        ```python title="safe_path.py"
        from pathlib import Path
        
        
        def safe_path(root, path, writing=False):
            root = Path(root).resolve()
            full = (root / path).resolve()  # follows ".." and links before checking
            if not full.is_relative_to(root):
                raise ValueError(f"{path} is outside the project")
            if writing and "tests" in full.relative_to(root).parts:
                raise ValueError("tests are read-only")
            return full
        ```

=== "Go"

    === "safe_path.go"
        ```go title="safe_path.go"
        package agent
        
        import (
        	"errors"
        	"os"
        	"path"
        	"slices"
        	"strings"
        )
        
        // os.Root (Go 1.25+) refuses ".." and links that lead outside its folder.
        // Open it once with os.OpenRoot(project).
        func ReadFile(root *os.Root, name string) ([]byte, error) {
        	return root.ReadFile(name)
        }
        
        func WriteFile(root *os.Root, name string, data []byte) error {
        	if slices.Contains(strings.Split(path.Clean(name), "/"), "tests") {
        		return errors.New("tests are read-only")
        	}
        	return root.WriteFile(name, data, 0o644)
        }
        ```

=== "TypeScript"

    === "safe_path.ts"
        ```typescript title="safe_path.ts"
        import { lstatSync, realpathSync } from "node:fs";
        import { basename, dirname, isAbsolute, join, relative, resolve, sep } from "node:path";
        
        export function safePath(root: string, path: string, writing = false) {
          const base = realpathSync(root);
          let head = resolve(base, path); // applies ".."
          const tail: string[] = [];
          // follow links on the part that already exists
          while (!lstatSync(head, { throwIfNoEntry: false })) {
            tail.unshift(basename(head));
            head = dirname(head);
          }
          const full = join(realpathSync(head), ...tail);
          const inside = relative(base, full);
          if (inside === ".." || inside.startsWith(".." + sep) || isAbsolute(inside)) {
            throw new Error(`${path} is outside the project`);
          }
          if (writing && inside.split(sep).includes("tests")) {
            throw new Error("tests are read-only");
          }
          return full;
        }
        ```

=== "Rust"

    === "safe_path.rs"
        ```rust title="safe_path.rs"
        use std::path::{Component, Path, PathBuf};
        
        pub fn safe_path(root: &Path, path: &str, writing: bool) -> Result<PathBuf, String> {
            let base = root.canonicalize().map_err(|e| e.to_string())?;
            let mut wanted = base.clone();
            for part in Path::new(path).components() {
                match part {
                    Component::ParentDir => {
                        wanted.pop();
                    }
                    other => wanted.push(other), // an absolute path replaces the base
                }
            }
            // follow links on the part that already exists
            let mut head = wanted.clone();
            while head.symlink_metadata().is_err() && head.pop() {}
            let rest = wanted.strip_prefix(&head).map_err(|e| e.to_string())?;
            let mut full = head.canonicalize().map_err(|e| e.to_string())?;
            if !rest.as_os_str().is_empty() {
                full.push(rest);
            }
        
            let inside = full
                .strip_prefix(&base)
                .map_err(|_| format!("{path} is outside the project"))?;
            if writing && inside.components().any(|c| c.as_os_str() == "tests") {
                return Err("tests are read-only".into());
            }
            Ok(full)
        }
        ```

<figure class="fig"><div class="plate"><img src="gate.svg" width="360" height="250" alt="The model asks for a tool call and your code checks it. Safe calls inside the project run, actions that can't be undone wait for a person, and anything outside the project or touching tests is refused." loading="lazy"></div><figcaption>The check is code, so the model can't talk its way past it.</figcaption></figure>

## When things fail

The plain loops above stop at a step limit, but a tool that raises an error or a name the model made up would crash them. Send the problem back as a result, so the model can try something else:

=== "Python"

    === "call_tool.py"
        ```python title="call_tool.py"
        def call_tool(tools, step, limit=4000):
            name = step.get("tool")
            if name not in tools:
                return f"error: no tool called {name!r}. Use one of: {', '.join(tools)}"
            try:
                result = str(tools[name](**step.get("args", {})))
            except Exception as error:
                result = f"error: {type(error).__name__}: {error}"
            return result[-limit:]  # test logs put the failure at the end
        ```

=== "Go"

    === "call_tool.go"
        ```go title="call_tool.go"
        package agent
        
        import (
        	"fmt"
        	"maps"
        	"slices"
        	"strings"
        )
        
        func CallTool(tools Tools, step Step, limit int) (result string) {
        	tool, ok := tools[step.Tool]
        	if !ok {
        		names := strings.Join(slices.Sorted(maps.Keys(tools)), ", ")
        		return fmt.Sprintf("error: no tool called %q. Use one of: %s", step.Tool, names)
        	}
        	defer func() {
        		if r := recover(); r != nil {
        			result = fmt.Sprint("error: ", r)
        		}
        	}()
        	result = tool(step.Args)
        	if len(result) > limit { // test logs put the failure at the end
        		result = strings.ToValidUTF8(result[len(result)-limit:], "")
        	}
        	return result
        }
        ```

=== "TypeScript"

    === "call_tool.ts"
        ```typescript title="call_tool.ts"
        import type { Tools } from "./react";
        
        export function callTool(tools: Tools, name: string, args: string, limit = 4000) {
          if (!Object.hasOwn(tools, name)) {
            const names = Object.keys(tools).join(", ");
            return `error: no tool called "${name}". Use one of: ${names}`;
          }
          let result: string;
          try {
            result = tools[name](args);
          } catch (error) {
            result = `error: ${error}`;
          }
          return result.slice(-limit); // test logs put the failure at the end
        }
        ```

=== "Rust"

    === "call_tool.rs"
        ```rust title="call_tool.rs"
        use crate::react::Tools;
        use std::panic::catch_unwind;
        
        pub fn call_tool(tools: &Tools, name: &str, args: &str, limit: usize) -> String {
            let Some(tool) = tools.get(name) else {
                let names: Vec<_> = tools.keys().copied().collect();
                return format!("error: no tool called {name:?}. Use one of: {}", names.join(", "));
            };
            let result = catch_unwind(|| tool(args))
                .unwrap_or_else(|_| "error: the tool crashed".to_string());
            // test logs put the failure at the end
            let skip = result.chars().count().saturating_sub(limit);
            result.chars().skip(skip).collect()
        }
        ```

In the ReAct loop, call this instead of calling the tool directly.

- **Set a time limit on anything that can hang**, such as a timeout on the command that runs the tests.
- **Retry model calls that fail for passing reasons**, such as rate limits and server errors, waiting longer each time. Don't blindly retry a tool that changes something, or it may happen twice.
- **Limit more than steps:** total time and money per task too.
- **Say how it ended.** "Solved", "ran out of steps" and "crashed" need different fixes, so record which one it was.

<figure class="fig"><div class="plate"><img src="errors.svg" width="360" height="170" alt="The model calls a tool and gets back the result or the error. When the step, time or money limit is reached, stop and record why." loading="lazy"></div><figcaption>An error goes back to the model; a limit ends the run.</figcaption></figure>

## Keeping the cost down

A model call normally has no memory, so every step sends the instructions, the tools and the history again. In a long run that repeated text is most of what you send. Each pattern adds to the bill in its own way:

| Pattern | Where the extra tokens go |
|---|---|
| ReAct | A history that is sent again, a bit longer, at every step |
| Plan-and-execute | Planning calls, on top of a small ReAct loop for each step |
| Reflection | A review call and another full attempt after each failure |

### Cache the part that repeats

Prompt caching lets the provider reuse the start of a prompt it has just processed, usually at a lower price. It only works when that start is exactly the same, so order the prompt from what never changes to what changes most:

1. Tool definitions and instructions.
2. The task and any reference files.
3. The history, with new results added at the end.

A timestamp at the top, a reordered tool list or an edited old message can lose the saving. Providers differ on the details: some cache automatically and some need you to mark what to cache, short prompts may not qualify, and writing to the cache can cost extra. Check the usage numbers in the response to see that you are getting hits. See the guides from [Anthropic](https://platform.claude.com/docs/en/build-with-claude/prompt-caching), [OpenAI](https://developers.openai.com/api/docs/guides/prompt-caching) and [Google](https://ai.google.dev/gemini-api/docs/caching).

### Send less

- **Trim tool results.** Return the failing assertion and the lines around it, not the whole test log.
- **Shorten old history in long runs.** Summarise or drop old steps once in a while. Doing it at every step changes the start of the prompt each time, which defeats the cache.
- **Stop loops early.** Keep the step limit, and stop or change course when the agent repeats the same action and gets the same result.

### Make fewer or cheaper calls

- Start with ReAct, and add planning or reflection only when it fixes a failure you have seen.
- Try a small model for simple steps and keep the large one for planning or review. A cache belongs to one model, so switching in the middle of a history starts it again.

Count the cost of a finished task, not of one call. A cheap model that needs three tries can cost more than a better one that needs one.

## How to measure them

One good run proves little, because the same agent can pass a task once and fail it the next time. So collect a fixed set of cases, ideally failing tests from real bugs you have fixed, and run each approach on each case several times.

| Measure | What it tells you |
|---|---|
| Pass rate | How often the job gets done |
| Cost per solved task | All the money spent, divided by the passes. Failures count too |
| Steps | Whether the agent wanders |
| Time | How long someone waits |
| Changed tests | How often it tried to pass by editing the tests |

The script below runs the set and reports these. `solve` is any of the approaches above, wrapped so that it returns what it used, including when it gives up. Take the cost from the usage numbers your model provider returns.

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

Change one thing at a time, such as the pattern, the model or the prompt, and keep the cases the same. With only a few cases, a difference of one or two passes may be chance. Read some of the failed runs too: the numbers say that something went wrong, and the history says why.

## Tracing: see what happened

A pass rate tells you that runs fail, not why. To find out, record every step as it happens: one line for each model call and each tool call, with an id that ties the run together.

| Record | So you can see |
|---|---|
| Run id and step number | Which lines belong together, and in what order |
| Model, tokens in and out, cached tokens | Where the money goes |
| Tool name, arguments and the end of the result | What the agent tried, and what came back |
| Time each call took | What is slow |
| How the run ended | Solved, out of steps or crashed |

A file of JSON lines is enough to start:

=== "Python"

    === "trace.py"
        ```python title="trace.py"
        import json
        import time
        import uuid
        
        
        def tracer(path="trace.jsonl"):
            run = uuid.uuid4().hex[:8]  # ties the lines of one run together
        
            def log(event, **data):
                line = {"run": run, "at": time.time(), "event": event, **data}
                with open(path, "a", encoding="utf-8") as f:
                    f.write(json.dumps(line, default=str) + "\n")
        
            return log
        ```

=== "Go"

    === "trace.go"
        ```go title="trace.go"
        package agent
        
        import (
        	"crypto/rand"
        	"io"
        	"log/slog"
        )
        
        // The standard logger already writes one JSON line per call.
        // The run id ties the lines of one run together.
        func Tracer(w io.Writer) *slog.Logger {
        	run := rand.Text()[:8]
        	return slog.New(slog.NewJSONHandler(w, nil)).With("run", run)
        }
        ```

=== "TypeScript"

    === "trace.ts"
        ```typescript title="trace.ts"
        import { randomUUID } from "node:crypto";
        import { appendFileSync } from "node:fs";
        
        export function tracer(path = "trace.jsonl") {
          const run = randomUUID().slice(0, 8); // ties the lines of one run together
        
          return (event: string, data: object = {}) => {
            const line = { run, at: Date.now() / 1000, event, ...data };
            appendFileSync(path, JSON.stringify(line) + "\n");
          };
        }
        ```

=== "Rust"

    === "trace.rs"
        ```rust title="trace.rs"
        use serde_json::{json, Value};
        use std::fs::{File, OpenOptions};
        use std::io::{self, Write};
        use std::time::{SystemTime, UNIX_EPOCH};
        
        pub struct Tracer {
            run: String, // ties the lines of one run together
            file: File,
        }
        
        impl Tracer {
            pub fn new(path: &str, run: &str) -> io::Result<Self> {
                let file = OpenOptions::new().create(true).append(true).open(path)?;
                Ok(Tracer { run: run.to_string(), file })
            }
        
            pub fn log(&mut self, event: &str, data: Value) -> io::Result<()> {
                let at = SystemTime::now().duration_since(UNIX_EPOCH).unwrap_or_default();
                let line = json!({ "run": self.run, "at": at.as_secs_f64(), "event": event, "data": data });
                writeln!(self.file, "{line}")
            }
        }
        ```

Call it after each model reply and each tool result. In Python that looks like `log("tool", step=3, name="run_tests", result=result[-500:])`.

- **Read the failed runs.** Look for the same action repeated, a tool error the model ignored, or a result cut off before the useful part.
- **Treat logs as private data.** Prompts and tool results can hold customer details or secrets. Remove what you don't need, limit who can read them and delete old ones.
- **Move to a tracing tool when files stop being enough.** [OpenTelemetry](https://opentelemetry.io/) is the common standard, and [Langfuse](https://langfuse.com/) and [LangSmith](https://www.langchain.com/langsmith) show each run as a tree of calls.

<figure class="fig"><div class="plate"><img src="trace.svg" width="360" height="244" alt="An example trace of one run: each model call and tool call is a line with its step number, and the last line says the run ran out of steps." loading="lazy"></div><figcaption>A made-up run, to show what one line per step looks like.</figcaption></figure>

## Which one to pick

These are rules of thumb. I haven't measured them:

| Pattern | Likely to suit | Likely problem |
|---|---|---|
| One-shot | Small changes where you know which files matter | No second chance |
| ReAct | Short jobs where each result changes the next move | Wandering, long history |
| Plan-and-execute | Longer jobs with clear steps | A bad first plan |
| Reflection | Jobs with a cheap way to check the answer | Extra cost for each retry |

Autonomy is how much the model decides about what happens next. More of it handles jobs you couldn't write down in advance, and makes the cost harder to predict. The levels are rough, and calls are per job:

| Pattern | Autonomy, calls |
|---|---|
| One-shot | None. One call |
| ReAct | High. One per step, up to a limit |
| Plan-and-execute | High. Planning, plus a loop for each step |
| Reflection | Medium. An attempt and a review each round |

[^react]: Yao et al., [ReAct: Synergizing Reasoning and Acting in Language Models](https://arxiv.org/abs/2210.03629).

[^reflexion]: A related idea with memory across attempts is Shinn et al., [Reflexion](https://arxiv.org/abs/2303.11366).
