"""Model-agnostic LLM adapter. The only package allowed to import vendor SDKs (via LiteLLM)."""

from __future__ import annotations

import litellm

# No telemetry or third-party callbacks: prompts and screenshots stay on this machine.
litellm.telemetry = False
litellm.success_callback = []
litellm.failure_callback = []
litellm.callbacks = []
