"""
litlas.app.library.author_profile
Access permanently stored author profiles for the Litlas UI.
"""

import base64

import streamlit as st

from litlas.cloud_db.connection import connect


@st.cache_data(ttl=300, show_spinner=False)
def _load_author_profile(wikidata_id):
    """Retrieve and cache an author profile from Neon."""

    with connect() as db:
        row = db.execute(
            """
            SELECT p.*
            FROM author_portraits AS p
            JOIN authors AS a
                ON a.id = p.author_id
               AND a.wikidata_id = p.wikidata_id
            WHERE p.wikidata_id = %s
            """,
            (wikidata_id,),
        ).fetchone()

    return dict(row) if row else {}


def get_author_profile(wikidata_id):
    """Retrieve permanently stored author metadata."""

    qid = str(wikidata_id or "").strip()

    if not qid:
        return {}

    return _load_author_profile(qid)


def get_author_portrait(wikidata_id):
    """Return the portrait bytes, if available."""

    profile = get_author_profile(wikidata_id)

    if profile.get("portrait_status") != "collected":
        return None

    image_data = profile.get("image_data")

    return bytes(image_data) if image_data else None


def author_portrait_data_uri(wikidata_id):
    """Encode a portrait for HTML rendering."""

    image_data = get_author_portrait(wikidata_id)

    if image_data is None:
        return None

    encoded = base64.b64encode(
        image_data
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


def clear_author_profile_cache():
    """Invalidate cached profiles after portrait enrichment."""

    _load_author_profile.clear()