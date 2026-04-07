"""
Banking Support Agent — Client

WebSocket-based client for interacting with the Banking Support environment.
Used by training scripts and inference code to connect to the deployed server.
"""

from typing import Optional, Dict, Any

try:
    from openenv.core.env_client import EnvClient
    from openenv.core.client_types import StepResult

    class BankingSupportEnv(EnvClient):
        """Client for the Banking Support Agent environment."""

        def _step_payload(self, action) -> dict:
            return {
                "tool_name": action.tool_name,
                "tool_args": action.tool_args if action.tool_args else {},
                "message": action.message,
                "resolve": action.resolve,
            }

        def _parse_result(self, payload: dict) -> StepResult:
            from .models import BankingSupportObservation

            obs_data = payload.get("observation", payload)
            return StepResult(
                observation=BankingSupportObservation(
                    done=payload.get("done", False),
                    reward=payload.get("reward"),
                    customer_message=obs_data.get("customer_message", ""),
                    tool_result=obs_data.get("tool_result"),
                    available_tools=obs_data.get("available_tools", []),
                    task_description=obs_data.get("task_description", ""),
                    conversation_history=obs_data.get("conversation_history", []),
                    error=obs_data.get("error"),
                    last_action_error=obs_data.get("last_action_error"),
                ),
                reward=payload.get("reward"),
                done=payload.get("done", False),
            )

        def _parse_state(self, payload: dict):
            from .models import BankingSupportState

            return BankingSupportState(
                episode_id=payload.get("episode_id"),
                step_count=payload.get("step_count", 0),
                task_name=payload.get("task_name", ""),
                max_steps=payload.get("max_steps", 15),
                tools_used=payload.get("tools_used", []),
                resolution_status=payload.get("resolution_status", "open"),
                score=payload.get("score", 0.0),
            )

except ImportError:
    # Fallback for environments without openenv-core
    class BankingSupportEnv:
        """Simplified client for direct usage without openenv-core."""

        def __init__(self, base_url: str = "http://localhost:8000"):
            self.base_url = base_url

        def sync(self):
            return self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass
