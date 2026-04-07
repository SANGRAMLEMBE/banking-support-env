---
title: Banking Support Env
emoji: 🏦
colorFrom: blue
colorTo: green
sdk: docker
pinned: false
---

# Banking Support Agent Environment

A realistic banking/fintech customer support simulation for training and evaluating AI agents using the [OpenEnv](https://github.com/meta-pytorch/OpenEnv) framework.

## Motivation

Banking customer support is one of the most common yet high-stakes applications of AI agents. Mistakes can cost real money, violate regulations, or erode customer trust. This environment simulates real support scenarios — from simple balance inquiries to complex fraud disputes — giving agents a safe sandbox to learn proper tool usage, policy compliance, and professional communication.

Unlike generic customer support simulations, this environment includes:
- **Banking-specific policy constraints** (refund limits, escalation thresholds, regulatory requirements)
- **A simulated backend** with realistic account data, transaction histories, and fraud detection
- **Multi-step tool chaining** where the agent must gather information, make decisions, and act in the correct order
- **Partial-credit reward shaping** that guides learning throughout the episode, not just at the end

## Environment Description

The agent plays the role of a banking support agent handling customer tickets. Each episode presents a customer issue that requires investigation and resolution using available tools.

### Action Space

| Field | Type | Description |
|-------|------|-------------|
| `tool_name` | `Optional[str]` | Tool to invoke: `get_account`, `get_transactions`, `check_fraud`, `block_card`, `initiate_refund`, `escalate` |
| `tool_args` | `Dict[str, Any]` | Arguments for the tool |
| `message` | `Optional[str]` | Message to send to the customer |
| `resolve` | `bool` | Set `True` when the agent considers the ticket resolved |

### Observation Space

| Field | Type | Description |
|-------|------|-------------|
| `customer_message` | `str` | Latest message from the customer |
| `tool_result` | `Optional[str]` | JSON result from the last tool call |
| `available_tools` | `List[str]` | Tools the agent can use |
| `task_description` | `str` | Description of the current task |
| `conversation_history` | `List[Dict]` | Full conversation so far |
| `done` | `bool` | Whether the episode has ended |
| `reward` | `float` | Reward for the current step |
| `error` | `Optional[str]` | Error message if action was invalid |

## Tasks

### Task 1: Balance Inquiry (Easy)
**Scenario:** Customer sees an unrecognized charge of Rs 4,999 from "XPay Corp."
**Optimal steps:** 4

### Task 2: Fraud Dispute (Medium)
**Scenario:** Customer reports 3 unauthorized purchases totaling Rs 37,248 from their stolen card.
**Optimal steps:** 6

### Task 3: Complex Escalation (Hard)
**Scenario:** Two unauthorized wire transfers totaling Rs 2,25,000. Account is frozen.
**Optimal steps:** 8

## Setup & Usage

```bash
# Install dependencies
pip install -r server/requirements.txt

# Run server
python -m uvicorn server.app:app --host 0.0.0.0 --port 7860

# Run inference
export HF_TOKEN="your-token"
python inference.py
```

## Baseline Scores

| Task | Score | Steps |
|------|-------|-------|
| balance_inquiry | ~0.70 | 4-5 |
| fraud_dispute | ~0.65 | 6-8 |
| complex_escalation | ~0.55 | 8-10 |
