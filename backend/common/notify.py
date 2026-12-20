"""Outbound channels: SNS email to the family, Amazon Polly for a Hindi voice."""

import base64
import logging
import os

import boto3

log = logging.getLogger(__name__)


def email_family(subject: str, body: str) -> bool:
    topic = os.environ.get("ALERT_TOPIC_ARN")
    if not topic:
        log.warning("No ALERT_TOPIC_ARN set; would have sent: %s", subject)
        return False
    boto3.client("sns").publish(TopicArn=topic, Subject=subject[:99], Message=body)
    return True


def speak_hindi(text: str) -> str:
    """Returns base64 MP3. Tries the neural Indian voice first, then the standard one."""
    polly = boto3.client("polly")
    attempts = [
        {"VoiceId": "Kajal", "Engine": "neural", "LanguageCode": "hi-IN"},
        {"VoiceId": "Aditi", "Engine": "standard", "LanguageCode": "hi-IN"},
    ]
    last_err = None
    for opts in attempts:
        try:
            res = polly.synthesize_speech(Text=text[:2900], OutputFormat="mp3", **opts)
            return base64.b64encode(res["AudioStream"].read()).decode()
        except Exception as err:  # voice or engine not offered in this Region
            last_err = err
    raise last_err
