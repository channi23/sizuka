#!/usr/bin/env python3
"""Validate and rank candidate evidence, prepare drafts, and export a shortlist."""

import argparse
import csv
import io
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

MAX_INPUT_BYTES = 5_000_000
MAX_CANDIDATES = 200
MAX_EVIDENCE = 30
SOURCES = {"github", "hackernews", "supplied"}
INTEREST = {"interested": 1.0, "conditional": 0.65, "question": 0.5, "declined": 0.0,
            "opt_out": 0.0, "unclear": None, "automated": None}
STOP = re.compile(r"\b(?:unsubscribe|remove me|stop (?:contacting|emailing) me|"
                  r"(?:do not|don't) (?:contact|email)(?: me)?|no more emails)\b", re.I)
DECLINE = re.compile(r"\b(?:not interested|no thanks|i(?:'m| am) going to pass|"
                     r"i(?:'ll| will) pass|i (?:must |have to )?decline)\b", re.I)
IDENTIFIER = re.compile(r"[a-z0-9][a-z0-9._:-]{0,199}\Z")
CONTROL = re.compile(r"[\x00-\x08\x0b-\x1f\x7f\u202a-\u202e\u2066-\u2069]")


def check(condition, message):
    if not condition:
        raise ValueError(message)


def object_value(value, field):
    check(isinstance(value, dict), f"{field} must be an object")
    return value


def string(value, field, limit=500, optional=False):
    check(isinstance(value, str), f"{field} must be text")
    check(len(value) <= limit and not CONTROL.search(value), f"Invalid or oversized {field}")
    value = value.strip()
    check(optional or bool(value), f"{field} is required")
    return value


def line(value, field, limit=150, optional=False):
    value = string(value, field, limit, optional)
    check("\n" not in value and "\t" not in value, f"{field} must be on one line")
    return value


def array(value, field, limit):
    check(isinstance(value, list) and len(value) <= limit, f"Invalid or oversized {field}")
    return value


def texts(value, field, limit=20):
    unique = {}
    for item in array(value, field, limit):
        item = line(item, field, 100)
        unique.setdefault(item.casefold(), item)
    return list(unique.values())


def identifier(value, field):
    value = line(value, field, 200).lower()
    check(IDENTIFIER.fullmatch(value), f"Invalid {field}")
    return value


def url(value, field, optional=False):
    value = line(value, field, 800, optional)
    if not value:
        return ""
    parsed = urlsplit(value)
    check(parsed.scheme == "https" and parsed.hostname and not parsed.username
          and not parsed.password and not any(c.isspace() for c in value)
          and "\\" not in value, f"Invalid HTTPS {field}")
    return value


def number(value, field, maximum):
    check(type(value) in (int, float) and 0 <= value <= maximum, f"Invalid {field}")
    return value


def normalize_job(raw):
    raw = object_value(raw, "job")
    required = texts(raw.get("required_skills", []), "required_skills")
    role_signals = texts(raw.get("role_signals", []), "role_signals")
    check(required or role_signals, "Supply at least one required skill or role signal")
    return {
        "job_id": identifier(raw.get("job_id"), "job_id"),
        "role_title": line(raw.get("role_title"), "role_title", 120),
        "company_name": line(raw.get("company_name"), "company_name", 120),
        "required_skills": required,
        "nice_to_have_skills": texts(raw.get("nice_to_have_skills", []), "nice_to_have_skills"),
        "role_signals": role_signals,
        "min_experience_years": number(raw.get("min_experience_years", 0), "min_experience_years", 70),
    }


