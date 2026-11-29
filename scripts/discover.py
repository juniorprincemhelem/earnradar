#!/usr/bin/env python3
"""Daily opportunity discovery from public feeds and Tavily web search."""
import json, os, re, urllib.request
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

SOURCES = [
    ("Remote OK", "https://remoteok.com/api", "https://remoteok.com"),
    ("Jobicy", "https://jobicy.com/api/v2/remote-jobs?count=50", "https://jobicy.com"),
    ("Himalayas", "https://himalayas.app/jobs/api", "https://himalayas.app/jobs"),
]
SKILLS = {
    "Video editing": ["video editor", "video editing", "motion designer", "motion graphics", "youtube editor", "tiktok editor", "short form editor"],
    "Graphic design": ["graphic designer", "graphic design", "illustrator", "brand designer", "visual designer"],
    "AI content": ["ai trainer", "prompt engineer", "ai content", "generative ai", "ugc creator"],
    "Writing": ["content writer", "copywriter", "technical writer", "scriptwriter", "blog writer"],
    "Marketing / community": ["social media manager", "social media specialist", "community manager", "influencer marketing", "creator partnerships"],
    "Web3": ["web3", "crypto", "blockchain", "solana"],
}
SEARCHES = [
    "remote paid video editor freelance jobs hiring worldwide",
    "remote graphic designer freelance jobs accepting international applicants",
    "paid AI trainer prompt engineering generative AI content creator opportunities",
    "remote freelance content writer copywriter scriptwriter paid jobs worldwide",
    "remote social media manager community manager creator partnership paid jobs",
    "Web3 crypto blockchain writing community bounties paid campaigns opportunities",
]
OPPORTUNITY_TERMS = [
    "hiring", "job", "jobs", "apply", "career", "freelance", "contract",
    "paid", "salary", "bounty", "campaign", "creator program", "opportunity",
    "vacancy", "opening", "recruit", "compensation"
]
# Reject explicit pay-to-work / pay-to-withdraw patterns. This is a basic
# text filter, not a guarantee that an employer or listing is legitimate.
SCAM_PATTERNS = [
    r"pay (?:a |an )?(?:registration|application|processing|activation|training) fee",
    r"upfront fee", r"deposit to (?:start|work|unlock|withdraw)",
    r"pay to (?:apply|get hired|unlock|withdraw|release)",
    r"fee to (?:apply|start|withdraw|receive)",
    r"buy (?:our |the )?(?:course|starter kit|training package) to (?:work|apply|get hired)",
    r"send (?:us )?(?:your )?(?:seed phrase|recovery phrase|private key)",
    r"guaranteed (?:daily|weekly|monthly) returns",
    r"investment required to (?:work|earn|get hired)",
]
def looks_like_scam(text_value):
    value = re.sub(r"\s+", " ", text_value.lower())
    return any(re.search(pattern, value) for pattern in SCAM_PATTERNS)


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent":"EarnRadar/1.0 (daily public-feed reader)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode("utf-8", "replace"))

def tavily_search(query, api_key):
    body = json.dumps({
        "api_key": api_key, "query": query, "topic": "general",
        "search_depth": "basic", "max_results": 8,
        "include_answer": False, "include_raw_content": False
    }).encode("utf-8")
    req = urllib.request.Request(
        "https://api.tavily.com/search", data=body,
        headers={"Content-Type":"application/json", "Accept":"application/json"},
        method="POST"
    )
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8", "replace"))

def text(v):
    if isinstance(v, list): return " ".join(map(str,v))
    return str(v or "")

def categories_for(value):
    value = value.lower()
    return [label for label, words in SKILLS.items() if any(w in value for w in words)]

def nigeria_eligibility(value):
    """Classify explicit geographic signals; remote alone is not enough."""
    value = re.sub(r"\s+", " ", value.lower())
    negative = [
        r"\bnot (?:open|available|eligible|hiring|accepting) in nigeria\b",
        r"\bnigeria (?:is )?not (?:eligible|supported|accepted)\b",
        r"\bexcluding nigeria\b", r"\bexcept nigeria\b",
        r"\bno applicants from nigeria\b", r"\bcannot hire in nigeria\b"
    ]
    if any(re.search(pattern, value) for pattern in negative):
        return "Not eligible"
    positive = [r"\bnigeria\b", r"\bafrica(n)?\b", r"\bworldwide\b", r"\bany country\b", r"\banywhere in the world\b", r"\bwork from anywhere\b", r"\bglobally remote\b", r"\ball countries\b"]
    if any(re.search(pattern, value) for pattern in positive):
        return "Likely eligible"
    return "Check eligibility"


