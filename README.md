# CvApplier

**A Python job matching assistant that checks the evidence behind a recommendation.**

I built CvApplier with AI coding assistance to answer a practical question. If a model gives a job a 9/10, can I trace that score back to the vacancy and my CV?

[Browser demo](index.html) · [Sample data](examples) · [Python rules](cvapplier/checks.py) · [Tests](tests/test_decisions.py)

![CvApplier shows two matching quotes, a 9/10 model assessment and a draft ready for review](docs/preview.png)

## Try it in one minute

Use **Code → Download ZIP**, extract it and open **index.html** in a browser. The single HTML file also works on its own. It includes the artwork, JavaScript and decision traces. No server, account, CV or API key is needed.

1. Open **Compare original texts** and locate the highlighted Python and SQL passages. Then open **View draft**.
2. Choose **Remove SQL evidence**. The simulated model response still says 9/10. The second CV quote is now unsupported, so the draft is blocked.
3. Choose **Below the cutoff**. Both quotes check out, but a score of 7/10 fails the separate score rule.
4. Open **Delivery test**. Simulate a timeout and try the same role again. The second attempt is blocked, and the original record stays unresolved.
5. Open **Engineering** to see the path from four sample postings to one draft and read the actual quote check.

## What the code does

This is an offline edition of my personal desktop project. I selected the matching code and built a reproducible example around it. It contains fictional applicant and vacancy data. The live scheduler, credentials, browser profiles, employer integrations and submission tools are excluded.

| Stage | Implementation |
| --- | --- |
| Read the feed | [HTTPX adapters](cvapplier/adapters.py) use an in-memory transport with local JSON. The example has two versions of the same opening. |
| Remove duplicates | [Identity functions](cvapplier/identity.py) normalize URLs, company names and role titles. The employer version comes first. |
| Screen before scoring | [Eligibility rules](cvapplier/checks.py) check the role, language, hours and location. The example excludes a Berlin hybrid job before the model stage. |
| Parse the assessment | The real Anthropic Python SDK parses a simulated response into [Pydantic models](cvapplier/models.py). No model is contacted. |
| Check evidence | [The decision logic](cvapplier/pipeline.py) requires an 8/10 minimum, confirmed eligibility, suitable work mode, no unresolved blockers and two distinct exact quotes on each side. |
| Prepare a draft | Only supported project excerpts are displayed in the fictional CV draft. The browser replays Python-generated decisions and never submits an application. |
| Test uncertain delivery | [The SQLite simulation](cvapplier/ledger.py) adapts the desktop reservation logic. A database transaction commits before the simulated handoff. A pending or uncertain record prevents a second claim. |

The desktop version also collects live public postings, uses Playwright for browser workflows, generates tailored documents and supports scheduled searches. Its review workflow leaves submission to the applicant. The code here simulates delivery without an SMTP client.

## Reproduce the decisions

Tested with Python 3.13. The standard demo needs only the packages in [requirements.txt](requirements.txt). The first installation downloads dependencies. The examples and tests then work offline.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python demo.py
python -m unittest discover -s tests -v
```

On Windows, use `py -3.13 -m venv .venv` and activate the environment with `.venv\Scripts\Activate.ps1` in PowerShell.

The expected result is **4 postings → 3 distinct roles → 2 assessments → 1 draft**. The missing-evidence scenario reuses the first response with one CV line removed. It tests the original role a second time.

Use `python demo.py --json` for the complete trace. To rebuild the browser demo after changing the example or the web files, run `python demo.py --build`. The test suite checks that the committed HTML agrees with the Python output. The scenario labels and explanations are written for the supplied examples.

### Optional browser checks

```sh
python -m pip install -r requirements-browser.txt
python -m playwright install chromium
python check_browser.py
```

These checks exercise desktop and phone widths, the original text and JSON views, the blocked draft, the delivery simulation and navigation. The browser is offline. The script fails if the page attempts an external request.

## Design trade-offs

- **Format and evidence are different checks.** A valid JSON response can contain invented quotes. Exact matching catches that error, but a quote may still be irrelevant. A person reviews the result.
- **Strict rules can miss suitable roles.** Exact text comparisons can fail on rewording. A normalized company and title may describe two distinct vacancies. Access restrictions and missing posting dates affect coverage.
- **Delivery can remain uncertain.** A timeout does not tell the client whether a server accepted a message. Reserving a role first prevents a repeat attempt at the cost of manual reconciliation if the process crashes.
- **A score is a fit estimate.** The model has no information about the candidate pool or the employer’s eventual hiring decision.
