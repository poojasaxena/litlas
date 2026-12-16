"""
litlas.enrichment.wikidata
Conservative birthplace lookup. Never silently substitute citizenship for birthplace.
"""

import requests
import re
from litlas.processing.countries import iso3

API = 'https://www.wikidata.org/w/api.php'

class WikidataRateLimit(RuntimeError):
    """Raised when Wikidata asks the client to slow down."""
    pass

HEADERS = {
    "User-Agent": (
        "Litlas/1.0 "
        "(https://litlas.streamlit.app/)"
    )
}

def api(params):
    response = requests.get(API, params={'format':'json', **params}, headers=HEADERS, timeout=18)
    if response.status_code == 429:
        raise WikidataRateLimit(
            'Wikidata returned HTTP 429 (too many requests). Stop this batch and retry later.'
        )
    response.raise_for_status()
    return response.json()


def entity(qid):
    data = api({'action':'wbgetentities', 'ids':qid, 'languages':'en', 'props': 'labels|descriptions|claims'})
    return data.get('entities',{}).get(qid,{})


def claim_ids(entry, prop):
    out = []
    for claim in entry.get('claims',{}).get(prop,[]):
        value = claim.get('mainsnak',{}).get('datavalue',{}).get('value',{})
        if isinstance(value,dict) and value.get('id'): out.append(value['id'])
    return out


def label(entry):
    return entry.get('labels',{}).get('en',{}).get('value','')


def normalize_author_name(name):
    """Normalise whitespace without changing the author's identity."""
    return " ".join(name.split())


def find_author_candidates(author):
    """Return all exact-name literary identities."""

    author = normalize_author_name(author)

    if not author:
        return []

    results = api(
        {
            "action": "wbsearchentities",
            "search": author,
            "language": "en",
            "type": "item",
            "limit": 10,
        }
    ).get("search", [])

    allowed = (
        "writer",
        "novelist",
        "author",
        "poet",
        "playwright",
        "journalist",
        "literary",
    )

    target = author.casefold()

    def exact_name(result):
        """Accept exact primary labels and recognised aliases."""

        match = result.get("match") or {}

        names = [result.get("label") or ""]

        if match.get("type") == "alias":
            names.append(match.get("text") or "")

        return any(
            normalize_author_name(name).casefold() == target
            for name in names
        )

    return [
        r
        for r in results
        if exact_name(r)
        and any(
            word in (r.get("description") or "").lower()
            for word in allowed
        )
    ]


def candidate(author):
    """Return an identity only when the match is unambiguous."""

    matches = find_author_candidates(author)

    return matches[0] if len(matches) == 1 else None


def resolve_place_country(place_qid):
    """Resolve a birthplace country without guessing from claim order."""

    seen = set()
    place = place_qid

    for _ in range(5):
        if place in seen:
            break
        seen.add(place)

        entry = entity(place)
        country_ids = set(claim_ids(entry, "P17"))

        if country_ids:
            country_names = {label(entity(qid)) for qid in country_ids}

            # Do not select the first claim: claim order is
            # not evidence of the present-day country.
            if len(country_names) != 1:
                return "", "review ambiguous country"

            country = next(iter(country_names))

            if not iso3(country):
                return "", "review historical or unknown country"

            return country, "provisional birthplace"

        # Only traverse upwards when no country claim exists.
        parents = set(claim_ids(entry, "P131"))

        if len(parents) != 1:
            return "", "review birthplace geography"

        place = next(iter(parents))

    return "", "review birthplace geography"


def resolve_birth_country(author):
    try:
        match = candidate(author)

        if not match:
            return "", "review identity", ""

        qid = match["id"]
        author_entry = entity(qid)
        places = set(claim_ids(author_entry, "P19"))

        if len(places) != 1:
            return "", "review birthplace", qid

        country, status = resolve_place_country(next(iter(places)))

        return country, status, qid

    except (requests.RequestException, ValueError, KeyError) as exc:
        return "", f"lookup error: {str(exc)[:85]}", ""


