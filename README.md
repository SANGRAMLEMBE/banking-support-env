---
title: Banking Support Env
emoji: 🏦
colorFrom: blue
colorTo: green
sdk: docker
pinned: false
---



# 🏦 Banking Support Agent Environment

**Team WIZARDIAN** · OpenEnv Hackathon Submission

A realistic banking/fintech customer support simulation for training and evaluating AI agents using the [OpenEnv](https://github.com/meta-pytorch/OpenEnv) framework.

## 🔗 Quick Links

| | Link |
|---|---|
| **Live Demo (UI)** | https://wizardian-banking-support-env.hf.space/ui |
| **API Docs** | https://wizardian-banking-support-env.hf.space/docs |
| **Health Check** | https://wizardian-banking-support-env.hf.space/health |
| **GitHub** | https://github.com/SANGRAMLEMBE/banking-support-env |



## Motivation

Banking customer support is one of the most common yet high-stakes applications of AI agents. Mistakes can cost real money, violate regulations, or erode customer trust. This environment simulates real support scenarios — from simple balance inquiries to complex fraud disputes — giving agents a safe sandbox to learn proper tool usage, policy compliance, and professional communication.

Unlike generic customer support simulations, this environment includes:
- **Banking-specific policy constraints** (RBI refund limits, escalation thresholds, SAR filing)
- **A simulated backend** with realistic account data, transaction histories, and fraud detection
- **Multi-step tool chaining** where the agent must gather information, make decisions, and act in the correct order
- **Partial-credit reward shaping** that guides learning throughout the episode, not just at the end
- **Anti-reward-hacking** — redundant tool calls are penalized

## Tasks

| Task | Difficulty | Optimal Steps | Scenario |
|------|-----------|--------------|----------|
| `balance_inquiry` | Easy | 4 | Customer sees an unrecognized charge |
| `fraud_dispute` | Medium | 6 | Stolen card with unauthorized purchases |
| `loan_emi_dispute` | Medium | 5 | Duplicate EMI debit + overdraft fee |
| `complex_escalation` | Hard | 8 | High-value wire fraud + RBI SAR compliance |
| `account_takeover` | Hard | 7 | Active account takeover — no money lost yet |

## Available Tools

| Tool | Description |
|------|-------------|
| `get_account` | Retrieve customer account details |
| `get_transactions` | Fetch transaction history |
| `check_fraud` | Run fraud detection on transactions |
| `block_card` | Block a compromised card |
| `initiate_refund` | Process a refund (limit: Rs 1,00,000) |
| `waive_fee` | Waive a fee caused by bank system error |
| `escalate` | Escalate to senior manager |

## Action & Observation Space

### Action
| Field | Type | Description |
|-------|------|-------------|
| `tool_name` | `Optional[str]` | Tool to invoke |
| `tool_args` | `Dict` | Arguments for the tool |
| `message` | `Optional[str]` | Message to send to the customer |
| `resolve` | `bool` | Set `True` when ticket is resolved |

### Observation
| Field | Type | Description |
|-------|------|-------------|
| `customer_message` | `str` | Latest message from the customer |
| `tool_result` | `Optional[str]` | JSON result from the last tool call |
| `available_tools` | `List[str]` | Tools the agent can use |
| `conversation_history` | `List[Dict]` | Full conversation so far |
| `done` | `bool` | Whether the episode has ended |
| `reward` | `float` | Step reward |

## API Endpoints

| Endpoint | Method | Description |
|----------|--------|-------------|
| `/health` | GET | Health check |
| `/reset` | POST | Start a new episode |
| `/step` | POST | Take an action |
| `/state` | GET | Get current state |
| `/grade` | GET | Get rubric/score breakdown |
| `/tasks` | GET | List all tasks |

## Setup & Local Run

```bash
# Clone
git clone https://huggingface.co/spaces/WIZARDIAN/banking-support-env
cd banking-support-env

# Install dependencies
pip install -r server/requirements.txt

# Run server
python -m uvicorn server.app:app --host 0.0.0.0 --port 7860

# Run inference agent (requires HF_TOKEN)
export HF_TOKEN="your-token"
python inference.py
```

## Reward Structure

| Criterion | Reward |
|-----------|--------|
| Correct tool use (first time) | +0.10 |
| Correct diagnosis | +0.20 |
| Proper resolution / escalation | +0.30 |
| Wrong tool in context | −0.10 |
| Redundant tool call (back-to-back) | −0.05 |
| Max score | **1.000** |
