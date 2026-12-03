
"""Form for adding books independently of Goodreads."""

import streamlit as st
import pycountry
from html import escape
from datetime import datetime
from zoneinfo import ZoneInfo

from litlas.app.library.book_editor import RATING_OPTIONS
from litlas.app.library.author_details import find_author_matches
from litlas.processing.countries import COUNTRY_DISPLAY_NAMES, country_name
from litlas.db_backend import connect, get_repository
from litlas.reading_notes import READING_NOTE_MAX_CHARS

add_book = get_repository().add_book

def render_add_book():
    """Render the Add a Book workspace."""
    if st.session_state.pop("reset_add_book_form", False):
        for key in (
            "add_book_title",
            "add_book_author",
            "add_book_country",
            "add_book_existing_country",
            "add_book_confirm_similar",
            "add_book_rating",
            "add_book_pages",
            "add_book_date",
            "add_book_reading_note",
        ):
            st.session_state.pop(key, None)

    with connect() as db:
        authors = db.execute(
            "SELECT id, name, iso3 FROM authors ORDER BY LOWER(name), name"
        ).fetchall()

    author_options = {
        " ".join(row["name"].split()): int(row["id"])
        for row in authors
    }

    author_countries = {
        " ".join(row["name"].split()): row["iso3"]
        for row in authors
    }


        
    # -------------------------------------------------
    # Row 1: title + author + country
    # -------------------------------------------------
    with st.container(key="litlas_add_book_identity"):
        col1, col2, col3 = st.columns(3, gap="small")

        with col1:
            title = st.text_input(
                "Book title",
                placeholder="Enter book title...",
                key="add_book_title",
            )

        with col2:
            author_name = st.selectbox(
                "Author",
                options=list(author_options),
                index=None,
                placeholder="Find or add an author...",
                accept_new_options=True,
                key="add_book_author",
            )

        normalized_name = (
            " ".join(author_name.split()) if author_name else ""
        )

        existing_name = next(
            (
                name for name in author_options
                if name.casefold() == normalized_name.casefold()
            ),
            None,
        )

        new_author = bool(normalized_name and existing_name is None)

        author_id = (
            author_options[existing_name]
            if existing_name is not None
            else None
        )

        iso3 = None
        confirm_similar = False
        possible = []

        with col3:
            if new_author:
                country_codes = sorted(
                    {country.alpha_3 for country in pycountry.countries}
                    | set(COUNTRY_DISPLAY_NAMES),
                    key=lambda code: country_name(code).casefold(),
                )

                iso3 = st.selectbox(
                    "Country of birth",
                    options=country_codes,
                    index=None,
                    format_func=country_name,
                    placeholder="Select country...",
                    key="add_book_country",
                )

            else:
                existing_iso3 = (
                    author_countries.get(existing_name)
                    if existing_name is not None
                    else None
                )

                st.text_input(
                    "Country of birth",
                    value=(
                        country_name(existing_iso3)
                        if existing_iso3
                        else "Country not recorded"
                        if existing_name is not None
                        else ""
                    ),
                    placeholder="Select an author first...",
                    disabled=True,
                    key="add_book_existing_country",
                )


    # -------------------------------------------------
    # Existing-book duplicate protection
    # -------------------------------------------------
    duplicate_book = False

    if title.strip() and author_id is not None:

        normalized_title = " ".join(title.split()).casefold()

        with connect() as db:
            existing_books = db.execute(
                """
                SELECT display_title, original_title
                FROM books
                WHERE author_id = %s
                  AND excluded_from_display = 0
                """,
                (author_id,),
            ).fetchall()

        duplicate_book = any(
            normalized_title == " ".join(str(value).split()).casefold()
            for book in existing_books
            for value in (
                book["display_title"],
                book["original_title"],
            )
            if value
        )

    if duplicate_book:
        st.html("""
            <div style="
                text-align:center;
                font-family:Georgia,serif;
                padding:8px 0 12px;
                line-height:1.4;
            ">
                <div style="
                    color:#A47B43;
                    font-size:18px;
                ">❦</div>

                <div style="
                    color:#79533D;
                    font-size:15px;
                    font-weight:600;
                ">
                    Already in your literary collection
                </div>

                <div style="
                    color:#81776E;
                    font-size:13px;
                    font-style:italic;
                    margin-top:3px;
                ">
                    To revisit or revise this entry,
                    use Edit a Book.
                </div>
            </div>
        """)
    # -------------------------------------------------
    # New-author duplicate protection
    # -------------------------------------------------
    if new_author:
        exact, possible = find_author_matches(normalized_name)

        if possible:
            st.warning(
                "Possible matching authors: "
                + ", ".join(row["name"] for row in possible)
            )

            confirm_similar = st.checkbox(
                "I confirm this is a different author",
                key="add_book_confirm_similar",
            )


    # -------------------------------------------------
    # Book details
    # -------------------------------------------------

    with st.form(
        "add_book_form",
        clear_on_submit=False,
        border=False,
    ):
        with st.container(key="litlas_add_book_details"):
            col4, col5, col6 = st.columns(3, gap="small")

            with col4:
                rating_label = st.selectbox(
                    "My rating",
                    list(RATING_OPTIONS),
                    index=0,
                    key="add_book_rating",
                )

            with col5:
                pages = st.number_input(
                    "Number of pages",
                    min_value=0,
                    value=0,
                    step=1,
                    help="Leave at 0 if unknown.",
                    key="add_book_pages",
                )

            with col6:
                reader_timezone = ZoneInfo(
                    getattr(st.context, "timezone", None) or "Europe/Berlin"
                )
                date_read = st.date_input(
                    "Date read (optional)",
                    value=None,
                    max_value=datetime.now(reader_timezone).date(),
                    format="DD.MM.YYYY",
                    key="add_book_date",
                )

        reading_note = st.text_input(
            "Reading note (optional)",
            max_chars=READING_NOTE_MAX_CHARS,
            key="add_book_reading_note",
            placeholder="One thought you want to remember",
        )

        submitted = st.form_submit_button(
            "Add to Litlas",
            type="secondary",
            width="stretch",
            disabled=duplicate_book,
        )

    if "added_book" in st.session_state:
        added_title = st.session_state.pop("added_book")

        st.markdown(
            f"""
            <div style="
                margin-top:8px;
                margin-bottom:16px;
                padding:0 8px;
                color:#6E4B3A;
                font-family:Georgia,serif;
                font-size:14px;
                line-height:1.5;
                text-align:center;
                overflow-wrap:anywhere;
            ">
                ✓ Added: {escape(added_title)}
            </div>
            """,
            unsafe_allow_html=True,
        )

    # -------------------------------------------------
    # Validation and saving
    # -------------------------------------------------
    if submitted:
        if not title.strip():
            st.error("Please enter a book title.")
            return

        if not normalized_name:
            st.error("Please select or enter an author.")
            return

        if new_author and iso3 is None:
            st.error("Please select the author's country of birth.")
            return

        if new_author and possible and not confirm_similar:
            st.error("Please confirm that this is a different author.")
            return

        try:
            add_book(
                author_id=author_id,
                new_author_name=normalized_name if new_author else None,
                new_author_iso3=iso3 if new_author else None,
                confirm_similar=confirm_similar,
                title=title,
                rating=RATING_OPTIONS[rating_label],
                pages=int(pages) if pages else None,
                shelf='read',
                reading_note=reading_note,
                date_read=(
                    date_read.strftime("%Y/%m/%d")
                    if date_read is not None
                    else None
                ),
            )
        except ValueError as exc:
            st.error(str(exc))
        else:
            st.session_state["added_book"] = title.strip()
            st.session_state["reset_add_book_form"] = True
            st.cache_data.clear()
            st.rerun()