def claim_values(entry, prop):
    """Return non-deprecated claim values, preferred claims first."""

    claims = [
        claim
        for claim in entry.get("claims", {}).get(prop, [])
        if claim.get("rank") != "deprecated"
    ]

    claims.sort(
        key=lambda claim: claim.get("rank") != "preferred"
    )

    values = []

    for claim in claims:
        value = (
            claim.get("mainsnak", {})
            .get("datavalue", {})
            .get("value")
        )

        if value is not None:
            values.append(value)

    return values


def extract_year(entry, prop):
    """Extract a year from a Wikidata date claim."""

    for value in claim_values(entry, prop):

        if not isinstance(value, dict):
            continue

        if value.get("precision", 0) < 9:
            continue

        match = re.match(
            r"^([+-])(\d+)-",
            value.get("time", ""),
        )

        if match:
            year = int(match.group(2))
            return -year if match.group(1) == "-" else year

    return None


def get_author_biography(qid):
    """Retrieve portrait references and lifespan information."""

    entry = entity(qid)

    if not entry or "missing" in entry:
        raise ValueError(f"Wikidata entity not found: {qid}")

    if "Q5" not in claim_values_as_ids(entry, "P31"):
        raise ValueError(f"Entity is not a human: {qid}")

    return {
        "wikidata_id": qid,
        "wikidata_label": label(entry),
        "birth_year": extract_year(entry, "P569"),
        "death_year": extract_year(entry, "P570"),
        "portraits": [
            value
            for value in claim_values(entry, "P18")
            if isinstance(value, str)
        ],
    }


def claim_values_as_ids(entry, prop):
    """Extract entity identifiers from valid claims."""

    return [
        value["id"]
        for value in claim_values(entry, prop)
        if isinstance(value, dict) and value.get("id")
    ]

def get_citizenship_options(entry):
    """Retrieve recognised citizenship countries for manual review."""

    countries = {}

    for qid in set(claim_values_as_ids(entry, "P27")):
        country = label(entity(qid))
        code = iso3(country)

        if code:
            countries[code] = {
                "name": country,
                "iso3": code,
            }

    return sorted(
        countries.values(),
        key=lambda country: country["name"].casefold(),
    )


def lookup_author_for_discovery(author, *, qid=None):
    """Retrieve a prospective author's identity and country information."""

    author = normalize_author_name(author)

    if not author:
        raise ValueError("Author name cannot be empty.")

    if qid is None:
        match = candidate(author)

        if not match:
            return None

        qid = match["id"]

    else:
        qid = qid.strip().upper()

        if not re.fullmatch(r"Q[1-9]\d*", qid):
            raise ValueError("Invalid Wikidata ID.")

        match = {}

    entry = entity(qid)

    if not entry or "missing" in entry:
        raise ValueError(f"Wikidata entity not found: {qid}")

    if "Q5" not in claim_values_as_ids(entry, "P31"):
        raise ValueError(f"Entity is not a human: {qid}")

    birth_country = ""
    birth_status = "review birthplace"

    places = set(claim_values_as_ids(entry, "P19"))

    if len(places) == 1:
        birth_country, birth_status = resolve_place_country(
            next(iter(places))
        )

    birth_iso3 = iso3(birth_country) if birth_country else ""

    return {
        "wikidata_id": qid,
        "wikidata_label": label(entry),
        "description": (
            match.get("description")
            or entry.get("descriptions", {})
                    .get("en", {})
                    .get("value", "")
        ),
        "birth_year": extract_year(entry, "P569"),
        "death_year": extract_year(entry, "P570"),

        "birth_country": birth_country,
        "birth_iso3": birth_iso3,
        "birth_country_status": birth_status,

        "citizenships": get_citizenship_options(entry),

        "portraits": [
            value
            for value in claim_values(entry, "P18")
            if isinstance(value, str)
        ],
    }