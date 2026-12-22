"""The same eligibility and evidence rules used by the desktop application."""

import re

from .focus import german_without_english_option, remote_job

MAX_DESCRIPTION_CHARS = 12_000
STUDENT = re.compile(
    r"werkstudent|werkstudierende|working[- ]student|work student|student (?:software (?:developer|engineer)|engineer|assistant|researcher|trainee|worker|employee|developer)|hiwi|"
    r"studentisch|hilfskraft|master(?:arbeit|.?s?\s*thesis)|abschlussarbeit",
    re.IGNORECASE,
)
CLOSED = re.compile(
    r"applications? (?:are )?(?:closed|no longer accepted)|no longer (?:available|accepting applications)|"
    r"position (?:has been|is) filled|stelle (?:ist )?(?:bereits )?besetzt|nicht mehr verfügbar",
    re.IGNORECASE,
)


def hard_screen(job, config):
    if CLOSED.search(job.description):
        return "Closed listing"
    if re.search(
        r"speculative application|initiativbewerbung|mechatronics|fixed income|customer success|pension products|rentenversicherungsprodukte|"
        r"chemical processes|microreaction|electrolyte additives|flow batteries|flow chemistry|reaktortechnologie|reaktionstechnik|elektrolyt|faserverbund",
        job.title,
        re.IGNORECASE,
    ):
        return "Outside targeted software vacancies"
    if job.market != "germany" or not STUDENT.search(job.title):
        return "Outside student search"
    if any(
        re.search(rx, job.title, re.IGNORECASE)
        for rx in config["search"]["screen_out_titles"]
    ):
        return "Excluded role"
    if config["direct"].get("strict_shortlist"):
        # The example policy checks for an explicit English alternative.
        if re.search(
            r"\b(?:(?:fehlerfrei|stilsicher|verhandlungssicher)\w*\s+(?:schriftlich\w*\s+)?(?:ausdrucksform|kommunikation|texte?|ausdrucksweise)\s+(?:in|auf)\s+deutsch|"
            r"(?:fluent|professional|excellent|strong|native|proficient|business.level)\s+(?:written and spoken |spoken and written |written |spoken )german|"
            r"(?:sehr |mindestens )?(?:gut|fließend|exzellent|verhandlungssicher|sicher|fundiert|hervorragend)\w*"
            r"(?:\s+auf){0,2}\s+deutsch(?:\s*-\s*und\s*englisch)?(?:kenntnisse)?|"
            r"(?:fluent|good|excellent|advanced|proficient|business.level|native|strong|fluency|proficiency)(?:\s+(?:command|knowledge)\s+of|\s+in)?\s+german|"
            r"(?:german|deutsch(?:kenntnisse)?)\b[^.;\n]{0,20}\b(?:b1|b2|c1|c2|fluent|required)|"
            r"deutscher sprache.{0,35}(?:b1|b2|c1|c2)|(?:b1|b2|c1|c2)\s+(?:german|deutsch))\b(?!\s*(?:or english|oder englisch|is (?:a plus|optional)|von Vorteil|wünschenswert))",
            job.description,
            re.IGNORECASE,
        ) and not re.search(
            r"(?:no )?german(?: (?:language )?(?:skills|knowledge))? (?:is |are )?not required|no german (?:is )?required|deutsch(?:kenntnisse)? (?:ist |sind )?nicht erforderlich|english (?:alone )?is sufficient|english or german",
            job.description,
            re.IGNORECASE,
        ):
            return "German above profile"
        if re.search(
            r"\b(?:minimum|min\.|at least|mindestens)\s*(?:2[1-9]|[3-9]\d)\s*(?:hours|h\b|stunden)",
            job.description,
            re.IGNORECASE,
        ):
            return "Minimum hours above profile"
        if commute(job, config["direct"])[0] in (
            "outside",
            "review",
        ) and not remote_job(job):
            return "Work location unconfirmed"
    if config["direct"].get(
        "prioritize_english_remote"
    ) and german_without_english_option(job.description):
        return "German posting without English-language evidence"
    rules = config["evaluation"]["auto_screens"]
    if re.search(
        rules["german_required"], job.description, re.IGNORECASE
    ) and not re.search(rules["english_ok_markers"], job.description, re.IGNORECASE):
        return "German requirement beyond current profile"
    if commute(job, config["direct"])[0] == "outside" and not remote_job(job):
        return "Outside the configured rail area"
    return ""


def commute(job, settings):
    city = job.location.strip().casefold()
    if city in {c.casefold() for c in settings["local_cities"]}:
        return "local", "Local"
    minutes = {
        c.casefold(): v for c, v in settings.get("rail_minutes", {}).items()
    }.get(city)
    if minutes is None:
        return "outside", "Outside mapped routes · requires fully remote work"
    limit = settings.get("max_minutes", 120)
    if minutes > limit:
        return "outside", f"Over {limit} min · requires fully remote work"
    desc = f"Approx. {minutes} min by rail · check local connections"
    if city in {c.casefold() for c in settings.get("review_commute", [])}:
        return "review", desc + " · route needs review"
    return "rail", desc


def strong_match(job, ev, cv, config):
    settings = config["direct"]
    cutoff = max(8, settings["min_score"], config["evaluation"]["min_score"])
    if not cutoff <= ev.match_score <= 10:
        return f"Below {cutoff}/10 threshold or invalid score"
    if hard_screen(job, config):
        return hard_screen(job, config)
    if not ev.all_mandatory_met or ev.language_requirement != "english_ok":
        return "Mandatory criteria or working language unconfirmed"
    if len(job.description) > MAX_DESCRIPTION_CHARS:
        return "Only part of this posting was scored"
    return validate_quotes(job, ev, cv)


def location_block(job, ev, settings):
    local = commute(job, settings)[0] in ("local", "rail")
    if ev.work_mode == "unclear":
        return "Working arrangements unclear"
    if not local and not (ev.work_mode == "fully_remote_germany" and remote_job(job)):
        return "Commute or remote eligibility needs review"
    return ""


def validate_quotes(job, ev, cv):
    # Validate quotes against real CV fields, never against LLM paraphrases.
    facts = [s for s in cv["skills"] if not re.match(r"English|German|Turkish", s)] + [
        v
        for section in ("experience", "education")
        for record in cv[section]
        for k, v in record.items()
        if k in ("role", "description", "highlights") and isinstance(v, str)
    ]
    pairs = [
        (x.requirement.strip().casefold(), x.cv_fact.strip().casefold())
        for x in ev.evidence
        if len(x.cv_fact.strip()) >= 3
        and len(x.requirement.strip()) >= 3
        and x.requirement in job.description
        and any(x.cv_fact in v for v in facts)
    ]
    if len({p[0] for p in pairs}) < 2 or len({p[1] for p in pairs}) < 2:
        return "Fewer than two traceable CV matches"
    return ""
