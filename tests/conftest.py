import os
import sys
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

os.environ.setdefault("AWS_DEFAULT_REGION", "ap-south-1")
os.environ.setdefault("AWS_ACCESS_KEY_ID", "testing")
os.environ.setdefault("AWS_SECRET_ACCESS_KEY", "testing")


@pytest.fixture
def aws(monkeypatch):
    """Fresh DynamoDB table and SNS topic for each test (moto, no real AWS)."""
    with mock_aws():
        ddb = boto3.client("dynamodb", region_name="ap-south-1")
        ddb.create_table(
            TableName="sardi-test",
            BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}, {"AttributeName": "sk", "AttributeType": "S"}],
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}],
        )
        topic = boto3.client("sns", region_name="ap-south-1").create_topic(Name="alerts")["TopicArn"]
        monkeypatch.setenv("TABLE_NAME", "sardi-test")
        monkeypatch.setenv("ALERT_TOPIC_ARN", topic)
        monkeypatch.setenv("AGENT_DISABLED", "1")
        monkeypatch.setenv("DEMO_MODE", "true")
        from common import store

        store._table = None
        yield
        store._table = None