def normalize_candidate(raw):
    raw = object_value(raw, "candidate")
    candidate_id = identifier(raw.get("candidate_id"), "candidate_id")
    source = raw.get("source")
    check(isinstance(source, str) and source in SOURCES, "Unknown candidate source")
    check(candidate_id.startswith(source + ":") and len(candidate_id) > len(source) + 1,
          "Candidate ID must start with its source prefix and include a source identifier")
    profile = url(raw.get("profile_url", ""), "profile_url", optional=True)
    if source != "supplied":
        expected = "https://github.com/" if source == "github" else "https://news.ycombinator.com/user?id="
        check(profile.casefold() == (expected + candidate_id.split(":", 1)[1]).casefold(),
              "Profile URL must match the source identity")
    evidence = []
    for item in array(raw.get("evidence", []), "evidence", MAX_EVIDENCE):
        item = object_value(item, "evidence item")
        excerpt = string(item.get("excerpt"), "evidence excerpt", 1000)
        locator = line(item.get("locator", ""), "evidence locator", 200, optional=True)
        link = url(item.get("url", ""), "evidence URL", optional=True)
        check(link or (source == "supplied" and locator), "Evidence needs a source URL or supplied locator")
        if source != "supplied":
            allowed = "github.com" if source == "github" else "news.ycombinator.com"
            parsed = urlsplit(link)
            check(parsed.netloc.casefold() == allowed, "Evidence URL must belong to its source")
            if source == "github":
                check(link.casefold() == profile.casefold() or
                      (link.casefold().startswith(profile.casefold() + "/") and
                       ".." not in parsed.path.split("/") and "%" not in parsed.path),
                      "GitHub evidence must belong to the candidate")
            else:
                check(parsed.path == "/item" and re.fullmatch(r"id=[0-9]+", parsed.query),
                      "HN evidence must link to a comment")
        years = item.get("relevant_years")
        if years is not None:
            check(source == "supplied", "Only supplied evidence can attest to confirmed relevant years")
            years = number(years, "relevant_years", 70)
            claims = re.findall(r"(?<![\d.])(\d+(?:\.\d+)?)\s*\+?\s+years?\b", excerpt, re.I)
            check(any(float(claim) == years for claim in claims), "Relevant years must be stated in the evidence")
        evidence.append({"excerpt": excerpt, "url": link, "locator": locator, "relevant_years": years})
    name = line(raw.get("name") or candidate_id.split(":", 1)[1], "candidate name")
    # Export only recruiter-approved contact data separately in their own system.
    return {"candidate_id": candidate_id, "source": source, "name": name,
            "profile_url": profile, "evidence": evidence}


def merge_candidates(raw_candidates):
    merged = {}
    for raw in array(raw_candidates, "candidates", MAX_CANDIDATES):
        candidate = normalize_candidate(raw)
        key = candidate["candidate_id"]
        if key not in merged:
            merged[key] = candidate
            continue
        existing = merged[key]
        check(not existing["profile_url"] or not candidate["profile_url"]
              or existing["profile_url"] == candidate["profile_url"], "Conflicting profiles for candidate ID")
        existing["profile_url"] = existing["profile_url"] or candidate["profile_url"]
        for item in candidate["evidence"]:
            if item not in existing["evidence"]:
                check(len(existing["evidence"]) < MAX_EVIDENCE, "Too much evidence for candidate")
                existing["evidence"].append(item)
    return list(merged.values())


def mentions(term, excerpt):
    pattern = r"(?<![\w+#])" + re.escape(term) + r"(?![\w+#])"
    for match in re.finditer(pattern, excerpt, re.I):
        prefix = excerpt[max(0, match.start() - 80):match.start()]
        if not re.search(r"\b(?:no|without|lack(?:s|ing)?|never used|unfamiliar with)"
                         r"\s+(?:prior\s+|professional\s+)?(?:experience (?:with|in)\s+)?$", prefix, re.I):
            return True
    return False


def links_for(terms, evidence):
    found = {}
    for term in terms:
        links = [index for index, item in enumerate(evidence) if mentions(term, item["excerpt"])]
        if links:
            found[term] = links
    return found


def assess(job, evidence):
    required = job["required_skills"]
    signals = job["role_signals"]
    skills = links_for(required, evidence)
    relevance = links_for(signals, evidence)
    nice = links_for(job["nice_to_have_skills"], evidence)
    observed_years = sorted({item["relevant_years"] for item in evidence if item["relevant_years"] is not None})
    years = observed_years[0] if len(observed_years) == 1 else None
    minimum = job["min_experience_years"]
    experience = "unspecified" if not minimum else "unknown"
    if minimum and years is None and observed_years:
        experience = "conflicting"
    terms = []
    if required:
        terms.append((55, len(skills) / len(required)))
    if signals:
        terms.append((30, len(relevance) / len(signals)))
    if minimum and years is not None:
        terms.append((15, min(1, years / minimum)))
        experience = "meets" if years >= minimum else "below"
    fit = round(100 * sum(weight * score for weight, score in terms) / sum(weight for weight, _ in terms), 2)
    return {
        "fit_score": fit, "required_matches": skills, "role_matches": relevance, "nice_to_have_matches": nice,
        "required_not_evidenced": [skill for skill in required if skill not in skills],
        "role_signals_not_evidenced": [signal for signal in signals if signal not in relevance],
        "experience_status": experience, "confirmed_relevant_years": years,
        "evidence_status": "review" if skills or relevance else "insufficient",
    }


