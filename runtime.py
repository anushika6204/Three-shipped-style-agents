import json
import os
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


@dataclass
class Agent:
    tools: Dict[str, Dict[str, Any]]
    system_prompt: str
    max_steps: int = 10
    model: str = "gpt-4o-mini"
    trace: list = field(default_factory=list)
    response_fn: Optional[Callable[[List[Dict[str, str]], int], Dict[str, Any]]] = None

    def _system(self) -> str:
        listing = "\n".join(
            f"- {name}({', '.join(spec.get('args', []))}): {spec.get('desc', '')}"
            for name, spec in self.tools.items()
        )
        return (
            f"{self.system_prompt}\nTools:\n{listing}\n"
            "Reply with ONLY JSON: "
            '{"thought":"","action":"tool|final","args":{},"answer":""}'
        )

    def _request(self, messages: List[Dict[str, str]], step: int) -> tuple[Dict[str, Any], int, int]:
        if self.response_fn is not None:
            return self.response_fn(messages, step), 0, 0

        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "OPENAI_API_KEY is not set. Set it to use the live model, "
                "or pass response_fn for a deterministic run."
            )

        from openai import OpenAI

        client = OpenAI(api_key=api_key)
        started = time.time()
        result = client.chat.completions.create(
            model=self.model,
            temperature=0,
            response_format={"type": "json_object"},
            messages=messages,
        )
        usage = getattr(result, "usage", None)
        input_tokens = getattr(usage, "prompt_tokens", 0) or 0
        output_tokens = getattr(usage, "completion_tokens", 0) or 0
        raw = result.choices[0].message.content
        return json.loads(raw), input_tokens, output_tokens

    def run(self, goal: str) -> Dict[str, Any]:
        messages = [
            {"role": "system", "content": self._system()},
            {"role": "user", "content": goal},
        ]
        started = time.time()
        observations = 0
        input_tokens = 0
        output_tokens = 0
        previous_action = None
        repeated_count = 0

        for step in range(1, self.max_steps + 1):
            try:
                decision, in_used, out_used = self._request(messages, step)
                input_tokens += in_used
                output_tokens += out_used
            except Exception as exc:
                entry = {
                    "step": step,
                    "goal": goal,
                    "action": "error",
                    "args": {},
                    "observation": f"model error: {exc}",
                    "observation_source": "runtime",
                }
                self.trace.append(entry)
                return self._result(False, "model error", step, started, input_tokens, output_tokens)

            if not isinstance(decision, dict):
                decision = {}
            entry = {"step": step, "goal": goal, **decision}
            action = decision.get("action")
            args = decision.get("args", {})
            if not isinstance(args, dict):
                args = {}
                entry["args"] = args

            if action == "final":
                if observations == 0:
                    entry["observation"] = "premature final: at least one tool observation is required"
                    entry["observation_source"] = "runtime"
                    entry["failure_class"] = "premature_final"
                    self.trace.append(entry)
                    messages += [
                        {"role": "assistant", "content": json.dumps(decision)},
                        {"role": "user", "content": "Do not finish yet. Use at least one tool first."},
                    ]
                    continue
                self.trace.append(entry)
                return self._result(
                    True,
                    decision.get("answer", ""),
                    step,
                    started,
                    input_tokens,
                    output_tokens,
                )

            tool = self.tools.get(action)
            action_signature = (action, json.dumps(args, sort_keys=True))
            if tool is None:
                observation = f"unknown tool {action}"
                entry["failure_class"] = "hallucinated_tool"
            elif (
                action_signature == previous_action
                and not (
                    tool.get("allow_repeat_once", False)
                    and repeated_count == 0
                )
            ):
                observation = f"loop prevented: repeated {action} with the same arguments"
                entry["failure_class"] = "looping"
            else:
                try:
                    required = tool.get("args", [])
                    missing = [name for name in required if name not in args]
                    if missing:
                        observation = f"missing arguments: {', '.join(missing)}"
                        entry["failure_class"] = "tool_misuse"
                    else:
                        observation = tool["fn"](**args)
                except Exception as exc:
                    observation = f"tool error: {type(exc).__name__}: {exc}"
                    entry["failure_class"] = "tool_misuse"

            if action_signature == previous_action:
                repeated_count += 1
            else:
                repeated_count = 0
            previous_action = action_signature
            observations += 1
            entry["observation"] = str(observation)[:800]
            entry["observation_source"] = "environment"
            self.trace.append(entry)
            messages += [
                {"role": "assistant", "content": json.dumps(decision)},
                {"role": "user", "content": f"Observation: {observation}"},
            ]

        return self._result(False, "step limit", self.max_steps, started, input_tokens, output_tokens)

    def _result(
        self,
        ok: bool,
        answer: str,
        steps: int,
        started: float,
        input_tokens: int,
        output_tokens: int,
    ) -> Dict[str, Any]:
        return {
            "ok": ok,
            "answer": answer,
            "steps": steps,
            "secs": round(time.time() - started, 3),
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "trace": self.trace,
        }
