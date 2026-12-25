"""Unit tests for Project 03 Serverless CRUD API (runs completely offline)."""

from __future__ import annotations

import json
import os
import sys
import types
import unittest
from unittest.mock import MagicMock, patch

SRC_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "src"))
if SRC_DIR not in sys.path:
    sys.path.insert(0, SRC_DIR)


def _install_boto3_stub():
    """Install a lightweight boto3 stub if boto3 is not installed locally."""
    if "boto3" in sys.modules:
        return
    boto3_mod = types.ModuleType("boto3")
    boto3_mod.resource = MagicMock()
    boto3_mod.client = MagicMock()

    dynamodb_mod = types.ModuleType("boto3.dynamodb")
    conditions_mod = types.ModuleType("boto3.dynamodb.conditions")

    class _FakeCondition:
        def __init__(self, expr):
            self.expr = expr

        def __and__(self, other):
            return _FakeCondition(("and", self.expr, other.expr))

    class _FakeKey:
        def __init__(self, name):
            self.name = name

        def eq(self, value):
            return _FakeCondition(("eq", self.name, value))

        def begins_with(self, value):
            return _FakeCondition(("begins_with", self.name, value))

    conditions_mod.Key = _FakeKey
    boto3_mod.dynamodb = dynamodb_mod
    dynamodb_mod.conditions = conditions_mod

    sys.modules["boto3"] = boto3_mod
    sys.modules["boto3.dynamodb"] = dynamodb_mod
    sys.modules["boto3.dynamodb.conditions"] = conditions_mod


_install_boto3_stub()

from handlers import stream_notifier, tasks  # noqa: E402


class ConditionalCheckFailedException(Exception):
    pass


def _event(method: str, body=None, task_id: str | None = None, user_id: str = "user-123", query=None):
    ev = {
        "requestContext": {
            "http": {"method": method},
            "authorizer": {"jwt": {"claims": {"sub": user_id}}},
        },
        "queryStringParameters": query,
    }
    if task_id:
        ev["pathParameters"] = {"taskId": task_id}
    if body is not None:
        ev["body"] = json.dumps(body)
    return ev


class TestTasksHandler(unittest.TestCase):
    def setUp(self):
        self.mock_table = MagicMock()
        tasks._table = self.mock_table

    def test_create_task_success(self):
        resp = tasks.lambda_handler(
            _event("POST", {"title": "Study VPC", "description": "Read docs"}), None
        )
        self.assertEqual(resp["statusCode"], 201)
        data = json.loads(resp["body"])
        self.assertEqual(data["title"], "Study VPC")
        self.assertEqual(data["status"], "pending")
        self.mock_table.put_item.assert_called_once()
        item = self.mock_table.put_item.call_args.kwargs["Item"]
        self.assertEqual(item["PK"], "USER#user-123")
        self.assertTrue(item["SK"].startswith("TASK#"))

    def test_create_task_validation_error(self):
        resp = tasks.lambda_handler(_event("POST", {"title": "  "}), None)
        self.assertEqual(resp["statusCode"], 400)
        self.mock_table.put_item.assert_not_called()

    def test_list_tasks(self):
        self.mock_table.query.return_value = {
            "Items": [
                {
                    "task_id": "t1",
                    "title": "Lab 1",
                    "description": "",
                    "status": "done",
                    "created_at": "2026-01-01T00:00:00+00:00",
                    "updated_at": "2026-01-01T00:00:00+00:00",
                }
            ]
        }
        resp = tasks.lambda_handler(_event("GET"), None)
        self.assertEqual(resp["statusCode"], 200)
        body = json.loads(resp["body"])
        self.assertEqual(body["count"], 1)
        self.assertEqual(body["items"][0]["taskId"], "t1")

    def test_get_task_not_found(self):
        self.mock_table.get_item.return_value = {}
        resp = tasks.lambda_handler(_event("GET", task_id="missing"), None)
        self.assertEqual(resp["statusCode"], 404)

    def test_update_task_success(self):
        self.mock_table.update_item.return_value = {
            "Attributes": {
                "task_id": "t1",
                "title": "Updated",
                "description": "",
                "status": "done",
                "created_at": "2026-01-01T00:00:00+00:00",
                "updated_at": "2026-01-02T00:00:00+00:00",
            }
        }
        resp = tasks.lambda_handler(_event("PUT", {"title": "Updated", "status": "done"}, task_id="t1"), None)
        self.assertEqual(resp["statusCode"], 200)
        self.assertEqual(json.loads(resp["body"])["status"], "done")

    def test_delete_task_not_found(self):
        self.mock_table.delete_item.side_effect = ConditionalCheckFailedException("missing")
        resp = tasks.lambda_handler(_event("DELETE", task_id="missing"), None)
        self.assertEqual(resp["statusCode"], 404)

    def test_missing_jwt_returns_401(self):
        ev = {"requestContext": {"http": {"method": "GET"}}}
        resp = tasks.lambda_handler(ev, None)
        self.assertEqual(resp["statusCode"], 401)


class TestStreamNotifier(unittest.TestCase):
    def test_publishes_only_insert_events(self):
        mock_sns = MagicMock()
        stream_notifier._sns = mock_sns
        event = {
            "Records": [
                {
                    "eventName": "INSERT",
                    "dynamodb": {
                        "NewImage": {
                            "PK": {"S": "USER#abc"},
                            "task_id": {"S": "t-99"},
                            "title": {"S": "Deploy SAM"},
                            "status": {"S": "pending"},
                        }
                    },
                },
                {"eventName": "MODIFY", "dynamodb": {}},
            ]
        }
        with patch.dict(os.environ, {"TOPIC_ARN": "arn:aws:sns:eu-central-1:111122223333:topic"}):
            result = stream_notifier.lambda_handler(event, None)

        self.assertEqual(result, {"published": 1})
        mock_sns.publish.assert_called_once()


if __name__ == "__main__":
    unittest.main()
