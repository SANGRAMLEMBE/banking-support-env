"""
Banking Support Agent — Gradio UI
Provides an interactive web interface for the banking support environment.
Judges can manually interact with tasks or watch the AI agent run automatically.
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
    "balance_inquiry":    ("Easy",   "🟢", "Customer has an unrecognized charge on their account"),
    "fraud_dispute":      ("Medium", "🟡", "Stolen card with multiple unauthorized purchases"),
    "loan_emi_dispute":   ("Medium", "🟡", "Duplicate EMI debit caused an overdraft fee"),
    "complex_escalation": ("Hard",   "🔴", "High-value wire fraud + RBI SAR compliance required"),
    "account_takeover":   ("Hard",   "🔴", "Active account takeover — no money lost yet"),
}

TOOLS = ["get_account", "get_transactions", "check_fraud", "block_card",
         "initiate_refund", "waive_fee", "escalate"]

SYSTEM_PROMPT = """You are a professional banking customer support agent. You help customers resolve their banking issues efficiently and following bank policies.

You interact with a banking support environment. Each turn, you must respond with a JSON object containing:
- "tool_name": (optional) name of tool to use — one of: get_account, get_transactions, check_fraud, block_card, initiate_refund, waive_fee, escalate
- "tool_args": (optional) dict of arguments for the tool (e.g., {"reason": "..."} for escalate)
- "message": (optional) message to send to the customer
- "resolve": (optional) set to true when you believe the ticket is fully resolved

IMPORTANT RULES:
1. Always start by looking up the customer's account (get_account) and transaction history (get_transactions)
2. Use check_fraud when there are suspicious transactions
3. Block the card BEFORE initiating refunds for fraud cases
4. For amounts over Rs 1,00,000, you must escalate — you cannot approve refunds above this limit
5. Always communicate professionally and empathetically with the customer
6. File/mention Suspicious Activity Report (SAR) for high-value fraud cases per RBI guidelines
7. Use waive_fee tool when a fee was caused by a bank system error
8. For account_takeover: block card proactively but do NOT initiate any refund (no money was lost)
9. Set resolve=true only when all necessary steps are complete

