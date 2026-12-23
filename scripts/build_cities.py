"""Build the offline list of Indian cities from GeoNames (CC BY 4.0).

Download IN.zip and admin1CodesASCII.txt from https://download.geonames.org/export/dump/, then run:
python scripts/build_cities.py IN.zip admin1CodesASCII.txt api/rolevani/data/cities.json
"""
import csv
import io
import json
import re
import sys
import zipfile
from pathlib import Path

MIN_POPULATION = 40_000
ALWAYS_INCLUDE = {"Gandhinagar", "Greater Noida", "Manesar", "Manipal", "Navi Mumbai", "Pilani", "Sriperumbudur"}
# Areas inside or beside a larger city that job adverts name on their own.
EXTRA_NAMES = {
    "Bengaluru": ["bangalore", "bengalooru", "blr", "electronic city", "whitefield", "koramangala", "hsr layout"],
    "Mumbai": ["bombay", "andheri", "bandra", "bkc", "powai", "goregaon"],
    "Gurugram": ["gurgaon"],
    "New Delhi": ["delhi", "delhi ncr", "ncr", "new delhi"],
    "Ahmedabad": ["ahmadabad", "amdavad"],
    "Hyderabad": ["hitec city", "gachibowli", "secunderabad"],
    "Vadodara": ["baroda"],
    "Kochi": ["cochin", "ernakulam"],
    "Thiruvananthapuram": ["trivandrum"],
    "Chennai": ["madras"],
    "Kolkata": ["calcutta"],
    "Gandhinagar": ["gift city"],
    "Mysuru": ["mysore"],
    "Prayagraj": ["allahabad"],
    "Visakhapatnam": ["vizag", "vishakhapatnam"],
    "Bhubaneswar": ["bhubaneshwar"],
    "Puducherry": ["pondicherry"],
    "Mangaluru": ["mangalore"],
    "Panaji": ["panjim", "goa"],
    "Aurangabad": ["chhatrapati sambhajinagar", "sambhajinagar"],
    "Navi Mumbai": ["vashi", "airoli", "belapur"],
    "Pune": ["poona", "hinjewadi", "hinjawadi"],
}
RENAME = {
    "Bangalore": "Bengaluru", "Gurgaon": "Gurugram", "Mysore": "Mysuru", "Cochin": "Kochi",
    "Allahabad": "Prayagraj", "Mangalore": "Mangaluru", "Ahmadabad": "Ahmedabad",
    "Delhi": "New Delhi", "Mahesana": "Mehsana", "Morvi": "Morbi", "Sholapur": "Solapur", "Dombivali": "Dombivli",
    "Panjim": "Panaji",
}


def main(archive, admin_file, output):
    states = {}
    for line in Path(admin_file).read_text(encoding="utf-8").splitlines():
        code, name, *_ = line.split("\t")
        if code.startswith("IN."):
            states[code[3:]] = name

    best = {}
    with zipfile.ZipFile(archive) as bundle:
        rows = csv.reader(io.StringIO(bundle.read("IN.txt").decode("utf-8")), delimiter="\t", quoting=csv.QUOTE_NONE)
        for row in rows:
            name, population = RENAME.get(row[2], row[2]), int(row[14] or 0)
            is_part = row[7] in {"PPLX", "PPLH", "PPLQ"} and name not in ALWAYS_INCLUDE
            if row[6] != "P" or is_part:
                continue
            if population < MIN_POPULATION and name not in ALWAYS_INCLUDE:
                continue
            state = states.get(row[10], "")
            known = best.get((name, state))
            if known is None or population > known["population"]:
                best[name, state] = {
                    "name": name, "state": state, "lat": round(float(row[4]), 4), "lon": round(float(row[5]), 4),
                    "population": population,
                }
    largest = set()
    cities = []
    for city in sorted(best.values(), key=lambda city: -city["population"]):
        if city["name"] in largest and city["population"] < MIN_POPULATION:
            continue
        cities.append(city)
        if city["name"] in EXTRA_NAMES and city["name"] not in largest:
            city["aliases"] = EXTRA_NAMES[city["name"]]
        largest.add(city["name"])
    missing = set(EXTRA_NAMES) - largest
    if missing:
        sys.exit(f"Not found in GeoNames: {sorted(missing)}")
    text = json.dumps(cities, ensure_ascii=False)
    Path(output).write_text(re.sub(r"\}, \{", "},\n{", text) + "\n", encoding="utf-8")
    print(len(cities), "cities")


if __name__ == "__main__":
    main(*sys.argv[1:4])
