"""Find known skills in text, using the list in data/skills.json."""
import json
import re
from functools import cache
from pathlib import Path

# Ordinary words too: they count as a skill only when written with a capital letter.
ORDINARY = {"excel", "swift", "spark", "rust", "express", "unity", "blender", "communication", "networking", "statistics", "recruitment"}
# Too common in other senses to find in text; "Golang" is still found.
NEVER_IN_TEXT = {"go"}


@cache
def _index():
    skills = json.loads((Path(__file__).parent / "data" / "skills.json").read_text(encoding="utf-8"))
    names = {alias: skill for skill, aliases in skills.items() for alias in [*aliases, skill.lower()] if len(alias) > 1}
    aliases = "|".join(re.escape(alias) for alias in sorted(names.keys() - NEVER_IN_TEXT, key=len, reverse=True))
    return names, re.compile(rf"(?<![\w+#.-])({aliases})(?![\w+#]|-\w)", re.I)


def find_skills(text):
    """Return the known skills named in the text, in order of first mention."""
    names, pattern = _index()
    found = (match.group(1) for match in pattern.finditer(text))
    return list(dict.fromkeys(names[word.lower()] for word in found if word.lower() not in ORDINARY or word[0].isupper()))


def spellings(skill):
    """Return every way a skill is written, so that "node js" also finds "Node.js" and "NodeJS"."""
    names, _ = _index()
    name = names.get(skill.lower())
    return sorted({skill.lower(), *(alias for alias, owner in names.items() if owner == name and len(alias) > 2)}) if name else [skill.lower()]


def standard_name(skill):
    """Return our name for a skill, or the text itself when we do not know it."""
    return _index()[0].get(skill.strip().lower(), skill.strip())
