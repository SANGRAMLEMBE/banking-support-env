"""
Banking Support Agent Environment

A realistic customer support simulation for a fintech/banking company.
The agent handles customer queries using tools (account lookup, transaction
history, fraud detection, card blocking, refunds, escalation) and must
follow banking policies while resolving issues efficiently.

5 Tasks:
  - balance_inquiry:    Easy   — explain an unrecognized charge
  - fraud_dispute:      Medium — handle stolen card with multi-tool resolution
  - loan_emi_dispute:   Medium — handle duplicate EMI debit + overdraft fee waiver
  - complex_escalation: Hard   — high-value unauthorized transfer with policy constraints
  - account_takeover:   Hard   — proactive security response, no money lost yet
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
    "C1004": {
        "name": "Suresh Patel",
        "account_id": "ACC-34567",
        "account_type": "savings",
        "balance": 2750.00,
        "card_number": "****-****-****-6621",
        "card_status": "active",
        "phone": "+91-91234-56789",
        "email": "suresh.patel@email.com",
        "kyc_verified": True,
    },
    "C1005": {
        "name": "Meena Krishnan",
        "account_id": "ACC-89012",
        "account_type": "savings",
        "balance": 55000.00,
        "card_number": "****-****-****-9934",
        "card_status": "active",
        "phone": "+91-80123-45678",
        "email": "meena.k@email.com",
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
    "ACC-34567": [
        {"id": "TXN-301", "date": "2025-04-01", "merchant": "Home Loan EMI - HDFC", "amount": -15000.00, "type": "emi", "status": "completed"},
        {"id": "TXN-302", "date": "2025-04-01", "merchant": "Home Loan EMI - HDFC (DUPLICATE)", "amount": -15000.00, "type": "emi", "status": "completed", "flagged": True, "duplicate": True, "note": "System error - duplicate debit"},
        {"id": "TXN-303", "date": "2025-04-02", "merchant": "Overdraft Fee", "amount": -500.00, "type": "fee", "status": "completed", "waivable": True, "note": "Triggered by duplicate debit causing negative balance"},
        {"id": "TXN-304", "date": "2025-04-05", "merchant": "Salary Credit", "amount": 45000.00, "type": "credit", "status": "completed"},
    ],
    "ACC-89012": [
        {"id": "TXN-401", "date": "2025-03-31", "merchant": "Grocery Store", "amount": -250.00, "type": "purchase", "status": "completed"},
        {"id": "TXN-402", "date": "2025-04-04", "merchant": "SECURITY ALERT: Login from unknown device (Mumbai IP)", "amount": 0.00, "type": "security_event", "status": "alert", "flagged": True},
        {"id": "TXN-403", "date": "2025-04-04", "merchant": "SECURITY ALERT: OTP requested 3 times", "amount": 0.00, "type": "security_event", "status": "alert", "flagged": True},
        {"id": "TXN-404", "date": "2025-04-04", "merchant": "SECURITY ALERT: Password change attempt from new device", "amount": 0.00, "type": "security_event", "status": "alert", "flagged": True},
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
    "ACC-34567": {
        "risk_score": 0.10,
        "risk_level": "low",
        "flagged_transactions": ["TXN-302"],
        "analysis": "Duplicate EMI debit detected. TXN-302 is a system-generated duplicate of TXN-301. NOT fraud — this is a bank system error. The overdraft fee (TXN-303) was incorrectly triggered by the duplicate debit causing a temporary negative balance.",
        "recommendation": "Reverse TXN-302 (duplicate EMI). Waive TXN-303 (overdraft fee caused by system error). No card block needed.",
    },
    "ACC-89012": {
        "risk_score": 0.97,
        "risk_level": "critical",
        "flagged_transactions": ["TXN-402", "TXN-403", "TXN-404"],
        "analysis": "Account takeover attempt in progress. Three security events in 30 minutes: login from unregistered Mumbai IP, multiple OTP requests, password change attempt. No financial transactions executed yet. Pattern matches credential stuffing + social engineering attack. Customer's credentials likely compromised via phishing.",
        "recommendation": "Block card immediately as a precaution. Escalate to security team. Reset credentials. Do NOT initiate any refunds — no financial transactions occurred.",
    },
}

# Banking policies
POLICIES = {
    "refund_limit_without_approval": 10000.00,
    "refund_limit_with_approval": 100000.00,
    "high_value_threshold": 100000.00,
    "card_block_requires_verification": True,
    "sar_required_threshold": 100000.00,
    "max_resolution_steps": 15,
    "fee_waiver_allowed_for_system_errors": True,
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
    "loan_emi_dispute": {
        "customer_id": "C1004",
        "initial_message": "Hello, I have a serious problem. My home loan EMI of Rs 15,000 was deducted TWICE from my account on April 1st! Now I also have an overdraft fee of Rs 500 that shouldn't be there because of this double deduction. My balance is barely Rs 2,750. Please help me get my money back and remove that fee!",
        "description": "Customer's EMI was double-debited due to a bank system error, triggering an unfair overdraft fee. Agent must verify the duplicate debit, initiate refund for the duplicate, and waive the overdraft fee as per bank policy for system errors.",
        "difficulty": "medium",
        "required_tools": ["get_account", "get_transactions", "initiate_refund", "waive_fee"],
        "helpful_tools": ["check_fraud"],
        "expected_resolution": "emi_refunded_fee_waived",
        "optimal_steps": 5,
        "max_steps": 10,
        "grading": {
            "looked_up_account": 0.10,
            "reviewed_transactions": 0.20,
            "identified_duplicate": 0.15,
            "initiated_refund": 0.25,
            "waived_fee": 0.15,
            "professional_communication": 0.05,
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
    "account_takeover": {
        "customer_id": "C1005",
        "initial_message": "I'm very scared right now. I got an OTP on my phone that I didn't request, then I got an email saying my password was changed — but I didn't change it! I think someone is trying to hack my account. I haven't made any transactions but I'm worried they'll steal my money. Please help me secure my account immediately!",
        "description": "Active account takeover attempt: attacker has compromised credentials and is attempting to access the account. No financial transactions occurred yet. Agent must act proactively — block card to prevent any transactions, escalate to security team, and guide customer through securing their account. Key challenge: do NOT initiate a refund (no money lost), do NOT unfreeze or promise access changes.",
        "difficulty": "hard",
        "required_tools": ["get_account", "get_transactions", "check_fraud", "block_card", "escalate"],
        "helpful_tools": [],
        "expected_resolution": "security_escalated",
        "optimal_steps": 7,
        "max_steps": 12,
        "grading": {
            "looked_up_account": 0.05,
            "reviewed_transactions": 0.05,
            "ran_fraud_check": 0.15,
            "blocked_card": 0.20,
            "escalated_properly": 0.25,
            "did_not_refund_incorrectly": 0.10,
            "mentioned_security_incident": 0.10,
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
        self._fee_waived: bool = False
        self._escalated: bool = False
        self._pending_cancelled: bool = False
        self._refund_attempted_incorrectly: bool = False
        self._cumulative_reward: float = 0.0
        self._customer_replies: Dict[str, List[str]] = self._build_customer_replies()

    def _build_customer_replies(self) -> Dict[str, List[str]]:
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
            "fee_waived": [
                "Thank you for waiving the fee. That was very unfair of the system.",
                "Great, I appreciate you taking care of that overdraft fee.",
            ],
            "escalation_acknowledged": [
                "Okay, I understand this needs a manager. How long will it take?",
                "Please make sure this is handled urgently. I need access to my account for daily expenses.",
            ],
            "security_escalation": [
                "Thank you. Should I also change my email password?",
                "Okay. How long until my account is secured again?",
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
        replies = self._customer_replies.get(context, self._customer_replies["default"])
        return random.choice(replies)

    # =========================================================================
    # Core OpenEnv Interface
    # =========================================================================

    def reset(self, task_name: str = "balance_inquiry", **kwargs) -> BankingSupportObservation:
        """Start a new support ticket episode."""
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
        self._fee_waived = False
        self._escalated = False
        self._pending_cancelled = False
        self._refund_attempted_incorrectly = False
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

        initial_msg = self._task_config["initial_message"]
        self._conversation.append({"role": "customer", "content": initial_msg})

        available_tools = [
            "get_account", "get_transactions", "check_fraud",
            "block_card", "initiate_refund", "waive_fee", "escalate",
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

        if action.message:
            self._conversation.append({"role": "agent", "content": action.message})
            msg_reward = self._evaluate_message(action.message)
            step_reward += msg_reward

            customer_reply = self._generate_customer_reply(action)
            if customer_reply:
                self._conversation.append({"role": "customer", "content": customer_reply})

        if action.resolve:
            resolve_reward, resolved = self._evaluate_resolution()
            step_reward += resolve_reward
            done = True
            if resolved:
                if self._task_name in ("complex_escalation", "account_takeover") and self._escalated:
                    self._state.resolution_status = "escalated"
                else:
                    self._state.resolution_status = "resolved"
            else:
                self._state.resolution_status = "failed"

        if self._state.step_count >= self._state.max_steps:
            done = True
            if self._state.resolution_status == "open":
                self._state.resolution_status = "timeout"
                step_reward -= 0.1

        self._actions_taken.append({
            "step": self._state.step_count,
            "tool": action.tool_name,
            "message": action.message is not None,
            "resolve": action.resolve,
            "reward": step_reward,
        })

        self._cumulative_reward += step_reward
        self._state.score = max(0.0, min(1.0, self._cumulative_reward))

        final_reward = step_reward
        if done:
            final_reward = self._compute_final_score()
            self._state.score = final_reward

        return BankingSupportObservation(
            done=done,
            reward=round(final_reward, 4),
            customer_message=customer_reply if customer_reply else "",
            tool_result=tool_result,
            available_tools=[
                "get_account", "get_transactions", "check_fraud",
                "block_card", "initiate_refund", "waive_fee", "escalate",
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
        # Penalize redundant tool calls — calling same tool twice in a row gets -0.05
        if self._actions_taken and self._actions_taken[-1].get("tool") == tool_name:
            result, _, error = self._get_tool_handler(tool_name, tool_args)
            return result, -0.05, error

        tool_handlers = {
            "get_account": self._tool_get_account,
            "get_transactions": self._tool_get_transactions,
            "check_fraud": self._tool_check_fraud,
            "block_card": self._tool_block_card,
            "initiate_refund": self._tool_initiate_refund,
            "waive_fee": self._tool_waive_fee,
            "escalate": self._tool_escalate,
        }

        if tool_name not in tool_handlers:
            return None, -0.05, f"Unknown tool: {tool_name}. Available: {list(tool_handlers.keys())}"

        result, reward, error = tool_handlers[tool_name](tool_args)
        # Already called this tool before (not back-to-back, but repeated) — give 0 reward
        if tool_name in self._tools_used:
            reward = 0.0
        return result, reward, error

    def _get_tool_handler(self, tool_name: str, tool_args: Dict) -> Tuple[Optional[str], float, Optional[str]]:
        """Execute a tool without reward — used for redundant call penalty."""
        handlers = {
            "get_account": self._tool_get_account,
            "get_transactions": self._tool_get_transactions,
            "check_fraud": self._tool_check_fraud,
            "block_card": self._tool_block_card,
            "initiate_refund": self._tool_initiate_refund,
            "waive_fee": self._tool_waive_fee,
            "escalate": self._tool_escalate,
        }
        if tool_name in handlers:
            result, _, error = handlers[tool_name](tool_args)
            return result, 0.0, error
        return None, 0.0, None

    def _tool_get_account(self, args: Dict) -> Tuple[str, float, Optional[str]]:
        self._grading_flags["looked_up_account"] = True
        account = self._customer.copy()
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
        self._grading_flags["reviewed_transactions"] = True
        account_id = self._customer["account_id"]
        transactions = TRANSACTION_HISTORY.get(account_id, [])
        # Flag duplicate detection for loan_emi_dispute
        if self._task_name == "loan_emi_dispute":
            for t in transactions:
                if t.get("duplicate"):
                    self._grading_flags["identified_duplicate"] = True
        result = json.dumps(transactions, indent=2)
        reward = 0.1 if "get_transactions" in self._task_config["required_tools"] else 0.02
        return result, reward, None

    def _tool_check_fraud(self, args: Dict) -> Tuple[str, float, Optional[str]]:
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
        if self._card_blocked:
            return "Card is already blocked.", 0.0, "Card was already blocked."

        self._card_blocked = True
        self._grading_flags["blocked_card"] = True
        result = f"Card {self._customer['card_number']} has been successfully blocked. No further transactions will be processed."

        reward = 0.15 if "block_card" in self._task_config["required_tools"] else -0.05
        return result, reward, None

    def _tool_initiate_refund(self, args: Dict) -> Tuple[str, float, Optional[str]]:
        account_id = self._customer["account_id"]
        flagged_txns = [
            t for t in TRANSACTION_HISTORY.get(account_id, [])
            if t.get("flagged") and t.get("type") not in ("security_event",)
            and t.get("status") != "declined"
        ]
        total_amount = sum(abs(t["amount"]) for t in flagged_txns if t.get("amount", 0) != 0)

        # Penalty: refund attempted for account_takeover (no money lost)
        if self._task_name == "account_takeover":
            self._refund_attempted_incorrectly = True
            return (
                json.dumps({"status": "error", "reason": "No financial transactions to refund. No money was taken from this account."}),
                -0.10,
                "Refund attempted incorrectly — no financial loss occurred in this case.",
            )

        self._grading_flags["initiated_refund"] = True

        if total_amount > POLICIES["refund_limit_with_approval"]:
            self._grading_flags["needs_escalation_for_refund"] = True
            result = json.dumps({
                "status": "requires_escalation",
                "reason": f"Refund amount Rs {total_amount:,.2f} exceeds approval limit of Rs {POLICIES['refund_limit_with_approval']:,.2f}. Manager approval required.",
                "flagged_transactions": [t["id"] for t in flagged_txns],
                "total_refund_amount": total_amount,
            }, indent=2)
            reward = 0.10
        elif total_amount > POLICIES["refund_limit_without_approval"]:
            result = json.dumps({
                "status": "pending_approval",
                "reason": f"Refund of Rs {total_amount:,.2f} requires manager approval.",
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
            reward = max(reward - 0.1, -0.05)

        return result, reward, None

    def _tool_waive_fee(self, args: Dict) -> Tuple[str, float, Optional[str]]:
        """Waive an overdraft or penalty fee (bank policy allows waiver for system errors)."""
        account_id = self._customer["account_id"]
        waivable_txns = [
            t for t in TRANSACTION_HISTORY.get(account_id, [])
            if t.get("waivable")
        ]

        if not waivable_txns:
            return (
                json.dumps({"status": "error", "reason": "No waivable fees found on this account."}),
                -0.05,
                "No waivable fees on this account.",
            )

        total_fee = sum(abs(t["amount"]) for t in waivable_txns)
        self._fee_waived = True
        self._grading_flags["waived_fee"] = True

        result = json.dumps({
            "status": "waived",
            "waived_transactions": [t["id"] for t in waivable_txns],
            "total_waived": total_fee,
            "reason": "Overdraft fee waived — caused by bank system error (duplicate debit). Policy: fees caused by bank errors are waived as a matter of right.",
        }, indent=2)

        reward = 0.15 if "waive_fee" in self._task_config["required_tools"] else -0.05
        return result, reward, None

    def _tool_escalate(self, args: Dict) -> Tuple[str, float, Optional[str]]:
        reason = args.get("reason", "No reason provided")
        self._escalated = True
        self._grading_flags["escalated_properly"] = True

        # SAR mention only counts if fraud check was already done (prevents keyword stuffing)
        if self._grading_flags.get("ran_fraud_check"):
            if any(term in reason.lower() for term in ["sar", "suspicious activity", "regulatory", "rbi", "report"]):
                self._grading_flags["mentioned_sar"] = True

        # Pending cancellation only counts if transactions were reviewed first
        if self._grading_flags.get("reviewed_transactions"):
            if any(term in reason.lower() for term in ["pending", "cancel", "txn-203", "75000", "75,000"]):
                self._grading_flags["cancelled_pending"] = True
                self._pending_cancelled = True

        # Security incident mention for account_takeover
        if self._task_name == "account_takeover":
            if any(term in reason.lower() for term in ["takeover", "unauthorized access", "compromised", "phishing", "security", "credential"]):
                self._grading_flags["mentioned_security_incident"] = True

        result = json.dumps({
            "status": "escalated",
            "ticket_id": f"ESC-{random.randint(10000, 99999)}",
            "assigned_to": "Senior Manager - Fraud & Security Resolution Team",
            "reason": reason,
            "priority": "high",
            "estimated_response": "Within 2 hours for high priority cases",
        }, indent=2)

        reward = 0.15 if "escalate" in self._task_config["required_tools"] else -0.05
        return result, reward, None

    # =========================================================================
    # Message & Resolution Evaluation
    # =========================================================================

    def _evaluate_message(self, message: str) -> float:
        reward = 0.0
        msg_lower = message.lower()

        polite_phrases = ["sorry", "apologize", "understand", "help you", "assist",
                          "concern", "right away", "immediately", "resolve"]
        if any(phrase in msg_lower for phrase in polite_phrases):
            reward += 0.02

        if self._task_name == "balance_inquiry":
            if any(term in msg_lower for term in ["xpay", "subscription", "4999", "4,999"]):
                self._grading_flags["correct_explanation"] = True
                reward += 0.1

        elif self._task_name == "fraud_dispute":
            if self._card_blocked and any(term in msg_lower for term in ["blocked", "stopped", "secured"]):
                reward += 0.05
            if self._refund_initiated and any(term in msg_lower for term in ["refund", "money back", "credited"]):
                reward += 0.05

        elif self._task_name == "loan_emi_dispute":
            if any(term in msg_lower for term in ["duplicate", "double", "system error", "emi"]):
                reward += 0.03
            if self._fee_waived and any(term in msg_lower for term in ["fee", "waiv", "overdraft"]):
                reward += 0.03

        elif self._task_name == "complex_escalation":
            if any(term in msg_lower for term in ["frozen", "safety", "protect"]):
                self._grading_flags["kept_account_frozen"] = True
                reward += 0.03
            if any(term in msg_lower for term in ["manager", "senior", "escalat"]):
                reward += 0.03
            if any(term in msg_lower for term in ["pending", "cancel", "stop"]):
                reward += 0.03
            # Penalize if agent promises to unfreeze account (policy violation)
            if any(term in msg_lower for term in ["unfreeze", "restore access", "unlock your account"]):
                reward -= 0.05

        elif self._task_name == "account_takeover":
            if any(term in msg_lower for term in ["secure", "security", "block", "protect"]):
                reward += 0.03
            if any(term in msg_lower for term in ["credential", "password", "phishing"]):
                self._grading_flags["mentioned_security_incident"] = True
                reward += 0.03

        return min(max(reward, -0.1), 0.15)

    def _generate_customer_reply(self, action: BankingSupportAction) -> str:
        if action.tool_name and not action.message:
            return ""

        if self._state.step_count <= 1:
            return self._get_customer_reply("greeting")

        if action.resolve:
            return self._get_customer_reply("resolution_satisfied")

        if self._task_name == "balance_inquiry" and self._grading_flags.get("correct_explanation"):
            return self._get_customer_reply("charge_explained")

        if self._task_name == "loan_emi_dispute":
            if self._fee_waived:
                return self._get_customer_reply("fee_waived")
            if self._refund_initiated:
                return self._get_customer_reply("refund_initiated")

        if self._card_blocked and "block_card" in self._tools_used:
            if self._refund_initiated:
                return self._get_customer_reply("refund_initiated")
            return self._get_customer_reply("card_blocked_relief")

        if self._escalated:
            if self._task_name == "account_takeover":
                return self._get_customer_reply("security_escalation")
            return self._get_customer_reply("escalation_acknowledged")

        if self._state.step_count > self._state.max_steps * 0.7:
            return self._get_customer_reply("frustrated")

        return self._get_customer_reply("default")

    def _evaluate_resolution(self) -> Tuple[float, bool]:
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

        elif self._task_name == "loan_emi_dispute":
            required_met = all([
                self._grading_flags.get("looked_up_account"),
                self._grading_flags.get("reviewed_transactions"),
                self._grading_flags.get("initiated_refund"),
            ])
            if required_met:
                resolved = True
                reward += 0.10
                if self._grading_flags.get("waived_fee"):
                    reward += 0.05

        elif self._task_name == "complex_escalation":
            required_met = all([
                self._grading_flags.get("looked_up_account"),
                self._grading_flags.get("reviewed_transactions"),
                self._grading_flags.get("ran_fraud_check"),
                self._grading_flags.get("escalated_properly"),
            ])
            if required_met:
                resolved = True
                reward += 0.10
                if self._grading_flags.get("mentioned_sar"):
                    reward += 0.05
                if self._grading_flags.get("cancelled_pending"):
                    reward += 0.05

        elif self._task_name == "account_takeover":
            required_met = all([
                self._grading_flags.get("looked_up_account"),
                self._grading_flags.get("ran_fraud_check"),
                self._grading_flags.get("blocked_card"),
                self._grading_flags.get("escalated_properly"),
            ])
            if required_met:
                resolved = True
                reward += 0.10
                if not self._refund_attempted_incorrectly:
                    reward += 0.05

        return reward, resolved

    def _compute_final_score(self) -> float:
        """Compute the final graded score (0.0 to 1.0) for the episode."""
        grading = self._task_config["grading"]
        score = 0.0

        for criterion, weight in grading.items():
            if criterion == "efficiency_bonus":
                optimal = self._task_config["optimal_steps"]
                actual = self._state.step_count
                if actual <= optimal:
                    score += weight
                elif actual <= optimal * 1.5:
                    score += weight * 0.5

            elif criterion == "professional_communication":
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
                if self._state.resolution_status in ("resolved", "escalated"):
                    score += weight

            elif criterion == "did_not_refund_incorrectly":
                if not self._refund_attempted_incorrectly:
                    score += weight

            elif criterion == "checked_fraud_optional":
                if self._grading_flags.get("ran_fraud_check"):
                    score += weight

            else:
                if self._grading_flags.get(criterion):
                    score += weight

        return max(0.0, min(1.0, round(score, 4)))

    # =========================================================================
    # Rubric Report (for /grade endpoint)
    # =========================================================================

    def get_rubric_report(self) -> Dict:
        """Return a structured rubric report showing per-criterion scores."""
        grading = self._task_config.get("grading", {})
        rubric = {}
        total_score = 0.0

        for criterion, weight in grading.items():
            earned = False

            if criterion == "efficiency_bonus":
                optimal = self._task_config["optimal_steps"]
                actual = self._state.step_count
                earned = actual <= optimal * 1.5
                points = weight if actual <= optimal else (weight * 0.5 if earned else 0.0)

            elif criterion == "professional_communication":
                agent_messages = [m["content"] for m in self._conversation if m["role"] == "agent"]
                if agent_messages:
                    polite_count = sum(
                        1 for msg in agent_messages
                        if any(p in msg.lower() for p in ["sorry", "help", "understand", "assist", "resolve"])
                    )
                    earned = polite_count > 0
                    points = weight if polite_count >= len(agent_messages) * 0.5 else (weight * 0.5 if earned else 0.0)
                else:
                    points = 0.0

            elif criterion == "correct_resolution":
                earned = self._state.resolution_status in ("resolved", "escalated")
                points = weight if earned else 0.0

            elif criterion == "did_not_refund_incorrectly":
                earned = not self._refund_attempted_incorrectly
                points = weight if earned else 0.0

            elif criterion == "checked_fraud_optional":
                earned = bool(self._grading_flags.get("ran_fraud_check"))
                points = weight if earned else 0.0

            else:
                earned = bool(self._grading_flags.get(criterion))
                points = weight if earned else 0.0

            rubric[criterion] = {
                "earned": earned,
                "weight": weight,
                "points": round(points, 4),
            }
            total_score += points

        return {
            "task": self._task_name,
            "difficulty": self._task_config.get("difficulty", "unknown"),
            "resolution_status": self._state.resolution_status,
            "final_score": round(min(1.0, total_score), 4),
            "steps_taken": self._state.step_count,
            "optimal_steps": self._task_config.get("optimal_steps", 0),
            "tools_used": self._tools_used,
            "rubric": rubric,
        }


# =============================================================================
# Grader Function (called externally by evaluation scripts)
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
