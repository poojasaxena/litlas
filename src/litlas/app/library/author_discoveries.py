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
from litlas.enrichment.wikidata import (
    lookup_author_for_discovery,
    WikidataRateLimit,
)

from litlas.enrichment.author_portraits import collect_author

from litlas.cloud_db.repository import (
    load_author_portrait_metadata,
)

from litlas.app.library.author_profile import (
    clear_author_profile_cache,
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

    profile_key = "discovery_wikidata_profile"
    name_key = "discovery_lookup_name"
    manual_key = "discovery_manual_entry"
    approved_key = "discovery_identity_approved"

    # Reset lookup information when the author changes.
    if st.session_state.get(name_key) != name:
        st.session_state[name_key] = name
        st.session_state.pop(profile_key, None)
        st.session_state.pop(manual_key, None)
        st.session_state.pop(approved_key, None)
        st.session_state.pop("discovery_author_country", None)
        st.session_state.pop("discovery_confirm_similar", None)

    wikidata_id = None
    iso3 = None
    confirm_similar = False
    ready_to_save = existing is not None

    if existing is None:

        profile = st.session_state.get(profile_key)
        manual_entry = st.session_state.get(manual_key, False)

        # ----------------------------------------------
        # WIKIDATA LOOKUP
        # ----------------------------------------------

        if not profile and not manual_entry:

            lookup_col, manual_col = st.columns(2)

            with lookup_col:
                lookup_requested = st.button(
                    "Look up",
                    icon=":material/search:",
                    key="discovery_lookup_button",
                    width="content",
                )

            with manual_col:
                if st.button(
                    "Enter manually",
                    key="discovery_manual_button",
                    width="content",
                ):
                    st.session_state[manual_key] = True
                    st.rerun()

            if lookup_requested:
                try:
                    with st.spinner("Looking up author..."):
                        profile = lookup_author_for_discovery(name)

                except WikidataRateLimit:
                    st.caption(
                        "Wikidata is temporarily rate-limited. "
                        "Retry or enter details manually."
                    )
                    return

                except Exception:
                    st.caption(
                        "Lookup unsuccessful. "
                        "Retry or enter details manually."
                    )
                    return

                if profile:
                    st.session_state[profile_key] = profile
                else:
                    st.session_state[manual_key] = True
                    st.session_state["discovery_lookup_missing"] = name

                st.rerun()

            return

        # ----------------------------------------------
        # IDENTITY APPROVAL
        # ----------------------------------------------

        if profile and not manual_entry:

            wikidata_id = profile["wikidata_id"]

            birth_year = profile.get("birth_year")
            death_year = profile.get("death_year")

            lifespan = (
                f"{birth_year}–{death_year}"
                if birth_year and death_year
                else f"b. {birth_year}" if birth_year else ""
            )

            st.html(f"""
                <div style="
                    font-family:Georgia,serif;
                    color:#795740;
                    padding:6px 0;
                ">
                    <div style="
                        font-size:19px;
                        font-weight:600;
                    ">
                        {escape(profile["wikidata_label"])}
                    </div>

                    <div style="
                        font-size:13px;
                        font-style:italic;
                        color:#906A52;
                    ">
                        {escape(lifespan)}
                    </div>

                    <div style="
                        font-size:12px;
                        color:#99836C;
                    ">
                        {escape(profile.get("description") or "")}
                    </div>

                    <a href="https://www.wikidata.org/wiki/{escape(wikidata_id)}"
                       target="_blank"
                       rel="noopener noreferrer"
                       style="color:#906A52;font-size:12px;">
                        Wikidata · {escape(wikidata_id)}
                    </a>
                </div>
            """)

            if not st.session_state.get(approved_key):

                approve_col, reject_col = st.columns(2)

                with approve_col:
                    if st.button(
                        "Approve",
                        icon=":material/check:",
                        key="discovery_approve_identity",
                        width="content",
                    ):
                        st.session_state[approved_key] = True
                        st.rerun()

                with reject_col:
                    if st.button(
                        "Not this author",
                        key="discovery_reject_identity",
                        width="content",
                    ):
                        st.session_state.pop(profile_key, None)
                        st.session_state[manual_key] = True
                        st.rerun()

                return

        # ----------------------------------------------
        # COUNTRY SELECTION
        # ----------------------------------------------

        if st.session_state.pop(
            "discovery_lookup_missing", None
        ) == name:
            st.caption("No matching identity found on Wikidata.")

        country_codes = sorted(
            {country.alpha_3 for country in pycountry.countries}
            | set(COUNTRY_DISPLAY_NAMES),
            key=lambda code: country_name(code).casefold(),
        )

        suggested_iso3 = (
            profile.get("birth_iso3")
            if profile and not manual_entry
            else None
        )

        country_index = (
            country_codes.index(suggested_iso3)
            if suggested_iso3 in country_codes
            else None
        )

        iso3 = st.selectbox(
            "Country",
            options=country_codes,
            index=country_index,
            format_func=country_name,
            placeholder="Select country...",
            key="discovery_author_country",
        )

        if suggested_iso3:
            st.caption("Country suggested from birthplace.")

        if profile and not manual_entry:
            citizenships = profile.get("citizenships", [])

            alternative_countries = [
                country["name"]
                for country in citizenships
                if country["iso3"] != suggested_iso3
            ]

            if alternative_countries:
                st.caption(
                    "Citizenship: "
                    + ", ".join(alternative_countries)
                )

        confirm_similar = st.checkbox(
            "Confirm if this is a different author with a similar name",
            key="discovery_confirm_similar",
        )

        ready_to_save = bool(iso3)

    # ----------------------------------------------
    # OPTIONAL DISCOVERY INFORMATION
    # ----------------------------------------------

    with st.container(
        key="litlas_discovery_optional_details",
        gap="xxsmall",
    ):
        st.caption("Optional discovery details")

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

    # ----------------------------------------------
    # SAVE DISCOVERY
    # ----------------------------------------------

    if st.button(
        "Save for Discovery",
        key="discovery_save",
        type="secondary",
        disabled=not ready_to_save,
        width="content",
    ):
        try:

            if existing is not None:

                author_id = existing["id"]
                wikidata_id = existing.get("wikidata_id")

                save_author_discovery(
                    author_id=author_id,
                    discovery_source=source,
                    note=note,
                    suggested_book=suggested_book,
                )

            else:

                author_id = add_author_for_discovery(
                    name=name,
                    country=country_name(iso3),
                    iso3=iso3,
                    discovery_source=source,
                    note=note,
                    suggested_book=suggested_book,
                    confirm_similar=confirm_similar,
                    wikidata_id=wikidata_id,
                )

        except ValueError as exc:
            st.error(str(exc))
            return

        # Portrait enrichment happens only after the
        # author and discovery have been committed.
        portrait_message = ""

        if wikidata_id:
            try:
                with st.spinner("Collecting author portrait..."):

                    result = collect_author(
                        {
                            "id": author_id,
                            "name": name,
                            "wikidata_id": wikidata_id,
                        },
                        load_author_portrait_metadata(),
                        delay=2,
                    )

                    clear_author_profile_cache()

                if result not in ("collected", "existing"):
                    portrait_message = (
                        " Portrait unavailable."
                    )

            except Exception:
                portrait_message = (
                    " Portrait collection unsuccessful; "
                    "the author has been saved."
                )

        st.session_state["discovery_saved_message"] = (
            f"{name} added to your discovery collection."
            + portrait_message
        )

        st.session_state["discovery_reset_form"] = True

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
    if st.session_state.pop("discovery_reset_form", False):
        for key in (
            "discovery_author_name",
            "discovery_author_country",
            "discovery_lookup_name",
            "discovery_wikidata_profile",
            "discovery_manual_entry",
            "discovery_identity_approved",
            "discovery_confirm_similar",
            "discovery_source",
            "discovery_suggested_book",
            "discovery_note",
            "discovery_lookup_missing",
        ):
            st.session_state.pop(key, None)
            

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