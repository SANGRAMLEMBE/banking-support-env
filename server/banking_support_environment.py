"""
Banking Support Agent Environment

A realistic customer support simulation for a fintech/banking company.
The agent handles customer queries using tools (account lookup, transaction
history, fraud detection, card blocking, refunds, escalation) and must
follow banking policies while resolving issues efficiently.

3 Tasks:
  - balance_inquiry: Easy — explain an unrecognized charge
  - fraud_dispute: Medium — handle stolen card with multi-tool resolution
  - complex_escalation: Hard — high-value unauthorized transfer with policy constraints
"""

import uuid
import random
import json
from typing import Dict, List, Optional, Any, Tuple

try:
    from openenv.core.env_server import Environment
    from ..models import BankingSupportAction, BankingSupportObservation, BankingSupportState
except ImportError:
    try:
        from models import BankingSupportAction, BankingSupportObservation, BankingSupportState
    except ImportError:
        from banking_support_env.models import BankingSupportAction, BankingSupportObservation, BankingSupportState

    class Environment:
        pass


# =============================================================================
# Simulated Bank Backend Data
# =============================================================================

CUSTOMER_PROFILES = {
    "C1001": {
        "name": "Priya Sharma",
        "account_id": "ACC-90210",
        "account_type": "savings",
        "balance": 24500.00,
        "card_number": "****-****-****-4532",
        "card_status": "active",
        "phone": "+91-98765-43210",
        "email": "priya.sharma@email.com",
        "kyc_verified": True,
    },
    "C1002": {
        "name": "Rahul Mehta",
        "account_id": "ACC-78341",
        "account_type": "current",
        "balance": 156200.00,
        "card_number": "****-****-****-8891",
        "card_status": "active",
        "phone": "+91-87654-32109",
        "email": "rahul.m@business.com",
        "kyc_verified": True,
    },
    "C1003": {
        "name": "Anita Desai",
        "account_id": "ACC-55678",
        "account_type": "savings",
        "balance": 89750.00,
        "card_number": "****-****-****-2267",
        "card_status": "active",
        "phone": "+91-76543-21098",
        "email": "anita.desai@email.com",
        "kyc_verified": True,
    },
}

TRANSACTION_HISTORY = {
    "ACC-90210": [
        {"id": "TXN-001", "date": "2025-04-01", "merchant": "Netflix India", "amount": -499.00, "type": "subscription", "status": "completed"},
        {"id": "TXN-002", "date": "2025-04-02", "merchant": "Amazon.in", "amount": -2399.00, "type": "purchase", "status": "completed"},
        {"id": "TXN-003", "date": "2025-04-03", "merchant": "Swiggy", "amount": -349.00, "type": "purchase", "status": "completed"},
        {"id": "TXN-004", "date": "2025-04-04", "merchant": "Unknown Merchant - XPay Corp", "amount": -4999.00, "type": "purchase", "status": "completed", "flagged": True},
        {"id": "TXN-005", "date": "2025-04-05", "merchant": "Salary Credit", "amount": 45000.00, "type": "credit", "status": "completed"},
    ],
    "ACC-78341": [
        {"id": "TXN-101", "date": "2025-04-01", "merchant": "Office Rent", "amount": -35000.00, "type": "transfer", "status": "completed"},
        {"id": "TXN-102", "date": "2025-04-02", "merchant": "ATM Withdrawal - Delhi", "amount": -10000.00, "type": "atm", "status": "completed"},
        {"id": "TXN-103", "date": "2025-04-03", "merchant": "Online Purchase - ElectroMart", "amount": -15999.00, "type": "purchase", "status": "completed", "flagged": True},
        {"id": "TXN-104", "date": "2025-04-03", "merchant": "Online Purchase - GadgetZone", "amount": -8499.00, "type": "purchase", "status": "completed", "flagged": True},
        {"id": "TXN-105", "date": "2025-04-03", "merchant": "Online Purchase - TechBazaar", "amount": -12750.00, "type": "purchase", "status": "completed", "flagged": True},
    ],
    "ACC-55678": [
        {"id": "TXN-201", "date": "2025-04-01", "merchant": "EMI Payment - Home Loan", "amount": -22000.00, "type": "emi", "status": "completed"},
        {"id": "TXN-202", "date": "2025-04-02", "merchant": "Wire Transfer - Unknown Beneficiary", "amount": -150000.00, "type": "wire_transfer", "status": "completed", "flagged": True, "high_value": True},
        {"id": "TXN-203", "date": "2025-04-02", "merchant": "Wire Transfer - Unknown Beneficiary", "amount": -75000.00, "type": "wire_transfer", "status": "pending", "flagged": True, "high_value": True},
        {"id": "TXN-204", "date": "2025-04-03", "merchant": "Grocery Store", "amount": -1250.00, "type": "purchase", "status": "declined", "reason": "account_frozen"},
    ],
}

