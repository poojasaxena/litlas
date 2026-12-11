"""Interactive author portrait enrichment."""

import streamlit as st

from litlas.db_backend import connect, is_postgres

from litlas.enrichment.author_portraits import (
    collect_author,
    load_metadata,
    resolve_author_identity,
)

from litlas.processing.paths import author_portrait_dir
from html import escape

def portrait_message(message):
    st.html(f"""
        <div style="
            font-family: Georgia, serif;
            font-size: 12px;
            font-style: italic;
            color: #906A52;
            margin: 0;
            padding: 0 2px;
        ">
            {escape(message)}
        </div>
    """)

def render_portrait_enrichment(author):
    """Allow manual portrait enrichment from the author editor."""

    author = dict(author)
    author_id = int(author["id"])
    qid = author.get("wikidata_id") or ""

    metadata = load_metadata()
    profile = metadata.get(qid, {})
    status = profile.get("portrait_status")

    portrait = profile.get("portrait")

    if (
        status == "collected"
        and portrait
        and (author_portrait_dir() / portrait).is_file()
    ):
        return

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

    /* Vintage portrait lookup spinner */
    .st-key-litlas_author_identity_enrichment
    [data-testid="stSpinner"] p {
        font-family: Georgia, serif !important;
        font-size: 13px !important;
        font-style: italic !important;
        color: #906A52 !important;
    }

    .st-key-litlas_author_identity_enrichment
    [data-testid="stSpinner"] {
        color: #906A52 !important;
    }
    </style>
    """)

    review_key = f"portrait_identity_review_{author_id}"

    def fetch_portrait():
        author_portrait_dir().mkdir(
            parents=True, exist_ok=True
        )

        result = collect_author(
            author,
            load_metadata(),
            delay=10,
        )

        st.session_state.pop(review_key, None)

        if result == "collected":
            st.rerun()

        elif result == "missing_portrait":
            portrait_message("No portrait available on Wikidata.")

        elif result == "review_required":
            portrait_message("Portrait licence requires review.")

        elif result == "existing":
            st.rerun()

    if st.button(
        "Retry Portrait" if status else "Fetch Portrait",
        icon=":material/download:",
        key=f"fetch_portrait_{author_id}",
        type="secondary",
    ):
        try:
            with st.spinner("Looking up author portrait..."):

                resolved_qid, identity_status = (
                    resolve_author_identity(author)
                )

                if identity_status == "existing":
                    fetch_portrait()

                elif identity_status == "review_identity":
                    st.session_state[review_key] = resolved_qid

                else:
                    portrait_message("No matching author found on Wikidata.")

        except Exception as exc:
            portrait_message(f"Portrait lookup failed: {exc}")

    suggested_qid = st.session_state.get(review_key)

    if suggested_qid:

        st.markdown(
            f"Suggested identity: "
            f"[{suggested_qid}]"
            f"(https://www.wikidata.org/wiki/{suggested_qid})"
        )

        if st.button(
            "Approve Identity",
            key=f"approve_portrait_identity_{author_id}",
        ):
            try:
                placeholder = "%s" if is_postgres() else "?"

                with connect() as db:
                    db.execute(
                        f"""
                        UPDATE authors
                        SET wikidata_id = {placeholder}
                        WHERE id = {placeholder}
                          AND COALESCE(wikidata_id, '') = ''
                        """,
                        (suggested_qid, author_id),
                    )

                    row = db.execute(
                        f"""
                        SELECT wikidata_id
                        FROM authors
                        WHERE id = {placeholder}
                        """,
                        (author_id,),
                    ).fetchone()

                    if row is None or row["wikidata_id"] != suggested_qid:
                        raise ValueError(
                            "Author identity has changed."
                        )

                    db.commit()

                author["wikidata_id"] = suggested_qid

                with st.spinner("Collecting portrait..."):
                    fetch_portrait()

            except Exception as exc:
                st.warning(f"Enrichment failed: {exc}")