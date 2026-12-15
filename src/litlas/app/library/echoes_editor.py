"""Manage memorable literary quotations in Litlas."""

import streamlit as st

from litlas.db_backend import get_repository, is_postgres


LANGUAGES = {
    "en": "English",
    "es": "Spanish",
    "de": "German",
    "fr": "French",
    "it": "Italian",
    "pt": "Portuguese",
    "ar": "Arabic",
    "hi": "Hindi",
    "ru": "Russian",
    "zh": "Chinese",
    "ja": "Japanese",
}


def _render_echo_form(repo, echo=None):
    """Render a shared form for creating and editing echoes."""

    editing = echo is not None
    data = echo or {}

    revision = st.session_state.get("echo_form_revision", 0)

    prefix = (
        f"echo_edit_{data['id']}"
        if editing
        else f"echo_add_{revision}"
    )

    authors = repo.get_authors_for_favourites()

    if not authors:
        st.info("Please register an author first.")
        return

    author_names = {
        row["id"]: row["name"]
        for row in authors
    }

    author_ids = list(author_names)
    current_author = data.get("author_id")

    author_id = st.selectbox(
        "Author",
        options=author_ids,
        index=(
            author_ids.index(current_author)
            if current_author in author_ids
            else None
        ),
        format_func=lambda value: author_names[value],
        placeholder="Find an author...",
        label_visibility="collapsed",
        key=f"{prefix}_author",
    )

    st.caption("Select the author of the literary quotation.")

    if author_id is None:
        return
    # Retrieve works only for the selected author.
    works = repo.get_works_for_echoes(author_id)

    work_titles = {
        row["id"]: row["title"]
        for row in works
    }

    # Allow selecting an existing work or entering a new title.
    title_to_id = {
        title: work_id
        for work_id, title in work_titles.items()
    }

    # Include previously entered collection titles.
    previous_echoes = repo.get_echoes(
        author_id=author_id,
        include_hidden=True,
    )

    saved_titles = {
        echo["work_title_fallback"].strip()
        for echo in previous_echoes
        if echo.get("work_title_fallback")
    }

    # Combine registered works and previously entered titles.
    title_options = sorted(
        set(title_to_id) | saved_titles,
        key=str.casefold,
    )


    current_title = (
        work_titles.get(data.get("work_id"))
        or data.get("work_title_fallback")
        or ""
    )

    if current_title and current_title not in title_options:
        title_options.append(current_title)

    selected_title = st.selectbox(
        "Book or collection",
        options=title_options,
        index=(
            title_options.index(current_title)
            if current_title in title_options
            else None
        ),
        accept_new_options=True,
        placeholder="Select or enter a title...",
        key=f"{prefix}_work_title_{author_id}",
    )

    work_id = title_to_id.get(selected_title)

    work_title_fallback = (
        selected_title
        if work_id is None
        else None
    )

    with st.form(key=f"{prefix}_form"):

        source_title = st.text_input(
            "Poem, story or chapter",
            value=data.get("source_title") or "",
            placeholder="Optional",
        )

        quote_text = st.text_area(
            "Quotation",
            value=data.get("quote_text") or "",
            height=160,
            placeholder="Preserve the words that touched you…",
        )

        current_language = data.get("language", "en")

        languages = dict(LANGUAGES)

        if current_language not in languages:
            languages[current_language] = current_language

        language_codes = list(languages)

        language = st.selectbox(
            "Language",
            options=language_codes,
            index=language_codes.index(current_language),
            format_func=lambda code: languages[code],
        )

        with st.expander("Optional details"):

            attribution = st.text_input(
                "Attribution",
                value=data.get("attribution") or "",
                placeholder="e.g. Proverb spoken by Zarifa",
            )

            translation = st.text_area(
                "Translation",
                value=data.get("translation") or "",
                height=100,
            )

            personal_note = st.text_area(
                "Personal reflection",
                value=data.get("personal_note") or "",
                height=100,
            )

        is_visible = st.checkbox(
            "Visible in the public collection",
            value=data.get("is_visible", True),
        )

        submitted = st.form_submit_button(
            "Save Changes" if editing else "Save Echo",
        )

    if not submitted:
        return

    payload = {
        "author_id": author_id,
        "work_id": work_id,
        "work_title_fallback": work_title_fallback,
        "source_title": source_title,
        "quote_text": quote_text,
        "language": language,
        "translation": translation,
        "personal_note": personal_note,
        "attribution": attribution,
        "is_visible": is_visible,
    }

    try:
        if editing:
            repo.update_echo(
                echo_id=data["id"],
                **payload,
            )
        else:
            repo.add_echo(**payload)

    except ValueError as exc:
        st.error(str(exc))
        return

    st.session_state["echoes_message"] = (
        "Echo updated."
        if editing
        else "Your words have been preserved."
    )

    if not editing:
        st.session_state["echo_form_revision"] = revision + 1

    st.rerun()