def norm(raw, source, base):
    title = text(raw.get("title") or raw.get("position") or raw.get("name")).strip()
    company = text(raw.get("company") or raw.get("company_name") or raw.get("organization")).strip()
    url = text(raw.get("url") or raw.get("job_url") or raw.get("applicationLink") or raw.get("link")).strip()
    desc = text(raw.get("description") or raw.get("excerpt") or raw.get("summary"))
    location = text(raw.get("location") or raw.get("candidate_required_location") or raw.get("locationRestriction") or raw.get("region"))
    if not title or not url or not url.startswith("http"): return None
    if looks_like_scam(title + " " + company + " " + desc): return None
    matches = categories_for(title)
    if not matches: return None
    loc = location.lower()
    broad = any(w in loc for w in ["worldwide", "global", "anywhere", "all countries", "africa", "nigeria", "emea", "remote"])
    restricted = any(w in loc for w in ["us only", "usa only", "united states only", "canada only", "uk only", "europe only", "eu only"])
    if restricted and not broad: return None
    if loc and not broad and any(w in loc for w in ["united states", "usa", "canada", "united kingdom", "uk", "europe", "germany", "france", "india", "australia"]):
        return None
    salary = raw.get("salary") or raw.get("salaryRange") or raw.get("salary_range") or ""
    date = raw.get("date") or raw.get("pubDate") or raw.get("published_at") or raw.get("publishedAt") or ""
    return {
        "id": re.sub(r"[^a-z0-9]+","-", (source+"-"+url).lower())[:150],
        "title": title, "company": company or "Not specified",
        "source": source, "source_url": base, "url": url,
        "location": location or "Not specified — check listing",
        "eligibility": "Nigeria / Africa / worldwide" if nigeria_eligibility(location + " " + desc) == "Likely eligible" else "Not specified — verify Nigeria eligibility",
        "eligibilityStatus": nigeria_eligibility(location + " " + desc),
        "salary": text(salary), "published": text(date),
        "categories": matches, "rewardType": "Cash / salary (verify listing)",
        "screening": "Basic scam-pattern filter passed — still verify employer and terms",
        "description": re.sub(r"<[^>]+>", " ", desc)[:500].strip(),
        "discoveredAt": datetime.now(timezone.utc).isoformat()
    }

def norm_search_result(result, query):
    title = text(result.get("title")).strip()
    # Drop broad job-board/category pages; keep individual role or campaign pages.
    if re.search(r"\bjobs\b", title.lower()) and re.search(r"\b(remote|freelance|international|worldwide|browse|search|apply online)\b", title.lower()):
        return None
    url = text(result.get("url")).strip()
    desc = text(result.get("content")).strip()
    combined = title + " " + desc
    matches = categories_for(combined)
    if not title or not url.startswith("http") or not matches: return None
    if looks_like_scam(combined): return None
    if not any(term in combined.lower() for term in OPPORTUNITY_TERMS): return None
    domain = re.sub(r"^www\.", "", urlparse(url).netloc)
    return {
        "id": re.sub(r"[^a-z0-9]+","-", ("tavily-"+url).lower())[:150],
        "title": title, "company": domain or "Not specified",
        "source": "Tavily Web Search", "source_url": "https://tavily.com",
        "url": url, "location": "Not specified — check listing",
        "eligibility": "Nigeria / Africa / worldwide" if nigeria_eligibility(combined) == "Likely eligible" else "Not specified — verify Nigeria eligibility",
        "eligibilityStatus": nigeria_eligibility(combined),
        "salary": "", "published": text(result.get("published_date")),
        "categories": matches, "rewardType": "Opportunity lead — verify payment",
        "screening": "Basic scam-pattern filter passed — still verify employer and terms",
        "description": (desc[:500] or "Found through a targeted web search.") + " Search: " + query,
        "discoveredAt": datetime.now(timezone.utc).isoformat()
    }

def main():
    found, errors = [], []
    checked = 0
    for source, endpoint, base in SOURCES:
        checked += 1
        try:
            payload = get(endpoint)
            if source == "Remote OK":
                rows = payload[1:] if isinstance(payload, list) else []
            elif isinstance(payload, dict):
                rows = payload.get("jobs") or payload.get("data") or payload.get("results") or []
            else: rows = payload if isinstance(payload, list) else []
            for row in rows:
                if isinstance(row, dict):
                    item = norm(row, source, base)
                    if item: found.append(item)
        except Exception as exc:
            errors.append(source + ": " + str(exc)[:160])

    api_key = os.environ.get("TAVILY_API_KEY", "").strip()
    if api_key:
        for query in SEARCHES:
            checked += 1
            try:
                payload = tavily_search(query, api_key)
                for result in payload.get("results", []):
                    item = norm_search_result(result, query)
                    if item: found.append(item)
            except Exception as exc:
                errors.append("Tavily (" + query[:42] + "): " + str(exc)[:140])
    else:
        errors.append("Tavily: TAVILY_API_KEY secret is not configured; web search skipped.")

    unique = {}
    for item in found:
        key = re.sub(r"[^a-z0-9]", "", item["url"].lower())
        if key and key not in unique: unique[key] = item
    listings = sorted(unique.values(), key=lambda x: x.get("published", ""), reverse=True)
    listings.sort(key=lambda x: x.get("eligibilityStatus") != "Likely eligible")
    listings = listings[:150]
    output = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "count": len(listings), "sourcesChecked": checked,
        "sourceErrors": errors, "opportunities": listings
    }
    Path("opportunities.json").write_text(json.dumps(output, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(f"Saved {len(listings)} matched opportunities from {checked} sources/searches; errors: {len(errors)}")

if __name__ == "__main__": main()
