"""Find Indian cities and remote work in location text."""
import json
import math
import re
from dataclasses import dataclass
from functools import cache
from pathlib import Path

INDIA = re.compile(r"\b(india|ind|bharat)\b", re.IGNORECASE)
REMOTE = re.compile(r"\b(remote|work from home|wfh|anywhere|distributed|home[- ]based)\b", re.IGNORECASE)
HYBRID = re.compile(r"\bhybrid\b", re.IGNORECASE)
OPEN_REGIONS = {"", "all countries", "global", "globally", "worldwide", "international", "apac", "asia", "asia pacific"}
FILLER = re.compile(
    r"\b(remote|work from home|wfh|anywhere|distributed|home[- ]based|hybrid|fully|first|friendly|position|job|"
    r"role|office|in the world|or|and|the|region|based|only)\b",
    re.IGNORECASE,
)
EARTH_RADIUS_KM = 6371


@dataclass(frozen=True)
class City:
    name: str
    state: str
    lat: float
    lon: float
    population: int


@cache
def city_index():
    """Map each lower-case name and alias to its largest city, plus "name, state" for repeated names."""
    index = {}
    for row in json.loads((Path(__file__).parent / "data" / "cities.json").read_text(encoding="utf-8")):
        city = City(row["name"], row["state"], row["lat"], row["lon"], row["population"])
        for name in [row["name"].lower(), *row.get("aliases", [])]:
            index.setdefault(name, city)
        index[f"{row['name']}, {row['state']}".lower()] = city
    return index


# Goa and the like are states without a city of the same name; Delhi and Chandigarh are read as cities first.
STATE_NAMES = {"tamilnadu": "Tamil Nadu", "orissa": "Odisha", "uttaranchal": "Uttarakhand", "telengana": "Telangana",
               "kashmir": "Jammu and Kashmir", "j&k": "Jammu and Kashmir", "andaman": "Andaman and Nicobar"}


@cache
def state_index():
    return {city.state.lower(): city.state for city in city_index().values()} | STATE_NAMES


def city_label(city):
    """Name the state too when a larger city has the same name."""
    return city.name if city_index()[city.name.lower()] == city else f"{city.name}, {city.state}"


# Indian names that also exist abroad, such as "Salem, Oregon" and "Hyderabad, Pakistan".
ABROAD = re.compile(
    r"^[a-z .-]{0,20},\s*(alabama|alaska|arizona|arkansas|california|colorado|connecticut|delaware|florida|georgia|idaho|illinois|indiana|"
    r"iowa|kansas|kentucky|louisiana|maine|maryland|massachusetts|michigan|minnesota|mississippi|missouri|montana|nebraska|nevada|"
    r"new hampshire|new jersey|new mexico|new york|north carolina|north dakota|ohio|oklahoma|oregon|pennsylvania|rhode island|"
    r"south carolina|south dakota|tennessee|texas|utah|vermont|virginia|washington|west virginia|wisconsin|wyoming|ontario|"
    r"united states|usa|us|u\.s\.a?\.?|canada|united kingdom|uk|england|pakistan|bangladesh|nepal|sri lanka|thailand|malaysia|indonesia|"
    r"philippines|vietnam|china|japan|singapore|australia|new zealand|south africa|nigeria|kenya|egypt|uae|united arab emirates|"
    r"saudi arabia|qatar|kuwait|oman|bahrain|germany|france|spain|portugal|italy|ireland|netherlands|poland|romania|turkey|brazil|"
    r"mexico|argentina|trinidad( and tobago)?)\b")


@cache
def _city_pattern():
    names = sorted(city_index(), key=len, reverse=True)
    return re.compile(r"(?<![a-z])(" + "|".join(map(re.escape, names)) + r")(?![a-z])")


def find_cities(text):
    found = []
    tidy = " ".join(text.lower().split()).replace(" ,", ",")
    for match in _city_pattern().finditer(tidy):
        if ABROAD.search(tidy[match.end():]):
            continue
        city = city_index()[match.group(1)]
        if city not in found:
            found.append(city)
    return found


def distance_km(lat1, lon1, lat2, lon2):
    lat1, lon1, lat2, lon2 = map(math.radians, (lat1, lon1, lat2, lon2))
    half = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * EARTH_RADIUS_KM * math.asin(math.sqrt(half))


@dataclass(frozen=True)
class Location:
    cities: tuple
    in_india: bool
    open_remote: bool

    @property
    def suits_india(self):
        return self.in_india or self.open_remote


def read_location(texts, country="", remote=False):
    """Decide whether someone in India could take the job.

    A remote job tied to another country does not count. One that names no country does, and stays
    marked as open_remote so that the page can say the country was not stated.
    """
    cities, in_india, open_remote = [], country.upper() in {"IN", "INDIA", "IND"}, False
    names_elsewhere = names_region = False
    for index, text in enumerate(texts):
        names_india = bool(INDIA.search(text)) or in_india or bool(ONLY_A_STATE.fullmatch(text.strip()) and not country)
        # Some Indian city names also exist abroad. The country belongs to the first place, and others may be elsewhere.
        found = find_cities(text) if names_india or not country or index else []
        found = [city for city in found if names_india or _only_places(text, city)]
        cities += [city for city in found if city not in cities]
        in_india = in_india or names_india or bool(found)
        rest = " ".join(re.sub(r"[^a-z ]+", " ", FILLER.sub(" ", text.lower())).split())
        if rest not in OPEN_REGIONS:
            names_elsewhere = True
        elif REMOTE.search(text) or remote:
            open_remote = True
            names_region = names_region or bool(rest) or "anywhere" in text.lower()
    # "Remote" beside "Boise, Idaho" means remote from Idaho, unless an entry says "Global" or "Asia".
    # A country given beside a bare "Remote" is where the person must be.
    open_remote = open_remote and (names_region or not (names_elsewhere or country))
    return Location(tuple(cities), in_india, open_remote and not in_india)


INDIAN_STATE = re.compile(
    r"\b(andhra pradesh|assam|bihar|chhattisgarh|delhi|goa|gujarat|haryana|himachal pradesh|jharkhand|karnataka|"
    r"kerala|madhya pradesh|maharashtra|odisha|punjab|rajasthan|tamil nadu|telangana|uttar pradesh|uttarakhand|"
    r"west bengal|ka|mh|ts|tn|gj|hr|up|dl|wb|kl)\b"
)
LARGE_CITY = 250_000
# Punjab is left out, because Pakistan has one too.
ONLY_A_STATE = re.compile(
    r"(andhra pradesh|assam|bihar|chhattisgarh|goa|gujarat|haryana|himachal pradesh|jharkhand|karnataka|kerala|madhya pradesh|"
    r"maharashtra|odisha|rajasthan|tamil nadu|telangana|uttar pradesh|uttarakhand|west bengal)", re.I)


def _only_places(text, city):
    """Without the word India, trust a city only when it is large or its state is named."""
    return city.population >= LARGE_CITY or bool(INDIAN_STATE.search(text.lower()))


def read_workplace(declared, texts):
    """Return remote, hybrid, office or None when the listing does not say."""
    declared = re.sub(r"[^a-z]", "", (declared or "").lower())
    if declared in {"remote", "hybrid"}:
        return declared
    joined = " ".join(texts)
    if HYBRID.search(joined):
        return "hybrid"
    if REMOTE.search(joined):
        return "remote"
    return "office" if declared in {"onsite", "office"} else None