def _render_manage_echoes(repo):
    """Browse, edit and delete preserved quotations."""

    echoes = repo.get_echoes(include_hidden=True)

    if not echoes:
        st.info("Your Echoes collection is waiting to begin.")
        return

    st.caption(f"{len(echoes)} preserved quotations")

    echo_lookup = {
        echo["id"]: echo
        for echo in echoes
    }

    def echo_label(echo_id):
        echo = echo_lookup[echo_id]

        preview = " ".join(echo["quote_text"].split())

        if len(preview) > 80:
            preview = preview[:80] + "…"

        return " · ".join(
            part for part in (
                echo["author"],
                echo.get("work_title"),
                echo.get("source_title"),
                preview,
            )
            if part
        )

    selected_id = st.selectbox(
        "Find an Echo",
        options=list(echo_lookup),
        format_func=echo_label,
        index=None,
        placeholder="Find an author, poem or quotation...",
        label_visibility="collapsed",
        key="echoes_selected_id",
    )

    if selected_id is None:
        return

    echo = echo_lookup[selected_id]

    _render_echo_form(repo, echo=echo)

    with st.expander("Delete this Echo"):

        confirmed = st.checkbox(
            "I want to permanently delete this quotation.",
            key=f"echo_delete_confirm_{selected_id}",
        )

        if st.button(
            "Delete Echo",
            disabled=not confirmed,
            key=f"echo_delete_{selected_id}",
        ):
            try:
                repo.delete_echo(selected_id)
            except ValueError as exc:
                st.error(str(exc))
            else:
                st.session_state["echoes_message"] = (
                    "Echo deleted."
                )
                st.rerun()

def render_echoes_editor():
    """Render the Echoes management workspace."""

    if not is_postgres():
        st.info("Echoes requires the PostgreSQL backend.")
        return

    repo = get_repository()

    if "litlas_echoes_view" not in st.session_state:
        st.session_state["litlas_echoes_view"] = "Add an Echo"

    with st.container(
        key="litlas_editor_card",
        border=True,
    ):
        with st.container(
            key="litlas_author_navigation",
            horizontal=True,
            horizontal_alignment="left",
            gap="small",
        ):
            for view, key in (
                ("Add an Echo", "echo_nav_add"),
                ("Manage Echoes", "echo_nav_manage"),
            ):
                selected = (
                    st.session_state["litlas_echoes_view"] == view
                )

                if st.button(
                    view,
                    key=key,
                    type="primary" if selected else "secondary",
                    width="content",
                ):
                    st.session_state["litlas_echoes_view"] = view
                    st.rerun()

        echo_view = st.session_state["litlas_echoes_view"]

        message = st.session_state.pop("echoes_message", None)

        if message:
            st.success(message)

        if echo_view == "Add an Echo":
            st.caption(
                "Preserve the words that stayed with you."
            )
            _render_echo_form(repo)

        else:
            st.caption(
                "Revisit and curate your preserved quotations."
            )
            _render_manage_echoes(repo)
 