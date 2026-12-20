# Demo video script (target 2:45, hard limit 3:00)

Judges only see the video, so it must show **who it's for, what it does, and where AWS fits**.
Record the browser at 1440 px wide so Amma's phone and the family view are both on screen.
Before recording, press **Start over** and set "Tonight's low" to **3°C**. The byline under "What we told her" should say "Written by the Strands agent on Amazon Bedrock". If it says "Fixed safety message", the model wasn't reached: press "Send the 6 PM brief" again.

| Time | On screen | Say (calm, slow) |
|---|---|---|
| **0:00–0:20** | Full page, nothing happening yet | "This is Kamla ji. She's 74 and lives alone in Varanasi. Her son works in Bengaluru. On cold nights she lights an angithi and shuts the windows, and every winter people in north India die this way, from carbon monoxide, in their sleep. Delhi lost fifteen people to angithi smoke in a single January." |
| **0:20–0:30** | Point at the phone, then the family side | "Sardi Saathi is a winter companion that stays quiet on mild nights and steps in only when the cold turns dangerous. Left is Amma's phone, right is her son's view." |
| **0:30–1:05** | Click **Send the 6 PM brief**. Point at the message and the byline "Written by the Strands agent on Amazon Bedrock", then click **सुनिए** | "Every evening at six, an agent built with **Strands Agents** on **Amazon Bedrock** checks tonight's forecast. It's going down to 3°C, a cold wave by IMD's rules. The agent writes Amma a short note in Hindi: don't sleep with the angithi in a closed room. She can tap to hear it read aloud." |
| **1:05–1:20** | Point at the reasons list and the byline | "The danger level comes from fixed IMD rules, never from the AI. The agent only chooses the words. If the model ever fails, a fixed warning goes out anyway." |
| **1:20–1:35** | Click **9:30 PM**. Point at the bedtime card | "At nine-thirty, because the night is dangerous and she heats with coal, she gets one bedtime reminder: put it out, take it outside." |
| **1:35–1:55** | Click **8:30 AM**. Point at the yellow banner and the night strip | "In the morning, all she does is press one button. It's eight-thirty and she hasn't. So first, a gentle reminder to her, not to her son." |
| **1:55–2:15** | Click **9:15 AM**. Status turns red; open "Read the email" | "Forty-five minutes later, still nothing, so now her son gets an email: call her now. On a mild night we'd wait three hours. Knowing when to stay quiet is the whole point." |
| **2:15–2:30** | Click **मैं ठीक हूँ**. Everything turns green | "She presses the button, and the all-clear goes out at once." |
| **2:30–2:45** | Switch to the architecture diagram in the README on GitHub, then flash `template.yaml` | "The agent is built with Strands Agents and runs on Amazon Bedrock. The full deployment is one SAM template: three Lambda functions behind API Gateway, DynamoDB, EventBridge Scheduler for the 6 PM and every-15-minute jobs, and SNS for family alerts." |
| **2:45–2:55** | Back to the green screen | "Sardi Saathi. Quiet on mild nights. There when the cold turns dangerous." |

**Tips**
- Do one full rehearsal first: the agent takes a few seconds on "Send the 6 PM brief". Cut that wait in editing.
- Turn on captions in the YouTube upload, since half the screen is in Hindi.
- Say "AWS" names clearly; the "Built on AWS" criterion is scored from what judges hear and see.
