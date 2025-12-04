"""BERT/NER-based extraction (lightweight heuristic mapping).

Requires `transformers` installed and a NER-capable model. Default model:
`dslim/bert-base-NER`. This is a heuristic mapping:
- PER -> client_name (first occurrence)
- ORG -> company (first occurrence)
- DATE-like strings parsed via existing date parser
- Amounts parsed via regex/parse_amount

If transformers is not installed or model cannot be loaded, it will raise
RuntimeError. Intended for optional usage; classic parsers remain default.
"""
from __future__ import annotations

import re
from functools import lru_cache
from typing import Dict, Optional

from techflow_automation.core.validation import parse_amount, parse_date


@lru_cache(maxsize=2)
def _get_pipeline(model_name: str):
    try:
        from transformers import pipeline
    except ImportError as exc:
        raise RuntimeError("transformers is required for BERT extraction") from exc
    return pipeline("ner", model=model_name, grouped_entities=True)


def extract_with_bert(text: str, model_name: Optional[str] = None) -> Dict[str, str]:
    """Return a raw fields dict extracted from text using a NER pipeline."""
    model = model_name or "dslim/bert-base-NER"
    nlp = _get_pipeline(model)
    entities = nlp(text)
    fields: Dict[str, str] = {}

    for ent in entities:
        label = ent.get("entity_group") or ent.get("entity")
        word = ent.get("word", "").strip()
        if not word:
            continue
        if label == "PER" and "client_name" not in fields:
            fields["client_name"] = word
        elif label == "ORG" and "company" not in fields:
            fields["company"] = word

    # Simple email/phone/amount/date heuristics
    email_match = re.search(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}", text)
    if email_match:
        fields.setdefault("email", email_match.group(0))

    phone_match = re.search(r"\+?\d[\d\s\-]{7,}", text)
    if phone_match:
        fields.setdefault("phone", phone_match.group(0))

    amt_match = re.search(r"([€$]?\s?\d+[.,]?\d*)", text)
    if amt_match:
        amt, currency = parse_amount(amt_match.group(1))
        if amt is not None:
            fields.setdefault("amount_total", str(amt))
        if currency:
            fields.setdefault("currency", currency)

    date_match = re.search(r"(\d{4}-\d{2}-\d{2}|\d{2}/\d{2}/\d{4}|\d{2}-\d{2}-\d{4})", text)
    if date_match:
        parsed_date = parse_date(date_match.group(1))
        if parsed_date:
            fields.setdefault("invoice_date", parsed_date.isoformat())

    fields["raw_text"] = text
    return fields
