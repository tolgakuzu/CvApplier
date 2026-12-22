"""Build a deterministic, inspectable decision trace for the example feed."""

from copy import deepcopy

from . import checks
from .adapters import evaluate, fixture, load_feed
from .identity import deduplicate
from .ledger import replay

# Small, public example policy. The private desktop configuration is separate.
POLICY = {
    "search": {"screen_out_titles": ["marketing", "recruiting"]},
    "direct": {
        "min_score": 8,
        "strict_shortlist": True,
        "prioritize_english_remote": True,
        "local_cities": ["Heidelberg"],
        "rail_minutes": {"Mannheim": 30},
        "max_minutes": 60,
    },
    "evaluation": {
        "min_score": 8,
        "auto_screens": {
            "german_required": "fluent German",
            "english_ok_markers": "or English",
        },
    },
}


def review(job, result, cv):
    reason = (
        checks.strong_match(job, result, cv, POLICY)
        or checks.location_block(job, result, POLICY["direct"])
        or ("Unresolved requirements" if result.blockers else "")
    )
    # Sample CV facts come from project descriptions. The desktop also
    # accepts skills and other defined fields, see checks.validate_quotes.
    lines = [record["description"] for record in cv["experience"]]
    evidence = [
        {
            "requirement": pair.requirement,
            "fact": pair.cv_fact,
            "posting": pair.requirement in job.description,
            "cv": any(pair.cv_fact in text for text in lines),
        }
        for pair in result.evidence
    ]
    draft = None
    if not reason:
        draft = {
            "candidate": cv["name"],
            "degree": cv["education"][0]["role"],
            "role": job.title,
            "company": job.company,
            "highlights": [e["fact"] for e in evidence if e["posting"] and e["cv"]],
        }
    return {
        "job": job.model_dump(),
        "response": result.model_dump(),
        "evidence": evidence,
        "lines": lines,
        "reason": reason,
        "draft": draft,
    }


def run():
    cv = fixture("cv.json")
    feed = load_feed()
    unique = deduplicate(feed)
    eligible = [job for job in unique if not checks.hard_screen(job, POLICY)]
    cases = {}
    for job in eligible:
        result = evaluate(job, cv)
        cases[job.company] = review(job, result, cv)
        if job.company == "Linden Archive":
            # Hold the model response fixed while removing the supporting line.
            edited = deepcopy(cv)
            edited["experience"] = [
                line for line in edited["experience"] if line["role"] != "Data project"
            ]
            cases["Missing proof"] = review(job, result, edited)
    return {
        "cases": cases,
        "delivery": replay(eligible[0]),
        "flow": {
            "fetched": len(feed),
            "distinct": len(unique),
            "assessed": len(eligible),
            "ready": sum(bool(cases[job.company]["draft"]) for job in eligible),
        },
        "excluded": [
            {"title": job.title, "reason": checks.hard_screen(job, POLICY)}
            for job in unique
            if job not in eligible
        ],
    }
