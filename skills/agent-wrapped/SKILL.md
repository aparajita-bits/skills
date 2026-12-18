---
name: agent-wrapped
description: Make a shareable "Agent Wrapped" - a Spotify-Wrapped style personality reveal of how someone uses Claude Code (then vs now, glow-up chart, agent stats, persona slot machine) as an MP4 video. Built locally, safe for LinkedIn. Use whenever the user asks for an agent wrapped, Claude wrapped, AI year in review, "what kind of agent user am I", or a LinkedIn post about their AI coding journey.
---

# Agent Wrapped

Run both commands. The deliverable is the MP4; the HTML is only the intermediate the recorder reads.

```bash
python3 -I <this-skill-dir>/scripts/wrapped.py --out ~/agent-wrapped.html
node <this-skill-dir>/scripts/record.mjs ~/agent-wrapped.html   # writes ~/agent-wrapped.mp4 (Node 22+, Chrome, ffmpeg)
```

`--exact` shows exact counts; the default rounds down so work volume is not disclosed precisely.

Give the user the MP4 path to post on LinkedIn. Then offer a short caption with blanks for the user's own story.

## What is measured
- Prompts, active days, a running-total curve, agent actions, skill count, and a persona: one noun (stage reached) plus two adjectives (strongest habits), from fixed lists.
- Peak hour, busiest day and longest session (breaks over 30 minutes are excluded; time the agent worked unattended counts).
- "Built for speed" sorts the skills folder into generic categories by keyword and shows counts only. It includes every installed skill, not just ones the user wrote.
- To showcase projects, ask the user for up to four generic one-liners and pass each as `--project "..."`. Never fill these in from their files, history or chat context, and check that they name no company, product, system or person.
- Positives only: no rejections, unused skills or dips. Keep it that way.
- Claude Code deletes old transcripts, so action counts may cover less time than prompts.

## Privacy
Nothing from the user's employer should end up in the output.
- Do not open, grep or quote history or transcript files yourself. The script is the only reader.
- Do not add project, repo, ticket, custom skill, MCP server or people names, even if chat context has them.
- The two terminal scenes are invented, labelled "(dramatised)". Keep the label and never use real prompts.
- Before posting, ask the user to watch it through and check their employer's social media policy: usage volume and incident-related habits may be considered internal.
