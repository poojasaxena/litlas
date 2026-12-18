"""
litlas.app.library.echoes_collection

Public literary quotation collection for Ink & Verse.
"""

from html import escape

import streamlit as st
from litlas.app.popups import flag
from litlas.db_backend import get_repository, is_postgres


def render_echoes_collection():
    """Display preserved literary quotations."""

    if not is_postgres():
        st.info("Verses requires the PostgreSQL backend.")
        return

    repo = get_repository()

    # Only publicly visible quotations.
    echoes = repo.get_echoes()

    if not echoes:
        st.caption("No passages have been published yet.")
        return

    author_names = {
        echo["author_id"]: echo["author"]
        for echo in echoes
    }

    author_ids = sorted(
        author_names,
        key=lambda author_id: author_names[author_id].casefold(),
    )

    selected_author = st.selectbox(
        "Filter verses by author",
        options=[None, *author_ids],
        format_func=lambda key: "All authors" if key is None else author_names[key],
        label_visibility="collapsed",
        key="public_echoes_author_filter",
    )

    if selected_author is not None:
        echoes = [
            echo for echo in echoes
            if echo["author_id"] == selected_author
        ]

    cards = []
    for echo in echoes:
        author = echo["author"]
        country = echo.get("country") or ""
        iso3 = echo.get("iso3") or ""
        country_flag = flag(iso3) if iso3 else ""

        country_label = f"{country_flag} {country}".strip()
        source = (echo.get("source_title") or "").strip()
        work = (echo.get("work_title") or echo.get("work_title_fallback") or "").strip()
        title = source or work or author
        credit = " · ".join(dict.fromkeys(
            part for part in (
                author,
                country_label,
                work,
                echo.get("attribution"),
            )
            if part and part != title
        ))
        byline = (
            f'<div class="verse-credit">{escape(credit)}</div>' if credit else ""
        )
        cards.append(f'''
            <article class="litlas-verse">
                <div class="verse-heading" role="heading" aria-level="2">
                    <span>{escape(title)}</span>
                    <span class="verse-jewel" aria-hidden="true">❦</span>
                </div>
                {byline}
                <div class="verse-lines">{escape(echo["quote_text"])}</div>
            </article>
        ''')

    st.html(
        '<div class="litlas-verses">'
        + "".join(cards)
        + '</div>'
    )