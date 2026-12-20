"""Try the Strands agent on your laptop against real Amazon Bedrock and the
real Open-Meteo forecast, before deploying anything.

    pip install -r backend/requirements.txt
    aws configure                      # an IAM user with Bedrock access
    python scripts/try_agent.py                    # real forecast for Varanasi tonight
    python scripts/try_agent.py --temp 3           # pretend tonight's low is 3°C
    python scripts/try_agent.py --model us.amazon.nova-lite-v1:0 --region us-east-1
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

parser = argparse.ArgumentParser()
parser.add_argument("--temp", type=float, default=None, help="override tonight's low in °C")
parser.add_argument("--model", default=os.environ.get("MODEL_ID", "apac.amazon.nova-lite-v1:0"))
parser.add_argument("--region", default=os.environ.get("BEDROCK_REGION", "ap-south-1"))
parser.add_argument("--city", default="Varanasi")
parser.add_argument("--heating", default="angithi")
args = parser.parse_args()

os.environ["MODEL_ID"] = args.model
os.environ["BEDROCK_REGION"] = args.region
logging.basicConfig(level=logging.WARNING)

from common import brief_agent, store  # noqa: E402

store.list_events = lambda *a, **k: []  # no DynamoDB needed for this test

elder = {"id": "kamla", "name": "कमला", "name_en": "Kamla", "city": args.city,
         "lat": 25.3176, "lon": 82.9739, "heating": args.heating}
brief = brief_agent.compose(elder, args.temp)

print(json.dumps(brief, ensure_ascii=False, indent=2))
if brief["composed_by"] == "fallback":
    print("\nThe agent did not run (see the error above). Check your AWS credentials, "
          "the Region, and that the model ID works in the Bedrock console playground.", file=sys.stderr)
else:
    print(f"\nAgent OK: {brief['composed_by']}")
