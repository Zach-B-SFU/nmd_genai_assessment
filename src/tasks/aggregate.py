"""Results aggregation task logic."""

import json
import logging

from botocore.exceptions import ClientError
from common.aws import get_s3_client

logger = logging.getLogger(__name__)


def aggregate_results(event: dict) -> dict:
    """Aggregate extraction results and write summary to S3.

    The candidate must implement writing the pipeline results to S3 as a JSON
    file in the results/ prefix.

    Args:
        event: Full pipeline state with preprocess, classify, and extract results.

    Returns:
        Summary of the pipeline execution.
    """
    logger.info("Aggregating results")

    preprocess = event.get("preprocess_result", {})
    classify = event.get("classify_result", {})
    extract = event.get("extract_result", {})
    document_id = preprocess.get("document_id", "unknown")
    s3_bucket = preprocess.get("s3_bucket", "")

    # Fail fast.
    if not s3_bucket:
        raise ValueError(
            f"Missing s3_bucket in preprocess_result for document {document_id}"
        )

    extraction_confidence = extract.get( #In case the file uses the alternate confidence name
        "extraction_confidence",
        extract.get("confidence", 0.0),
    )

    summary = {
        "document_id": document_id,
        "document_type": classify.get("document_type", "unknown"),
        "classification_confidence": classify.get("confidence", 0.0),
        "extracted_fields": extract.get("extracted_fields", {}),
        "extraction_confidence": extract.get("confidence", 0.0),
        "status": "completed",
    }

    # TODO: Write the summary to S3 at results/{document_id}.json
    # 1. Serialize summary as JSON
    # 2. Put the object to s3://{s3_bucket}/results/{document_id}.json
    # 3. Return the summary dict
    #
    # Hint: Use get_s3_client().put_object(...)

    output_key = f"results/{document_id}.json"
 
    # Obtain src/common/aws.py.
    s3 = get_s3_client()
 
    # Upload the JSON to S3.
    try:
        s3.put_object(
            Bucket=s3_bucket,
            Key=output_key,
            Body=json.dumps(summary, indent=2).encode("utf-8"),
            ContentType="application/json",
        )
    # Catch S3 API errors.
    except ClientError as exc:
        logger.error("Failed to write s3://%s/%s: %s", s3_bucket, output_key, exc)
        # Re-raise so Step Functions marks the execution FAILED instead of silent loss.
        raise
 
    # Log the S3 URI where the file was written.
    logger.info("Wrote aggregated results to s3://%s/%s", s3_bucket, output_key)
 
    # Return the summary.
    return summary


    raise NotImplementedError(
        "aggregate_results() is not implemented. "
        "Write the summary JSON to S3 at results/{document_id}.json and return it."
    )
