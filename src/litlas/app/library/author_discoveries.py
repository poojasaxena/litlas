"""
litlas.app.library.author_discoveries

Manage authors awaiting literary discovery.
"""

from html import escape
import re
from urllib.parse import urlsplit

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
    find_author_candidates,
    lookup_author_for_discovery,
    WikidataRateLimit,
)

from litlas.enrichment.author_portraits import (
    collect_author,
    resolve_author_identity,
)

from litlas.cloud_db.repository import (
    load_author_portrait_metadata,
)

from litlas.app.library.author_profile import (
    author_portrait_data_uri,
    author_lifespan,
    get_author_profile,
)

def discovery_portrait_message(message):
    st.html(f"""
        <div style="
            font-family: Georgia, serif;
            font-size: 13px;
            font-style: italic;
            color: #906A52;
            margin: 0;
            padding: 0 2px;
        ">
            {escape(message)}
        </div>
    """)

def _retry_missing_portrait(author_id, name, qid, key):
    """Fetch a missing portrait or offer identity lookup."""

    profile = get_author_profile(qid)

    if profile.get("author_id") != author_id:
        profile = {}

    status = profile.get("portrait_status")

    if status == "collected" and profile.get("image_data"):
        return

    fallback_key = f"{key}_fallback"
    review_key = f"{key}_review"

    stored_message = {
        "missing": "No portrait available on Wikidata.",
        "review_required": "Portrait requires licence review.",
    }.get(status)

    st.html("""
        <style>
        div[class*="st-key-fetch_portrait_"] button {
            background: transparent !important;
            border: 1px solid #D4C1A7 !important;
            border-radius: 6px !important;
            color: #906A52 !important;
            min-height: 28px !important;
            padding: 3px 10px !important;
            box-shadow: none !important;
        }

        div[class*="st-key-fetch_portrait_"] button p {
            font-family: Georgia, serif !important;
            font-size: 12px !important;
            color: #906A52 !important;
        }

        div[class*="st-key-fetch_portrait_"] button:hover {
            background: #EDE3D4 !important;
            border-color: #A98160 !important;
        }

        /* Discovery dialog — portrait lookup spinner */

        [role="dialog"]:has(.litlas-discovery-edit-name)
        [data-testid="stSpinner"] {
            color: #906A52 !important;
            margin: 0 !important;
            padding: 0 !important;
        }

        [role="dialog"]:has(.litlas-discovery-edit-name)
        [data-testid="stSpinner"] p {
            font-family: Georgia, serif !important;
            font-size: 13px !important;
            font-style: italic !important;
            color: #906A52 !important;
            line-height: 1.3 !important;
        }

        [role="dialog"]:has(.litlas-discovery-edit-name)
        [data-testid="stSpinner"] svg {
            color: #906A52 !important;
        }

        </style>
    """)

    author = {
        "id": author_id,
        "name": name,
        "wikidata_id": qid or None,
    }

    if st.button(
        "Retry Portrait" if stored_message else "Fetch Portrait",
        icon=":material/download:",
        key=f"fetch_portrait_{key}",
        type="secondary",
        width="content",
    ):
        st.session_state.pop(fallback_key, None)
        st.session_state.pop(review_key, None)

        try:
            with st.spinner("Looking up author portrait..."):

                resolved_qid, identity_status = (
                    resolve_author_identity(author)
                )

                if identity_status == "existing":

                    result = collect_author(
                        author,
                        load_author_portrait_metadata(),
                        delay=2,
                    )

                    clear_author_profile_cache()

                    if result in ("collected", "existing"):
                        discovery_portrait_message(
                            "Portrait retrieved successfully."
                        )
                        return

                    elif result == "review_required":
                        st.session_state[fallback_key] = (
                            "Portrait licence requires review."
                        )

                    else:
                        st.session_state[fallback_key] = (
                            "No portrait available on Wikidata."
                        )

                elif identity_status == "review_identity":

                    st.session_state[review_key] = resolved_qid

                else:
                    st.session_state[fallback_key] = (
                        "No matching author found."
                    )

        except Exception:
            st.session_state[fallback_key] = (
                "Portrait lookup unsuccessful. Please try again."
            )

    message = (
        st.session_state.get(fallback_key)
        or stored_message
    )

    if message:
        discovery_portrait_message(message)

    if (
        fallback_key in st.session_state
        or st.session_state.get(review_key)
        or st.session_state.get(f"{key}_profile")
    ):
        _render_discovery_identity_lookup(
            author,
            key,
        )

