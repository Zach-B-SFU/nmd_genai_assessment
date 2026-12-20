"""LLM-based field extraction task logic."""

import json
import logging
import os
import re

from botocore.exceptions import ClientError
from common.aws import get_bedrock_client

logger = logging.getLogger(__name__)

EXTRACT_MODEL_ID = os.environ.get("BEDROCK_MODEL_ID", "us.anthropic.claude-haiku-5-5")

SCHEMAS_BY_TYPE: dict[str, dict[str, str]] = {
    # Schema 1: Security advisories (4 required keys)
    "cybersecurity_advisory": {
        "severity": "string (e.g., critical, high, medium, low) or null",
        "cve_ids": 'list of CVE identifier strings (e.g., ["CVE-2025-1234"]) or []',
        "affected_products": "list of affected product/version strings or []",
        "mitigation_steps": "list of concrete remediation/mitigation step strings or []",
    },
    # Schema 2: Pharmaceutical / FDA drug approvals (5 required keys)
    "drug_approval": {
        "drug_name": "string (brand and/or generic name) or null",
        "indication": "string describing approved medical condition/use or null",
        "approval_date": "string (YYYY-MM-DD if available) or null",
        "applicant": "string (pharmaceutical company/sponsor) or null",
        "dosage": "string describing dosage/administration or null",
    },
    # Schema 3: Aviation airworthiness directives (4 required keys)
    "airworthiness_directive": {
        "ad_number": "string (e.g., AD 2025-10-04) or null",
        "affected_aircraft": "list of affected aircraft makes/models or []",
        "compliance_deadline": "string describing deadline/flight-hour limit or null",
        "required_action": "string summarizing mandatory inspection/modification or null",
    },
    # Schema 4: Corporate financial / SEC filings (5 required keys)
    "financial_filing": {
        "company_name": "string or null",
        "filing_date": "string (YYYY-MM-DD if available) or null",
        "event_type": "string (e.g., 10-K, 10-Q, 8-K, earnings release) or null",
        "revenue": "string or number with units/currency as stated, or null",
        "net_income": "string or number with units/currency as stated, or null",
    },
}

def _parse_json_response(raw_text: str) -> dict: 
    #clean response
    cleaned = raw_text.strip()

    cleaned = re.sub(r"^```(?:json)?\s*", "", cleaned, flags=re.IGNORECASE)

    cleaned = re.sub(r"\s*```$", "", cleaned)

    match = re.search(r"\{.*\}", cleaned, flags=re.DOTALL)

    if match:
        cleaned = match.group(0)

    return json.loads(cleaned)

def extract_fields(event: dict) -> dict:
    """Extract structured fields from document content using Bedrock.

    The candidate must implement the Bedrock API call to extract key fields
    based on the document type. Different document types have different fields.

    Args:
        event: Input with document content and classification.

    Returns:
        Extracted fields as structured data.
    """
    document_id = event["document_id"]
    content = event.get("content", "")
    document_type = event.get("document_type", "unknown")
    logger.info("Extracting fields from: %s (type: %s)", document_id, document_type)

    # TODO: Implement Bedrock field extraction
    # 1. Build a prompt that asks the LLM to extract fields based on document_type
    # 2. Call Bedrock InvokeModel with the prompt
    # 3. Parse the JSON response to extract structured fields
    #
    # Expected fields by document type:
    #   cybersecurity_advisory: severity, cve_ids, affected_products, mitigation_steps
    #   drug_approval: drug_name, indication, approval_date, applicant, dosage
    #   airworthiness_directive: ad_number, affected_aircraft, compliance_deadline, required_action
    #   financial_filing: company_name, filing_date, event_type, revenue, net_income
    #
    # Return format: {"extracted_fields": {...}, "extraction_confidence": 0.0-1.0}

    schema = SCHEMAS_BY_TYPE.get(document_type)

    # skip calling Bedrock and return empty fields.
    if not schema or not content or not content.strip():
        logger.info("Skipping extraction for %s (type=%s)", document_id, document_type)
        return {"extracted_fields": {}, "extraction_confidence": 0.0}

    schema_lines = "\n".join(f'    "{key}": {desc}' for key, desc in schema.items())

    prompt = f"""You are a precise structured data extraction engine.
Extract the required fields from the {document_type} document inside <document> tags.
 
Rules:
1. Extract ONLY facts explicitly stated in the document. NEVER fabricate or guess values.
2. If a field is not present in the document, set its value to null (or [] for list fields).
3. Respond ONLY with a single valid JSON object. No markdown, no fences, no commentary.
4. Use this EXACT top-level JSON structure:
{{
  "extracted_fields": {{
{schema_lines}
  }},
  "extraction_confidence": <float 0.0 to 1.0 reflecting completeness and certainty>
}}
 
<document>
{content}
</document>"""

    bedrock = get_bedrock_client()

    try:
        response = bedrock.invoke_model(
            modelId=EXTRACT_MODEL_ID,
            contentType="application/json",
            accept="application/json",
            body=json.dumps(
                {
                    "anthropic_version": "bedrock-2023-05-31",
                    "max_tokens": 1024, # More tokens for better results
                    "temperature": 0.0,
                    "messages": [{"role": "user", "content": prompt}],
                }
            ),
        )
 
        # Read bytes from Bedrock.
        response_body = json.loads(response["body"].read().decode("utf-8"))
 
        # Extract the text string.
        raw_text = response_body["content"][0]["text"]
 
        # Strip and parse the extracted JSON object.
        parsed = _parse_json_response(raw_text)
 
    # Catch AWS errors.
    except ClientError as exc:
        logger.error("Bedrock API error extracting %s: %s", document_id, exc)
        # Re-raise so Step Functions sees the failure and can trigger retry logic.
        raise
 
    # Catch bad JSON.
    except (json.JSONDecodeError, KeyError, IndexError, TypeError) as exc:
        logger.error("Failed to parse extraction JSON for %s: %s", document_id, exc)
        raise ValueError(
            f"Invalid Bedrock extraction response for {document_id}"
        ) from exc
 
    # Pull the nested "extracted_fields" dict from the parsed JSON response.
    raw_fields = parsed.get("extracted_fields", {})
 
    # Type check
    if not isinstance(raw_fields, dict):
        raw_fields = {}
 
    # Schema enforcement.
    extracted_fields = {key: raw_fields.get(key) for key in schema}
 
    # Parse extraction_confidence.
    try:
        raw_conf = parsed.get("extraction_confidence", parsed.get("confidence", 0.0))
        confidence = float(raw_conf)
    except (TypeError, ValueError):
        confidence = 0.0
 
    # Clamp confidence.
    confidence = max(0.0, min(1.0, round(confidence, 4)))
 
    # Log.
    logger.info(
        "Extracted %d fields for %s (confidence=%.2f)",
        len(extracted_fields),
        document_id,
        confidence,
    )
 
    # Return the output.
    return {
        "extracted_fields": extracted_fields,
        "extraction_confidence": confidence,
    }


    raise NotImplementedError(
        "extract_fields() is not implemented. "
        "Call Bedrock to extract structured fields based on the document type."
    )
