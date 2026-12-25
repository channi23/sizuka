# Sizuka Technical Talent Scout

Standalone skill source for technical recruiting. This directory can run without the Sizuka application, hosting, third-party Python packages, or provider credentials.

## Offline demo

From this directory, run with Python 3.10 or newer:

```sh
python3 scripts/scout.py --job examples/job.json \
  --candidates examples/candidates.json --replies examples/replies.json \
  --out demo-shortlist
python3 -B -m unittest discover -s tests -v
```

The output starts with Avery Example, whose supplied evidence covers the role criteria and confirms four relevant years. Avery has an interested reply and a follow-up draft. Robin Example has partial evidence, unknown reply status, and an initial draft. Quinn Example stays visible in the fit review with an opt-out and no draft.

For requested public sourcing, add `--source github` or `--source hackernews` with a new output directory. Use `--source-limit` to cap results at 1–25 per source, and `--draft-limit 0` for a sourcing-only run. Mixed public and supplied data can run together. Agensi and Gmail connections are optional agent-side integrations described in [integrations](references/integrations.md). The CLI cannot use them or send email. The host agent handles interpretation of a raw JD or an unclassified reply, with reviewable structured inputs for the helper.

## Release materials

[SKILL.md](SKILL.md) is the entry point. [Listing draft](MARKETPLACE.md) is proposed buyer-facing text. [Distribution record](DISTRIBUTION.md) explains the release gate and intended file allowlist. The synthetic example and local tests do not contact providers. Agent behavior, live provider compatibility and hiring criteria remain subject to buyer review.

## Verification

32 tests passed on Python 3.11, 3.12, 3.13, and 3.14. The skill frontmatter passed the skill validator. A credential-free live smoke test returned one public sourcing result from each direct provider. Only counts and statuses were recorded. Paid Agensi execution and live Gmail operations were outside verification scope. Python 3.10 compatibility is based on language syntax and standard-library use.
