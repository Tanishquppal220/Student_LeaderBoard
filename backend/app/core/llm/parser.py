import json
import logging
import re
from typing import Any, Dict

logger = logging.getLogger(__name__)


def extract_json_payload(raw_text: str) -> Dict[str, Any]:
    """
    Extracts and parses a JSON object from raw LLM output.
    Resilient to markdown code fences, conversational preambles, trailing chatter,
    and slight syntax errors common in smaller/open-weight models (Gemma, Mistral, Qwen).
    """
    if not raw_text or not raw_text.strip():
        raise ValueError("Cannot parse JSON from empty LLM response")

    cleaned = raw_text.strip()

    # 1. Strip markdown code fences if present
    if "```json" in cleaned:
        parts = cleaned.split("```json", 1)[1].split("```", 1)
        cleaned = parts[0].strip()
    elif "```" in cleaned:
        parts = cleaned.split("```", 1)[1].split("```", 1)
        cleaned = parts[0].strip()

    # 2. Try direct JSON parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # 3. Regex match for outermost JSON object { ... }
    match = re.search(r"\{[\s\S]*\}", raw_text)
    if match:
        extracted = match.group(0).strip()
        try:
            return json.loads(extracted)
        except json.JSONDecodeError:
            # 4. Attempt to fix common trailing comma errors before } or ]
            fixed = re.sub(r",\s*([\}\]])", r"\1", extracted)
            try:
                return json.loads(fixed)
            except json.JSONDecodeError:
                pass

    logger.warning("Failed to extract JSON from LLM output: %.200s...", raw_text)
    raise ValueError(f"Could not parse valid JSON from LLM output: {raw_text[:150]}")
