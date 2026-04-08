"""
Banking Support Agent — Gradio UI
"""

import json
import os
import sys

import gradio as gr

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from server.banking_support_environment import BankingSupportEnvironment
from models import BankingSupportAction

# =============================================================================
# Constants
# =============================================================================

TASKS = [
    "balance_inquiry",
    "fraud_dispute",
    "loan_emi_dispute",
    "complex_escalation",
    "account_takeover",
]

TASK_META = {
    "balance_inquiry":    ("Easy",   "🟢", "Customer has an unrecognized charge"),
    "fraud_dispute":      ("Medium", "🟡", "Stolen card with unauthorized purchases"),
    "loan_emi_dispute":   ("Medium", "🟡", "Duplicate EMI debit + overdraft fee"),
    "complex_escalation": ("Hard",   "🔴", "High-value wire fraud + SAR compliance"),
    "account_takeover":   ("Hard",   "🔴", "Active account takeover — no money lost"),
}

TOOLS = ["get_account", "get_transactions", "check_fraud", "block_card",
         "initiate_refund", "waive_fee", "escalate"]

SYSTEM_PROMPT = """You are a professional banking customer support agent. You help customers resolve their banking issues efficiently and following bank policies.

Each turn, respond with a JSON object:
- "tool_name": one of: get_account, get_transactions, check_fraud, block_card, initiate_refund, waive_fee, escalate
- "tool_args": dict of arguments
- "message": message to send to the customer
- "resolve": set true when fully resolved

RULES:
1. Start by calling get_account then get_transactions
2. Use check_fraud for suspicious transactions
3. Block card BEFORE initiating refunds for fraud
4. Escalate for amounts over Rs 1,00,000
5. Mention SAR for high-value fraud (RBI guidelines)
6. Use waive_fee for bank system errors
7. For account_takeover: block card but do NOT initiate refund
8. Set resolve=true only when done

CRITICAL ANTI-LOOP RULES:
- Do NOT repeat a tool you have already called — you already have that data.
- If you are stuck and cannot progress, escalate to the manager immediately.
- Repeating the same tool call will be penalized with negative reward.

Respond ONLY with valid JSON."""

# Global session (single-user demo)
SESSION = {"env": None, "rewards": []}


# =============================================================================
# Helpers
# =============================================================================

def history_to_chat(conversation_history):
    chat = []
    for msg in conversation_history:
        role = msg.get("role", "")
        content = msg.get("content", "")
        if role == "customer":
            chat.append({"role": "user", "content": content})
        elif role == "agent":
            chat.append({"role": "assistant", "content": content})
    return chat


def score_text(env):
    s = env.state
    icons = {"active": "🔵", "resolved": "✅", "escalated": "📋", "failed": "❌"}
    icon = icons.get(s.resolution_status, "⚪")
    return f"{icon} Score: {s.score:.3f}  |  Steps: {s.step_count}  |  Status: {s.resolution_status.upper()}"


def parse_llm_json(text):
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        text = text.strip()
    try:
        return json.loads(text)
    except Exception:
        s, e = text.find("{"), text.rfind("}") + 1
        if s >= 0 and e > s:
            try:
                return json.loads(text[s:e])
            except Exception:
                pass
    return {"message": text, "resolve": False}


# =============================================================================
# Event handlers (use global SESSION, no gr.State for complex objects)
# =============================================================================

def do_start(task_name):
    env = BankingSupportEnvironment()
    obs = env.reset(task_name=task_name)
    SESSION["env"] = env
    SESSION["rewards"] = []

    diff, icon, short_desc = TASK_META.get(task_name, ("", "", task_name))
    task_text = f"{icon} [{diff}] {short_desc}\n\n{obs.task_description}"
    tools_text = " | ".join(obs.available_tools)
    chat = history_to_chat(obs.conversation_history)

    return (
        chat,
        task_text,
        tools_text,
        obs.tool_result or "",
        score_text(env),
        [],
    )


def do_step(tool_name, tool_args_str, message, resolve):
    env = SESSION.get("env")
    if env is None:
        return [], "Click Start Task first.", "", "Not started", []

    tool_args = {}
    if tool_args_str.strip() not in ("", "{}"):
        try:
            tool_args = json.loads(tool_args_str)
        except Exception:
            pass

    action = BankingSupportAction(
        tool_name=tool_name if tool_name and tool_name != "(none)" else None,
        tool_args=tool_args,
        message=message.strip() if message.strip() else None,
        resolve=resolve,
    )

    obs = env.step(action)
    step = env.state.step_count
    reward = obs.reward if obs.reward is not None else 0.0

    label = action.tool_name or ("msg" if action.message else "noop")
    if action.resolve:
        label += "+resolve"

    SESSION["rewards"].append([step, label, f"{reward:+.2f}", "✅" if obs.done else "—"])

    return (
        history_to_chat(obs.conversation_history),
        obs.tool_result or "",
        score_text(env),
        SESSION["rewards"],
    )


