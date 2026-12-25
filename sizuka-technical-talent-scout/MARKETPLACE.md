# Agensi listing draft

## Sizuka Technical Talent Scout

- **Price** $9 USD, one-time purchase
- **Category** HR & Recruiting
- **Audience** Technical recruiters, engineering founders, and small hiring teams
- **Tags** technical recruiting, candidate sourcing, GitHub, Hacker News, shortlist, outreach drafts

Turn a technical job description into a shortlist you can verify. Sizuka finds relevant public work on GitHub and Hacker News or reviews candidates you provide, shows the evidence behind each match, and drafts outreach for your review.

- Turn a job description into clear sourcing and ranking criteria.
- Review skill matches, source links, and criteria where evidence is still missing.
- Draft an individual outreach note from the candidate’s actual work.
- Review replies and track expressed interest separately from role fit.
- Export a shortlist to CSV and JSON in a compatible file-enabled host.

**Example request**

“Shortlist platform engineers for Lantern Example Labs. The role needs Python, PostgreSQL, and queue-recovery experience. Use my candidate list, explain the evidence for each match, and draft outreach for the strongest leads.”

**Example result**

Avery Example leads with source-backed Python, PostgreSQL, queue recovery and load-testing evidence. Their confirmed interest is visible alongside fit. Robin Example has evidence for Python and load testing and needs follow-up verification. Quinn Example’s opt-out suppresses outreach drafts. All identities and records in the demo are synthetic.

**Requirements and permissions**

A host that can load the skill can review buyer-supplied evidence in chat. Python 3.10+ and access to supplied input files and a new output directory are required for deterministic local scoring and file exports. Direct sourcing optionally uses HTTPS access to GitHub REST and HN Algolia. An optional GitHub token is provided via the host environment and transmitted only to GitHub. Optional Agensi tools require price approval. A supported Gmail connector can read a selected thread and create a requested draft with authorization. The buyer does not need a separate Sizuka server or database.

**Known limitations**

Public profiles cover only visible work and may be outdated. Evidence and score outputs support recruiter review. The workflow is on demand and has no scheduled inbox watcher, ATS sync, contact enrichment, or automatic message delivery. Optional tools can carry usage charges separate from the $9 purchase. Chat-only hosts can provide a manual shortlist and drafts in chat.

**Proposed tool IDs**

- `crawl4ai.github.search.general`
- `crawl4ai.hackernews.search.stories`
- `crawl4ai.hackernews.story.comments`

**Declared access**

Optional terminal, file read and write, network and environment variable access. Local file scope is the user-selected job, candidate and reply inputs and a new output directory. Direct network hosts are `api.github.com` and `hn.algolia.com`. Optional connector access is scoped by the host to the selected thread and authorized draft action.
