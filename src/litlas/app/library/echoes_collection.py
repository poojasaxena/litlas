"""
litlas.app.library.echoes_collection

Public literary quotation collection for Ink & Verse.
"""

from html import escape
from collections import Counter

import streamlit as st

from litlas.db_backend import get_repository, is_postgres


def render_echoes_collection():
    """Display preserved literary quotations."""

    if not is_postgres():
        st.info("Echoes requires the PostgreSQL backend.")
        return

    repo = get_repository()

    # Only publicly visible quotations.
    echoes = repo.get_echoes()

    if not echoes:
        st.caption("The Echoes collection is waiting to begin.")
        return

    author_counts = Counter(
        echo["author_id"] for echo in echoes
    )

    author_names = {
        echo["author_id"]: echo["author"]
        for echo in echoes
    }

    author_ids = sorted(
        author_names,
        key=lambda author_id: author_names[author_id].casefold(),
    )

    st.html("""
        <div class="litlas-echoes-intro">
            Words that stayed with me
        </div>
    """)

    st.html(f"""
        <div class="litlas-echoes-summary">
            {len(echoes)} passages ·
            {len(author_names)} literary voices
        </div>
    """)

    # Compact, centred author selector.
    _, filter_col, _ = st.columns([1, 2, 1])

    with filter_col:
        selected_author = st.selectbox(
            "Literary voices",
            options=[None, *author_ids],
            format_func=lambda author_id: (
                "All literary voices"
                if author_id is None
                else (
                    f"{author_names[author_id]} "
                    f"({author_counts[author_id]})"
                )
            ),
            label_visibility="collapsed",
            key="public_echoes_author_filter",
        )

    if selected_author is not None:
        echoes = [
            echo for echo in echoes
            if echo["author_id"] == selected_author
        ]

    fragments = []

    for echo in echoes:

        quotation = escape(echo["quote_text"])
        author = escape(echo["author"])

        # Avoid repeating the title when the poem
        # and collection have identical names.
        source_parts = list(dict.fromkeys(
            part for part in (
                echo.get("source_title"),
                echo.get("work_title"),
            )
            if part
        ))

        source = escape(" · ".join(source_parts))

        attribution = escape(
            echo.get("attribution") or ""
        )

        attribution_html = (
            f'<div class="litlas-public-echo-attribution">'
            f'{attribution}</div>'
            if attribution else ""
        )

        fragments.append(f"""
            <article class="litlas-public-echo">

                <div class="litlas-public-echo-text">{quotation}</div>

                <div class="litlas-public-echo-credit">
                    <div class="litlas-public-echo-author">
                        {author}
                    </div>
                    <div class="litlas-public-echo-source">
                        {source}
                    </div>
                    {attribution_html}
                </div>

            </article>
        """)

    separator = """
        <div class="litlas-echo-ornament">
            <span></span> ❦ <span></span>
        </div>
    """

    st.html(
        '<div class="litlas-public-echoes">'
        + separator.join(fragments)
        + '</div>'
    )