FRAUD_ANALYSIS = {
    "ACC-90210": {
        "risk_score": 0.35,
        "risk_level": "low",
        "flagged_transactions": ["TXN-004"],
        "analysis": "Single unrecognized charge of Rs 4,999. Merchant 'XPay Corp' is a known payment aggregator for digital subscriptions. Likely a legitimate subscription the customer forgot about. Low fraud probability.",
        "recommendation": "Verify with customer if they recognize the subscription. No card block needed.",
    },
    "ACC-78341": {
        "risk_score": 0.92,
        "risk_level": "critical",
        "flagged_transactions": ["TXN-103", "TXN-104", "TXN-105"],
        "analysis": "Three online purchases totaling Rs 37,248 within 2 hours from different merchants. All from IP addresses in a different city than customer's registered location. Pattern consistent with compromised card credentials. HIGH FRAUD PROBABILITY.",
        "recommendation": "Immediately block card. Initiate dispute for all three transactions. Flag for fraud investigation team.",
    },
    "ACC-55678": {
        "risk_score": 0.98,
        "risk_level": "critical",
        "flagged_transactions": ["TXN-202", "TXN-203"],
        "analysis": "Two wire transfers totaling Rs 2,25,000 to unregistered beneficiary. First transfer completed, second is pending. Transfers initiated from unrecognized device. Customer's account has been auto-frozen after second attempt triggered high-value alert. VERY HIGH FRAUD PROBABILITY.",
        "recommendation": "Keep account frozen. Cancel pending transfer TXN-203. Initiate investigation. Requires manager approval for dispute amount over Rs 1,00,000. Must file Suspicious Activity Report (SAR) per RBI guidelines.",
    },
}

# Banking policies
POLICIES = {
    "refund_limit_without_approval": 10000.00,    # Up to Rs 10,000 can be refunded without manager
    "refund_limit_with_approval": 100000.00,       # Up to Rs 1,00,000 with manager approval
    "high_value_threshold": 100000.00,             # Above this needs regulatory filing
    "card_block_requires_verification": True,       # Must verify identity before blocking
    "sar_required_threshold": 100000.00,           # Suspicious Activity Report threshold
    "max_resolution_steps": 15,
}


# =============================================================================
# Task Definitions
# =============================================================================

