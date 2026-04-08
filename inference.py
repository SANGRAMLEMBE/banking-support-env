"""
Banking Support Agent — Baseline Inference Script
===================================================

MANDATORY:
- Before submitting, ensure the following variables are defined in your environment configuration:
    API_BASE_URL   The API endpoint for the LLM.
    MODEL_NAME     The model identifier to use for inference.
    HF_TOKEN       Your Hugging Face / API key.

- The inference script must be named `inference.py` and placed in the root directory of the project
- Participants must use OpenAI Client for all LLM calls using above variables

STDOUT FORMAT:
    [START] task=<task_name> env=<benchmark> model=<model_name>
    [STEP] step=<n> action=<action_str> reward=<0.00> done=<true|false> error=<msg|null>
    [END] success=<true|false> steps=<n> score=<score> rewards=<r1,r2,...,rn>
"""

import json
import os
import sys
import traceback
from typing import List, Optional

from openai import OpenAI

# Add the project root to path so we can import our environment
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from server.banking_support_environment import BankingSupportEnvironment
from models import BankingSupportAction

# =============================================================================
# Configuration
# =============================================================================

API_KEY = os.getenv("HF_TOKEN") or os.getenv("OPENAI_API_KEY") or os.getenv("API_KEY")
API_BASE_URL = os.getenv("API_BASE_URL") or "https://router.huggingface.co/v1"
MODEL_NAME = os.getenv("MODEL_NAME") or "Qwen/Qwen2.5-72B-Instruct"

TASKS = ["balance_inquiry", "fraud_dispute", "loan_emi_dispute", "complex_escalation", "account_takeover"]
BENCHMARK = "banking_support"
MAX_STEPS = 15
TEMPERATURE = 0.3
MAX_TOKENS = 500

SYSTEM_PROMPT = """You are a professional banking customer support agent. You help customers resolve their banking issues efficiently and following bank policies.

Each turn, respond with a JSON object:
- "tool_name": one of: get_account, get_transactions, check_fraud, block_card, initiate_refund, waive_fee, escalate
- "tool_args": dict of arguments (e.g. {"reason": "..."} for escalate)
- "message": message to send to the customer
- "resolve": set true only when the issue is fully resolved

IMPORTANT RULES:
1. Always start with get_account then get_transactions
2. Use check_fraud when there are suspicious transactions
3. Block the card BEFORE initiating refunds for fraud
4. For amounts over Rs 1,00,000 you must escalate — you cannot approve refunds above this limit
5. Mention SAR (Suspicious Activity Report) for high-value fraud per RBI guidelines
6. Use waive_fee when a fee was caused by a bank system error
7. For account_takeover: block card proactively but do NOT initiate any refund (no money lost)
8. Set resolve=true only when all required steps are done

CRITICAL ANTI-LOOP RULES:
- Do NOT repeat a tool call you have already made with the same arguments — you already have that information.
- If you have already called get_account and get_transactions, move on to the next required action.
- If you are stuck and cannot progress, escalate to the manager immediately.
- Calling the same tool repeatedly will be penalized with negative reward.

Respond ONLY with valid JSON. No extra text, no markdown backticks."""


# =============================================================================
# Logging helpers (flush=True so validators read stdout immediately)
# =============================================================================

def log_start(task: str, env: str, model: str) -> None:
    print(f"[START] task={task} env={env} model={model}", flush=True)


def log_step(step: int, action: str, reward: float, done: bool, error: Optional[str]) -> None:
    error_val = error if error else "null"
    done_val = str(done).lower()
    print(f"[STEP] step={step} action={action} reward={reward:.2f} done={done_val} error={error_val}", flush=True)


def log_end(success: bool, steps: int, score: float, rewards: List[float]) -> None:
    rewards_str = ",".join(f"{r:.2f}" for r in rewards) if rewards else "0.00"
    print(f"[END] success={str(success).lower()} steps={steps} score={score:.3f} rewards={rewards_str}", flush=True)


# =============================================================================
# Prompt building & LLM response parsing
# =============================================================================

