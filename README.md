# Sardi Saathi (सर्दी साथी)

**A quiet winter companion for elderly people who live alone in north India.**
It says almost nothing on mild nights, and steps in when the cold turns dangerous.

Built for **Winter Hacks** (WeMakeDevs × AWS Builder Center, Bharat Builds Tour, Dec 2026).

---

## Who it's for

Kamla ji is 74 and lives alone in Varanasi. Her son Rahul works in Bengaluru.
On cold nights she lights an angithi (coal brazier) and closes the door and windows to keep the warmth in.

Every winter, families in north India lose people this way: a brazier burning in a closed room fills it with
carbon monoxide overnight, and nobody notices until morning. Delhi alone recorded 15 deaths from angithi
smoke in January 2024. Rahul can't call his mother every night, and a daily "are you okay?" call soon turns
into a chore both of them ignore.

## What it does

| When | Kamla sees | Rahul sees |
|---|---|---|
| **6 PM** | A short, warm message in Hindi about tonight, written by an AI agent: how cold it will get and the one or two things to do, such as *"don't sleep with the angithi in a closed room."* She can tap **सुनिए** to hear it read aloud. | The forecast, the danger level and why, and exactly what she was told. |
| **9:30 PM** (dangerous nights only, if she heats with fuel) | "सोने से पहले": put the angithi out, take it outside, open a window a little. | |
| **Morning** | One big yellow button: **मैं ठीक हूँ** (I'm fine). | "Kamla checked in at 7:42 AM." |
| **No check-in** | A gentle reminder: "क्या आप ठीक हैं?" | Only if she still doesn't answer: an email asking him to call her now. |
| **She checks in late** | | An all-clear email straight away. |

**The hard part is knowing when to stay quiet.** The colder the night, the sooner it steps in:

| Last night | Reminder to her | Email to family |
|---|---|---|
| Severe cold wave (≤2°C) | at her usual wake-up time | 30 min later |
| Cold wave (≤4°C) | at wake-up | 45 min later |
| Cold night (≤10°C) | wake-up + 30 min | wake-up + 90 min |
| Mild night | wake-up + 1 h | wake-up + 3 h |

Thresholds follow the India Meteorological Department (IMD) cold-wave criteria for the plains.

### Safety design
- **The danger level never comes from the AI.** Fixed IMD rules decide it (`backend/common/risk.py`).
  The agent only turns the decision into words, and its instructions forbid changing the level or inventing numbers.
- **If the model fails, the warning still goes out.** If Bedrock is down or the agent doesn't save a message,
  a fixed Hindi message is sent instead (`backend/common/messages.py`).
- **Reminders and alerts use fixed wording.** They never depend on the model.

---

## Architecture

```mermaid
flowchart LR
  subgraph Phone["Kamla's phone (Amplify)"]
    A[मैं ठीक हूँ button<br/>Tonight's message<br/>सुनिए]
  end
  subgraph Family["Family view (Amplify)"]
    F[Status, night strip,<br/>what we told her, log]
  end
  A & F -->|HTTPS| G[API Gateway<br/>HTTP API]
  G --> L1[Lambda: api]
  L1 -->|read aloud| P[Amazon Polly<br/>Hindi voice]
  S1[EventBridge Scheduler<br/>6 PM IST daily] --> L2[Lambda: evening brief]
  L2 --> AG[Strands Agent]
  AG -->|tools| OM[Open-Meteo forecast]
  AG -->|tools| R[IMD risk rules]
  AG -->|model| BR[Amazon Bedrock<br/>Nova Lite]
  S2[EventBridge Scheduler<br/>every 15 min] --> L3[Lambda: watchdog]
  L3 -->|family email| SNS[Amazon SNS]
  L1 & L2 & L3 <--> DB[(DynamoDB)]
```

### Where AWS fits (both kinds of tools the brief lists)

| From the brief's list | How Sardi Saathi uses it |
|---|---|
| **Strands Agents** (open source) | The evening agent. Tools: `get_tonight_forecast`, `assess_cold_risk`, `get_recent_checkins`, `save_brief` |
| **SAM CLI** (open source) | The whole backend is one `template.yaml`, deployed with `sam deploy` |
| **Lambda** | Three functions: API, evening brief, watchdog |
| **API Gateway** | HTTP API with CORS for the web app |
| **DynamoDB** | Profiles and every night's events, in one table |
| **Amplify** | Hosts the web app with a public link |
| Also used: **Bedrock**, **EventBridge Scheduler**, **SNS**, **Polly** | Model, IST schedules, family emails, Hindi voice |

Everything fits in the AWS Free Tier and the $200 new-account credits.

---

## Run it on your laptop (no AWS account needed)

```bash
cd sardi-saathi
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r backend/requirements.txt moto pytest
python -m pytest -q tests                              # 14 tests
python scripts/local_server.py                         # open http://localhost:8000
```
DynamoDB and SNS are simulated in memory. Without AWS credentials the agent is skipped and the fixed
messages are used. With credentials, run `USE_BEDROCK=1 python scripts/local_server.py` to use the real agent.

## Deploy to AWS

**Fastest way:** open AWS CloudShell in ap-south-1, upload the project zip, then:
```bash
unzip sardi-saathi.zip && cd sardi-saathi
bash scripts/cloudshell_deploy.sh you@example.com
```
It deploys the backend, publishes the web app on Amplify, runs a first brief and prints the live link.
The manual steps below do the same thing one at a time.


You need: an AWS account, the AWS CLI, the SAM CLI, and Python 3.12. If your Python version is different,
use `sam build --use-container` with Docker or **Finch** (also on the brief's open-source list).

**1. Credentials and Region**
```bash
aws configure          # Region: ap-south-1 (Mumbai)
```

**2. Check the agent works with Bedrock (2 minutes)**
```bash
python scripts/try_agent.py --temp 3
```
It should end with `Agent OK: agent:apac.amazon.nova-lite-v1:0` and print a Hindi message.
If the model ID is rejected, open **Bedrock → Playgrounds → Chat** in ap-south-1, pick Amazon Nova Lite,
and copy its inference profile ID. If you still get errors, use the US Region, which always works:
`python scripts/try_agent.py --temp 3 --model us.amazon.nova-lite-v1:0 --region us-east-1`
and pass `BedrockRegion=us-east-1 ModelId=us.amazon.nova-lite-v1:0` in step 3.

**3. Build and deploy the backend**
```bash
sam build
sam deploy --guided
#   Stack name: sardi-saathi
#   Region: ap-south-1
#   Parameter FamilyEmail: your email
#   Parameter ModelId / BedrockRegion: keep defaults (or the values from step 2)
#   Parameter DemoMode: true
#   Confirm changes / allow IAM role creation / save config: Y
```
Copy the **ApiUrl** output. **Open your inbox and click "Confirm subscription"** in the AWS email,
or family alerts won't arrive.

**4. Test the API**
```bash
API=https://xxxx.execute-api.ap-south-1.amazonaws.com
curl -X POST $API/demo/reset
curl -X POST $API/demo/brief -H 'content-type: application/json' -d '{"min_temp":3}'
```
The brief's `composed_by` should start with `agent:`.

**5. Deploy the web app on Amplify**
1. Put the ApiUrl into `frontend/config.js` as `API_BASE`.
2. Zip the **contents** of `frontend/` (index.html must be at the top of the zip):
   `cd frontend && zip -r ../frontend.zip . && cd ..`
3. AWS console → **Amplify** → *Create new app* → **Deploy without Git** → name it `sardi-saathi`
   → drag in `frontend.zip` → *Save and deploy*.
4. Your link looks like `https://main.xxxx.amplifyapp.com`.
   Kamla's phone-only screen is the same link with `?view=amma`.

**6. Real schedule**
The 6 PM brief and the 15-minute watchdog run by themselves (Asia/Kolkata time).
The `/demo/*` routes and the dashed "Demo clock" bar let you show a whole night in two minutes.
Set `DemoMode=false` to turn them off.

### Clean up after judging
```bash
sam delete --stack-name sardi-saathi
```
Then delete the Amplify app in the console.

---

## Project layout

```
template.yaml               SAM: DynamoDB, 3 Lambdas, HTTP API, 2 schedules, SNS, IAM
backend/
  common/risk.py            IMD rules and escalation policy (no AI here)
  common/forecast.py        Open-Meteo, tonight = 6 PM to 8 AM IST
  common/brief_agent.py     Strands agent on Bedrock, with fallback
  common/messages.py        Fixed Hindi/English wording
  common/store.py           DynamoDB access
  common/notify.py          SNS email, Polly voice
  handlers/api.py           HTTP routes (+ demo routes)
  handlers/evening.py       6 PM job
  handlers/watchdog.py      Every-15-minute job: bedtime, reminder, alert, all-clear
frontend/                   Static web app (Amma's screen + family view)
scripts/local_server.py     Whole app locally with simulated AWS
scripts/try_agent.py        Test the agent against real Bedrock
tests/                      Risk rules, watchdog timing, full night end to end, agent wiring
docs/                       Build plan, demo video script, submission writeup
```

## Limitations and next steps
- No login yet: anyone with the link can see the page. Next: Amazon Cognito for families.
- Email only, because SMS in India needs DLT registration. Next: WhatsApp or SMS, and a missed-call check-in for feature phones.
- One family email per deployment. Next: a contact list per person, and a neighbour as a second contact.
- A low-cost carbon monoxide sensor could turn the bedtime reminder into a real alarm.
