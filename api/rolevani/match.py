"""Score a listing against a confirmed profile with fixed rules. The parts always add up to the total."""
import re

from .places import city_index, distance_km
from .skills import find_skills, standard_name

SKILL_POINTS, LEVEL_POINTS, PLACE_POINTS, PAY_POINTS = 60, 20, 15, 5
NEAR_KM = 50
YEARS = re.compile(r"\b(\d{1,2})\s*(?:\+|-|to|–)?\s*(?:\d{1,2})?\s*\+?\s*(?:years?|yrs?)\b[^.\n]{0,40}\bexperience\b", re.I)
BATCH = re.compile(r"\b(?:batch(?:es)?|graduat(?:ing|es?|ion)|pass(?:ing)?[ -]?out)\b[^.\n]{0,40}", re.I)


def match(facts, listing):
    """Return {score, parts, missing, blockers}. A part the listing does not state is left out of the score."""
    text = f"{listing['title']}\n{listing['description']}"
    parts, blockers = [], []

    wanted = find_skills(text)
    has = {standard_name(skill).lower() for skill in facts.skills}
    matched = [skill for skill in wanted if skill.lower() in has]
    missing = [skill for skill in wanted if skill.lower() not in has]
    if wanted:
        parts.append(_part("Skills", SKILL_POINTS * len(matched) / len(wanted), SKILL_POINTS,
                           f"You have {len(matched)} of the {len(wanted)} skills it names" + (f": {', '.join(matched[:8])}" if matched else "")))

    years = [int(found.group(1)) for found in YEARS.finditer(text)]
    needed = min(years) if years else None
    level = listing["level"]
    if needed is not None and facts.years_of_experience is not None:
        enough = facts.years_of_experience >= needed
        parts.append(_part("Experience", LEVEL_POINTS if enough else 0, LEVEL_POINTS,
                           f"It asks for {needed} years, you have {facts.years_of_experience:g}"))
        if not enough and needed - facts.years_of_experience >= 1:
            blockers.append(f"It asks for at least {needed} years of experience.")
    elif level and facts.level:
        suits = facts.level == "experienced" if level == "experienced" else facts.level in ("student", "fresher")
        parts.append(_part("Experience", LEVEL_POINTS if suits else 0, LEVEL_POINTS,
                           "The level suits you" if suits else "It is for a different level"))
        if level == "experienced" and not suits:
            blockers.append("It is for experienced people.")

    if listing["workplace"] == "remote":
        parts.append(_part("Place", PLACE_POINTS, PLACE_POINTS, "It is remote"))
    elif facts.city and listing["cities"]:
        home = city_index()[facts.city.lower()]
        places = [city_index()[name.lower()] for name in listing["cities"] if name.lower() in city_index()]
        if places:
            nearest = min(distance_km(home.lat, home.lon, place.lat, place.lon) for place in places)
            parts.append(_part("Place", PLACE_POINTS if nearest <= NEAR_KM else 0, PLACE_POINTS,
                               f"It is {round(nearest)} km from {facts.city}"))

    if facts.wants_paid_only and listing["pay_status"] != "unstated":
        paid = listing["pay_status"] == "paid"
        parts.append(_part("Pay", PAY_POINTS if paid else 0, PAY_POINTS, "It is paid" if paid else "It is unpaid"))
        if not paid:
            blockers.append("It is unpaid, and you want paid work only.")

    batch_years = {int(year) for found in BATCH.finditer(text) for year in re.findall(r"\b20[2-3]\d\b", found.group())}
    own_years = {study.end_year for study in facts.studies if study.end_year}
    if batch_years and own_years and not batch_years & own_years:
        blockers.append(f"It names the {', '.join(map(str, sorted(batch_years)))} batch.")

    possible = sum(part["of"] for part in parts)
    return {
        "score": round(100 * sum(part["points"] for part in parts) / possible) if possible else None,
        "parts": parts, "missing": missing[:12], "blockers": blockers,
    }


def _part(name, points, of, reason):
    return {"name": name, "points": round(points, 1), "of": of, "reason": reason}
