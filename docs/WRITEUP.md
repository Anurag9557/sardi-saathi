# Sardi Saathi (सर्दी साथी): a quiet winter companion for elderly people who live alone

**Demo video:** https://youtu.be/a1q8KdIQ2hs
**Code:** https://github.com/Anurag9557/sardi-saathi

## Who it's for
Kamla ji is 74 and lives alone in Varanasi; her son works in Bengaluru. On cold nights she lights an angithi
(coal brazier) and shuts the windows. Every north Indian winter, people die this way: carbon monoxide builds up
in a closed room overnight. Delhi alone lost 15 people to angithi smoke in January 2024. Her son can't call
every night, and a daily "are you okay?" call soon becomes something both of them ignore.

## What it does
- **6 PM:** an AI agent checks tonight's forecast and writes her a short, warm message in Hindi: how cold it
  will get, and one or two things to do, such as never sleeping with the angithi in a closed room.
  She can tap **सुनिए** to hear it read aloud in a Hindi voice.
- **9:30 PM, dangerous nights only:** a bedtime reminder to put the angithi out and take it outside.
- **Morning:** one big button, **मैं ठीक हूँ** (I'm fine).
- **No check-in:** a gentle reminder to her first. Only if she still doesn't answer does her son get an email.
  If she checks in late, he gets an all-clear straight away.

### The hard part: knowing when to stay quiet
A companion that alarms the family every morning gets switched off by the first weekend. So Sardi Saathi
scales its patience to the night: after a severe cold wave (≤2°C) it reminds her at her usual wake-up time and
emails her son 30 minutes later; after a mild night it waits an hour to remind her and three hours to email.
The thresholds are the India Meteorological Department's cold-wave criteria for the plains.

### Safety by design
- The danger level is decided by fixed IMD rules, never by the AI. The agent only writes the words, and its
  instructions forbid it to change the level or invent numbers.
- If Bedrock fails or the agent doesn't produce a message, a fixed Hindi warning goes out anyway.
- Reminders and family emails use fixed wording.

## Where it runs
The demo runs the real Strands agent against **Amazon Bedrock (Nova Lite)** inside an AWS Builder Center
sandbox, with the web app served from that environment. The full serverless deployment is defined in one
AWS SAM template (`template.yaml`) and a one-command script (`scripts/cloudshell_deploy.sh`) that builds it,
deploys Lambda, API Gateway, DynamoDB, EventBridge Scheduler and SNS, and publishes the web app on Amplify.
My own AWS account was still in new-account verification on submission day, and the sandbox only allows
Bedrock and read access, so the SAM stack is deployment-ready but was not live for judging.

## How it's built on AWS
- **Strands Agents** (AWS open source) runs the evening agent, with four tools: tonight's forecast
  (Open-Meteo), the IMD risk assessment, recent check-ins, and save.
- **Amazon Bedrock** (Amazon Nova Lite) is the model behind the agent.
- **AWS Lambda**: three functions: the API, the 6 PM brief, and a watchdog that runs every 15 minutes.
- **Amazon API Gateway** (HTTP API) serves the web app.
- **Amazon DynamoDB** stores profiles and every night's events in one table.
- **Amazon EventBridge Scheduler** runs the jobs on India time (Asia/Kolkata).
- **Amazon SNS** emails the family. **Amazon Polly** reads the Hindi message aloud.
- **AWS SAM** (open source) deploys the whole backend from one template. **AWS Amplify** hosts the web app.

## Design
Two screens on one page. Amma's screen is Hindi first, with large type, one message and one big yellow button.
The family view leads with one plain sentence ("Kamla checked in at 7:42 AM") and a strip showing the
night from 6 PM to noon: what has happened and what will happen if she doesn't check in.
A dashed demo bar with a simulated clock lets the whole night play out in two minutes.

## What I learned
Keeping the AI out of the safety decision made everything simpler: fixed IMD rules decide how dangerous the night is, and the Strands agent only turns that decision into a warm Hindi message, so a model failure can never silence a warning. Strands kept the agent small, just a system prompt and four Python tools. Bedrock model IDs depend on the Region: in Mumbai I needed the inference profile apac.amazon.nova-lite-v1:0, in the US us.amazon.nova-lite-v1:0. EventBridge Scheduler's time-zone setting runs the 6 PM brief and the 15-minute watchdog on India time with no UTC conversion. And the lesson of submission day: a brand-new AWS account can stay in verification for hours, so I ran the real agent in a Builder Center sandbox and kept the SAM stack ready to deploy with one command.

## What's next
Login with Amazon Cognito; WhatsApp or SMS alerts and a missed-call check-in for feature phones; a neighbour as a
second contact; and a low-cost carbon monoxide sensor so the bedtime reminder becomes a real alarm.
