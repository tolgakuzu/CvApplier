"""Reproduce the portfolio in a local browser or print the decision trace."""

import argparse
import inspect
import json
from pathlib import Path

from cvapplier.checks import validate_quotes
from cvapplier.pipeline import run

ROOT = Path(__file__).resolve().parent


def render(trace):
    assets = ROOT / "web"
    template = (assets / "page.html").read_text(encoding="utf-8")
    for marker, file in [
        ("STYLE", "style.css"),
        ("ART", "loupe.svg"),
        ("LOGIC", "app.js"),
    ]:
        template = template.replace(
            "@@" + marker + "@@", (assets / file).read_text(encoding="utf-8")
        )
    # Keep job text inside a non-executable JSON block, including </script>.
    payload = json.dumps(
        {**trace, "source": inspect.getsource(validate_quotes)}, ensure_ascii=False
    )
    return template.replace(
        "@@DATA@@",
        payload.replace("&", r"\u0026").replace("<", r"\u003c").replace(">", r"\u003e"),
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--build", action="store_true", help="regenerate the self-contained index.html"
    )
    parser.add_argument("--json", action="store_true", help="print the full trace")
    args = parser.parse_args()
    trace = run()
    if args.build:
        (ROOT / "index.html").write_text(render(trace), encoding="utf-8", newline="\n")
    if args.json:
        print(json.dumps(trace, indent=2))
    else:
        print("CvApplier | Fictional data | No network or email")
        print(
            "Feed: {fetched} listings -> {distinct} distinct -> {assessed} assessed -> {ready} draft".format(
                **trace["flow"]
            )
        )
        for label, case in trace["cases"].items():
            print(
                f"{label:16} {case['response']['match_score']}/10  {case['reason'] or 'Ready for review'}"
            )
        print(
            "Delivery simulation: {first} -> {retry} ({records} record)".format(
                **trace["delivery"]
            )
        )


if __name__ == "__main__":
    main()
