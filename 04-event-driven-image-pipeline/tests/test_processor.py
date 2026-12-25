"""Unit tests for Project 04 Event-Driven Media Processing Worker (runs offline)."""

from __future__ import annotations

import io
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
    if "boto3" in sys.modules:
        return
    boto3_mod = types.ModuleType("boto3")
    boto3_mod.client = MagicMock()
    boto3_mod.resource = MagicMock()
    sys.modules["boto3"] = boto3_mod


_install_boto3_stub()

from worker import processor  # noqa: E402


class ConditionalCheckFailedException(Exception):
    pass


def _sqs_record(msg_id: str, bucket: str, key: str) -> dict:
    return {
        "messageId": msg_id,
        "body": json.dumps(
            {
                "source": "aws.s3",
                "detail-type": "Object Created",
                "detail": {"bucket": {"name": bucket}, "object": {"key": key}},
            }
        ),
    }


class TestMediaProcessor(unittest.TestCase):
    def setUp(self):
        self.mock_s3 = MagicMock()
        self.mock_table = MagicMock()
        processor._s3 = self.mock_s3
        processor._table = self.mock_table

    def test_valid_object_writes_summary_and_job_status(self):
        self.mock_s3.get_object.return_value = {
            "Body": io.BytesIO(b"hello-aws-media"),
            "ContentType": "text/plain",
        }
        event = {"Records": [_sqs_record("m-1", "raw-b", "uploads/photo.txt")]}
        with patch.dict(os.environ, {"PROCESSED_BUCKET": "out-b", "JOBS_TABLE": "jobs-t"}):
            result = processor.lambda_handler(event, None)

        self.assertEqual(result, {"batchItemFailures": []})
        self.mock_s3.put_object.assert_called_once()
        put_kwargs = self.mock_s3.put_object.call_args.kwargs
        self.assertEqual(put_kwargs["Bucket"], "out-b")
        self.assertEqual(put_kwargs["Key"], "metadata/uploads/photo.txt.summary.json")
        self.assertEqual(self.mock_table.put_item.call_count, 2)
        final_item = self.mock_table.put_item.call_args.kwargs["Item"]
        self.assertEqual(final_item["status"], "COMPLETED")

    def test_duplicate_message_is_skipped_idempotently(self):
        self.mock_table.put_item.side_effect = ConditionalCheckFailedException("exists")
        event = {"Records": [_sqs_record("m-dup", "raw-b", "uploads/already.txt")]}
        with patch.dict(os.environ, {"PROCESSED_BUCKET": "out-b", "JOBS_TABLE": "jobs-t"}):
            result = processor.lambda_handler(event, None)

        self.assertEqual(result, {"batchItemFailures": []})
        self.mock_s3.get_object.assert_not_called()
        self.mock_s3.put_object.assert_not_called()

    def test_partial_batch_failure_isolates_corrupt_record(self):
        self.mock_s3.get_object.return_value = {
            "Body": io.BytesIO(b"good-bytes"),
            "ContentType": "application/octet-stream",
        }
        event = {
            "Records": [
                _sqs_record("m-good", "raw-b", "good.bin"),
                _sqs_record("m-bad", "raw-b", "poison.corrupt"),
            ]
        }
        with patch.dict(os.environ, {"PROCESSED_BUCKET": "out-b", "JOBS_TABLE": "jobs-t"}):
            result = processor.lambda_handler(event, None)

        self.assertEqual(result, {"batchItemFailures": [{"itemIdentifier": "m-bad"}]})
        self.mock_s3.put_object.assert_called_once()


if __name__ == "__main__":
    unittest.main()
