"""Write 20+ local copies of application form layouts to web/e2e/forms/, each field with the value it should get.

The layouts follow how Greenhouse, Lever and Ashby build their forms. The questions and people are invented for tests.
"""
import html
import json
from pathlib import Path

TARGET = Path(__file__).parents[1] / "web" / "e2e" / "forms"
FACTS = {
    "full_name": "Asha Devi Test", "email": "asha@example.test", "phone": "+91 98765 43210", "city": "Ahmedabad",
    "linkedin": "https://linkedin.com/in/asha-test", "github": "https://github.com/asha-test", "website": "",
    "skills": ["Python"], "studies": [{"course": "B.Tech", "school": "Test University", "end_year": 2027, "result": ""}],
    "work": [], "projects": [], "years_of_experience": None, "available_from": "", "level": "student", "wants_paid_only": False,
}
NOTE = "I would like to join your team."
ANSWERS = [{"question": "Why are you interested in this role?", "answer": "I enjoy working with data."}]
PDF = "JVBERi0xLjQKJSVFT0YK"
F = FACTS
# (label, kind, expected value). An empty value means that the field must stay blank.
NAMES = [("First Name *", "text", "Asha Devi"), ("Last Name *", "text", "Test")]
FULL = [("Full name✱", "text", F["full_name"])]
REACH = [("Email *", "email", F["email"]), ("Phone", "tel", F["phone"])]
RESUME = [("Resume/CV *", "file", "asha.pdf")]
LINKS = [("LinkedIn Profile", "url", F["linkedin"]), ("GitHub URL", "text", F["github"])]
SETS = {
    "basic": [*REACH, *RESUME],
    "links": [*REACH, *RESUME, ("Preferred First Name", "text", "Asha Devi"), *LINKS, ("Website", "url", "")],
    "study": [*REACH, ("University", "text", "Test University"), ("Expected graduation year", "number", "2027"), ("Degree", "text", "B.Tech")],
    "other-people": [*REACH, ("Emergency contact name", "text", ""), ("Emergency contact phone", "tel", ""), ("Reference email", "email", ""),
                     ("Name of employee who referred you", "text", ""), ("Father's name", "text", "")],
    "private": [*REACH, ("Date of birth", "text", ""), ("Expected CTC", "text", ""), ("PAN number", "text", ""), ("Password", "password", ""),
                ("Gender", "select:Woman|Man|Prefer not to say", ""), ("Do you need visa sponsorship?", "radio:Yes|No", "")],
    "questions": [*REACH, ("Why are you interested in this role?", "textarea", ANSWERS[0]["answer"]), ("What is your favourite tool and why?", "textarea", ""),
                  ("Cover letter", "textarea", NOTE), ("How did you hear about us?", "text", ""), ("Current company", "text", "")],
    "choices": [*REACH, ("City", "select:Mumbai|Ahmedabad|Pune", "Ahmedabad"), ("Notice period", "select:None|One month", ""),
                ("I agree to the privacy notice", "checkbox", ""), ("Photo", "file", "")],
}


def field(index, label, kind, expected):
    kind, _, choices = kind.partition(":")
    name = f"question_{index}"
    expect = f'data-expect="{html.escape(expected, quote=True)}"'
    text = html.escape(label)
    if kind == "radio":
        inner = "".join(f'<label><input type="radio" name="{name}" value="{c}">{c}</label>' for c in choices.split("|"))
        return f"<fieldset><legend>{text}</legend>{inner}</fieldset>"
    if kind == "checkbox":
        return f'<label><input type="checkbox" name="{name}">{text}</label>'
    if kind == "select":
        inner = '<option value="">Select...</option>' + "".join(f"<option>{c}</option>" for c in choices.split("|"))
        # A select's value is the option's text here.
        return f'<label for="{name}">{text}</label><select id="{name}" name="{name}" {expect}>{inner}</select>'
    if kind == "textarea":
        return f'<label for="{name}">{text}</label><textarea id="{name}" name="{name}" {expect}></textarea>'
    return f'<label for="{name}">{text}</label><input type="{kind}" id="{name}" name="{name}" {expect}>'


def lever_field(index, label, kind, expected):
    """Lever wraps the field in its label, with the text in a child element."""
    if kind in ("text", "email", "tel", "url", "number", "file", "password"):
        return (f'<label><div class="application-label">{html.escape(label)}</div><div class="application-field">'
                f'<input type="{kind}" name="field{index}" data-expect="{html.escape(expected, quote=True)}"></div></label>')
    return field(index, label, kind, expected)


def ashby_field(index, label, kind, expected):
    """Ashby names fields through aria-labelledby in many places."""
    if kind in ("text", "email", "tel", "url", "number"):
        return (f'<div id="label{index}">{html.escape(label)}</div><input type="{kind}" name="f{index}" aria-labelledby="label{index}" '
                f'data-expect="{html.escape(expected, quote=True)}">')
    return field(index, label, kind, expected)


def main():
    TARGET.mkdir(parents=True, exist_ok=True)
    for old in TARGET.glob("*.html"):
        old.unlink()
    for prefix, draw, names in (("gh", field, NAMES), ("lv", lever_field, FULL), ("ab", ashby_field, FULL)):
        for name, fields in SETS.items():
            body = "\n".join(draw(i, *entry) for i, entry in enumerate([*names, *fields]))
            page = f'''<!doctype html>
<meta charset="utf-8"><title>Test form</title>
<form onsubmit="document.title='SUBMITTED'; return false">
{body}
<button type="submit">Submit application</button>
</form>
'''
            (TARGET / f"{prefix}-{name}.html").write_text(page, encoding="utf-8", newline="\n")
    request = {"type": "rolevani:fill", "facts": FACTS, "note": NOTE, "answers": ANSWERS, "resume": {"name": "asha.pdf", "base64": PDF}}
    (TARGET / "request.json").write_text(json.dumps(request, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(len(list(TARGET.glob("*.html"))), "forms")


if __name__ == "__main__":
    main()