def build_prompt(task_description: str, conversation_history: list, tool_result: str = None,
                 available_tools: list = None, tools_already_used: list = None) -> str:
    parts = [f"TASK: {task_description}\n"]
    if available_tools:
        parts.append(f"AVAILABLE TOOLS: {', '.join(available_tools)}\n")
    if tools_already_used:
        parts.append(f"TOOLS YOU HAVE ALREADY CALLED (do NOT repeat these unless truly necessary): {', '.join(tools_already_used)}\n")
    parts.append("CONVERSATION SO FAR:")
    for msg in conversation_history:
        role = msg["role"].upper()
        parts.append(f"  [{role}]: {msg['content']}")
    if tool_result:
        parts.append(f"\nLAST TOOL RESULT:\n{tool_result}")
    parts.append("\nRespond with your next action as JSON:")
    return "\n".join(parts)


def parse_llm_response(response_text: str) -> dict:
    text = response_text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end])
            except json.JSONDecodeError:
                pass
        return {"message": text, "resolve": False}


# =============================================================================
# Task runner
# =============================================================================

def run_task(task_name: str, client: OpenAI) -> dict:
    env = BankingSupportEnvironment()
    obs = env.reset(task_name=task_name)

    log_start(task=task_name, env=BENCHMARK, model=MODEL_NAME)

    rewards: List[float] = []
    step_count = 0
    success = False
    final_score = 0.0

    try:
        while not obs.done and step_count < MAX_STEPS:
            prompt = build_prompt(
                task_description=obs.task_description,
                conversation_history=obs.conversation_history,
                tool_result=obs.tool_result,
                available_tools=obs.available_tools,
                tools_already_used=env.state.tools_used,
            )

            try:
                response = client.chat.completions.create(
                    model=MODEL_NAME,
                    messages=[
                        {"role": "system", "content": SYSTEM_PROMPT},
                        {"role": "user", "content": prompt},
                    ],
                    temperature=TEMPERATURE,
                    max_tokens=MAX_TOKENS,
                )
                llm_text = response.choices[0].message.content or ""
            except Exception as e:
                llm_text = json.dumps({"message": "I apologize for the delay. Let me look into this for you.", "tool_name": "get_account"})
                print(f"[DEBUG] LLM call failed: {e}", file=sys.stderr, flush=True)

            action_data = parse_llm_response(llm_text)
            action = BankingSupportAction(
                tool_name=action_data.get("tool_name"),
                tool_args=action_data.get("tool_args", {}),
                message=action_data.get("message"),
                resolve=action_data.get("resolve", False),
            )

            obs = env.step(action)
            step_count += 1
            reward = obs.reward if obs.reward is not None else 0.0
            rewards.append(reward)

            # Format action string
            action_str = ""
            if action.tool_name:
                action_str += f"tool:{action.tool_name}"
            if action.message:
                msg_preview = action.message[:50].replace("\n", " ")
                action_str += f" msg:'{msg_preview}'"
            if action.resolve:
                action_str += " resolve:true"
            action_str = action_str.strip() or "noop"

            log_step(
                step=step_count,
                action=action_str,
                reward=reward,
                done=obs.done,
                error=obs.last_action_error,
            )

        final_score = env.state.score
        success = env.state.resolution_status in ("resolved", "escalated") and final_score > 0.3

    except Exception as e:
        traceback.print_exc(file=sys.stderr)
        final_score = env.state.score if env.state else 0.0

    finally:
        log_end(success=success, steps=step_count, score=final_score, rewards=rewards)

    return {
        "task": task_name,
        "success": success,
        "steps": step_count,
        "score": final_score,
        "rewards": rewards,
    }


# =============================================================================
# Main
# =============================================================================

def main():
    client = OpenAI(api_key=API_KEY, base_url=API_BASE_URL)

    results = []
    for task_name in TASKS:
        result = run_task(task_name, client)
        results.append(result)
        print(flush=True)

    avg_score = sum(r["score"] for r in results) / len(results) if results else 0.0
    print("--- SUMMARY ---", flush=True)
    for r in results:
        print(f"  {r['task']:25s} score={r['score']:.3f} success={r['success']} steps={r['steps']}", flush=True)
    print(f"  {'Average':25s} score={avg_score:.3f}", flush=True)


if __name__ == "__main__":
    main()
