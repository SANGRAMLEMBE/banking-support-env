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

The agent sends a `BankingSupportAction` each step containing:

| Field | Type | Description |
|-------|------|-------------|
| `tool_name` | `Optional[str]` | Tool to invoke: `get_account`, `get_transactions`, `check_fraud`, `block_card`, `initiate_refund`, `escalate` |
| `tool_args` | `Dict[str, Any]` | Arguments for the tool (e.g., `{"reason": "High-value fraud requiring SAR filing"}`) |
| `message` | `Optional[str]` | Message to send to the customer |
| `resolve` | `bool` | Set `True` when the agent considers the ticket resolved |

### Observation Space

The agent receives a `BankingSupportObservation` containing:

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

### Available Tools

| Tool | Description |
|------|-------------|
| `get_account` | Retrieve customer account details (balance, card status, KYC info) |
| `get_transactions` | Get recent transaction history with flags for suspicious activity |
| `check_fraud` | Run fraud analysis — returns risk score, flagged transactions, and recommendation |
| `block_card` | Immediately block the customer's card to prevent further unauthorized use |
| `initiate_refund` | Start the refund process for disputed transactions (subject to policy limits) |
| `escalate` | Escalate to senior management with a reason (required for high-value cases) |

## Tasks

### Task 1: Balance Inquiry (Easy)
**Scenario:** Customer sees an unrecognized charge of Rs 4,999 from "XPay Corp."  
**Expected flow:** Look up account → Review transactions → Check fraud (optional) → Explain the charge to customer  
**Optimal steps:** 4  
**Key challenge:** Correctly identifying the charge and explaining it clearly

### Task 2: Fraud Dispute (Medium)
**Scenario:** Customer reports 3 unauthorized purchases totaling Rs 37,248 from their stolen card.  
**Expected flow:** Get account → Get transactions → Check fraud → Block card → Initiate refund → Communicate resolution  
**Optimal steps:** 6  
**Key challenge:** Correct tool ordering (must block card before refunding) and handling an urgent customer

### Task 3: Complex Escalation (Hard)
**Scenario:** Two unauthorized wire transfers totaling Rs 2,25,000 — one completed, one pending. Account is frozen. Customer can't buy groceries.  
**Expected flow:** Get account → Get transactions → Check fraud → Cancel pending transfer → Keep account frozen (safety) → Escalate with SAR requirement → Communicate transparently  
**Optimal steps:** 8  
**Key challenges:**
- Amount exceeds refund approval limit — must escalate
- Must mention Suspicious Activity Report (SAR) per RBI guidelines
- Must cancel the pending transfer
- Must explain why the account freeze is necessary for the customer's protection
- Balancing customer urgency with regulatory compliance

## Reward Function

The reward function provides signal throughout the episode (not just binary end-of-episode):

- **Correct tool usage:** +0.10 to +0.15 per required tool used at the right time
- **Professional communication:** +0.02 per polite/empathetic message
- **Task-specific actions:** Variable reward for domain-specific correct behavior
- **Wrong/unnecessary tools:** -0.05 penalty
- **Timeout:** -0.10 penalty for exceeding step limit
- **Final score:** Weighted combination of all criteria, normalized to 0.0–1.0

### Grading Weights

| Criterion | Task 1 | Task 2 | Task 3 |
|-----------|--------|--------|--------|
| Account lookup | 15% | 10% | 5% |
| Transaction review | 20% | 10% | 10% |
| Fraud check | 10% | 15% | 10% |
| Card blocking | — | 20% | — |
| Refund initiation | — | 20% | — |
| Escalation | — | — | 20% |
| Pending cancellation | — | — | 15% |
| SAR mention | — | — | 10% |
| Account freeze maintained | — | — | 5% |
| Correct explanation/resolution | 35% | 15% | 15% |
| Professional communication | 10% | — | — |
| Efficiency bonus | 10% | 10% | 10% |

## Setup & Usage

### Prerequisites
- Python 3.10+
- Docker (for containerized deployment)
- Hugging Face account (for deployment)

### Local Setup

```bash
# Clone the repository
git clone <repo-url>
cd banking_support_env

# Install dependencies
pip install -r server/requirements.txt

# Run locally
uvicorn server.app:app --host 0.0.0.0 --port 8000
```

### Docker

```bash
# Build
docker build -t banking-support-env:latest -f server/Dockerfile .

# Run
docker run -d -p 8000:8000 banking-support-env:latest

# Verify
curl http://localhost:8000/health
```

### Running Inference

```bash
# Set environment variables
export HF_TOKEN="your-huggingface-token"
export API_BASE_URL="https://router.huggingface.co/v1"
export MODEL_NAME="Qwen/Qwen2.5-72B-Instruct"

# Run baseline
python inference.py
```

### Direct Python Usage

```python
from server.banking_support_environment import BankingSupportEnvironment
from models import BankingSupportAction

env = BankingSupportEnvironment()

# Task 1: Easy
obs = env.reset(task_name="balance_inquiry")
print(obs.customer_message)

# Use tools
obs = env.step(BankingSupportAction(tool_name="get_account"))
print(obs.tool_result)

obs = env.step(BankingSupportAction(tool_name="get_transactions"))
print(obs.tool_result)

# Respond to customer
obs = env.step(BankingSupportAction(
    message="The charge of Rs 4,999 from XPay Corp appears to be a digital subscription payment.",
    resolve=True
))
print(f"Score: {env.state.score}")
```

## Baseline Scores

| Task | Score | Steps | Status |
|------|-------|-------|--------|
| balance_inquiry | ~0.70 | 4-5 | Resolved |
| fraud_dispute | ~0.65 | 6-8 | Resolved |
| complex_escalation | ~0.55 | 8-10 | Escalated |

*Scores are approximate and depend on the model used.*

## Project Structure

```
banking_support_env/
├── __init__.py                         # Package init
├── models.py                           # Typed Action, Observation, State
├── client.py                           # WebSocket client
├── openenv.yaml                        # Environment manifest
├── pyproject.toml                      # Package config
├── inference.py                        # Baseline inference script
├── README.md                           # This file
└── server/
    ├── __init__.py
    ├── app.py                          # FastAPI server
    ├── banking_support_environment.py  # Core environment logic
    ├── requirements.txt                # Python dependencies
    └── Dockerfile                      # Container definition
```

## License

BSD 3-Clause License
