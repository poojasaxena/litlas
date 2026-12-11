"""Author profiles and personal reading collections for Litlas."""

from html import escape
from base64 import b64encode
import os
import pandas as pd
import streamlit as st

from litlas.db_backend import connect, get_repository, is_postgres
from litlas.processing.countries import country_name
from litlas.app.popups import flag
from litlas.app.library.author_profile import (
    author_portrait_data_uri,
    author_lifespan,
)
from litlas.app.library.author_enrichment import render_portrait_enrichment



FAVOURITE_TIERS = {
    1: "Exceptional Author",
    2: "Favourite Author",
    3: "Good Author",
}


def get_author_profile(author_id: int):
    """Retrieve the author's profile information."""

    placeholder = "%s" if is_postgres() else "?"

    with connect() as db:
        return db.execute(
            f"""
            SELECT
                id,
                name,
                country,
                iso3,
                favourite_tier,
                wikidata_id
            FROM authors
            WHERE id = {placeholder}
            """,
            (author_id,),
        ).fetchone()


def render_stars(rating):
    """Render personal ratings, including half-stars."""

    if pd.isna(rating) or float(rating) <= 0:
        return """
        <span class="litlas-author-unrated">
            Unrated
        </span>
        """

    rating = min(5.0, float(rating))
    percentage = rating / 5 * 100

    return f"""
    <span
        class="litlas-author-stars"
        title="{rating:g} out of 5"
        aria-label="{rating:g} out of 5"
    >
        <span class="litlas-author-stars-empty">★★★★★</span>
        <span
            class="litlas-author-stars-filled"
            style="width:{percentage}%"
        >★★★★★</span>
    </span>
    """