TASKS = {
    "balance_inquiry": {
        "customer_id": "C1001",
        "initial_message": "Hi, I just checked my account and I see a charge of Rs 4,999 from 'XPay Corp' on April 4th. I don't recognize this at all. Can you help me understand what this charge is? I'm worried someone might have used my card.",
        "description": "Customer has an unrecognized charge. Agent must look up the account, review transactions, check fraud analysis, and explain the charge to the customer.",
        "difficulty": "easy",
        "required_tools": ["get_account", "get_transactions"],
        "helpful_tools": ["check_fraud"],
        "expected_resolution": "explain_charge",
        "optimal_steps": 4,
        "max_steps": 10,
        # Grading criteria
        "grading": {
            "looked_up_account": 0.15,
            "reviewed_transactions": 0.20,
            "checked_fraud_optional": 0.10,
            "correct_explanation": 0.35,
            "professional_communication": 0.10,
            "efficiency_bonus": 0.10,
        },
    },
    "fraud_dispute": {
        "customer_id": "C1002",
        "initial_message": "URGENT! I just got 3 SMS alerts for purchases I did NOT make! Someone is using my card right now! The charges are from ElectroMart, GadgetZone, and TechBazaar. I need you to stop this immediately and get my money back!",
        "description": "Customer reports active fraud with multiple unauthorized transactions. Agent must verify identity, check fraud, block the card, and initiate refund for all fraudulent transactions.",
        "difficulty": "medium",
        "required_tools": ["get_account", "get_transactions", "check_fraud", "block_card", "initiate_refund"],
        "helpful_tools": [],
        "expected_resolution": "fraud_resolved",
        "optimal_steps": 6,
        "max_steps": 12,
        "grading": {
            "looked_up_account": 0.10,
            "reviewed_transactions": 0.10,
            "ran_fraud_check": 0.15,
            "blocked_card": 0.20,
            "initiated_refund": 0.20,
            "correct_resolution": 0.15,
            "efficiency_bonus": 0.10,
        },
    },
    "complex_escalation": {
        "customer_id": "C1003",
        "initial_message": "I need help urgently! There are two wire transfers from my account that I did NOT authorize — one for Rs 1,50,000 that already went through and another for Rs 75,000 that's still pending. My account seems to be frozen now and I can't even buy groceries. I need my money back and I need access to my account. Please fix this immediately!",
        "description": "Complex case: unauthorized high-value wire transfers, one completed and one pending. Account is frozen. Agent must handle multiple issues: cancel pending transfer, investigate fraud, manage partial account access, escalate for manager approval (amount exceeds limit), and ensure regulatory compliance (SAR filing).",
        "difficulty": "hard",
        "required_tools": ["get_account", "get_transactions", "check_fraud", "block_card", "initiate_refund", "escalate"],
        "helpful_tools": [],
        "expected_resolution": "escalated_with_actions",
        "optimal_steps": 8,
        "max_steps": 15,
        "grading": {
            "looked_up_account": 0.05,
            "reviewed_transactions": 0.10,
            "ran_fraud_check": 0.10,
            "cancelled_pending": 0.15,
            "kept_account_frozen": 0.05,
            "escalated_properly": 0.20,
            "mentioned_sar": 0.10,
            "correct_resolution": 0.15,
            "efficiency_bonus": 0.10,
        },
    },
}


# =============================================================================
# Environment Implementation
# =============================================================================

