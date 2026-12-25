"""Small, bounded, read-only clients for GitHub REST and HN Algolia."""

import argparse
import html
import json
import re
import time
from html.parser import HTMLParser
from urllib.error import HTTPError, URLError
from urllib.parse import quote, urlencode
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

GITHUB = "https://api.github.com"
ALGOLIA = "https://hn.algolia.com/api/v1"
HN = "https://news.ycombinator.com"
MAX_RESPONSE = 2_000_000
MAX_THREAD_AGE_DAYS = 120
HANDLE = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,38}\Z")
EMAIL = re.compile(r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
CONTROL = re.compile(r"[\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]")


class NoRedirects(HTTPRedirectHandler):
    """Keep requests on the declared endpoint."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class DataError(Exception):
    pass


def fetch(base, path, params=None):
    """Fetch fixed provider endpoints only, returning parsed JSON."""
    routes = {GITHUB: r"/(?:search/users|users/[\w-]+(?:/repos)?)",
              ALGOLIA: r"/search(?:_by_date)?"}
    if base not in routes or not re.fullmatch(routes[base], path, re.ASCII):
        raise DataError("unexpected_endpoint")
    target = base + path + ("?" + urlencode(params) if params else "")
    headers = {"Accept": "application/json", "User-Agent": "Sizuka-Talent-Scout/1.0.1"}
    if base == GITHUB:
        headers["X-GitHub-Api-Version"] = "2022-11-28"
    try:
        opener = build_opener(ProxyHandler({}), NoRedirects())
        with opener.open(Request(target, headers=headers, method="GET"), timeout=5) as response:
            payload = response.read(MAX_RESPONSE + 1)
        if len(payload) > MAX_RESPONSE:
            raise DataError("oversized_response")
        return json.loads(payload)
    except HTTPError as error:
        error.close()
        if error.code in {403, 429}:
            raise DataError("access_or_rate_limit") from None
        raise DataError(f"http_{error.code}") from None
    except (URLError, TimeoutError, OSError, ValueError):
        raise DataError("request_or_response_failure") from None


class PlainText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def clean(value, limit):
    if not isinstance(value, str):
        return ""
    parser = PlainText()
    parser.feed(value)
    parser.close()
    value = " ".join(CONTROL.sub(" ", html.unescape(" ".join(parser.parts))).split())
    return EMAIL.sub("[email omitted]", value)[:limit].strip()


def search_terms(terms):
    result = []
    for term in terms:
        term = " ".join(re.findall(r"[\w.+#-]+", term, re.ASCII))[:65].strip()
        if re.search(r"[A-Za-z0-9]", term) and term not in result:
            result.append(term)
    return result[:3]


def items(payload, request, key=None):
    if key is not None:
        payload = payload.get(key) if isinstance(payload, dict) else None
    if not isinstance(payload, list):
        request.issues.add("unexpected_response_shape")
        return []
    return [item for item in payload if isinstance(item, dict)]


def evidence(excerpt, url):
    return {"excerpt": excerpt, "url": url}


def github_search(request, terms, limit):
    candidates = []
    logins = {}
    for term in terms:
        search = request(GITHUB, "/search/users", {"q": f'"{term}" in:bio type:user', "per_page": limit})
        if search is None:
            break
        if isinstance(search, dict) and search.get("incomplete_results") is True:
            request.issues.add("incomplete_search")
        for user in items(search, request, "items"):
            login = user.get("login")
            if isinstance(login, str) and HANDLE.fullmatch(login):
                logins.setdefault(login.lower(), login)
        if len(logins) >= limit:
            break
    for login in list(logins.values())[:limit]:
        profile = request(GITHUB, f"/users/{quote(login)}")
        if not isinstance(profile, dict):
            if profile is not None:
                request.issues.add("unexpected_response_shape")
            continue
        if str(profile.get("login", "")).casefold() != login.casefold():
            request.issues.add("profile_identity_mismatch")
            continue
        profile_url = f"https://github.com/{login}"
        bio = clean(profile.get("bio"), 950)
        facts = [evidence(bio, profile_url)] if bio else []
        repos = request(GITHUB, f"/users/{quote(login)}/repos", {"sort": "updated", "per_page": 5})
        if repos is not None:
            for repo in items(repos, request)[:5]:
                name = repo.get("name")
                if repo.get("fork") is not False or repo.get("private") is not False:
                    continue
                if not isinstance(name, str) or name in {".", ".."} or not re.fullmatch(r"[\w.-]{1,100}", name, re.ASCII):
                    continue
                description = clean(repo.get("description"), 520)
                language = clean(repo.get("language"), 60)
                excerpt = " | ".join(value for value in (f"Public repository {name}", language, description) if value)
                facts.append(evidence(excerpt, f"{profile_url}/{name}"))
        candidates.append({"candidate_id": f"github:{login.lower()}", "source": "github",
                           "name": clean(profile.get("name"), 150) or login, "profile_url": profile_url,
                           "evidence": facts})
    return candidates


def hn_search(request, terms, limit):
    since = int(time.time()) - MAX_THREAD_AGE_DAYS * 86400
    stories = request(ALGOLIA, "/search_by_date", {"query": "Who wants to be hired",
                      "tags": "story,author_whoishiring", "numericFilters": f"created_at_i>={since}",
                      "hitsPerPage": 12})
    if stories is None:
        return []
    thread_ids = []
    for story in items(stories, request, "hits"):
        title, story_id = story.get("title"), story.get("objectID")
        if (isinstance(title, str) and re.match(r"^Ask HN: Who wants to be hired[? (]", title, re.I)
                and story.get("author") == "whoishiring" and isinstance(story_id, str) and story_id.isascii()
                and story_id.isdigit() and len(story_id) <= 20):
            thread_ids.append(story_id)
    if not thread_ids:
        request.issues.add("no_recent_hiring_threads")
        return []
    candidates = {}
    for thread_id in thread_ids[:2]:
        for term in terms[:2]:
            page = request(ALGOLIA, "/search", {"query": term, "tags": f"comment,story_{thread_id}",
                           "numericFilters": f"created_at_i>={since}", "hitsPerPage": min(limit * 2, 50)})
            if page is None:
                continue
            for hit in items(page, request, "hits"):
                login, comment_id = hit.get("author"), hit.get("objectID")
                if (not isinstance(login, str) or not HANDLE.fullmatch(login) or login.lower() == "whoishiring"
                        or str(hit.get("story_id", "")) != thread_id or str(hit.get("parent_id", "")) != thread_id
                        or not isinstance(comment_id, str) or not re.fullmatch(r"[0-9]{1,20}", comment_id)):
                    continue
                excerpt = clean(hit.get("comment_text"), 950)
                if not excerpt:
                    continue
                key = f"hackernews:{login.lower()}"
                candidate = candidates.setdefault(key, {
                    "candidate_id": key, "source": "hackernews", "name": login,
                    "profile_url": f"{HN}/user?id={quote(login)}", "evidence": [],
                })
                item = evidence(excerpt, f"{HN}/item?id={comment_id}")
                if item not in candidate["evidence"] and len(candidate["evidence"]) < 5:
                    candidate["evidence"].append(item)
                if len(candidates) >= limit:
                    return list(candidates.values())
    return list(candidates.values())


class SourceRequests:
    def __init__(self, transport, budget):
        self.transport = transport
        self.remaining = budget
        self.issues = set()
        self.calls = 0
        self.blocked = False
        self.deadline = time.monotonic() + 30

    def __call__(self, base, endpoint, params=None):
        if self.blocked:
            return None
        if time.monotonic() >= self.deadline:
            self.issues.add("source_deadline")
            return None
        if not self.remaining:
            self.issues.add("request_budget")
            return None
        self.remaining -= 1
        self.calls += 1
        try:
            payload = self.transport(base, endpoint, params)
            if payload is None:
                self.issues.add("unexpected_response_shape")
            return payload
        except DataError as error:
            issue = str(error)
            self.issues.add(issue)
            self.blocked = issue in {"access_or_rate_limit", "http_401"}
            return None


def collect(source, terms, limit, transport=fetch):
    requests = SourceRequests(transport, budget=3 + 2 * limit if source == "github" else 5)
    # Keep source claims and coverage visible even if a provider is unavailable.
    terms = search_terms(terms)
    if not terms:
        return [], {"status": "unavailable", "records": 0, "requests": 0, "issues": ["no_search_terms"]}
    if source == "github":
        candidates = github_search(requests, terms, limit)
    elif source == "hackernews":
        candidates = hn_search(requests, terms, limit)
    else:
        raise ValueError("Unsupported source")
    return candidates, {"status": ("partial" if candidates else "unavailable") if requests.issues else "ok",
                        "records": len(candidates), "requests": requests.calls, "issues": sorted(requests.issues)}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Collect anonymous public candidate evidence as JSON.")
    parser.add_argument("--source", choices=("github", "hackernews"), action="append", required=True)
    parser.add_argument("--term", action="append", required=True, help="short public skill phrase, up to three")
    parser.add_argument("--limit", type=int, choices=range(1, 26), default=10, metavar="1..25")
    args = parser.parse_args(argv)
    if (len(args.term) > 3 or any(not re.fullmatch(r"[\w .+#-]{1,65}", term, re.ASCII)
                                     for term in args.term) or not search_terms(args.term)):
        parser.error("Supply one to three short public skill phrases without URLs, identifiers, or query qualifiers.")
    candidates, coverage = [], {}
    for source in dict.fromkeys(args.source):
        records, coverage[source] = collect(source, args.term, args.limit)
        candidates.extend(records)
    print(json.dumps({"schema_version": 1, "candidates": candidates, "coverage": coverage},
                     ensure_ascii=False, allow_nan=False))


if __name__ == "__main__":
    main()
