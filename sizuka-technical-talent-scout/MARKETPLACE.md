# Agensi v1.0.1 update preview

Local preview for creator review. The existing v1.0.0 listing remains live.

## Sizuka Technical Talent Scout

- **Price** Free
- **Version** 1.0.1
- **Intended category** HR & Recruiting

Turn a technical job description into an evidence-backed shortlist and personalized outreach drafts you can review.

Sizuka helps technical recruiters, engineering founders, and small hiring teams review candidates from GitHub, Hacker News, or profiles they supply. It maps public or supplied evidence to the role, shows gaps in coverage, and keeps role fit separate from interest expressed in replies. Review draft outreach in your agent, then export the shortlist to CSV and JSON on supported hosts.

## What it does

- Extract role criteria from a job description.
- Source GitHub and Hacker News profiles or review supplied candidates.
- Rank candidates with source-backed fit scores and evidence gaps.
- Prepare personalized outreach and follow-up drafts for recruiter review.
- Track interest from replies and export CSV and JSON on supported hosts.

## Who it’s for

**Technical recruiters** — Check the evidence behind each match and review outreach drafts before contacting candidates.

Try “Shortlist platform engineers who have worked with Python and PostgreSQL.”

**Engineering founders and small hiring teams** — Run a sourcing pass without deploying a dedicated application.

Try “Use my candidate list and rank it against this job description.”

## Example

**Request** Shortlist platform engineers for Lantern Example Labs. The role needs Python, PostgreSQL, and queue-recovery experience. Use my supplied candidates, explain the evidence, and draft outreach.

**Result** Synthetic example: Avery Example leads with evidence for Python, PostgreSQL, queue recovery and load testing, plus an interested reply and a follow-up draft. Robin Example has partial fit evidence and an initial draft. Quinn Example's opt-out suppresses outreach drafts.

## Requirements and compatibility

- A compatible agent that loads Agensi skills.
- Python 3.10+ and file access for deterministic scoring and CSV/JSON exports.
- Network access for direct GitHub or Hacker News sourcing.
- Agensi MCP tools for the optional quote-and-approve sourcing route.
- A compatible authorized Gmail connector to read a selected thread or create a requested draft.

The supplied-candidate workflow needs no separate server, database, or paid Agensi tool calls.

Chat-only hosts can produce manual shortlists and drafts. Terminal and file access are required for deterministic local scoring and exports. Gmail and Agensi tool availability varies by host.

Two independent Python scripts support Agensi's temporary-file delivery. The offline script ranks evidence deterministically and writes CSV and JSON. The anonymous public sourcing script takes short skill phrases and returns evidence and coverage. The host agent interprets raw job descriptions and replies before the deterministic scoring step. Direct GitHub and Hacker News sourcing passed credential-free smoke tests. The 36 local tests passed on Python 3.11–3.14. Python 3.10 syntax was checked.

## Known limitations

Paid Agensi sourcing, live Gmail operations, and the optional authenticated GitHub connector have not been tested end to end. Direct GitHub sourcing is anonymous and subject to GitHub's shared per-IP limits. Direct sourcing does not use proxies, so a proxy-only host may need a connector or supplied evidence. Public profile evidence can be incomplete or outdated. Recruiters review candidate fit and draft messages. The skill runs on demand with no scheduled polling, automatic sending, contact enrichment, or ATS sync. The skill is free. Optional Agensi sourcing may incur per-use charges and requires explicit approval of the exact quote.

## Declared permissions

- **Access** terminal, file_read, file_write, network
- **Direct network hosts** `api.github.com`, `hn.algolia.com`
- **File access** User-selected job, candidate, and reply input files. New user-selected shortlist output directory.

Direct sourcing is optional and anonymous. The network helper reads no local input files and sends only selected public skill phrases and identifiers to the two declared endpoints. The offline helper reads user-selected inputs and writes to a new output directory. Each script uses its own temporary file on Agensi. The optional Gmail connector uses the buyer-authorized selected thread and makes draft changes only with permission. External Agensi sourcing requires explicit approval of the quoted cost.

## Optional Agensi tools

- `crawl4ai.github.search.general`
- `crawl4ai.hackernews.search.stories`
- `crawl4ai.hackernews.story.comments`

## Update changelog

Separate offline scoring and public sourcing into independently executable scripts. Public GitHub and Hacker News requests are anonymous. Keep evidence-based scoring, drafts, reply tracking, exports, and exact-quote approval for optional paid calls. Update the declared permissions and test both scripts under isolated delivery.
