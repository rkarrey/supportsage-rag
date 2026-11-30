# Demo video script (5 minutes or less)

The brief asks you to: walk through the application, explain what you built, describe how you used AI coding tools, and show the final result live. Aim for about 4:30 so you stay under 5:00. Rehearse once. The numbers below come from the evaluation report; do not quote anything you have not checked.

## Before recording
- Start the UI once so the models are loaded: `uv run streamlit run app/streamlit_app.py`. The first question after a restart is slow.
- Open these in tabs: the app, `docs/evaluation-report.md`, `docs/decision-log.md`, and the project folder.
- Close anything showing your `.env` or API key. Never show the key on screen.
- Use a screen recorder (Windows: Win+G, Game Bar). Turn off notifications.

## Outline

| Time | What to show | What to say |
|---|---|---|
| 0:00-0:30 | Title slide or README | What it is: a support bot for a fictional product, CloudDesk, with hybrid search, reranking and escalation to a human. Project 4 of Week 2. Built with LangChain and LangGraph. |
| 0:30-1:15 | Architecture diagram from the README | The flow: hybrid retrieval, rerank, confidence gate, answer or escalate. 40 synthetic documents; 78 chunks. Models on Nebius. |
| 1:15-2:45 | **Live demo in the UI** (see questions below) | Show an answer with citations, an exact error code, a multi-document answer, and an escalation. Open "Retrieved sources" once. |
| 2:45-3:30 | Switch the retrieval mode in the sidebar | Show dense vs. hybrid on the error-code question to make the iteration idea concrete. |
| 3:30-4:15 | Evaluation report: the iteration table and the final table | The baseline-then-improve process. Say the honest numbers: 13 of 16 answerable queries answered correctly, 3 of 4 escalations correct, 1 hallucination, latency target not reliably met. |
| 4:15-4:50 | Decision log, and how you used Claude Code | Claude Code wrote the code and first drafts; you decided and reviewed, approved the queries, froze the threshold before the held-out run. One failure worth naming: the bot answered "no" about on-premises hosting with no source. |
| 4:50-5:00 | Close | What you would do next, in one sentence. |

## Questions to ask live (all tested in the UI)
1. "How long is the password reset link valid?" (a simple cited answer)
2. "What does error BIL-3021 mean?" (an exact code, where keyword search helps)
3. "Can guests edit tasks, and how many guests can a Team workspace have?" (two documents)
4. "Can I import my projects from Jira?" (escalates; shows the banner and the reason)
5. "It's not working" (vague, so it should escalate; try it before recording to be sure how it behaves for you)

Avoid asking "Do you offer an on-premises version?" live unless you want to show the known weakness on purpose.

## Things not to claim
- Do not say the latency target was met; the report says it was not reliably met.
- Do not say reranking is proven to improve answers; the evidence is one run on a small set and the same pipeline varied between runs.
- Do not say the judge is fully verified until you have hand-checked it.
