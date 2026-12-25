# Data format and rubric

The portable workflow takes validated JSON or candidate CSV, then produces a versioned JSON report and spreadsheet-safe CSV. Examples are under `examples/`.

## Job

Required fields are `job_id`, `role_title`, and `company_name`. All IDs are lowercase normalized identifiers. Provide `required_skills` or `role_signals` as arrays of concise phrases. Optional fields are `nice_to_have_skills` and `min_experience_years`. Use only criteria relevant to the role. Avoid generic terms such as “engineer” when they do not distinguish the work. Leave requirements the recruiter never stated out of the input.

## Candidates

Provide an array of objects with `candidate_id` (`supplied:opaque-id`, `github:login`, or `hackernews:handle`), `source` (`supplied`, `github`, or `hackernews`), `name`, optional `profile_url` for supplied records, and `evidence`. For each evidence item provide an exact or source-faithful excerpt and an HTTPS `url`, or for supplied records a private `locator` such as “intake sheet, row 7”. Limit excerpts to material relevant to the role. Exclude contact details, full resumes, private URLs containing tokens, and unrelated personal information.

For CSV, use one evidence item per row with `candidate_id,name,profile_url,excerpt,url,locator,relevant_years`. Only `candidate_id` and `excerpt` are required as column names. Supply either URL or locator for every row. CSV IDs use the `supplied:` prefix. Repeating an ID adds evidence for the same candidate. Handle cross-site identity resolution only with explicit corroboration and recruiter review.

Only supplied records may use `relevant_years`. Set it only when an excerpt explicitly states years relevant to the role and the recruiter has vetted the claim. Conflicting years are surfaced as conflicting. A missing value remains unknown. The script checks format and textual traceability. Source authenticity and claim context require human review.

## Fit and interest

Fit is a 0–100 weighted mean of required-skill coverage (55), role-signal coverage (30), and verified experience relative to the minimum (15). Exclude dimensions without requested criteria or, for experience, without a confirmed value. Confirmed experience coverage is capped at 1. Optional skills are reported separately. Exact case-insensitive phrase matches reference zero-based indexes in the candidate’s evidence array. The helper skips common explicit negations. Examine excerpts for context, aliases, nuanced negation, and whether the observed work supports the claim. A score is based on evidence available for review and will vary with coverage. Stable ties break by candidate ID.

For replies, give a newest-last JSON array. Each row needs `job_id`, `candidate_id`, `thread_id`, `message_id`, and the latest human-authored `text` for that message. Remove quoted history and signatures before analysis. For pasted replies, use stable recruiter-confirmed IDs. Never infer the thread from display name or subject. Set `followups_sent` to the total already sent in the verified thread. The CLI suppresses follow-up drafts at three and prompts the agent to route conditional replies and questions to recruiter review. The host interprets the reply and supplies `status` plus a verbatim supporting `quote`:

| Status | Meaning | Interest |
|---|---|---:|
| `interested` | Explicit willingness to discuss or schedule | 1.00 |
| `conditional` | Explicit willingness tied to a condition | 0.65 |
| `question` | A genuine role question without an explicit commitment | 0.50 |
| `declined` | Declined the role or a conversation | 0.00 |
| `opt_out` | Requested no further contact | 0.00 |
| `unclear` | Acknowledgment, ambiguous reply, or insufficient evidence | Unknown |
| `automated` | Auto-reply, absence notice, or automated bounce | Unknown |

Common explicit decline or stop phrases override an inconsistent label. Give ambiguous or conflicting language to the recruiter for review. An exact reimport of a message is ignored, conflicting reimports are rejected, and opt-outs suppress drafts across repeated runs that include the full history. Maintain a cross-job suppression list externally and filter inputs before each campaign. Automated replies do not supersede known human replies. Fit rank always remains visible. The additional reply-weighted view applies 60% fit and 40% interest only to eligible candidates with known interest. Candidates who declined or opted out are left out of that view.

## Outputs and state

`shortlist.json` includes the job, per-source coverage, normalized evidence, fit rank, reply analysis, and reviewable drafts. `shortlist.csv` is the compact review table. The helper writes to a new private directory and refuses to overwrite an existing directory. Direct sourcing emits a versioned JSON object with candidate records and per-source coverage. Save it and pass it with `--sourced`; you may combine it with `--candidates`. Save the original job and candidate inputs plus the full reply list to rerun consistently. For replaying a live result without calling a provider again, copy the `shortlist` array from JSON to a new candidate input file. The normalizer reads the candidate/evidence fields and recalculates the rest. Keep outputs local or in recruiter-approved storage. Delete exports when they are no longer needed.
