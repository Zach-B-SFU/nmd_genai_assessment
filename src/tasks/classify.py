"""Document classification task logic using Bedrock LLM."""

import json
import logging
import os
import re

from botocore.exceptions import ClientError
from common.aws import get_bedrock_client

logger = logging.getLogger(__name__)

CLASSIFY_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "us.anthropic.claude-haiku-5-5")

VALID_DOCUMENT_TYPES = { #Set the Valid document types
    "cybersecurity_advisory",
    "drug_approval",
    "airworthiness_directive",
    "financial_filing",
    "unknown"
}

CLASSIFY_PROMPT = """You are a precision document classification system. You will classify the document inside <documents> tags into EXACTLY ONE of these catogories:
-cybersecurity_advisory: Security vulnerability notices, CVEs, patches, or advisories.
-drug_approval: Regulatory pharmaceutical / FDA drug approvals, indications, or dosages.
-airworthiness_directive: Aviation safety directives (FAA/EASA) for aircraft compliance.
-financial_filing: Corporate financial reports, earnings, SEC filings.
-unknown: Anything that does not fit into any of the previous categories

Follow these Rules:
1. Respond ONLY with a single VALID JASON object. No markdown, no code fences, etc
2. Follow this schema for JASON: {{"document_type": "<one of the 5 categories>", "confidence": <float 0.0 to 1.0>}}

<document>
{content}
</document>"""

def _parse_json_response(raw_text: str) -> dict:
    #clean response
    cleaned = raw_text.strip()

    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)

    cleaned = re.sub(r"\s*```$", "", cleaned)

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)

    if match:
        cleaned = match.group(0)

    return json.loads(cleaned)

def classify_document(event: dict) -> dict:
    """Classify a document using Bedrock LLM.

    The candidate must implement the Bedrock API call to classify the document
    into one of these types: cybersecurity_advisory, drug_approval,
    airworthiness_directive, financial_filing, or unknown.

    Args:
        event: Input with document content from preprocessing.

    Returns:
        Classification result with document_type and confidence.
    """
    document_id = event["document_id"]
    content = event.get("content", "")
    logger.info("Classifying document: %s", document_id)

    # TODO: Implement Bedrock classification
    # 1. Build a prompt that asks the LLM to classify the document
    # 2. Call Bedrock InvokeModel with the prompt
    # 3. Parse the response to extract document_type and confidence
    #
    # Expected document types: cybersecurity_advisory, drug_approval,
    #   airworthiness_directive, financial_filing, unknown
    #
    # Hint: Use the Messages API format for Claude models:
    #   bedrock.invoke_model(
    #       modelId=CLASSIFY_MODEL_ID,
    #       body=json.dumps({
    #           "anthropic_version": "bedrock-2023-05-31",
    #           "max_tokens": 256,
    #           "messages": [{"role": "user", "content": prompt}]
    #       })
    #   )

    if not content or not content.strip():
        logger.warning("Empty content for document %s; returning unknown", document_id)
        return {
            "document_type": "unknown",
            "classification_confidence": 0.0,
            "confidence": 0.0,
        }

    prompt = CLASSIFY_PROMPT.format(content=content)

    bedrock = get_bedrock_client()

    try:
        response = bedrock.invoke_model(
            modelId=CLASSIFY_MODEL_ID,
            contentType="application/json",
            accept="application/json",
            body=json.dumps(
                {
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 256,
                    "messages": [{"role": "user", "content": prompt}],
                }
            ),
        )

        response_body = json.loads(response["body"].read().decode("utf-8"))
        raw_text = response_body["content"][0]["text"]
        parsed = _parse_json_response(raw_text)

            # Catch AWS/Bedrock service-level errors
    except ClientError as exc:
        logger.error("Bedrock API error classifying %s: %s", document_id, exc)
        # Marks the task failed
        raise
 
    # Catch unexpected response.
    except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
        logger.error("Failed to parse classification JSON for %s: %s", document_id, exc)
        raise ValueError(
            f"Invalid Bedrock classification response for {document_id}"
        ) from exc

    doc_type = str(parsed.get("document_type", "unknown")).strip().lower()

    if doc_type not in VALID_DOCUMENT_TYPES:
        logger.warning(
            "Unexpected doc_type '%s' for %s; defaulting to unknown",
            doc_type,
            document_id,
        )
        doc_type = "unknown"

    try:
        confidence = float(parsed.get("confidence", 0.0))
    except (TypeError, ValueError):
        confidence = 0.0
 
    # Clamp confidence
    confidence = max(0.0, min(1.0, round(confidence, 4)))
 
# Assemble
    result = {
        "document_type": doc_type,
        "classification_confidence": confidence,
        "confidence": confidence,
    }
 
    # Log the final classification outcome (%.2f formats confidence to 2 decimal places).
    logger.info("Classified %s as %s (confidence=%.2f)", document_id, doc_type, confidence)
 
    # Return the classification dictionary to Step Functions.
    return result
