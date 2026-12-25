"""Project 03: Serverless CRUD Lambda handler for Tasks API.

Expects API Gateway HTTP API (v2) payload format with Cognito JWT claims.
Stores items in DynamoDB using:
  PK = USER#<cognito_sub>
  SK = TASK#<task_id>
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from typing import Any

import boto3
from boto3.dynamodb.conditions import Key

logger = logging.getLogger()
logger.setLevel(logging.INFO)

VALID_STATUSES = {"pending", "in_progress", "done"}

_dynamodb = None
_table = None


def _get_table():
    global _dynamodb, _table
    if _table is None:
        _dynamodb = boto3.resource("dynamodb")
        _table = _dynamodb.Table(os.environ["TABLE_NAME"])
    return _table


def _json_default(obj: Any):
    if isinstance(obj, Decimal):
        return int(obj) if obj % 1 == 0 else float(obj)
    raise TypeError(f"Object of type {type(obj).__name__} is not JSON serializable")


def _response(status_code: int, body: dict[str, Any] | list[Any]) -> dict[str, Any]:
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": "*",
        },
        "body": json.dumps(body, default=_json_default),
    }


def _extract_user_id(event: dict[str, Any]) -> str | None:
    claims = (
        event.get("requestContext", {})
        .get("authorizer", {})
        .get("jwt", {})
        .get("claims", {})
    )
    return claims.get("sub")


def _parse_body(event: dict[str, Any]) -> dict[str, Any] | None:
    raw = event.get("body")
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        return None


def _serialize_task(item: dict[str, Any]) -> dict[str, Any]:
    return {
        "taskId": item["task_id"],
        "title": item["title"],
        "description": item.get("description", ""),
        "status": item["status"],
        "createdAt": item["created_at"],
        "updatedAt": item["updated_at"],
    }


def create_task(user_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    title = str(payload.get("title", "")).strip()
    if not title or len(title) > 200:
        return _response(400, {"error": "Field 'title' is required (1..200 chars)."})

    status = str(payload.get("status", "pending")).strip()
    if status not in VALID_STATUSES:
        return _response(400, {"error": f"Invalid status. Use one of: {sorted(VALID_STATUSES)}"})

    now = datetime.now(timezone.utc).isoformat()
    task_id = str(uuid.uuid4())
    item = {
        "PK": f"USER#{user_id}",
        "SK": f"TASK#{task_id}",
        "task_id": task_id,
        "title": title,
        "description": str(payload.get("description", "")).strip(),
        "status": status,
        "created_at": now,
        "updated_at": now,
    }
    _get_table().put_item(Item=item)
    logger.info(json.dumps({"event": "task_created", "user_id": user_id, "task_id": task_id}))
    return _response(201, _serialize_task(item))


def list_tasks(user_id: str, query_params: dict[str, str] | None) -> dict[str, Any]:
    table = _get_table()
    status_filter = (query_params or {}).get("status")
    pk = f"USER#{user_id}"

    if status_filter:
        if status_filter not in VALID_STATUSES:
            return _response(400, {"error": f"Invalid status filter. Use one of: {sorted(VALID_STATUSES)}"})
        result = table.query(
            IndexName="StatusIndex",
            KeyConditionExpression=Key("PK").eq(pk) & Key("status").eq(status_filter),
        )
    else:
        result = table.query(
            KeyConditionExpression=Key("PK").eq(pk) & Key("SK").begins_with("TASK#"),
        )

    tasks = [_serialize_task(item) for item in result.get("Items", [])]
    return _response(200, {"items": tasks, "count": len(tasks)})


def get_task(user_id: str, task_id: str) -> dict[str, Any]:
    result = _get_table().get_item(Key={"PK": f"USER#{user_id}", "SK": f"TASK#{task_id}"})
    item = result.get("Item")
    if not item:
        return _response(404, {"error": "Task not found."})
    return _response(200, _serialize_task(item))


def update_task(user_id: str, task_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    updates: list[str] = []
    values: dict[str, Any] = {":updated_at": datetime.now(timezone.utc).isoformat()}
    names: dict[str, str] = {}

    if "title" in payload:
        title = str(payload["title"]).strip()
        if not title or len(title) > 200:
            return _response(400, {"error": "Field 'title' must be 1..200 chars."})
        updates.append("title = :title")
        values[":title"] = title

    if "description" in payload:
        updates.append("description = :description")
        values[":description"] = str(payload["description"]).strip()

    if "status" in payload:
        status = str(payload["status"]).strip()
        if status not in VALID_STATUSES:
            return _response(400, {"error": f"Invalid status. Use one of: {sorted(VALID_STATUSES)}"})
        updates.append("#s = :status")
        names["#s"] = "status"
        values[":status"] = status

    if not updates:
        return _response(400, {"error": "Provide at least one field to update: title, description, status."})

    updates.append("updated_at = :updated_at")
    kwargs: dict[str, Any] = {
        "Key": {"PK": f"USER#{user_id}", "SK": f"TASK#{task_id}"},
        "UpdateExpression": "SET " + ", ".join(updates),
        "ExpressionAttributeValues": values,
        "ConditionExpression": "attribute_exists(PK) AND attribute_exists(SK)",
        "ReturnValues": "ALL_NEW",
    }
    if names:
        kwargs["ExpressionAttributeNames"] = names

    try:
        result = _get_table().update_item(**kwargs)
    except Exception as exc:
        if exc.__class__.__name__ == "ConditionalCheckFailedException":
            return _response(404, {"error": "Task not found."})
        raise

    return _response(200, _serialize_task(result["Attributes"]))


def delete_task(user_id: str, task_id: str) -> dict[str, Any]:
    try:
        _get_table().delete_item(
            Key={"PK": f"USER#{user_id}", "SK": f"TASK#{task_id}"},
            ConditionExpression="attribute_exists(PK) AND attribute_exists(SK)",
        )
    except Exception as exc:
        if exc.__class__.__name__ == "ConditionalCheckFailedException":
            return _response(404, {"error": "Task not found."})
        raise

    return _response(200, {"deleted": True, "taskId": task_id})


def lambda_handler(event: dict[str, Any], _context: Any) -> dict[str, Any]:
    user_id = _extract_user_id(event)
    if not user_id:
        return _response(401, {"error": "Unauthorized: missing JWT sub claim."})

    http = event.get("requestContext", {}).get("http", {})
    method = http.get("method", "").upper()
    path_params = event.get("pathParameters") or {}
    task_id = path_params.get("taskId")

    try:
        if method == "POST" and not task_id:
            payload = _parse_body(event)
            if payload is None:
                return _response(400, {"error": "Invalid JSON body."})
            return create_task(user_id, payload)

        if method == "GET" and not task_id:
            return list_tasks(user_id, event.get("queryStringParameters"))

        if method == "GET" and task_id:
            return get_task(user_id, task_id)

        if method == "PUT" and task_id:
            payload = _parse_body(event)
            if payload is None:
                return _response(400, {"error": "Invalid JSON body."})
            return update_task(user_id, task_id, payload)

        if method == "DELETE" and task_id:
            return delete_task(user_id, task_id)

        return _response(405, {"error": f"Unsupported route: {method}"})
    except Exception:
        logger.exception("Unhandled error in TasksFunction")
        return _response(500, {"error": "Internal server error."})