def apply_author_collection_style():
    """Vintage styling for author profiles and collections."""

    st.html("""
    <style>

    .litlas-author-profile {
        font-family: Georgia, serif;
        color: #58412F;
        padding: 0 4px;
    }

    .litlas-author-identity {
        display: flex;
        align-items: center;
        gap: 12px;
        margin-bottom: 4px;
    }

    .litlas-author-identity-text {
        flex: 1;
        min-width: 0;
        overflow-wrap: anywhere;
    }

    .litlas-author-identity-summary {
        text-align: right;
        flex-shrink: 0;
    }

    .litlas-author-summary-label {
        font-size: 12px;
        color: #81776E;
    }

    .litlas-author-portrait {
        width: 65px;
        height: 80px;
        flex-shrink: 0;
        display: flex;
        align-items: center;
        justify-content: center;
        background: #EDE3D4;
        border: 1px solid #D4C1A7;
        border-radius: 6px;
        color: #A98160;
    }

    .litlas-author-name {
        font-size: 25px;
        font-weight: 600;
        color: #58412F;
        line-height: 1.3;
        margin-bottom: 6px;
    }

    .litlas-author-lifespan {
        font-family: Georgia, serif;
        font-size: 13px;
        font-style: italic;
        color: #906A52;
        margin-top: -4px;
        margin-bottom: 5px;
    }

    .litlas-author-country {
        font-size: 15px;
        color: #81776E;
        margin-bottom: 6px;
    }

    .litlas-author-favourite {
        font-size: 15px;
        color: #906A52;
        font-style: italic;
    }

    .litlas-author-divider {
        border: none;
        border-top: 1px solid #D4C1A7;
        margin: 8px 0;
    }

    .litlas-author-collection-heading {
        display: flex;
        justify-content: space-between;
        align-items: baseline;
        gap: 8px;
        margin-bottom: 10px;
    }

    .litlas-author-collection-title {
        font-size: 20px;
        font-style: italic;
        font-weight: 600;
        color: #795740;
    }

    .litlas-author-book-count {
        font-size: 13px;
        color: #81776E;
        white-space: nowrap;
    }

    .litlas-author-book-row {
        display: grid;
        grid-template-columns: 18px minmax(0, 1fr) auto;
        align-items: center;
        gap: 8px;
        padding: 5px 0;
    }

    .litlas-author-book-icon {
        color: #906A52;
        display: flex;
        align-items: center;
    }

    .litlas-author-book-title {
        font-size: 16px;
        line-height: 1.4;
        overflow-wrap: anywhere;
        color: #58412F;
    }

    .litlas-author-stars {
        position: relative;
        display: inline-block;
        font-size: 18px;
        line-height: 1.2;
        letter-spacing: 1px;
        white-space: nowrap;
    }

    .litlas-author-stars-empty {
        color: #DED2C0;
    }

    .litlas-author-stars-filled {
        position: absolute;
        top: 0;
        left: 0;
        overflow: hidden;
        white-space: nowrap;
        color: #A98160;
    }

    .litlas-author-unrated {
        font-size: 12px;
        font-style: italic;
        color: #A69A8D;
    }

    .litlas-author-summary {
        display: flex;
        justify-content: space-between;
        align-items: center;
        font-size: 14px;
        color: #81776E;
    }

    .litlas-author-average {
        font-size: 21px;
        color: #906A52;
    }

    .litlas-author-empty {
        font-size: 14px;
        font-style: italic;
        color: #81776E;
        padding: 12px 0;
    }

    .litlas-author-portrait img {
        width: 100%;
        height: 100%;
        object-fit: cover;
        border-radius: 5px;
    }

    .litlas-author-portrait img.litlas-placeholder {
        width: 36px;
        height: 36px;
        object-fit: contain;
    }

    .litlas-author-book-icon img {
        width: 16px;
        height: 16px;
    }

    .st-key-litlas_author_identity_enrichment
div[class*="st-key-fetch_portrait_"] {
    margin-left: 81px;
    margin-top: -3px;
}

.st-key-litlas_author_identity_enrichment
div[class*="st-key-approve_portrait_identity_"] {
    margin-left: 81px;
}


    /* Mobile layout */

    @media screen and (max-width: 640px) {

        .st-key-litlas_author_identity_enrichment {
        gap: 0 !important;
    }

    .st-key-litlas_author_identity_enrichment
    [data-testid="stVerticalBlock"] {
        gap: 0 !important;
    }

    .st-key-litlas_author_identity_enrichment
    div[class*="st-key-fetch_portrait_"] {
        margin-left: 60px !important;
        margin-top: -12px !important;
        margin-bottom: 0 !important;
        width: fit-content !important;
    }

    .st-key-litlas_author_identity_enrichment
    div[class*="st-key-fetch_portrait_"] button {
        min-height: 24px !important;
        padding: 2px 8px !important;
    }

    .st-key-litlas_author_identity_enrichment
    div[class*="st-key-approve_portrait_identity_"] {
        margin-left: 60px !important;
    }
        .litlas-author-profile {
            padding: 0;
        }

        .litlas-author-identity {
            gap: 8px;
            margin-bottom: 2px;
            flex-wrap: nowrap;
        }

        .litlas-author-portrait {
            width: 52px;
            height: 65px;
        }

        .litlas-author-name {
            font-size: 18px;
            margin-bottom: 3px;
        }

        .litlas-author-country,
        .litlas-author-favourite {
            font-size: 12px;
            margin-bottom: 3px;
        }

        .litlas-author-collection-heading {
            margin-bottom: 0px;
        }
        .litlas-author-lifespan {
            font-size: 11px;
        }

        .litlas-author-average {
            font-size: 16px;
        }

        .litlas-author-summary-label {
            font-size: 10px;
        }


        .litlas-author-collection-title {
            font-size: 17px;
        }

        .litlas-author-book-count {
            font-size: 11px;
        }

        .litlas-author-book-row {
            grid-template-columns: 14px minmax(0, 1fr) auto;
            gap: 6px;
            padding: 2px 0;
        }

        .litlas-author-book-title {
            font-size: 14px;
        }

        .litlas-author-stars {
            font-size: 14px;
            letter-spacing: 0;
        }

        .litlas-author-divider {
            margin: -2px 0 4px 0;
        }

        .litlas-author-summary {
            font-size: 12px;
        }

        .litlas-author-average {
            font-size: 18px;
        }

        .litlas-author-identity-summary {
            margin-left: auto;
        }

        .litlas-author-summary-label {
            font-size: 10px;
        }
    }

    </style>
    """)


# ---------------------------------------------------------
# Vintage icons
# ---------------------------------------------------------

AUTHOR_ICON = """
<svg xmlns="http://www.w3.org/2000/svg"
     width="52" height="52"
     viewBox="0 0 24 24"
     fill="none"
     stroke="currentColor"
     stroke-width="1"
     stroke-linecap="round"
     stroke-linejoin="round">
    <circle cx="12" cy="7" r="4"/>
    <path d="M4 21v-2a8 8 0 0 1 16 0v2"/>
</svg>
"""

BOOK_ICON = """
<svg xmlns="http://www.w3.org/2000/svg"
     width="16" height="16"
     viewBox="0 0 24 24"
     fill="none"
     stroke="currentColor"
     stroke-width="1.5"
     stroke-linecap="round"
     stroke-linejoin="round">
    <path d="M12 5v16"/>
    <path d="M12 5C9 3 5 3 2 4v15c4-1 7-1 10 2"/>
    <path d="M12 5c3-2 7-2 10-1v15c-4-1-7-1-10 2"/>
</svg>
"""


