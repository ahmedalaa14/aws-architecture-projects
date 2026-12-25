"""Project 04: Idempotent SQS Lambda worker for event-driven media processing.

Features demonstrated:
- Parses EventBridge-wrapped S3 "Object Created" events delivered through SQS.
- Supports partial batch failure reporting (`batchItemFailures`).
- Guarantees idempotency via DynamoDB conditional PutItem (`attribute_not_exists`).
- Computes SHA-256 digest & writes a JSON metadata artifact to the processed bucket.
- Optionally generates a 128x128 thumbnail if Pillow is installed in the package.
- Rejects `.corrupt` keys or empty objects to make DLQ + Alarm testing straightforward.
"""

from __future__ import annotations

import hashlib
import io
import json
import logging
import os
from datetime import datetime, timezone
from typing import Any
from urllib.parse import unquote_plus

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

_s3 = None
_dynamodb = None
_table = None


def _get_s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3")
    return _s3


def _get_table():
    global _dynamodb, _table
    if _table is None:
        _dynamodb = boto3.resource("dynamodb")
        _table = _dynamodb.Table(os.environ["JOBS_TABLE"])
    return _table


def _extract_s3_location(sqs_body: str) -> tuple[str, str]:
    event = json.loads(sqs_body)
    detail = event.get("detail")
    if isinstance(detail, dict) and "bucket" in detail and "object" in detail:
        bucket = detail["bucket"]["name"]
        key = unquote_plus(detail["object"]["key"])
        return bucket, key
    raise ValueError("Unsupported event payload: missing EventBridge S3 detail fields.")


def _claim_job_idempotently(object_key: str, source_bucket: str) -> bool:
    """Atomically reserve job key. Returns False if already processed."""
    now = datetime.now(timezone.utc).isoformat()
    try:
        _get_table().put_item(
            Item={
                "object_key": object_key,
                "source_bucket": source_bucket,
                "status": "PROCESSING",
                "updated_at": now,
            },
            ConditionExpression="attribute_not_exists(object_key)",
        )
        return True
    except Exception as exc:
        if exc.__class__.__name__ == "ConditionalCheckFailedException":
            return False
        raise


def _try_make_thumbnail(data: bytes, key: str) -> tuple[bytes, dict[str, Any]] | None:
    """Optional Pillow thumbnail generator; gracefully skipped when Pillow isn't bundled."""
    try:
        from PIL import Image
    except ImportError:
        return None

    try:
        with Image.open(io.BytesIO(data)) as img:
            width, height = img.size
            fmt = img.format or "PNG"
            thumb = img.copy()
            thumb.thumbnail((128, 128))
            buf = io.BytesIO()
            thumb.save(buf, format="PNG")
            return buf.getvalue(), {"width": width, "height": height, "format": fmt}
    except Exception:
        logger.info("Skipping thumbnail generation for non-image file: %s", key)
        return None


def _process_single_object(source_bucket: str, key: str) -> dict[str, Any]:
    if key.lower().endswith(".corrupt"):
        raise ValueError(f"Simulated poison-pill error for corrupt file: {key}")

    if not _claim_job_idempotently(key, source_bucket):
        logger.info(json.dumps({"event": "duplicate_skipped", "object_key": key}))
        return {"status": "SKIPPED_DUPLICATE", "object_key": key}

    s3 = _get_s3()
    processed_bucket = os.environ["PROCESSED_BUCKET"]

    obj = s3.get_object(Bucket=source_bucket, Key=key)
    raw_bytes: bytes = obj["Body"].read()
    content_type = obj.get("ContentType", "application/octet-stream")

    if not raw_bytes:
        # Remove reservation so a fixed re-upload could retry if desired, or surface failure.
        raise ValueError(f"Empty file is not allowed: {key}")

    sha256 = hashlib.sha256(raw_bytes).hexdigest()
    now = datetime.now(timezone.utc).isoformat()
    artifact: dict[str, Any] = {
        "sourceBucket": source_bucket,
        "objectKey": key,
        "sizeBytes": len(raw_bytes),
        "contentType": content_type,
        "sha256": sha256,
        "processedAt": now,
    }

    thumb_result = _try_make_thumbnail(raw_bytes, key)
    if thumb_result is not None:
        thumb_bytes, image_info = thumb_result
        thumb_key = f"thumbnails/{key}.png"
        s3.put_object(
            Bucket=processed_bucket,
            Key=thumb_key,
            Body=thumb_bytes,
            ContentType="image/png",
        )
        artifact["thumbnailKey"] = thumb_key
        artifact["image"] = image_info

    summary_key = f"metadata/{key}.summary.json"
    s3.put_object(
        Bucket=processed_bucket,
        Key=summary_key,
        Body=json.dumps(artifact, indent=2).encode("utf-8"),
        ContentType="application/json",
    )

    _get_table().put_item(
        Item={
            "object_key": key,
            "source_bucket": source_bucket,
            "status": "COMPLETED",
            "size_bytes": len(raw_bytes),
            "sha256": sha256,
            "summary_key": summary_key,
            "updated_at": now,
        }
    )
    logger.info(json.dumps({"event": "object_processed", "object_key": key, "summary_key": summary_key}))
    return {"status": "COMPLETED", "object_key": key, "summary_key": summary_key}


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    """Process an SQS batch and report only failed message IDs."""
    failures: list[dict[str, str]] = []

    for record in event.get("Records", []):
        message_id = record["messageId"]
        try:
            source_bucket, key = _extract_s3_location(record["body"])
            _process_single_object(source_bucket, key)
        except Exception:
            logger.exception("Failed to process SQS messageId=%s", message_id)
            failures.append({"itemIdentifier": message_id})

    return {"batchItemFailures": failures}
