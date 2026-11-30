# Submission checklist

Certification deadline: **30 November 2026**. Submit through the form linked in the Week 2 brief.

## Things only you can do
- [ ] Hand-check the judge: fill in `my_faithful` and `my_correct` in `eval/results/judge_review.csv`, then run `uv run python eval/make_judge_review.py --score` and note the agreement in the project document.
- [ ] Read `docs/project-document.md`; change anything that does not sound like you.
- [ ] Create the GitHub repository (an empty repo, no README, so the first push is clean).
- [ ] Tell Claude Code to commit and push, or do it yourself (see below).
- [ ] Create the Google Doc from `docs/project-document.md`: paste it in, add the GitHub link and the video link, fill in the judge numbers (two places marked `[FILL IN]`).
- [ ] Attach or link the evaluation metrics document (`docs/evaluation-report.md`, pasted into a Google Doc or added as a second section).
- [ ] Record the demo video (5 minutes or less) using `docs/demo-script.md`.
- [ ] Submit the form with: Google Doc link, video link, GitHub link.

## Checks already done (2026-11-28)
- [x] `.env`, `.chroma/`, `.cache/` and `.venv/` are git-ignored.
- [x] No file that would be committed contains the real API key (scanned).
- [x] 69 unit tests pass.
- [x] Repository would contain 104 files, about 1.3 MB (mostly `uv.lock`).
- [x] README has setup, run, results and known limitations.

## Committing and pushing (when you are ready)
Nothing has been committed. When you give the go-ahead I can run:

```bash
git add -A
git commit -m "SupportSage RAG: hybrid search support bot with escalation"
git remote add origin https://github.com/<your-user>/supportsage-rag.git
git push -u origin main
```

Check `git status` first: `.env` must not be listed. `docs/notes.md` is a small personal note; delete it first if you do not want it in the repo.