def do_run_agent(task_name):
    API_KEY = os.getenv("HF_TOKEN") or os.getenv("OPENAI_API_KEY") or os.getenv("API_KEY")
    MODEL_NAME = os.getenv("MODEL_NAME") or "Qwen/Qwen2.5-72B-Instruct"
    API_BASE_URL = os.getenv("API_BASE_URL") or "https://router.huggingface.co/v1"

    if not API_KEY:
        return [], "", "⚠️ No API key — set HF_TOKEN in Space secrets", []

    from openai import OpenAI
    client = OpenAI(api_key=API_KEY, base_url=API_BASE_URL)

    env = BankingSupportEnvironment()
    obs = env.reset(task_name=task_name)
    SESSION["env"] = env
    SESSION["rewards"] = []

    for _ in range(15):
        if obs.done:
            break

        parts = [f"TASK: {obs.task_description}",
                 f"AVAILABLE TOOLS: {', '.join(obs.available_tools)}"]
        if env.state.tools_used:
            parts.append(f"TOOLS ALREADY CALLED (do NOT repeat): {', '.join(env.state.tools_used)}")
        parts.append("CONVERSATION:")
        for m in obs.conversation_history:
            parts.append(f"  [{m['role'].upper()}]: {m['content']}")
        if obs.tool_result:
            parts.append(f"LAST TOOL RESULT:\n{obs.tool_result}")
        parts.append("Respond with JSON:")

        try:
            resp = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": "\n".join(parts)},
                ],
                temperature=0.3,
                max_tokens=500,
            )
            llm_text = resp.choices[0].message.content or ""
        except Exception:
            llm_text = json.dumps({"tool_name": "get_account", "message": "Let me check your account."})

        d = parse_llm_json(llm_text)
        action = BankingSupportAction(
            tool_name=d.get("tool_name"),
            tool_args=d.get("tool_args", {}),
            message=d.get("message"),
            resolve=d.get("resolve", False),
        )
        obs = env.step(action)
        step = env.state.step_count
        reward = obs.reward if obs.reward is not None else 0.0
        label = action.tool_name or "message"
        if action.resolve:
            label += "+resolve"
        SESSION["rewards"].append([step, label, f"{reward:+.2f}", "✅" if obs.done else "—"])

    return (
        history_to_chat(obs.conversation_history),
        obs.tool_result or "",
        score_text(env),
        SESSION["rewards"],
    )


# =============================================================================
# Build Gradio app
# =============================================================================

def create_gradio_app():
    task_choices = [(f"{icon} {t.replace('_', ' ').title()} [{diff}]", t)
                    for t, (diff, icon, _) in TASK_META.items()]

    with gr.Blocks(
        title="Banking Support Agent",
        theme=gr.themes.Soft(),
    ) as demo:

        gr.Markdown("""
# 🏦 Banking Support Agent Environment
**Team WIZARDIAN** · OpenEnv Hackathon · 5 Tasks · Partial-Credit Rewards

Select a task and click **Start Task**, then interact manually or click **Run AI Agent** to watch it solve the task automatically with live rewards.
        """)

        with gr.Row():
            with gr.Column(scale=3):
                task_dropdown = gr.Dropdown(
                    choices=task_choices,
                    value="balance_inquiry",
                    label="Select Task",
                    info="5 tasks ranging from Easy to Hard",
                )
                with gr.Row():
                    start_btn = gr.Button("▶  Start Task", variant="primary")
                    run_agent_btn = gr.Button("🤖  Run AI Agent", variant="secondary")
            with gr.Column(scale=2):
                score_display = gr.Textbox(
                    value="Click Start Task to begin",
                    label="Live Score & Status",
                    interactive=False,
                )

        with gr.Row():
            task_desc = gr.Textbox(label="Task Description", interactive=False, lines=2, scale=3)
            tools_box = gr.Textbox(label="Available Tools", interactive=False, scale=2)

        with gr.Row():
            with gr.Column(scale=3):
                chatbot = gr.Chatbot(label="💬 Conversation", height=400)
                tool_result_box = gr.Textbox(label="Last Tool Result", interactive=False, lines=3)
            with gr.Column(scale=2):
                rewards_df = gr.DataFrame(
                    headers=["Step", "Action", "Reward", "Done"],
                    label="📊 Step Rewards",
                    interactive=False,
                )
                gr.Markdown("""
**Reward Guide:**
- `+0.10` each correct tool use
- `+0.20` correct diagnosis
- `+0.30` proper resolution
- `−0.10` wrong tool used
- Max score: **1.000**
                """)

        gr.Markdown("### 🎮 Manual Interaction")
        with gr.Row():
            tool_select = gr.Dropdown(choices=["(none)"] + TOOLS, value="(none)", label="Tool", scale=2)
            tool_args_input = gr.Textbox(label='Tool Args (JSON)', value="{}", scale=2)
            resolve_check = gr.Checkbox(label="Mark Resolved", scale=1)
        with gr.Row():
            message_input = gr.Textbox(label="Message to Customer", lines=2, scale=5)
            send_btn = gr.Button("Send", variant="primary", scale=1)

        gr.Markdown("<small>API docs: [/docs](/docs)</small>")

        # Wire up events
        start_btn.click(
            fn=do_start,
            inputs=[task_dropdown],
            outputs=[chatbot, task_desc, tools_box, tool_result_box, score_display, rewards_df],
        )

        send_btn.click(
            fn=do_step,
            inputs=[tool_select, tool_args_input, message_input, resolve_check],
            outputs=[chatbot, tool_result_box, score_display, rewards_df],
        )

        run_agent_btn.click(
            fn=do_run_agent,
            inputs=[task_dropdown],
            outputs=[chatbot, tool_result_box, score_display, rewards_df],
        )

    return demo


if __name__ == "__main__":
    demo = create_gradio_app()
    demo.launch(server_name="0.0.0.0", server_port=7860)
