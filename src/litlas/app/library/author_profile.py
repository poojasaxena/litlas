"""Access locally collected author profiles for the Litlas UI."""

import base64

from litlas.enrichment.author_portraits import load_metadata
from litlas.processing.paths import author_portrait_dir


def get_author_profile(wikidata_id):
    """Retrieve locally stored author metadata."""

    qid = str(wikidata_id or "").strip()

    if not qid:
        return {}

    return load_metadata().get(qid, {})


def get_author_portrait(wikidata_id):
    """Return the portrait path, if available."""

    profile = get_author_profile(wikidata_id)

    if profile.get("portrait_status") != "collected":
        return None

    filename = profile.get("portrait")

    if not filename:
        return None

    path = author_portrait_dir() / filename

    return path if path.is_file() else None


def author_portrait_data_uri(wikidata_id):
    """Encode a portrait for HTML rendering."""

    path = get_author_portrait(wikidata_id)

    if path is None:
        return None

    encoded = base64.b64encode(
        path.read_bytes()
    ).decode("ascii")

    return f"data:image/webp;base64,{encoded}"


def author_lifespan(wikidata_id):
    """Format the author's lifespan."""

    profile = get_author_profile(wikidata_id)

    birth = profile.get("birth_year")
    death = profile.get("death_year")

    if birth and death:
        return f"{birth}–{death}"

    if birth:
        return f"b. {birth}"

    return ""