Respond ONLY with valid JSON. No extra text, no markdown backticks."""


# =============================================================================
# Helpers
# =============================================================================

def history_to_chat(conversation_history: list) -> list:
    """Convert env conversation history to Gradio chatbot [(user, bot)] format."""
    chat = []
    for msg in conversation_history:
        role = msg.get("role", "")
        content = msg.get("content", "")
        if role == "customer":
            chat.append((content, None))
        elif role == "agent":
            if chat and chat[-1][1] is None:
                chat[-1] = (chat[-1][0], content)
            else:
                chat.append((None, content))
    return chat


def score_badge(env: BankingSupportEnvironment) -> str:
    s = env.state
    status_icons = {
        "active": "🔵",
        "resolved": "✅",
        "escalated": "📋",
        "failed": "❌",
    }
    icon = status_icons.get(s.resolution_status, "⚪")
    return f"{icon} Score: **{s.score:.3f}** | Steps: {s.step_count} | Status: {s.resolution_status.upper()}"


def parse_llm_json(text: str) -> dict:
    text = text.strip()
    if text.startswith("```"):
        lines = text.split("\n")
        text = "\n".join(lines[1:-1] if lines[-1].strip() == "```" else lines[1:])
        text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}") + 1
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end])
            except Exception:
                pass
    return {"message": text, "resolve": False}


# =============================================================================
# Event handlers
# =============================================================================

def do_start(task_name):
    env = BankingSupportEnvironment()
    obs = env.reset(task_name=task_name)

    diff, icon, short_desc = TASK_META.get(task_name, ("", "", task_name))
    task_text = f"{icon} [{diff}] {short_desc}\n\n{obs.task_description}"
    tools_text = " | ".join(obs.available_tools)
    chat = history_to_chat(obs.conversation_history)
    rewards_rows = []
    tool_result_text = obs.tool_result or ""

    return (
        env,                  # env_state
        [],                   # rewards_state
        chat,                 # chatbot
        task_text,            # task_desc
        tools_text,           # tools_box
        tool_result_text,     # tool_result_box
        score_badge(env),     # score_display
        rewards_rows,         # rewards_df
        gr.update(value="(none)"),  # tool_select reset
        gr.update(value="{}"),       # tool_args reset
        gr.update(value=""),         # message_input reset
        gr.update(value=False),      # resolve_check reset
    )


def do_step(env, rewards_list, tool_name, tool_args_str, message, resolve):
    if env is None:
        gr.Warning("Click 'Start Task' first.")
        return env, rewards_list, [], "", score_badge(BankingSupportEnvironment()) if False else "Not started", [], gr.update(), gr.update(), gr.update(), gr.update()

    if env.state.done:
        gr.Info("Task already completed.")
        return env, rewards_list, history_to_chat(env.state.conversation_history if hasattr(env.state, "conversation_history") else []), env.state.tool_result if hasattr(env.state, "tool_result") else "", score_badge(env), rewards_list, gr.update(), gr.update(), gr.update(), gr.update()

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

    action_label = action.tool_name or ("msg" if action.message else "noop")
    if action.resolve:
        action_label += " + resolve"

    rewards_list = rewards_list + [[step, action_label, f"{reward:+.2f}", "✅" if obs.done else "—"]]
    chat = history_to_chat(obs.conversation_history)
    tool_result_text = obs.tool_result or ""

    return (
        env,
        rewards_list,
        chat,
        tool_result_text,
        score_badge(env),
        rewards_list,
        gr.update(value="(none)"),
        gr.update(value="{}"),
        gr.update(value=""),
        gr.update(value=False),
    )


def do_run_agent(task_name, progress=gr.Progress(track_tqdm=True)):
    API_KEY = os.getenv("HF_TOKEN") or os.getenv("OPENAI_API_KEY") or os.getenv("API_KEY")
    MODEL_NAME = os.getenv("MODEL_NAME") or "Qwen/Qwen2.5-72B-Instruct"
    API_BASE_URL = os.getenv("API_BASE_URL") or "https://router.huggingface.co/v1"

    if not API_KEY:
        gr.Warning("No API key found. Set HF_TOKEN environment variable.")
        return None, [], [], "", "⚠️ No API key — set HF_TOKEN", []

    from openai import OpenAI
    client = OpenAI(api_key=API_KEY, base_url=API_BASE_URL)

    env = BankingSupportEnvironment()
    obs = env.reset(task_name=task_name)
    rewards_list = []
    MAX_STEPS = 15

    progress(0, desc="Starting agent...")

    for step_num in range(MAX_STEPS):
        if obs.done:
            break

        progress(step_num / MAX_STEPS, desc=f"Step {step_num + 1} — {env.state.resolution_status}")

        parts = [f"TASK: {obs.task_description}\n",
                 f"AVAILABLE TOOLS: {', '.join(obs.available_tools)}\n",
                 "CONVERSATION SO FAR:"]
        for msg in obs.conversation_history:
            parts.append(f"  [{msg['role'].upper()}]: {msg['content']}")
        if obs.tool_result:
            parts.append(f"\nLAST TOOL RESULT:\n{obs.tool_result}")
        parts.append("\nRespond with your next action as JSON:")
        prompt = "\n".join(parts)

        try:
            response = client.chat.completions.create(
                model=MODEL_NAME,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.3,
                max_tokens=500,
            )
            llm_text = response.choices[0].message.content or ""
        except Exception as e:
            llm_text = json.dumps({"message": "Let me look into this for you.", "tool_name": "get_account"})

        action_data = parse_llm_json(llm_text)
        action = BankingSupportAction(
            tool_name=action_data.get("tool_name"),
            tool_args=action_data.get("tool_args", {}),
            message=action_data.get("message"),
            resolve=action_data.get("resolve", False),
        )

        obs = env.step(action)
        step = env.state.step_count
        reward = obs.reward if obs.reward is not None else 0.0

        action_label = action.tool_name or "message"
        if action.resolve:
            action_label += " + resolve"

        rewards_list.append([step, action_label, f"{reward:+.2f}", "✅" if obs.done else "—"])

    progress(1.0, desc="Done!")

    chat = history_to_chat(obs.conversation_history)
    tool_result_text = obs.tool_result or ""

    return env, rewards_list, chat, tool_result_text, score_badge(env), rewards_list


# =============================================================================
# Build Gradio app
# =============================================================================

def create_gradio_app() -> gr.Blocks:
    task_choices = [(f"{icon} {t.replace('_', ' ').title()} [{diff}]", t)
                    for t, (diff, icon, _) in TASK_META.items()]

    with gr.Blocks(
        title="🏦 Banking Support Agent",
        theme=gr.themes.Soft(primary_hue="blue", neutral_hue="slate"),
        css="""
        .score-md { font-size: 1.1em; padding: 8px 12px; border-radius: 8px; background: #f0f4ff; }
        footer { display: none !important; }
        """,
    ) as demo:

        # ── Header ──────────────────────────────────────────────────────────
        gr.Markdown("""
        # 🏦 Banking Support Agent Environment
        **Team WIZARDIAN** · OpenEnv Hackathon · 5 Tasks · Partial-Credit Rewards

        An AI agent trained to handle real banking customer support scenarios — from simple balance inquiries
        to active account takeover attacks. Select a task, then either **interact manually** or let the
        **AI Agent** solve it automatically and watch the rewards accumulate step-by-step.
        """)

        # ── State ────────────────────────────────────────────────────────────
        env_state = gr.State(None)
        rewards_state = gr.State([])

        # ── Task selector + controls ─────────────────────────────────────────
        with gr.Row():
            with gr.Column(scale=3):
                task_dropdown = gr.Dropdown(
                    choices=task_choices,
                    value="balance_inquiry",
                    label="Select Task",
                    info="5 tasks from Easy → Hard",
                )
                with gr.Row():
                    start_btn = gr.Button("▶  Start Task", variant="primary", scale=2)
                    run_agent_btn = gr.Button("🤖  Run AI Agent", variant="secondary", scale=2)

            with gr.Column(scale=2):
                score_display = gr.Markdown(
                    value="⚪ Click **Start Task** to begin",
                    elem_classes=["score-md"],
                    label="Live Score",
                )

        # ── Task info ────────────────────────────────────────────────────────
        with gr.Row():
            task_desc = gr.Textbox(
                label="Task Description", interactive=False, lines=2, scale=3,
            )
            tools_box = gr.Textbox(
                label="Available Tools", interactive=False, scale=2,
            )

        # ── Chat + rewards ───────────────────────────────────────────────────
        with gr.Row():
            with gr.Column(scale=3):
                chatbot = gr.Chatbot(
                    label="💬 Customer Conversation",
                    height=420,
                    bubble_full_width=False,
                    avatar_images=(
                        "https://api.dicebear.com/7.x/personas/svg?seed=customer",
                        "https://api.dicebear.com/7.x/personas/svg?seed=agent",
                    ),
                )
                tool_result_box = gr.Textbox(
                    label="🔧 Last Tool Result", interactive=False, lines=3,
                )

            with gr.Column(scale=2):
                rewards_df = gr.DataFrame(
                    headers=["Step", "Action", "Reward", "Done"],
                    label="📊 Step-by-Step Rewards",
                    interactive=False,
                    wrap=True,
                )
                gr.Markdown("""
                **Reward Guide:**
                - `+0.10` each completed tool use
                - `+0.20` correct diagnosis
                - `+0.30` proper resolution
                - `−0.10` wrong tool in context
                - Max score: **1.000**
                """)

        # ── Manual interaction ───────────────────────────────────────────────
        gr.Markdown("---\n### 🎮 Try It Yourself — Manual Interaction")
        with gr.Row():
            tool_select = gr.Dropdown(
                choices=["(none)"] + TOOLS,
                value="(none)",
                label="Tool to Use",
                scale=2,
            )
            tool_args_input = gr.Textbox(
                label='Tool Args (JSON, e.g. {"reason": "fraud"})',
                value="{}",
                scale=2,
            )
            resolve_check = gr.Checkbox(label="✅ Mark Resolved", scale=1)

        with gr.Row():
            message_input = gr.Textbox(
                label="Message to Customer",
                placeholder="Type your response to the customer...",
                lines=2,
                scale=5,
            )
            send_btn = gr.Button("Send ➤", variant="primary", scale=1)

        gr.Markdown("""
        ---
        <small>API: `/reset` `/step` `/state` `/grade` `/tasks` · [Swagger Docs](/docs)</small>
        """)

        # ── Wire events ──────────────────────────────────────────────────────
        start_outputs = [
            env_state, rewards_state, chatbot, task_desc, tools_box,
            tool_result_box, score_display, rewards_df,
            tool_select, tool_args_input, message_input, resolve_check,
        ]

        start_btn.click(
            fn=do_start,
            inputs=[task_dropdown],
            outputs=start_outputs,
        )

        step_outputs = [
            env_state, rewards_state, chatbot, tool_result_box,
            score_display, rewards_df,
            tool_select, tool_args_input, message_input, resolve_check,
        ]

        send_btn.click(
            fn=do_step,
            inputs=[env_state, rewards_state, tool_select, tool_args_input, message_input, resolve_check],
            outputs=step_outputs,
        )

        agent_outputs = [env_state, rewards_state, chatbot, tool_result_box, score_display, rewards_df]

        run_agent_btn.click(
            fn=do_run_agent,
            inputs=[task_dropdown],
            outputs=agent_outputs,
        )

    return demo


# Run standalone
if __name__ == "__main__":
    demo = create_gradio_app()
    demo.launch(server_name="0.0.0.0", server_port=7860)
