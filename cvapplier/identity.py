"""Posting identity and deduplication from CvApplier."""

import re
import unicodedata
from urllib.parse import parse_qsl, urlencode, urlsplit


def canonical(url):
    u = urlsplit(url)
    host = (u.hostname or "").lower().removeprefix("www.")
    if host.endswith("linkedin.com") and "/jobs/view/" in u.path:
        number = re.search(r"(\d{6,})/?$", u.path)
        if number:
            return "linkedin.com/jobs/view/" + number.group(1)
    params = sorted(
        (k, v)
        for k, v in parse_qsl(u.query)
        if not re.fullmatch(
            r"utm_.*|referrer|trackingId|trk|source|src|lang|language|gh_src|fbclid|gclid",
            k,
            re.IGNORECASE,
        )
    )
    return host + u.path.rstrip("/") + ("?" + urlencode(params) if params else "")


def role_key(company, title):
    def compact(text):
        return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", text.casefold()))

    company = company.replace("˚", "°")
    company = re.sub(r"\b(?:gmbh|ag|se|kg|mbh|co|inc|ltd)\b", "", company.casefold())
    title = re.sub(
        r"\b[mwfdx](?:\s*[/|*]\s*[mwfdx]){1,4}\b|\ball genders\b", "", title.casefold()
    )
    title = re.sub(r"\b(?:werkstudent(?:in)?|working student)\b", "student", title)
    return compact(company) + "|" + compact(title)


def deduplicate(jobs):
    """Direct employer records are passed first and take precedence over board copies."""
    kept = []
    urls = set()
    titles = set()
    descriptions = set()
    for job in jobs:
        key = role_key(job.company, job.title)
        url = canonical(job.url)
        text = re.sub(r"\s+", " ", job.description).strip().casefold()
        if url in urls or key in titles or (len(text) > 450 and text in descriptions):
            continue
        urls.add(url)
        titles.add(key)
        descriptions.add(text)
        kept.append(job)
    return kept
