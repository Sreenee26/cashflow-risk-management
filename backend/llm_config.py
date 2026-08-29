"""LLM configuration for all agents."""

import os
from crewai import LLM


def get_llm():
    """Return the LLM configured for the class proxy with deepseek-v4-pro."""
    return LLM(
        model="openai/deepseek-v4-pro",
        api_key=os.environ["ANTHROPIC_AUTH_TOKEN"],
        base_url="https://llmproxy.mrchloep.com/v1",
        temperature=0.3,
    )