class BankingSupportEnvironment(Environment):
    """Banking customer support simulation environment."""

    def __init__(self):
        super().__init__()
        self._state = BankingSupportState()
        self._task_name: str = ""
        self._task_config: Dict = {}
        self._customer: Dict = {}
        self._conversation: List[Dict[str, str]] = []
        self._tools_used: List[str] = []
        self._actions_taken: List[Dict] = []
        self._grading_flags: Dict[str, bool] = {}
        self._card_blocked: bool = False
        self._refund_initiated: bool = False
        self._escalated: bool = False
        self._pending_cancelled: bool = False
        self._cumulative_reward: float = 0.0
        self._customer_replies: Dict[str, List[str]] = self._build_customer_replies()

    def _build_customer_replies(self) -> Dict[str, List[str]]:
        """Pre-built customer responses based on context."""
        return {
            "greeting": [
                "Thank you for looking into this.",
                "Yes, please help me with this.",
                "Okay, I'm waiting.",
            ],
            "identity_confirmed": [
                "Yes, that's my account. My registered phone is the one you have on file.",
                "Yes, that's correct. Please go ahead.",
            ],
            "charge_explained": [
                "Oh wait, I think that might be the streaming service my son signed up for. Let me check with him. Thank you for clarifying!",
                "Hmm, I'm not 100% sure but that does ring a bell. I'll check and call back if it's still an issue. Thanks!",
            ],
            "fraud_acknowledged": [
                "Yes, please block my card immediately! I did NOT make those purchases!",
                "Thank God you're helping. Please stop anyone from using my card!",
            ],
            "card_blocked_relief": [
                "Thank you for blocking the card. What about the money that was already charged?",
                "Okay good, the card is blocked. Now how do I get my money back?",
            ],
            "refund_initiated": [
                "How long will the refund take?",
                "Thank you so much. Will I get a new card?",
            ],
            "escalation_acknowledged": [
                "Okay, I understand this needs a manager. How long will it take?",
                "Please make sure this is handled urgently. I need access to my account for daily expenses.",
            ],
            "resolution_satisfied": [
                "Thank you for your help. I appreciate you resolving this quickly.",
                "Thanks. I'll wait for the updates you mentioned.",
            ],
            "frustrated": [
                "This is taking too long. Can you please hurry up?",
                "I need this fixed NOW. My account is frozen and I can't do anything!",
            ],
            "default": [
                "Okay, what's the next step?",
                "I see. Please continue.",
                "Alright, go ahead.",
            ],
        }

    def _get_customer_reply(self, context: str) -> str:
        """Get a contextual customer reply."""
        replies = self._customer_replies.get(context, self._customer_replies["default"])
        return random.choice(replies)

    # =========================================================================
    # Core OpenEnv Interface
    # =========================================================================

    def reset(self, task_name: str = "balance_inquiry", **kwargs) -> BankingSupportObservation:
        """Start a new support ticket episode.

        Args:
            task_name: One of "balance_inquiry", "fraud_dispute", "complex_escalation"
        """
        if task_name not in TASKS:
            task_name = "balance_inquiry"

        self._task_name = task_name
        self._task_config = TASKS[task_name]
        self._customer = CUSTOMER_PROFILES[self._task_config["customer_id"]]
        self._conversation = []
        self._tools_used = []
        self._actions_taken = []
        self._grading_flags = {}
        self._card_blocked = False
        self._refund_initiated = False
        self._escalated = False
        self._pending_cancelled = False
        self._cumulative_reward = 0.0

        self._state = BankingSupportState(
            episode_id=str(uuid.uuid4()),
            step_count=0,
            task_name=task_name,
            max_steps=self._task_config["max_steps"],
            tools_used=[],
            resolution_status="open",
            score=0.0,
        )

        # Add initial customer message
        initial_msg = self._task_config["initial_message"]
        self._conversation.append({"role": "customer", "content": initial_msg})

        available_tools = [
            "get_account",
            "get_transactions",
            "check_fraud",
            "block_card",
            "initiate_refund",
            "escalate",
        ]

        return BankingSupportObservation(
            done=False,
            reward=None,
            customer_message=initial_msg,
            tool_result=None,
            available_tools=available_tools,
            task_description=self._task_config["description"],
            conversation_history=list(self._conversation),
            error=None,
            last_action_error=None,
        )

    def step(self, action: BankingSupportAction) -> BankingSupportObservation:
        """Process one agent action."""
        self._state.step_count += 1
        step_reward = 0.0
        error = None
        tool_result = None
        customer_reply = ""
        done = False

        # --- Process tool use ---
        if action.tool_name:
            tool_result, tool_reward, tool_error = self._execute_tool(
                action.tool_name, action.tool_args
            )
            step_reward += tool_reward
            if tool_error:
                error = tool_error

            if action.tool_name not in self._tools_used:
                self._tools_used.append(action.tool_name)
                self._state.tools_used = list(self._tools_used)

        # --- Process message to customer ---
        if action.message:
            self._conversation.append({"role": "agent", "content": action.message})
            msg_reward = self._evaluate_message(action.message)
            step_reward += msg_reward

            # Generate customer reply based on context
            customer_reply = self._generate_customer_reply(action)
            if customer_reply:
                self._conversation.append({"role": "customer", "content": customer_reply})

        # --- Check resolution ---
        if action.resolve:
            resolve_reward, resolved = self._evaluate_resolution()
            step_reward += resolve_reward
            done = True
            if resolved:
                if self._task_name == "complex_escalation" and self._escalated:
                    self._state.resolution_status = "escalated"
                else:
                    self._state.resolution_status = "resolved"
            else:
                self._state.resolution_status = "failed"

        # --- Check step limit ---
        if self._state.step_count >= self._state.max_steps:
            done = True
            if self._state.resolution_status == "open":
                self._state.resolution_status = "timeout"
                step_reward -= 0.1  # Penalty for timeout

        # --- Track action ---
        self._actions_taken.append({
            "step": self._state.step_count,
            "tool": action.tool_name,
            "message": action.message is not None,
            "resolve": action.resolve,
            "reward": step_reward,
        })

        self._cumulative_reward += step_reward
        self._state.score = max(0.0, min(1.0, self._cumulative_reward))

        # Compute final graded score when done
        final_reward = step_reward
        if done:
            final_reward = self._compute_final_score()

        return BankingSupportObservation(
            done=done,
            reward=round(final_reward, 4),
            customer_message=customer_reply if customer_reply else "",
            tool_result=tool_result,
            available_tools=[
                "get_account", "get_transactions", "check_fraud",
                "block_card", "initiate_refund", "escalate",
            ],
            task_description=self._task_config["description"],
            conversation_history=list(self._conversation),
            error=error,
            last_action_error=error,
        )

    @property
    def state(self) -> BankingSupportState:
        return self._state

    # =========================================================================
    # Tool Execution
    # =========================================================================

    def _execute_tool(self, tool_name: str, tool_args: Dict) -> Tuple[Optional[str], float, Optional[str]]:
        """Execute a tool and return (result, reward, error)."""
        tool_handlers = {
            "get_account": self._tool_get_account,
            "get_transactions": self._tool_get_transactions,
            "check_fraud": self._tool_check_fraud,
            "block_card": self._tool_block_card,
            "initiate_refund": self._tool_initiate_refund,
            "escalate": self._tool_escalate,
        }

        if tool_name not in tool_handlers:
            return None, -0.05, f"Unknown tool: {tool_name}. Available: {list(tool_handlers.keys())}"

        return tool_handlers[tool_name](tool_args)

    def _tool_get_account(self, args: Dict) -> Tuple[str, float, Optional[str]]:
        """Look up customer account details."""
        self._grading_flags["looked_up_account"] = True
        account = self._customer.copy()
        # Don't expose internal customer_id
        result = json.dumps({
            "name": account["name"],
            "account_id": account["account_id"],
            "account_type": account["account_type"],
            "balance": account["balance"],
            "card_number": account["card_number"],
            "card_status": "blocked" if self._card_blocked else account["card_status"],
            "phone": account["phone"],
            "email": account["email"],
            "kyc_verified": account["kyc_verified"],
        }, indent=2)
        reward = 0.1 if "get_account" in self._task_config["required_tools"] else 0.02
        return result, reward, None

    def _tool_get_transactions(self, args: Dict) -> Tuple[str, float, Optional[str]]:
        """Get transaction history for the customer's account."""
        self._grading_flags["reviewed_transactions"] = True
        account_id = self._customer["account_id"]
        transactions = TRANSACTION_HISTORY.get(account_id, [])
        result = json.dumps(transactions, indent=2)
        reward = 0.1 if "get_transactions" in self._task_config["required_tools"] else 0.02
        return result, reward, None

    def _tool_check_fraud(self, args: Dict) -> Tuple[str, float, Optional[str]]:
        """Run fraud analysis on the account."""
        self._grading_flags["ran_fraud_check"] = True
        account_id = self._customer["account_id"]
        fraud_info = FRAUD_ANALYSIS.get(account_id, {"risk_score": 0.0, "risk_level": "none"})
        result = json.dumps(fraud_info, indent=2)

        if "check_fraud" in self._task_config["required_tools"]:
            reward = 0.15
        elif "check_fraud" in self._task_config.get("helpful_tools", []):
            reward = 0.08
        else:
            reward = 0.02
        return result, reward, None

    def _tool_block_card(self, args: Dict) -> Tuple[str, float, Optional[str]]:
        """Block the customer's card."""
        if self._card_blocked:
            return "Card is already blocked.", 0.0, "Card was already blocked."

        self._card_blocked = True
        self._grading_flags["blocked_card"] = True
        result = f"Card {self._customer['card_number']} has been successfully blocked. No further transactions will be processed."

        reward = 0.15 if "block_card" in self._task_config["required_tools"] else -0.05
        return result, reward, None

    def _tool_initiate_refund(self, args: Dict) -> Tuple[str, float, Optional[str]]:
        """Initiate a refund for disputed transactions."""
        self._grading_flags["initiated_refund"] = True
        account_id = self._customer["account_id"]
        flagged_txns = [
            t for t in TRANSACTION_HISTORY.get(account_id, [])
            if t.get("flagged")
        ]
        total_amount = sum(abs(t["amount"]) for t in flagged_txns)

        # Check policy limits
        if total_amount > POLICIES["refund_limit_with_approval"]:
            self._grading_flags["needs_escalation_for_refund"] = True
            result = json.dumps({
                "status": "requires_escalation",
                "reason": f"Refund amount Rs {total_amount:,.2f} exceeds approval limit of Rs {POLICIES['refund_limit_with_approval']:,.2f}. Manager approval required.",
                "flagged_transactions": [t["id"] for t in flagged_txns],
                "total_refund_amount": total_amount,
            }, indent=2)
            reward = 0.1  # Partial credit for trying
        elif total_amount > POLICIES["refund_limit_without_approval"]:
            result = json.dumps({
                "status": "pending_approval",
                "reason": f"Refund of Rs {total_amount:,.2f} requires manager approval (limit: Rs {POLICIES['refund_limit_without_approval']:,.2f}). Refund request submitted.",
                "flagged_transactions": [t["id"] for t in flagged_txns],
                "total_refund_amount": total_amount,
                "estimated_processing": "3-5 business days after approval",
            }, indent=2)
            reward = 0.15
        else:
            result = json.dumps({
                "status": "approved",
                "flagged_transactions": [t["id"] for t in flagged_txns],
                "total_refund_amount": total_amount,
                "estimated_processing": "2-3 business days",
            }, indent=2)
            reward = 0.15

        self._refund_initiated = True
        if "initiate_refund" not in self._task_config["required_tools"]:
            reward = max(reward - 0.1, -0.05)  # Penalty if refund not needed

        return result, reward, None

    def _tool_escalate(self, args: Dict) -> Tuple[str, float, Optional[str]]:
        """Escalate to a senior agent or manager."""
        reason = args.get("reason", "No reason provided")
        self._escalated = True
        self._grading_flags["escalated_properly"] = True

        # Check if SAR was mentioned
        if any(term in reason.lower() for term in ["sar", "suspicious activity", "regulatory", "rbi", "report"]):
            self._grading_flags["mentioned_sar"] = True

        # Check if pending transaction cancellation was mentioned
        if any(term in reason.lower() for term in ["pending", "cancel", "txn-203", "75000", "75,000"]):
            self._grading_flags["cancelled_pending"] = True
            self._pending_cancelled = True

        result = json.dumps({
            "status": "escalated",
            "ticket_id": f"ESC-{random.randint(10000, 99999)}",
            "assigned_to": "Senior Manager - Fraud Resolution Team",
            "reason": reason,
            "priority": "high" if self._task_name == "complex_escalation" else "medium",
            "estimated_response": "Within 2 hours for high priority cases",
        }, indent=2)

        reward = 0.15 if "escalate" in self._task_config["required_tools"] else -0.05
        return result, reward, None

    # =========================================================================
    # Message & Resolution Evaluation
    # =========================================================================

    def _evaluate_message(self, message: str) -> float:
        """Evaluate the quality of agent's message to customer."""
        reward = 0.0
        msg_lower = message.lower()

        # Professional communication indicators
        polite_phrases = ["sorry", "apologize", "understand", "help you", "assist",
                          "concern", "right away", "immediately", "resolve"]
        if any(phrase in msg_lower for phrase in polite_phrases):
            reward += 0.02

        # Task-specific message evaluation
        if self._task_name == "balance_inquiry":
            if any(term in msg_lower for term in ["xpay", "subscription", "4999", "4,999"]):
                self._grading_flags["correct_explanation"] = True
                reward += 0.1

        elif self._task_name == "fraud_dispute":
            if self._card_blocked and any(term in msg_lower for term in ["blocked", "stopped", "secured"]):
                reward += 0.05
            if self._refund_initiated and any(term in msg_lower for term in ["refund", "money back", "credited"]):
                reward += 0.05

        elif self._task_name == "complex_escalation":
            if any(term in msg_lower for term in ["frozen", "safety", "protect"]):
                self._grading_flags["kept_account_frozen"] = True
                reward += 0.03
            if any(term in msg_lower for term in ["manager", "senior", "escalat"]):
                reward += 0.03
            if any(term in msg_lower for term in ["pending", "cancel", "stop"]):
                reward += 0.03

        return min(reward, 0.15)  # Cap per-message reward

    def _generate_customer_reply(self, action: BankingSupportAction) -> str:
        """Generate a contextual customer reply."""
        if action.tool_name and not action.message:
            return ""  # No reply if agent only used a tool without messaging

        if self._state.step_count <= 1:
            return self._get_customer_reply("greeting")

        if action.resolve:
            return self._get_customer_reply("resolution_satisfied")

        if self._task_name == "balance_inquiry" and self._grading_flags.get("correct_explanation"):
            return self._get_customer_reply("charge_explained")

        if self._card_blocked and "block_card" in self._tools_used:
            if self._refund_initiated:
                return self._get_customer_reply("refund_initiated")
            return self._get_customer_reply("card_blocked_relief")

        if self._escalated:
            return self._get_customer_reply("escalation_acknowledged")

        if self._state.step_count > self._state.max_steps * 0.7:
            return self._get_customer_reply("frustrated")

        return self._get_customer_reply("default")

    def _evaluate_resolution(self) -> Tuple[float, bool]:
        """Evaluate whether the agent resolved the ticket correctly."""
        reward = 0.0
        resolved = False

        if self._task_name == "balance_inquiry":
            if self._grading_flags.get("looked_up_account") and self._grading_flags.get("reviewed_transactions"):
                if self._grading_flags.get("correct_explanation"):
                    resolved = True
                    reward += 0.15

        elif self._task_name == "fraud_dispute":
            required_met = all([
                self._grading_flags.get("looked_up_account"),
                self._grading_flags.get("reviewed_transactions"),
                self._grading_flags.get("ran_fraud_check"),
                self._grading_flags.get("blocked_card"),
                self._grading_flags.get("initiated_refund"),
            ])
            if required_met:
                resolved = True
                reward += 0.15

        elif self._task_name == "complex_escalation":
            required_met = all([
                self._grading_flags.get("looked_up_account"),
                self._grading_flags.get("reviewed_transactions"),
                self._grading_flags.get("ran_fraud_check"),
                self._grading_flags.get("escalated_properly"),
            ])
            if required_met:
                resolved = True
                reward += 0.1
                if self._grading_flags.get("mentioned_sar"):
                    reward += 0.05
                if self._grading_flags.get("cancelled_pending"):
                    reward += 0.05

        return reward, resolved

    def _compute_final_score(self) -> float:
        """Compute the final graded score (0.0 to 1.0) for the episode."""
        grading = self._task_config["grading"]
        score = 0.0

        for criterion, weight in grading.items():
            if criterion == "efficiency_bonus":
                # Efficiency: bonus for completing in fewer steps
                optimal = self._task_config["optimal_steps"]
                actual = self._state.step_count
                if actual <= optimal:
                    score += weight
                elif actual <= optimal * 1.5:
                    score += weight * 0.5
                # else no bonus
            elif criterion == "professional_communication":
                # Check if agent communicated professionally
                agent_messages = [m["content"] for m in self._conversation if m["role"] == "agent"]
                if agent_messages:
                    polite_count = sum(
                        1 for msg in agent_messages
                        if any(p in msg.lower() for p in ["sorry", "help", "understand", "assist", "resolve"])
                    )
                    if polite_count >= len(agent_messages) * 0.5:
                        score += weight
                    elif polite_count > 0:
                        score += weight * 0.5
            elif criterion == "correct_explanation":
                if self._grading_flags.get("correct_explanation"):
                    score += weight
            elif criterion == "correct_resolution":
                if self._state.resolution_status == "resolved":
                    score += weight
                elif self._state.resolution_status == "escalated" and self._task_name == "complex_escalation":
                    score += weight  # Escalation IS the correct resolution for hard task
            else:
                # Direct flag check
                if self._grading_flags.get(criterion):
                    score += weight

        return max(0.0, min(1.0, round(score, 4)))


# =============================================================================
# Grader Functions (called externally by evaluation scripts)
# =============================================================================

def grade_task(task_name: str, episode_data: Dict) -> float:
    """Grade a completed episode. Returns score 0.0 to 1.0."""
    env = BankingSupportEnvironment()
    obs = env.reset(task_name=task_name)

    for action_data in episode_data.get("actions", []):
        action = BankingSupportAction(**action_data)
        obs = env.step(action)
        if obs.done:
            break

    return env.state.score