def _render_discovery_identity_lookup(author, key):
    """Offer alternative identity lookup and approval."""

    author_id = author["id"]
    name = author["name"]

    review_key = f"{key}_review"
    fallback_key = f"{key}_fallback"
    manual_key = f"{key}_manual"
    profile_key = f"{key}_profile"

    st.html("""
        <style>
        div[class*="st-key-discovery_identity_actions_"] button {
            background: transparent !important;
            color: #906A52 !important;
            border: 1px solid #D4C1A7 !important;
            border-radius: 6px !important;
            min-height: 28px !important;
            padding: 3px 10px !important;
            box-shadow: none !important;
        }

        div[class*="st-key-discovery_identity_actions_"] button p {
            font-family: Georgia, serif !important;
            font-size: 13px !important;
            color: #906A52 !important;
        }

        div[class*="st-key-discovery_identity_actions_"] button:hover {
            background: #EDE3D4 !important;
            border-color: #A98160 !important;
        }
        </style>
    """)

    def load_identity(qid):
        try:
            with st.spinner("Looking up author..."):
                profile = lookup_author_for_discovery(
                    name,
                    qid=qid,
                )

            if profile and profile.get("wikidata_id") == qid:
                st.session_state[profile_key] = profile
            else:
                discovery_portrait_message(
                    "No matching identity found."
                )

        except WikidataRateLimit:
            discovery_portrait_message(
                "Wikidata is temporarily unavailable."
            )

        except Exception:
            discovery_portrait_message(
                "Identity lookup unsuccessful."
            )

    suggested_qid = st.session_state.pop(review_key, None)

    if suggested_qid:
        st.session_state.setdefault(fallback_key, "")
        load_identity(suggested_qid)

    if not st.session_state.get(profile_key):

        with st.container(
            key=f"discovery_identity_actions_{key}",
            horizontal=True,
            gap="small",
        ):
            lookup = st.button(
                "Look up",
                icon=":material/search:",
                key=f"{key}_lookup",
                width="content",
            )

            manual = st.button(
                "Wikidata ID",
                key=f"{key}_manual_button",
                width="content",
            )

        if lookup:
            try:
                matches = find_author_candidates(name)

                if matches:
                    st.session_state[f"{key}_matches"] = matches
                else:
                    discovery_portrait_message(
                        "No matching author found."
                    )

            except Exception:
                discovery_portrait_message(
                    "Lookup unsuccessful. Please try again."
                )

        if manual:
            st.session_state[manual_key] = True
            st.session_state.pop(f"{key}_matches", None)

        matches = st.session_state.get(f"{key}_matches", [])

        if matches:
            match_lookup = {
                item["id"]: item for item in matches
            }

            selected = st.selectbox(
                "Select an identity",
                options=list(match_lookup),
                index=None,
                format_func=lambda value: (
                    match_lookup[value]["label"]
                    + " · "
                    + (match_lookup[value].get("description") or "")
                ),
                key=f"{key}_selected_identity",
            )

            if selected:
                load_identity(selected)

        if st.session_state.get(manual_key):

            manual_qid = st.text_input(
                "Wikidata ID",
                placeholder="e.g. Q552892",
                key=f"{key}_qid_input",
            ).strip().upper()

            if st.button(
                "Look up",
                icon=":material/search:",
                key=f"fetch_portrait_manual_{key}",
                disabled=not manual_qid,
                width="content",
            ):
                if re.fullmatch(r"Q[1-9][0-9]*", manual_qid):
                    load_identity(manual_qid)
                else:
                    discovery_portrait_message(
                        "Please enter a valid Wikidata ID."
                    )

    profile = st.session_state.get(profile_key)

    if not profile:
        return

    birth = profile.get("birth_year")
    death = profile.get("death_year")

    lifespan = (
        f"{birth}–{death}"
        if birth and death
        else f"b. {birth}" if birth else ""
    )

    st.html(f"""
        <div style="
            font-family: Georgia, serif;
            color: #795740;
            margin: 8px 0;
            line-height: 1.4;
        ">
            <div style="
                font-size: 19px;
                font-weight: 600;
            ">
                {escape(profile["wikidata_label"])}
            </div>

            <div style="
                font-size: 13px;
                font-style: italic;
                color: #906A52;
            ">
                {escape(lifespan)}
            </div>

            <div style="
                font-size: 13px;
                color: #99836C;
            ">
                {escape(profile.get("description") or "")}
            </div>
        </div>
    """)

    with st.container(
        key=f"discovery_identity_actions_approval_{key}",
        horizontal=True,
        gap="small",
    ):
        approve = st.button(
            "Approve",
            icon=":material/check:",
            key=f"{key}_approve",
            width="content",
        )

        reject = st.button(
            "Not this author",
            key=f"{key}_reject",
            width="content",
        )

    if reject:
        st.session_state.pop(profile_key, None)
        st.session_state.pop(f"{key}_matches", None)
        st.session_state[fallback_key] = (
            "Try another identity."
        )
        st.session_state.pop(f"{key}_approved_qid", None)
        st.rerun(scope="fragment")

    if approve:
        approved_qid = profile["wikidata_id"]

        if (
            author.get("wikidata_id")
            and author["wikidata_id"] != approved_qid
        ):
            discovery_portrait_message(
                "A different Wikidata identity is already linked."
            )
            return

        st.session_state[f"{key}_approved_qid"] = approved_qid

        discovery_portrait_message(
            "Identity approved. Save to collect the portrait."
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
    matches_key = "discovery_wikidata_matches"
    manual_qid_key = "discovery_manual_qid_mode"

    # Reset lookup information when the author changes.
    if st.session_state.get(name_key) != name:
        st.session_state[name_key] = name

        st.session_state.pop(profile_key, None)
        st.session_state.pop(manual_key, None)
        st.session_state.pop(approved_key, None)

        st.session_state.pop(matches_key, None)
        st.session_state.pop(manual_qid_key, None)

        st.session_state.pop("discovery_author_country", None)
        st.session_state.pop("discovery_confirm_similar", None)
        st.session_state.pop("discovery_selected_qid", None)
        st.session_state.pop("discovery_manual_qid", None)
        st.session_state.pop("discovery_lookup_missing", None)

    wikidata_id = (existing or {}).get("wikidata_id") or None
    iso3 = None
    confirm_similar = False
    ready_to_save = existing is not None

    if existing and wikidata_id:
        st.caption("Already in Litlas.")

        if not author_portrait_data_uri(wikidata_id):
            discovery_portrait_message(
                "Portrait retrieval will be attempted on Save."
            )
    elif existing:
        st.caption("Already in Litlas. Link a Wikidata ID or keep the existing author without one.")

    if not wikidata_id:
        profile = st.session_state.get(profile_key)
        manual_entry = st.session_state.get(manual_key, False)

        # ----------------------------------------------
        # WIKIDATA LOOKUP
        # ----------------------------------------------

        matches = st.session_state.get(matches_key, [])
        manual_qid_mode = st.session_state.get(
            manual_qid_key, False
        )

        def load_selected_identity(qid):
            """Retrieve the biography of the selected identity."""

            try:
                with st.spinner("Looking up author..."):
                    result = lookup_author_for_discovery(
                        name,
                        qid=qid,
                    )

            except WikidataRateLimit:
                st.caption(
                    "Wikidata is temporarily rate-limited. "
                    "Please retry later."
                )
                return

            except Exception:
                st.caption(
                    "Identity lookup unsuccessful. "
                    "Please check the Wikidata ID or retry."
                )
                return

            if result:
                st.session_state[profile_key] = result
                st.session_state.pop(matches_key, None)
                st.session_state.pop(manual_qid_key, None)
                st.session_state.pop(
                    "discovery_lookup_missing", None
                )
                st.rerun()
            else:
                st.warning("No identity returned. Check the ID and retry.")

        if manual_entry and st.button("Look up on Wikidata", key="discovery_retry_lookup"):
            st.session_state.pop(manual_key, None)
            st.session_state.pop(approved_key, None)
            st.rerun()

        if not profile and not manual_entry:

            # Multiple matching identities

            if matches:

                with st.container(key="litlas_discovery_identity_selection"):

                    st.html("""
                        <style>
                        .st-key-litlas_discovery_identity_selection {
                            margin-top: 12px;
                            margin-bottom: 12px;
                        }

                        .st-key-litlas_discovery_identity_selection
                        [data-testid="stCaptionContainer"] {
                            margin-bottom: 8px;
                        }

                        .st-key-litlas_discovery_identity_selection
                        div[role="radiogroup"] {
                            gap: 8px;
                        }

                        .st-key-litlas_discovery_identity_selection
                        div[role="radiogroup"] label {
                            line-height: 1.5;
                        }
                        </style>
                    """)

                    st.caption("Multiple literary identities found.")

                    match_lookup = {
                        match["id"]: match
                        for match in matches
                    }

                    selected_qid = st.radio(
                        "Select an identity",
                        options=list(match_lookup),
                        format_func=lambda qid: (
                            match_lookup[qid].get("description")
                            or match_lookup[qid]["label"]
                        ),
                        index=None,
                        label_visibility="collapsed",
                        key="discovery_selected_qid",
                    )

                with st.container(
                    key="litlas_discovery_lookup_actions"
                ):
                    select_col, reject_col = st.columns(
                        2,
                        gap="small",
                        vertical_alignment="center",
                    )

                with select_col:
                    if st.button(
                        "Select identity",
                        icon=":material/check:",
                        key="discovery_select_identity",
                        disabled=selected_qid is None,
                        width="content",
                    ):
                        load_selected_identity(selected_qid)

                with reject_col:
                    if st.button(
                        "None of these",
                        key="discovery_reject_matches",
                        width="content",
                    ):
                        st.session_state.pop(matches_key, None)
                        st.session_state[manual_qid_key] = True
                        st.rerun()

                return

            # Manual Wikidata ID
            if manual_qid_mode:

                manual_qid = st.text_input(
                    "Wikidata ID",
                    placeholder="e.g. Q16285",
                    key="discovery_manual_qid",
                ).strip()

                with st.container(
                    key="litlas_discovery_lookup_actions"
                ):
                    fetch_col, manual_col = st.columns(
                        2,
                        gap="small",
                        vertical_alignment="center",
                    )

                with fetch_col:
                    if st.button(
                        "Fetch",
                        icon=":material/search:",
                        key="discovery_lookup_qid",
                        disabled=not manual_qid,
                        width="content",
                    ):
                        load_selected_identity(manual_qid)

                with manual_col:
                    if st.button(
                        "Keep existing" if existing else "Enter manually",
                        key="discovery_manual_fallback",
                        width="content",
                    ):
                        st.session_state[manual_key] = True
                        st.session_state.pop(
                            manual_qid_key, None
                        )
                        st.rerun()

                return

            # Standard name lookup
            with st.container(
                key="litlas_discovery_lookup_actions"
            ):
                lookup_col, qid_col, manual_col = st.columns(
                    3,
                    gap="small",
                    vertical_alignment="center",
                )

            with lookup_col:
                lookup_requested = st.button(
                    "Look up",
                    icon=":material/search:",
                    key="discovery_lookup_button",
                    width="content",
                )

            with qid_col:
                if st.button(
                    "Wikidata ID",
                    key="discovery_enter_qid",
                    width="content",
                ):
                    st.session_state[manual_qid_key] = True
                    st.rerun()

            with manual_col:
                if st.button(
                    "Keep existing" if existing else "Enter manually",
                    key="discovery_manual_button",
                    width="content",
                ):
                    st.session_state[manual_key] = True
                    st.rerun()

            if lookup_requested:

                try:
                    with st.spinner("Looking up author..."):
                        matches = find_author_candidates(name)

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

                if len(matches) == 1:
                    load_selected_identity(matches[0]["id"])

                elif len(matches) > 1:
                    st.session_state[matches_key] = matches
                    st.rerun()

                else:
                    st.session_state[
                        "discovery_lookup_missing"
                    ] = name

            if st.session_state.get(
                "discovery_lookup_missing"
            ) == name:
                st.caption(
                    "No matching literary identity found. "
                    "Try a Wikidata ID or enter details manually."
                )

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
                    padding:0;
                    line-height:1.35;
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

                with st.container(key="litlas_discovery_approval_actions"):
                    approve_col, reject_col = st.columns(
                        2,
                        gap="small",
                        vertical_alignment="center",
                    )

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
                        st.session_state.pop(manual_key, None)
                        st.rerun()

                return

        # ----------------------------------------------
        # COUNTRY SELECTION
        # ----------------------------------------------

        if st.session_state.pop(
            "discovery_lookup_missing", None
        ) == name:
            st.caption("No matching identity found on Wikidata.")

        if existing:
            st.caption(f"Keeping saved country · {existing.get('country') or 'Unknown'}")
        else:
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

        source_col, book_col = st.columns(
            2,
            gap="small",
        )

        with source_col:
            source = st.text_input(
                "Discovered through",
                placeholder="Book, conversation...",
                key="discovery_source",
            )

        with book_col:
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
                save_author_discovery(
                    author_id=author_id,
                    link_wikidata_id=wikidata_id,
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

        if wikidata_id and not author_portrait_data_uri(wikidata_id):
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


def _discovery_links(value):
    """Keep stored URLs intact and abbreviate only their visible text."""
    parts = []
    end = 0
    for match in re.finditer(r"""https?://[^\s<>"']+""", value, re.I):
        url = match.group().rstrip(".,;:!")
        while url.endswith(")") and url.count(")") > url.count("("):
            url = url[:-1]
        try:
            parsed = urlsplit(url)
            host = parsed.hostname
            if not host or parsed.username is not None or "\\" in url:
                continue
        except ValueError:
            continue
        parts.append(escape(value[end:match.start()]))
        label = host.removeprefix("www.")
        if parsed.path.lower().endswith(".pdf"):
            label += " · PDF"
        parts.append(
            f'<a href="{escape(url)}" target="_blank" rel="noopener noreferrer" '
            f'style="color:#795740;text-underline-offset:3px">{escape(label)} ↗</a>'
        )
        end = match.start() + len(url)
    return "".join(parts) + escape(value[end:])


def render_discovery_card(author):
    """Display an author awaiting discovery."""

    author_id = author["author_id"]
    qid = author.get("wikidata_id")

    portrait = author_portrait_data_uri(qid)
    lifespan = author_lifespan(qid)

    name = escape(author["name"])
    country = escape(author.get("country") or "")
    source = _discovery_links(author.get("discovery_source") or "")
    suggested = _discovery_links(author.get("suggested_book") or "")
    note = _discovery_links(author.get("note") or "")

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
                    '<span class="litlas-book-mark" role="img" '
                    'aria-label="Suggested reading" title="Suggested reading">'
                    '</span>'
                    f'<i>{suggested}</i></div>'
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

    if st.button(
        ":material/edit:",
        key=f"discovery_pencil_{author_id}",
        help=f"Edit discovery details for {author['name']}",
        type="tertiary",
    ):
        edit_discovery_dialog(author)


@st.dialog("Edit discovery details")
def edit_discovery_dialog(author):
    author_id = author["author_id"]
    st.html("""
        <style>
        [role="dialog"]:has(.litlas-discovery-edit-name) {
            background: #F7F1E5 !important;
            border: 1px solid #D4C1A7;
            border-radius: 16px;
            color: #594334;
        }
        [role="dialog"]:has(.litlas-discovery-edit-name) :is(h1,h2,h3,[data-testid="stDialogTitle"],[data-testid="stDialogTitle"] p) {
            font: normal 22px/1.2 Georgia, serif !important;
            color: #795740 !important;
        }
        .litlas-discovery-edit-name {
            font: italic 20px/1.25 Georgia, serif;
            color: #795740;
            border-bottom: 1px solid #D4C1A7;
            padding-bottom: 8px;
        }
        [role="dialog"]:has(.litlas-discovery-edit-name) label p {
            font: 15px Georgia, serif !important;
            color: #70543F !important;
        }
        [role="dialog"]:has(.litlas-discovery-edit-name) :is([data-baseweb="input"],[data-baseweb="base-input"],[data-baseweb="textarea"],input,textarea) {
            background: #FFFBF3 !important;
            color: #513E30 !important;
            font: 16px Georgia, serif !important;
        }
        [role="dialog"]:has(.litlas-discovery-edit-name) [data-testid="stHorizontalBlock"] {
            flex-wrap: nowrap !important;
            gap: 8px !important;
        }
        [role="dialog"]:has(.litlas-discovery-edit-name) [data-testid="stColumn"] {
            min-width: 0 !important;
            flex: 1 1 0 !important;
        }
        </style>
    """)
    st.html(f'<div class="litlas-discovery-edit-name">{escape(author["name"])}</div>')

    qid = str(author.get("wikidata_id") or "")
    portrait_key = f"retry_edit_{author_id}"

    _retry_missing_portrait(
        author_id,
        author["name"],
        qid,
        portrait_key,
    )

    link_id = st.session_state.get(
        f"{portrait_key}_approved_qid"
    )
    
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
            "Save",
            key=f"discovery_update_{author_id}",
        ):
            try:
                save_author_discovery(
                    author_id=author_id,
                    link_wikidata_id=link_id,
                    discovery_source=new_source,
                    note=new_note,
                    suggested_book=new_book,
                )
            except ValueError as exc:
                st.error(str(exc))
            else:
                if link_id:
                    for suffix in (
                        "approved_qid",
                        "profile",
                        "fallback",
                        "review",
                        "manual",
                        "matches",
                    ):
                        st.session_state.pop(
                            f"{portrait_key}_{suffix}", None
                        )
                    try:
                        result = collect_author(
                            {
                                "id": author_id,
                                "name": author["name"],
                                "wikidata_id": link_id,
                            },
                            load_author_portrait_metadata(),
                            delay=2,
                        )

                        clear_author_profile_cache()

                        messages = {
                            "collected": "Portrait successfully retrieved.",
                            "existing": "Portrait already available.",
                            "missing_portrait": (
                                "No portrait available on Wikidata."
                            ),
                            "review_required": (
                                "Portrait requires licence review."
                            ),
                            "missing_identity": (
                                "No matching author found."
                            ),
                            "review_identity": (
                                "Author identity requires confirmation."
                            ),
                        }

                        st.session_state["discovery_saved_message"] = (
                            messages.get(
                                result,
                                "Portrait retrieval unsuccessful.",
                            )
                        )

                    except Exception:
                        st.session_state["discovery_saved_message"] = (
                            "Details saved. Portrait retrieval unsuccessful."
                        )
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


def render_author_discoveries(is_mobile=False):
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
            "discovery_wikidata_matches",
            "discovery_manual_qid_mode",
            "discovery_selected_qid",
            "discovery_manual_qid",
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
        discovery_portrait_message(message)

    with st.expander("Add an author for discovery"):
        render_add_discovery()

    st.html('<div style="height: 12px;"></div>')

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

    st.html("""
        <style>
        .litlas-book-mark {
            display: inline-flex;
            vertical-align: -1px;
            margin-right: 6px;
            color: #906847;
        }
        .litlas-book-mark::before, .litlas-book-mark::after {
            content: "";
            width: 8px;
            height: 12px;
            box-sizing: border-box;
            border: 1.5px solid currentColor;
            border-radius: 2px 3px 0 1px;
            transform: skewY(10deg);
        }
        .litlas-book-mark::after {
            transform: skewY(-10deg);
            margin-left: -1px;
        }
        div[class*="st-key-discovery_card_"] {
            position: relative;
        }
        .litlas-discovery-card .litlas-discovery-information {
            flex: 1;
            min-width: 0;
            overflow-wrap: anywhere;
        }
        .litlas-discovery-card .litlas-discovery-name {
            padding-right: 42px;
        }
        div[class*="st-key-discovery_pencil_"] {
            position: absolute !important;
            top: 0;
            right: 0;
            width: 40px !important;
            z-index: 2;
        }
        div[class*="st-key-discovery_pencil_"] button {
            width: 40px !important;
            height: 40px;
            padding: 0 !important;
            color: #906847 !important;
            border: none !important;
            background: transparent !important;
        }
        div[class*="st-key-discovery_pencil_"] button:hover {
            background: #A981601A !important;
        }
        div[class*="st-key-discovery_pencil_"] button span {
            color: inherit !important;
            font-size: 19px !important;
        }
        </style>
    """)

    # Responsive discovery collection
    with st.container(
        key="litlas_discovery_grid",
        gap="small",
    ):
        if is_mobile:
            for author in authors:
                with st.container(
                    key=f"discovery_card_{author['author_id']}",
                    gap="xxsmall",
                ):
                    render_discovery_card(author)
            return

        for start in range(0, len(authors), 2):

            columns = st.columns(2, gap="medium")

            for col, author in zip(
                columns,
                authors[start:start + 2],
            ):
                with col:
                    with st.container(
                        key=f"discovery_card_{author['author_id']}",
                        gap="xxsmall",
                    ):
                        render_discovery_card(author)