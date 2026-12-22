"""Location and language detection from the Germany workflow."""

import re

COUNTRY = re.compile(r"\b(?:Germany|Deutschland)\b", re.IGNORECASE)


REMOTE = re.compile(
    r"\b(?:(?:fully|completely|entirely|full|vollständig|komplett|ausschließlich|rein|"
    r"100\s*(?:%|percent|Prozent))[\s\-–]*(?:remote|home[- ]?office)|"
    r"(?:fully|entirely|100\s*%|komplett|vollständig)\s+(?:work(?:ing)? from home|von (?:zu\s?hause|daheim)(?: aus)?)|"
    r"(?:work(?:ing)?|arbeiten?) (?:remotely |from home )?(?:from )?anywhere (?:within|in) Germany|"
    r"(?:ortsunabhängig|standortunabhängig) (?:in ganz Deutschland|innerhalb Deutschlands)|"
    r"(?:deutschlandweit|bundesweit) (?:aus dem |von zu hause im )?home[- ]?office|"
    r"remote[\s\-–]*only|100\s*%\s*im home[- ]?office|remote\s*\(100\s*%\)|"
    r"(?:work|working|remote|arbeiten|arbeite)\s+(?:remotely\s+)?(?:from\s+)?anywhere (?:in|within) Germany|"
    r"(?:fully )?remote\s+(?:from |within |across |throughout )(?:all (?:of )?)?Germany|"
    r"remote(?:ly)?(?: work)? (?:in |throughout )?\(?Germany[- ]wide\)?|"
    r"remote (?:work )?in Germany\b|remote (?:from )?anywhere in Germany|"
    r"(?:deutschlandweit|bundesweit)\s+(?:im\s+)?(?:remote|home[- ]?office)|"
    r"remote\s+(?:in ganz Deutschland|deutschlandweit|bundesweit)|"
    r"(?:von )?überall (?:in|aus) Deutschland (?:aus )?(?:arbeiten|remote)|"
    r"(?:remote|home[- ]?office)\s*\((?:GER/AT|Deutschland|Germany)\))(?=\W|$)",
    re.IGNORECASE,
)


CONFLICT = re.compile(
    r"\b(?:not|never|no|kein\w*|nicht|can't|cannot)(?:\s+[\w'-]+){0,3}\s+"
    r"(?:(?:100\s*%|vollständig|fully|completely)[\s-]*)?(?:remote|home[- ]?office)\b|"
    r"(?:remote|home[- ]?office)(?: work| arbeiten| working)? (?:is |ist )?(?:not (?:possible|allowed|available)|nicht möglich)|"
    r"\b(?:Arbeitsmodell hybrid|hybrid (?:only|role|position|model|schedule|working model)|hybridpflicht|präsenzpflicht|"
    r"on[- ]site (?:presence )?(?:required|mandatory)|mandatory (?:on[- ]site|office)|"
    r"(?:must|expected to|required to) (?:work|be|come) (?:from |in |to )?(?:the |our )?(?:office|on[- ]site)|"
    r"(?:one|two|three|four|five|[1-5]) (?:days?|tage?) (?:per |a |pro )?(?:week|woche|month|monat) (?:in (?:the |our )?office|on[- ]site|im büro|vor ort)|"
    r"remote (?:only )?(?:within |in |from )?(?:the )?(?:US(?:A)?|UK|United States|United Kingdom|Austria|Switzerland|Österreich|Schweiz)\b|"
    r"(?:UK|US|USA|United States|United Kingdom|Austria|Switzerland|Österreich|Schweiz)[ -]only)\b",
    re.IGNORECASE,
)


ENGLISH_OK = re.compile(
    r"\b(?:english[- ]speaking (?:team|company|environment)|(?:our )?(?:working|company|team|business|corporate) language is english|"
    r"(?:work|communicate) in English|English (?:is |as )?(?:the |our )?(?:working|company|team|corporate) language|"
    r"english (?:alone )?is (?:sufficient|enough)|english or german|german or english|"
    r"(?:no )?german(?: (?:language )?(?:skills|knowledge))? (?:is |are )?(?:optional|not (?:required|necessary)|(?:only )?a (?:plus|bonus)|nice to have)|"
    r"no german (?:is )?(?:needed|required)|englisch als (?:unsere )?arbeitssprache|"
    r"englisch oder deutsch|deutsch oder englisch|deutsch(?:kenntnisse)? (?:ist |sind )?(?:nicht erforderlich|optional|ein plus|von vorteil))\b",
    re.IGNORECASE,
)


ENGLISH_WORDS = re.compile(
    r"\b(?:your|you|our|we|the|and|with|for|working|will|have|are|teamwork|experience|skills|who|what)\b",
    re.IGNORECASE,
)


GERMAN_WORDS = re.compile(
    r"\b(?:du|dein\w*|wir|und|der|das|die|mit|für|sind|uns\w*|haben|bist|kannst|erfahrung|kenntnisse)\b",
    re.IGNORECASE,
)


def fully_remote(title, description, location=""):
    text = " ".join(f"{title}. {description}".split())
    if CONFLICT.search(text) or re.search(
        r"\b(?:after (?:an? |successful )?on[- ]?boarding|nach (?:der |einer )?einarbeitung)\b",
        text,
        re.IGNORECASE,
    ):
        return False
    if CONFLICT.search(location):
        return False
    if REMOTE.search(text):
        return True
    # Dedicated employer location fields can list a remote option alongside offices.
    return bool(
        re.search(
            r"(?:^|[,;|]\s*)(?:(?:Germany|Deutschland)\s*(?:[–-]\s*remote|\(remote\))|remote\s*(?:[–-]\s*(?:Germany|Deutschland)|\((?:GER/AT|Deutschland|Germany)\)))\s*$",
            location,
            re.IGNORECASE,
        )
    )


def remote_job(job):
    return fully_remote(job.title, job.description, job.location)


def english_priority(title, description):
    """Order by working-language evidence. A translated title alone proves nothing."""
    if ENGLISH_OK.search(description):
        return 3
    en = len(ENGLISH_WORDS.findall(description))
    de = len(GERMAN_WORDS.findall(description))
    if en >= 6 and en > 2 * de:
        return 2
    if de < 5 and re.search(
        r"\b(?:working student|student assistant|student researcher|master'?s? thesis)\b",
        title,
        re.IGNORECASE,
    ):
        return 1
    return 0


def german_without_english_option(description):
    """Avoid spending credits on long German ads with no English evidence at all."""
    de = len(GERMAN_WORDS.findall(description))
    return (
        de >= 18
        and de > 2 * len(ENGLISH_WORDS.findall(description))
        and not ENGLISH_OK.search(description)
        and not re.search(r"englisch|english", description, re.IGNORECASE)
    )
