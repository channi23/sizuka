# Sizuka Technical Talent Scout

Standalone skill source for technical recruiting. This directory can run without the Sizuka application, hosting, third-party Python packages, or provider credentials. The Agensi listing is free. Optional Agensi sourcing can incur per-use charges and requires explicit quote approval.

## Offline demo

From this directory, run with Python 3.10 or newer:

```sh
python3 scripts/scout.py --job examples/job.json \
  --candidates examples/candidates.json --replies examples/replies.json \
  --out demo-shortlist
python3 -B -m unittest discover -s tests -v
```

The output starts with Avery Example, whose supplied evidence covers the role criteria and confirms four relevant years. Avery has an interested reply and a follow-up draft. Robin Example has partial evidence, unknown reply status, and an initial draft. Quinn Example stays visible in the fit review with an opt-out and no draft.

For public sourcing, run `python3 scripts/sources.py --source github --source hackernews --term Python --limit 5`. Save its output as a new private JSON file. Pass it to `scout.py` with `--sourced public-candidates.json`, optionally alongside `--candidates`. Use `--draft-limit 0` for a scoring-only report. The sourcing script runs anonymously and reports partial or unavailable providers. The scoring script runs offline. Each script can run independently when copied to a temporary file by Agensi. Agensi and Gmail connections are optional agent-side integrations described in [integrations](references/integrations.md). The CLI cannot use them or send email. The host agent handles interpretation of a raw JD or an unclassified reply, with reviewable structured inputs for the helper.

## Release materials

[SKILL.md](SKILL.md) is the entry point. [Listing draft](MARKETPLACE.md) is proposed buyer-facing text. [Distribution record](DISTRIBUTION.md) explains the release gate and intended file allowlist. The synthetic example and local tests do not contact providers. Agent behavior, live provider compatibility and hiring criteria remain subject to buyer review.

## Changes in 1.0.1

The scorer and public sourcing helper now run independently. The sourcing helper no longer uses a GitHub token from the environment. Anonymous GitHub traffic has per-IP limits, and proxy-only environments may need an authorized host connector or supplied candidate evidence. See the [integration limits](references/integrations.md).

## Verification

All 36 tests passed on Python 3.11–3.14. Both scripts ran alone in separate temporary directories. An anonymous live smoke test returned one evidence-backed result from each provider and the isolated scorer exported both. Python 3.10 syntax was checked. Paid Agensi execution and live operations through Gmail or an authenticated GitHub connector are outside verification scope.
