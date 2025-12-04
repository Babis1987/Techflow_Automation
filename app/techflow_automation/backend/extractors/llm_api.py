"""LLM API-based extraction using OpenAI client (optional).

Requires `openai` package. API key and model settings are loaded from environment
variables via config.py. If OPENAI_API_KEY is not set, returns only raw_text.

Configurable via environment variables:
- OPENAI_API_KEY: Your OpenAI API key
- OPENAI_MODEL: Model to use (default: gpt-4o-mini)
- OPENAI_TEMPERATURE: Temperature for generation (default: 0.0)
- OPENAI_MAX_TOKENS: Max tokens in response (default: 500)
- OPENAI_SYSTEM_PROMPT: Custom system prompt (optional)
"""
from __future__ import annotations

import os
import json
import logging
from dataclasses import dataclass
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# Default user prompt template - could be made configurable if needed
USER_PROMPT_TEMPLATE = """Extract the following fields from the text below. Return JSON with these keys:
- client_name: Full name of the person/client
- email: Email address
- phone: Phone number
- company: Company/organization name
- invoice_number: Invoice or reference number
- invoice_date: Date in YYYY-MM-DD format
- amount_total: Total amount as a number
- currency: Currency code (EUR, USD, etc.)
- service_interest: Service or product of interest
- message: Any additional message or notes

If a field is not found in the text, use an empty string.

Text to extract from:
{text}"""


@dataclass
class LLMConfig:
    """Configuration for LLM extraction - all values from environment."""
    api_key: Optional[str] = None
    model: str = "gpt-4o-mini"
    temperature: float = 0.0
    max_tokens: int = 500
    system_prompt: str = (
        "You are a data extraction assistant. Extract structured information from text "
        "and return it as valid JSON. Be precise and extract only what is explicitly stated."
    )


def extract_with_llm(
    text: str,
    config: Optional[LLMConfig] = None,
    # Legacy parameters for backward compatibility
    api_key: Optional[str] = None,
    model_name: Optional[str] = None,
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    system_prompt: Optional[str] = None,
) -> Dict[str, str]:
    """Call an OpenAI model to extract structured fields.
    
    Args:
        text: The text to extract information from
        config: LLMConfig object with all settings (preferred)
        api_key: OpenAI API key (legacy, use config instead)
        model_name: Model to use (legacy, use config instead)
        temperature: Generation temperature (legacy, use config instead)
        max_tokens: Max tokens in response (legacy, use config instead)
        system_prompt: System prompt (legacy, use config instead)
        
    Returns:
        Dict with extracted fields, always includes 'raw_text'
    """
    # Build effective config from config object or individual params
    if config is None:
        config = LLMConfig()
    
    # Override config with explicit parameters if provided (backward compatibility)
    effective_api_key = api_key or config.api_key
    effective_model = model_name or config.model
    effective_temperature = temperature if temperature is not None else config.temperature
    effective_max_tokens = max_tokens if max_tokens is not None else config.max_tokens
    effective_system_prompt = system_prompt or config.system_prompt
    
    # Check for API key - OpenAI client can also read from OPENAI_API_KEY env var
    if not effective_api_key and not os.environ.get("OPENAI_API_KEY"):
        logger.warning("No API key provided for LLM extraction - set OPENAI_API_KEY env var")
        return {"raw_text": text}
    
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise RuntimeError("openai package is required for LLM extraction") from exc

    # OpenAI client auto-reads OPENAI_API_KEY from environment if not provided
    client = OpenAI(api_key=effective_api_key) if effective_api_key else OpenAI()
    
    logger.debug(
        "LLM extraction: model=%s, temperature=%s, max_tokens=%s",
        effective_model, effective_temperature, effective_max_tokens
    )
    
    try:
        resp = client.chat.completions.create(
            model=effective_model,
            messages=[
                {"role": "system", "content": effective_system_prompt},
                {"role": "user", "content": USER_PROMPT_TEMPLATE.format(text=text)},
            ],
            max_tokens=effective_max_tokens,
            temperature=effective_temperature,
            response_format={"type": "json_object"},
        )
        content = resp.choices[0].message.content
        data = json.loads(content)
        data["raw_text"] = text
        logger.info("LLM extraction successful, extracted %d fields", len(data) - 1)
        return {k: str(v) if v is not None else "" for k, v in data.items()}
    except json.JSONDecodeError as exc:
        logger.warning("LLM returned invalid JSON: %s", exc)
        return {"raw_text": text}
    except Exception as exc:
        logger.warning("LLM extraction failed: %s", exc)
        return {"raw_text": text}
