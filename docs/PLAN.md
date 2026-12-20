# Build plan: Sunday 20 Dec, submit by midnight IST

The code is written and tested locally. What's left is mostly AWS setup, the demo video and the submission.
**Aim to submit by 9 PM**, three hours before the form closes.

| Time (IST) | Do this | Done when |
|---|---|---|
| **Now, before sleeping** (20 min) | Run it locally (`python scripts/local_server.py`) and click through the demo bar. Create the GitHub repo and push. | You've seen the full night play out at localhost:8000 |
| **Before sleeping** (10 min) | AWS account (free, $200 credits). Builder Center profile, student verification, profile picture and bio. | Account works, verification submitted |
| **9:00–10:00** | Install the AWS CLI and SAM CLI (and Python 3.12, or Finch/Docker). `aws configure` with region ap-south-1. Run `python scripts/try_agent.py --temp 3`. | It prints `Agent OK` and a Hindi message |
| **10:00–11:30** | `sam build` then `sam deploy --guided`. **Confirm the SNS email.** Test with the curl commands in the README. | `/demo/brief` returns `composed_by: agent:...` |
| **11:30–12:30** | Put the ApiUrl in `frontend/config.js`, zip, deploy on Amplify. Run the whole demo on the live link. Try the real forecast (leave "Tonight's low" on *Real forecast*). Check that the alert email arrives. | Live link works end to end on your phone too |
| **12:30–14:00** | Buffer for problems. Small polish only: nothing new. Push the final code. | |
| **14:00–17:00** | Record the demo video (`docs/DEMO_SCRIPT.md`): screen recording plus voice. Keep it **under 3:00**. Upload to YouTube as *unlisted*. | Video link works in a private window |
| **17:00–19:00** | Finish the writeup (`docs/WRITEUP.md`): add the live link, video and repo. Optional but good: post it on Builder Center (past winners did). | |
| **19:00–21:00** | **Submit**: repo, writeup, video. Check student verification shows as verified. | Confirmation received |

## If something breaks
- **Bedrock model ID rejected** → use `us-east-1` with `us.amazon.nova-lite-v1:0` (README step 2).
- **`sam build` complains about the Python version** → `sam build --use-container` (needs Docker or Finch running).
- **Agent times out in the demo** → the fixed message is used and the demo still works. The byline says so honestly.
- **No alert email** → you haven't confirmed the SNS subscription, or it went to spam.
- **Amplify shows "Can't reach the server"** → `API_BASE` in config.js is wrong or has a trailing slash.
- **Short on time** → skip Polly and Amplify hosting. Run the frontend from `localhost` in the video; the backend on AWS is what matters.