def import_replies(raw, job_id, candidates):
    known = {item["candidate_id"] for item in candidates}
    seen = {}
    latest = {}
    stop_records = {}
    threads = {}
    followup_counts = {}
    for record in array(raw, "replies", 2000):
        record = object_value(record, "reply")
        key = identifier(record.get("candidate_id"), "candidate_id")
        check(key in known and record.get("job_id") == job_id, "Reply must match the current job and a candidate")
        message = line(record.get("message_id"), "message_id", 250)
        thread = line(record.get("thread_id"), "thread_id", 250)
        text = string(record.get("text"), "reply text", 8000)
        status = line(record.get("status", "unclear"), "reply status")
        check(status in INTEREST, "Unknown reply status")
        quote = string(record.get("quote", ""), "reply quote", 600, optional=True)
        check(not quote or quote in text, "Reply quote must be present in the reply")
        check(status in {"unclear", "automated"} or quote, "Interest status needs a verbatim reply quote")
        check(threads.setdefault(key, thread) == thread, "Candidate replies must use the same verified thread")
        followups = record.get("followups_sent", 0)
        check(type(followups) is int and 0 <= followups <= 100, "Invalid followups_sent")
        followup_counts[key] = max(followups, followup_counts.get(key, 0))
        signature = (key, thread, text, status, quote, followups)
        if message in seen:
            check(seen[message] == signature, "Conflicting records for one message ID")
            continue
        seen[message] = signature
        # Explicit stop language takes precedence even if the supplied label disagrees.
        if match := STOP.search(text):
            status, quote = "opt_out", match.group()
        elif status != "opt_out" and (match := DECLINE.search(text)):
            status, quote = "declined", match.group()
        analysis = {"status": status, "interest_score": INTEREST[status], "quote": quote,
                    "message_id": message, "thread_id": thread}
        previous_stop = stop_records.get(key)
        if status == "opt_out" or (status == "declined" and previous_stop is None):
            stop_records[key] = analysis
        if status != "automated" or key not in latest:
            latest[key] = analysis
    latest.update(stop_records)
    for key, analysis in latest.items():
        analysis["followups_sent"] = followup_counts[key]
    return latest, set(stop_records)


def draft(job, row, reply):
    if row["contact_suppressed"] or row["evidence_status"] == "insufficient":
        return None
    if reply and (reply["status"] != "interested" or reply["followups_sent"] >= 3):
        return None
    role, company = job["role_title"], job["company_name"]
    name = row["name"]
    if reply:
        return {"kind": "follow_up", "subject": f"Re: {role} at {company}",
                "thread_id": reply["thread_id"],
                "body": f"Hi {name},\n\nThanks for getting back to me about the {role} role at {company}. "
                        "Would a brief introductory call be useful? If so, feel free to share a time that works for you.\n\nBest,\n[Recruiter name]"}
    term, indexes = next(iter((row["required_matches"] or row["role_matches"]).items()))
    item = row["evidence"][indexes[0]]
    origin = item["url"] or "the background shared with us"
    # Link the verified evidence. Do not embed arbitrary profile text in mail.
    return {"kind": "initial", "subject": f"{role} at {company}",
            "body": f"Hi {name},\n\nI’m recruiting for a {role} role at {company}. "
                    f"I noticed you mentioned {term} in {origin}. "
                    "Would you be open to a brief conversation about the role?\n\nBest,\n[Recruiter name]"}


def shortlist(job, candidates, replies, draft_limit, coverage):
    latest, blocked = import_replies(replies, job["job_id"], candidates)
    rows = []
    for candidate in candidates:
        key = candidate["candidate_id"]
        reply = latest.get(key)
        evidence = candidate["evidence"]
        row = {**candidate, **assess(job, evidence)}
        score = reply["interest_score"] if reply else None
        row.update(reply=reply, contact_suppressed=key in blocked,
                   reply_weighted_score=round(0.6 * row["fit_score"] + 40 * score, 2) if score is not None else None,
                   draft=None)
        rows.append(row)
    rows.sort(key=lambda row: (-row["fit_score"], row["candidate_id"]))
    drafts = 0
    for rank, row in enumerate(rows, 1):
        row["fit_rank"] = rank
        if drafts < draft_limit:
            row["draft"] = draft(job, row, row["reply"])
            drafts += row["draft"] is not None
    replied = [row for row in rows if row["reply_weighted_score"] is not None and not row["contact_suppressed"]]
    replied.sort(key=lambda row: (-row["reply_weighted_score"], row["candidate_id"]))
    return {"schema_version": 1, "job": job, "coverage": coverage, "shortlist": rows,
            "reply_weighted_order": [row["candidate_id"] for row in replied]}


def read_text(path):
    with path.open("rb") as stream:
        data = stream.read(MAX_INPUT_BYTES + 1)
    check(len(data) <= MAX_INPUT_BYTES, "Input exceeds 5 MB")
    return data.decode("utf-8-sig")


def read_json(path):
    return json.loads(read_text(path))