def svg_image(svg: str, css_class: str = "") -> str:
    """Render a trusted local SVG as an image instead of inline markup."""
    svg = svg.replace("currentColor", "#A98160")
    encoded = b64encode(svg.encode("utf-8")).decode("ascii")
    return (
        f'<img class="{css_class}" '
        f'src="data:image/svg+xml;base64,{encoded}" alt="">'
    )


def render_author_collection(
    author_id=None,
    allow_portrait_fetch=False,
):
    """Display the selected author's profile and read books."""

    if author_id is None:
        author_id = st.session_state.get(
            "author_details_selected_id"
        )

    if author_id is None:
        return

    author = get_author_profile(int(author_id))

    if author is None:
        return

    apply_author_collection_style()

    repository = get_repository()

    books = repository.get_author_reading_collection(
        int(author_id)
    )

    name = escape(author["name"])

    wikidata_id = author["wikidata_id"]

    portrait_uri = author_portrait_data_uri(wikidata_id)
    lifespan = author_lifespan(wikidata_id)

    portrait_html = (
        f'<img src="{portrait_uri}" alt="Portrait of {name}">'
        if portrait_uri
        else svg_image(AUTHOR_ICON, "litlas-placeholder")
    )

    lifespan_html = (
        f'<div class="litlas-author-lifespan">{escape(lifespan)}</div>'
        if lifespan
        else ""
    )

    iso3 = author["iso3"] or ""
    country = escape(
        country_name(iso3)
        if iso3
        else "Country unknown"
    )

    country_flag = flag(iso3) if iso3 else ""

    favourite_tier = author["favourite_tier"] or 0
    favourite_label = FAVOURITE_TIERS.get(
        favourite_tier, ""
    )

    favourite_html = (
        f"""
        <div class="litlas-author-favourite">
            {escape(favourite_label)}
        </div>
        """
        if favourite_label
        else ""
    )

    # -----------------------------------------------------
    # Reading collection
    # -----------------------------------------------------

    book_count = len(books)

    book_count_label = (
        "1 book" if book_count == 1
        else f"{book_count} books"
    )

    book_rows = []

    for _, book in books.iterrows():

        title = escape(str(book["title"]))
        stars = render_stars(book["rating"])

        book_rows.append(f"""
            <div class="litlas-author-book-row">

                <div class="litlas-author-book-icon">
                    {svg_image(BOOK_ICON)}
                </div>

                <div class="litlas-author-book-title">
                    {title}
                </div>

                <div>
                    {stars}
                </div>

            </div>
        """)

    collection_html = "".join(book_rows)

    if books.empty:
        collection_html = """
        <div class="litlas-author-empty">
            No books read by this author yet.
        </div>
        """

    # -----------------------------------------------------
    # Average personal rating — exclude unrated books
    # -----------------------------------------------------

    ratings = pd.to_numeric(
        books["rating"],
        errors="coerce",
    )

    rated_books = ratings[ratings > 0]

    average_html = ""

    if not rated_books.empty:

        average_rating = rated_books.mean()

        average_html = f"""
            <div class="litlas-author-identity-summary">

                <div class="litlas-author-average">
                    {average_rating:.2f} / 5
                </div>

                <div class="litlas-author-summary-label">
                    Average personal rating
                </div>

            </div>
        """

    # -----------------------------------------------------
    # Render complete profile
    # -----------------------------------------------------

    profile_html = f"""
    <div class="litlas-author-profile">

        <div class="litlas-author-identity">

            <div class="litlas-author-portrait">
                {portrait_html}
            </div>

            <div class="litlas-author-identity-text">

                <div class="litlas-author-name">
                    {name}
                </div>
                {lifespan_html}

                <div class="litlas-author-country">
                    {country_flag} {country}
                </div>

                {favourite_html}

            </div>

            {average_html}

        </div>

        <hr class="litlas-author-divider">

        <div class="litlas-author-collection-heading">

            <div class="litlas-author-collection-title">
                My Reading Collection
            </div>

            <div class="litlas-author-book-count">
                {book_count_label}
            </div>

        </div>

        {collection_html}

    </div>
    """

    show_fetch = (
        allow_portrait_fetch
        and not portrait_uri
        and os.getenv("LITLAS_ENABLE_PORTRAIT_FETCH") == "1"
    )

    if not show_fetch:
        st.html(profile_html)
        return

    identity_html, reading_html = profile_html.split(
        '<hr class="litlas-author-divider">',
        1,
    )

    with st.container(
        key="litlas_author_identity_enrichment",
        gap="xxsmall",
    ):
        st.html(identity_html + "</div>")

        render_portrait_enrichment(author)

    st.html(
        '<div class="litlas-author-profile">'
        '<hr class="litlas-author-divider">'
        + reading_html
    )