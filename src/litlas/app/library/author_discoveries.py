"""Manage authors awaiting literary discovery."""

from html import escape

import pycountry
import streamlit as st

from litlas.cloud_db.repository import (
    get_authors_to_discover,
    get_discovery_candidates,
    save_author_discovery,
    remove_author_discovery,
    add_author_for_discovery,
)

from litlas.processing.countries import (
    COUNTRY_DISPLAY_NAMES,
    country_name,
)

from litlas.app.library.author_profile import (
    author_portrait_data_uri,
    author_lifespan,
)


def render_add_discovery():
    """Add an existing or new author to the discovery collection."""

    candidates = get_discovery_candidates()

    author_lookup = {
        author["name"]: author
        for author in candidates
    }

    name = st.selectbox(
        "Author",
        options=list(author_lookup),
        index=None,
        accept_new_options=True,
        placeholder="Find or enter an author...",
        key="discovery_author_name",
        label_visibility="collapsed",
    )

    if not name:
        return

    existing = author_lookup.get(name)

    if existing is None:
        country_codes = sorted(
            {country.alpha_3 for country in pycountry.countries}
            | set(COUNTRY_DISPLAY_NAMES),
            key=lambda code: country_name(code).casefold(),
        )

        iso3 = st.selectbox(
            "Country",
            options=country_codes,
            index=None,
            format_func=country_name,
            placeholder="Select country...",
            key="discovery_author_country",
        )

        confirm_similar = st.checkbox(
            "Confirm if this is a different author with a similar name",
            key="discovery_confirm_similar",
        )

    source = st.text_input(
        "Discovered through",
        placeholder="Book, conversation, recommendation...",
        key="discovery_source",
    )

    suggested_book = st.text_input(
        "Suggested first book",
        placeholder="Optional",
        key="discovery_suggested_book",
    )

    note = st.text_area(
        "Personal note",
        placeholder="What drew you to this author?",
        height=80,
        key="discovery_note",
    )

    if st.button(
        "Save for Discovery",
        key="discovery_save",
        type="secondary",
        disabled=existing is None and not iso3,
    ):
        try:
            if existing is not None:
                save_author_discovery(
                    author_id=existing["id"],
                    discovery_source=source,
                    note=note,
                    suggested_book=suggested_book,
                )

            else:
                add_author_for_discovery(
                    name=name,
                    country=country_name(iso3),
                    iso3=iso3,
                    discovery_source=source,
                    note=note,
                    suggested_book=suggested_book,
                    confirm_similar=confirm_similar,
                )

        except ValueError as exc:
            st.error(str(exc))

        else:
            st.session_state["discovery_saved_message"] = (
                f"{name} added to your discovery collection."
            )
            st.rerun()


def render_discovery_card(author):
    """Display an author awaiting discovery."""

    author_id = author["author_id"]
    qid = author.get("wikidata_id")

    portrait = author_portrait_data_uri(qid)
    lifespan = author_lifespan(qid)

    name = escape(author["name"])
    country = escape(author.get("country") or "")
    source = escape(author.get("discovery_source") or "")
    suggested = escape(author.get("suggested_book") or "")
    note = escape(author.get("note") or "")

    if portrait:
        portrait_html = f"""
            <img class="litlas-discovery-portrait"
                 src="{portrait}"
                 alt="{name}">
        """
    else:
        portrait_html = """
            <div class="litlas-discovery-placeholder">
                ✒
            </div>
        """

    st.html(f"""
        <div class="litlas-discovery-card">

            {portrait_html}

            <div class="litlas-discovery-information">

                <div class="litlas-discovery-name">
                    {name}
                </div>

                <div class="litlas-discovery-country">
                    {country}
                </div>

                <div class="litlas-discovery-lifespan">
                    {escape(lifespan)}
                </div>

                {
                    f'<div class="litlas-discovery-source">'
                    f'Discovered through {source}</div>'
                    if source else ""
                }

                {
                    f'<div class="litlas-discovery-book">'
                    f'Suggested reading: <i>{suggested}</i></div>'
                    if suggested else ""
                }

                {
                    f'<div class="litlas-discovery-note">'
                    f'{note}</div>'
                    if note else ""
                }

            </div>
        </div>
    """)

    with st.expander("Edit discovery details"):

        new_source = st.text_input(
            "Discovered through",
            value=author.get("discovery_source") or "",
            key=f"discovery_source_{author_id}",
        )

        new_book = st.text_input(
            "Suggested first book",
            value=author.get("suggested_book") or "",
            key=f"discovery_book_{author_id}",
        )

        new_note = st.text_area(
            "Personal note",
            value=author.get("note") or "",
            key=f"discovery_note_{author_id}",
        )

        save_col, remove_col = st.columns(2)

        with save_col:
            if st.button(
                "Save Changes",
                key=f"discovery_update_{author_id}",
            ):
                try:
                    save_author_discovery(
                        author_id=author_id,
                        discovery_source=new_source,
                        note=new_note,
                        suggested_book=new_book,
                    )
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.rerun()

        with remove_col:
            if st.button(
                "Remove",
                key=f"discovery_remove_{author_id}",
            ):
                try:
                    remove_author_discovery(author_id)
                except ValueError as exc:
                    st.error(str(exc))
                else:
                    st.rerun()


def render_author_discoveries():
    """Render the Authors to Discover collection."""

    authors = get_authors_to_discover()

    st.html("""
        <div style="
            font-family: Georgia, serif;
            font-size: 15px;
            font-style: italic;
            color: #906A52;
        ">
            Literary encounters yet to unfold.
        </div>
    """)

    message = st.session_state.pop(
        "discovery_saved_message", None
    )

    if message:
        st.caption(f"✓ {message}")

    with st.expander("Add an author for discovery"):
        render_add_discovery()

    if not authors:
        st.html("""
            <div style="
                text-align: center;
                padding: 24px 8px;
                font-family: Georgia, serif;
                color: #99836C;
                font-size: 14px;
                font-style: italic;
            ">
                Every literary journey begins with a discovery.
            </div>
        """)
        return

    st.caption(
        f"{len(authors)} "
        f"{'author' if len(authors) == 1 else 'authors'} "
        "awaiting discovery"
    )

    for author in authors:
        with st.container(
            key=f"discovery_card_{author['author_id']}",
            gap="xxsmall",
        ):
            render_discovery_card(author)