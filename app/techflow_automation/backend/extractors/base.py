"""Extraction strategy factory and types.

Use this to plug in different extraction backends (classic, bert, llm_api).
The classic regex/parsers flow is handled separately; these strategies are
for optional ML/LLM-based extraction of raw fields from text.
"""
from __future__ import annotations

from typing import Callable, Dict, Optional

from techflow_automation.backend.extractors import bert, llm_api
from techflow_automation.backend.extractors.llm_api import LLMConfig

Extractor = Callable[[str], Dict[str, str]]


def get_extractor(
    name: str,
    model_name: Optional[str] = None,
    api_key: Optional[str] = None,
    # LLM-specific settings
    temperature: Optional[float] = None,
    max_tokens: Optional[int] = None,
    system_prompt: Optional[str] = None,
) -> Extractor:
    """Return an extractor function by name; defaults to a no-op.
    
    Args:
        name: Extractor type ('bert', 'llm', or empty for no-op)
        model_name: Model name for BERT or LLM
        api_key: API key for LLM (or set OPENAI_API_KEY env var)
        temperature: LLM temperature (default from OPENAI_TEMPERATURE env var)
        max_tokens: LLM max tokens (default from OPENAI_MAX_TOKENS env var)
        system_prompt: LLM system prompt (default from OPENAI_SYSTEM_PROMPT env var)
        
    Returns:
        Extractor function that takes text and returns dict of extracted fields
    """
    name = (name or "").lower()
    
    if name == "bert":
        return lambda text: bert.extract_with_bert(text, model_name=model_name)
    
    if name == "llm":
        # Build LLM config from provided parameters
        # Use defaults from LLMConfig dataclass if not provided
        default_config = LLMConfig()
        config = LLMConfig(
            api_key=api_key,
            model=model_name or default_config.model,
            temperature=temperature if temperature is not None else default_config.temperature,
            max_tokens=max_tokens if max_tokens is not None else default_config.max_tokens,
            system_prompt=system_prompt or default_config.system_prompt,
        )
        return lambda text: llm_api.extract_with_llm(text, config=config)
    
    # No-op extractor
    return lambda text: {"raw_text": text}
