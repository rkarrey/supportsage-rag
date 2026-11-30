# Data Dictionary: CloudDesk Support Corpus

A fictional corpus written for this project. **CloudDesk** is an invented project-management SaaS; its company, plans, prices, error codes and policies do not exist. The corpus is deliberately different from the instructor's ShopEasy dataset (different company, domain, documents and wording). Generated with Claude Code assistance and reviewed by me.

Location: `data/raw/`. Format: Markdown with a YAML front-matter block. Language: English.

## Counts
| Type | Folder | Count | Typical length |
|---|---|---|---|
| FAQ | `faqs/` | 12 | 58-90 words (avg 77) |
| Product manual | `manuals/` | 8 | 175-245 words (avg 211) |
| Resolved ticket | `tickets/` | 20 | 53-101 words (avg 84) |
| **Total** | | **40** | |

## Front-matter fields
| Field | Meaning |
|---|---|
| `source_id` | Stable ID used in citations (FAQ-001, MAN-004, TCK-1010) |
| `title` | Document title |
| `doc_type` | `faq`, `manual` or `ticket` |
| `product_area` | `accounts_billing`, `integrations`, `notifications`, `permissions`, `exports_data`, `security`, `performance`, `general` |
| `status` | Tickets only: `resolved` |
| `updated_at` | Last update date (used for freshness and conflict handling) |
| `owner` | Team that owns the source (`support-ops` or `product-docs`) |

## Noise deliberately included (for the cleaning step)
- Ticket footers: signature block and confidentiality boilerplate on every ticket.
- Markup and entities: `<br>` tags and `&gt;` in some tickets.
- These must be removed before chunking (design.md, ingestion and cleaning).

## Facts the corpus contains (ground truth for writing evaluation labels)
Key facts and where they live. These are the source of truth for gold labels in stage 7.

| Topic | Fact | Source documents |
|---|---|---|
| Password reset | Link valid 30 minutes; SSO users reset at the identity provider | FAQ-001, MAN-007, TCK-1013 |
| Plan change | Upgrade immediate and prorated; downgrade at end of billing cycle | FAQ-002, MAN-003, TCK-1002 |
| Refunds | Annual: 14 days from purchase or renewal; monthly: none; 5-10 business days | FAQ-003, MAN-003, TCK-1003 |
| Card error | BIL-3021 = declined by issuer; auto-retry after 3 days | FAQ-004, MAN-003, TCK-1001 |
| Slack | Team and above; INT-4401 when the authorising person is deactivated | FAQ-005, MAN-004, TCK-1004 |
| Calendar | Team one-way; Business and Enterprise two-way; about 15-minute sync | FAQ-006, MAN-004, TCK-1005 |
| Digest | 8:00 a.m. in profile timezone | FAQ-007, MAN-005, TCK-1006 |
| Push | App 3.8+, iOS 16+, Android 10+; battery settings | FAQ-008, MAN-005, TCK-1007 |
| Guests | View and comment only | FAQ-009, MAN-002, TCK-1008 |
| Guest limits | Free 2, Team 10, Business 50, Enterprise unlimited | FAQ-010, MAN-003, TCK-1009 |
| Export limit | 50,000 rows since v4.2 (June 2026); EXP-5003 when exceeded | FAQ-011, MAN-006, TCK-1010 |
| Trash | 30 days (Enterprise 90) | FAQ-012, MAN-006, TCK-1012 |
| API rate limit | Business 100 req/min, Enterprise 1,000; INT-4429 | MAN-004, MAN-008, TCK-1016 |
| Webhooks | Auto-disabled after 10 consecutive failures | MAN-004, TCK-1018 |
| 2FA | 10 recovery codes; support reset about 1 business day | MAN-007, TCK-1020 |
| SSO | Enterprise only; ACS URL mismatch or clock skew over 5 minutes | MAN-007, TCK-1014 |
| Task limits | 5,000 per project; slow above about 1,500 | MAN-008, TCK-1015 |
| Billing access | Only the Owner sees billing | MAN-002, TCK-1017 |
| Tax/VAT | Applies to future invoices only; support can reissue | MAN-003, TCK-1019 |

## Seeded conditions for the evaluation
These are built into the corpus so the 20 evaluation queries (stage 7) can exercise different retrieval behaviours. The actual queries and gold labels are written separately, before any system run.

| Condition | How the corpus supports it |
|---|---|
| **Exact identifier** | Error codes (BIL-3021, INT-4401, INT-4429, EXP-5003, EXP-5009) and ticket IDs appear in specific documents |
| **Vocabulary mismatch** | Docs say "guest", "downgrade", "Trash", "battery optimisation"; users will say "client", "go to a cheaper plan", "recycle bin", "phone saving power" |
| **Multi-document** | Answers combine facts across documents, e.g. guest rights (FAQ-009) with guest limits (FAQ-010); downgrade timing (FAQ-002) with Slack availability (FAQ-005) |
| **Conflicting / outdated source** | TCK-1011 (2025-11-14) says the export limit is 10,000 rows. The current limit is 50,000 rows (FAQ-011, MAN-006, TCK-1010). The newer sources should win |
| **Unanswerable (not in corpus)** | Topics never mentioned, e.g. a support phone number, Jira import, on-premises hosting, a Windows Phone app, Enterprise price. Enterprise pricing is only "custom"; Support channels listed are email (all plans) and live chat (Business and Enterprise) only |
| **Ambiguous** | Short, underspecified questions (for example, "it is not working", "how many users?") that need clarification |

## A labelling problem found during stage 6 (2026-11-13)
I listed "a support phone number" as unanswerable. In a smoke test the bot answered "CloudDesk does not provide a phone number" and cited the passages that list the support channels (email on all plans, live chat on Business and Enterprise). That is a reasonable inference from a list that names only those two channels, but no document says phone support does not exist, so the label is genuinely ambiguous. I am not editing the corpus to make the system look better. Before the evaluation queries are written, I will decide between (a) treating this question as answerable-by-inference, or (b) replacing it with a clearer unanswerable topic (such as a Jira import, which the corpus never mentions). Whichever I choose will be recorded in the decision log.

## Known limitations
- Synthetic data is cleaner and more consistent than real tickets, so results will look easier than real-world performance. The seeded conditions above are meant to reduce that.
- Written by an AI assistant from a design I specified, so wording may be more uniform than real support content.
