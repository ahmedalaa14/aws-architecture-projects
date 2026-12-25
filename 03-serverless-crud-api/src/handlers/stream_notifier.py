"""Project 03: DynamoDB Stream consumer Lambda that publishes SNS notifications."""

from __future__ import annotations

import json
import logging
import os
from typing import Any

import boto3

logger = logging.getLogger()
logger.setLevel(logging.INFO)

_sns = None


def _get_sns():
    global _sns
    if _sns is None:
        _sns = boto3.client("sns")
    return _sns


def _extract_str(image: dict[str, Any], key: str, default: str = "") -> str:
    val = image.get(key)
    if isinstance(val, dict) and "S" in val:
        return val["S"]
    return default


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    topic_arn = os.environ["TOPIC_ARN"]
    published = 0

    for record in event.get("Records", []):
        if record.get("eventName") != "INSERT":
            continue

        new_image = record.get("dynamodb", {}).get("NewImage", {})
        task_id = _extract_str(new_image, "task_id", "unknown")
        title = _extract_str(new_image, "title", "(untitled)")
        status = _extract_str(new_image, "status", "pending")
        pk = _extract_str(new_image, "PK", "USER#unknown")

        message = {
            "event": "NewTaskCreated",
            "owner": pk,
            "taskId": task_id,
            "title": title,
            "status": status,
        }
        _get_sns().publish(
            TopicArn=topic_arn,
            Subject=f"New AWS Lab Task: {title[:50]}",
            Message=json.dumps(message, indent=2, ensure_ascii=False),
        )
        published += 1
        logger.info(json.dumps({"event": "sns_published", "task_id": task_id}))

    return {"published": published}
