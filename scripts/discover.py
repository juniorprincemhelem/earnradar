#!/usr/bin/env python3
"""Daily, no-key opportunity discovery for EarnRadar."""
import json, re, urllib.request
from datetime import datetime, timezone
from pathlib import Path

SOURCES = [
    ("Remote OK", "https://remoteok.com/api", "https://remoteok.com"),
    ("Jobicy", "https://jobicy.com/api/v2/remote-jobs?count=50", "https://jobicy.com"),
    ("Himalayas", "https://himalayas.app/jobs/api", "https://himalayas.app/jobs"),
]
KEYWORDS = [
    "video editor", "video editing", "motion designer", "motion graphics",
    "graphic designer", "graphic design", "illustrator", "brand designer",
    "social media", "content creator", "content writer", "copywriter",
    "creative writer", "writer", "editor", "marketing", "community manager",
    "ai trainer", "prompt engineer", "generative ai", "web3", "crypto",
    "blockchain", "creator", "ugc", "youtube", "tiktok", "short form"
]
SKILLS = {
    "Video editing": ["video editor", "video editing", "motion designer", "motion graphics", "youtube", "tiktok", "short form"],
    "Graphic design": ["graphic designer", "graphic design", "illustrator", "brand designer"],
    "AI content": ["ai trainer", "prompt engineer", "generative ai", "ugc", "content creator"],
    "Writing": ["content writer", "copywriter", "creative writer", "writer", "editor"],
    "Marketing / community": ["social media", "marketing", "community manager", "creator"],
    "Web3": ["web3", "crypto", "blockchain"],
}
def get(url):
    req = urllib.request.Request(url, headers={"User-Agent":"EarnRadar/1.0 (daily public-feed reader)"})
    with urllib.request.urlopen(req, timeout=25) as r:
        return json.loads(r.read().decode("utf-8", "replace"))
def text(v):
    if isinstance(v, list): return " ".join(map(str,v))
    return str(v or "")
def norm(raw, source, base):
    title = text(raw.get("title") or raw.get("position") or raw.get("name")).strip()
    company = text(raw.get("company") or raw.get("company_name") or raw.get("organization")).strip()
    url = text(raw.get("url") or raw.get("job_url") or raw.get("applicationLink") or raw.get("link")).strip()
    desc = text(raw.get("description") or raw.get("excerpt") or raw.get("summary"))
    tags = text(raw.get("tags") or raw.get("skills") or raw.get("category"))
    location = text(raw.get("location") or raw.get("candidate_required_location") or raw.get("locationRestriction") or raw.get("region"))
    combined = " ".join([title, tags]).lower()
    if not title or not url or not url.startswith("http"): return None
    matches = [label for label, words in SKILLS.items() if any(w in combined for w in words)]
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
        "eligibility": "Nigeria / Africa / worldwide" if any(w in loc for w in ["worldwide", "global", "anywhere", "all countries", "africa", "nigeria", "emea"]) else "Not specified — verify Nigeria eligibility",
        "salary": text(salary), "published": text(date),
        "categories": matches, "rewardType": "Cash / salary (verify listing)",
        "description": re.sub(r"<[^>]+>", " ", desc)[:360].strip(),
        "discoveredAt": datetime.now(timezone.utc).isoformat()
    }
def main():
    found, errors = [], []
    for source, endpoint, base in SOURCES:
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
    unique = {}
    for item in found:
        key = re.sub(r"[^a-z0-9]", "", item["title"].lower()+item["company"].lower())
        if key and key not in unique: unique[key] = item
    listings = sorted(unique.values(), key=lambda x: x.get("published",""), reverse=True)[:150]
    output = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "count": len(listings), "sourcesChecked": len(SOURCES),
        "sourceErrors": errors, "opportunities": listings
    }
    Path("opportunities.json").write_text(json.dumps(output, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")
    print(f"Saved {len(listings)} matched opportunities; source errors: {len(errors)}")
if __name__ == "__main__": main()