def read_candidates(path):
    if path.suffix.lower() != ".csv":
        return read_json(path)
    with io.StringIO(read_text(path), newline="") as stream:
        reader = csv.DictReader(stream)
        allowed = {"candidate_id", "name", "profile_url", "excerpt", "url", "locator", "relevant_years"}
        header = reader.fieldnames or []
        check({"candidate_id", "excerpt"} <= set(header) <= allowed and len(set(header)) == len(header),
              "Invalid candidate CSV header")
        result = []
        for row in reader:
            check(None not in row and None not in row.values(), "Invalid candidate CSV row")
            check(len(result) < MAX_CANDIDATES, "Too many input CSV rows")
            years = row.get("relevant_years", "").strip()
            result.append({"candidate_id": row["candidate_id"], "source": "supplied",
                           "name": row.get("name"), "profile_url": row.get("profile_url", ""),
                           "evidence": [{"excerpt": row["excerpt"], "url": row.get("url", ""),
                                         "locator": row.get("locator", ""),
                                         "relevant_years": float(years) if years else None}]})
    return result


def spreadsheet_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def write_csv(stream, report):
    fields = ["fit_rank", "candidate_id", "name", "source", "profile_url", "fit_score",
              "required_matches", "required_not_evidenced", "experience_status", "evidence_status",
              "reply_status", "reply_weighted_score", "contact_suppressed", "evidence_references", "draft_subject"]
    writer = csv.DictWriter(stream, fieldnames=fields)
    writer.writeheader()
    for row in report["shortlist"]:
        values = {key: row.get(key) for key in fields}
        values.update(required_matches="; ".join(row["required_matches"]),
                      required_not_evidenced="; ".join(row["required_not_evidenced"]),
                      reply_status=(row["reply"] or {}).get("status", "no_reply"),
                      evidence_references="; ".join(item["url"] or item["locator"] for item in row["evidence"]),
                      draft_subject=(row["draft"] or {}).get("subject", ""))
        writer.writerow({key: spreadsheet_cell(value) for key, value in values.items()})


def run(args):
    job = normalize_job(read_json(args.job))
    candidates = []
    coverage = {}
    if args.candidates:
        candidates = merge_candidates(read_candidates(args.candidates))
        coverage["import"] = {"status": "ok", "records": len(candidates)}
    if args.sourced:
        batch = object_value(read_json(args.sourced), "sourcing output")
        check(batch.get("schema_version") == 1, "Unsupported sourcing output version")
        sources = object_value(batch.get("coverage"), "coverage")
        check(sources and set(sources) <= SOURCES - {"supplied"}, "Invalid public sources")
        public = merge_candidates(batch.get("candidates"))
        check(all(row["source"] in sources for row in public), "Missing source coverage")
        for source, summary in sources.items():
            summary = object_value(summary, "source coverage")
            records = sum(row["source"] == source for row in public)
            status = summary.get("status")
            check(status in ("ok", "partial", "unavailable"), "Invalid source status")
            coverage[source] = {
                "status": status, "records": records,
                "requests": number(summary.get("requests"), "requests", 53),
                "issues": texts(summary.get("issues"), "coverage issues", 60),
            }
        candidates.extend(public)
    replies = read_json(args.replies) if args.replies else []
    report = shortlist(job, merge_candidates(candidates), replies, args.draft_limit, coverage)
    write_report(args.out, report)
    print(f"{len(report['shortlist'])} candidates. Wrote shortlist.json and shortlist.csv.")


def write_report(directory, report):
    # Serialize before reserving the directory. An output failure leaves no
    # partial pair that a subsequent run could mistake for a complete report.
    payload = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False) + "\n"
    directory.mkdir(mode=0o700)
    created = []
    try:
        json_path = directory / "shortlist.json"
        with json_path.open("x", encoding="utf-8") as stream:
            created.append(json_path)
            stream.write(payload)
        csv_path = directory / "shortlist.csv"
        with csv_path.open("x", encoding="utf-8", newline="") as stream:
            created.append(csv_path)
            write_csv(stream, report)
    except (OSError, csv.Error):
        for path in created:
            path.unlink(missing_ok=True)
        directory.rmdir()
        raise


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job", required=True, type=Path)
    parser.add_argument("--candidates", type=Path)
    parser.add_argument("--replies", type=Path)
    parser.add_argument("--sourced", type=Path, help="JSON output from the public sourcing helper")
    parser.add_argument("--draft-limit", type=int, choices=range(21), default=5, metavar="0..20")
    parser.add_argument("--out", required=True, type=Path, help="new directory for private exports")
    args = parser.parse_args(argv)
    if not (args.candidates or args.sourced):
        parser.error("Provide --candidates or --sourced.")
    try:
        run(args)
    except json.JSONDecodeError as error:
        parser.exit(2, f"Invalid JSON at line {error.lineno}, column {error.colno}.\n")
    except (ValueError, OverflowError, csv.Error) as error:
        parser.exit(2, f"Invalid input: {error}.\n")
    except OSError:
        parser.exit(2, "Unable to read the input or create the export directory and files.\n")


if __name__ == "__main__":
    main()
