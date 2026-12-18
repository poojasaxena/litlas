"""
litlas.app.pages.3_Library_Management
Library Management workspace for Litlas.
"""

import streamlit as st
import base64
from pathlib import Path
from textwrap import dedent

from litlas.db_backend import is_postgres
from litlas.app.library.author_favourites import (
    render_author_favourites,
    render_favourite_collection,
)

from textwrap import dedent
from litlas.app.library.echoes_editor import render_echoes_editor
from litlas.app.library.author_details import render_author_details
from litlas.app.library.book_add import render_add_book
from litlas.app.ui import apply_page_style, render_page_header, is_mobile_browser
from litlas.app.library.book_editor import render_book_editor_contents
from litlas.database.importer import (
    preview_goodreads_import,
    resolve_goodreads_date_conflict,
)
from litlas.db_backend import get_repository
from litlas.processing.paths import illustration_path
from litlas.app.library.unforgotten_editor import render_unforgotten_editor
from litlas.app.library.author_discoveries import render_author_discoveries

ADD_BOOK_ICON = str(illustration_path("add_book"))
EDIT_BOOK_ICON = str(illustration_path("edit_book"))
AUTHOR_ICON = str(illustration_path("author"))
FAVOURITE_ICON = str(illustration_path("favourite"))
UNFORGOTTEN_ICON = str(illustration_path("unforgotten"))

def image_to_base64(path: str) -> str:
    return base64.b64encode(Path(path).read_bytes()).decode("ascii")

st.set_page_config(
    page_title="Library Management · Litlas",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="collapsed",
)

apply_page_style()
is_mobile = is_mobile_browser()

render_page_header(
    "Library Management",
    "A home for books and their stories",
    illustration="lib_management",
    illustration_size=230,
    illustration_top=-42,
    ornament_offset_y=-6,
    subtitle_offset_y=-6,

    illustration_left=0,
    heading_gap=20,
    title_height=90,
    ornament_width=200,

    # Mobile illustration on the left
    mobile_title_svg="Ledger.svg",
    mobile_title_width=140,

    mobile_illustration_size=100,
    mobile_illustration_top=0,  # Move the illustration up 4 px

    # Mobile layout of the text group
    mobile_heading_gap=-10,         # Gap between the illustration and text columns
    mobile_heading_offset_x=-45, # Move the entire text group left 45 px

    # Individual elements, from top to bottom
    mobile_eyebrow_offset_x=15,
    mobile_eyebrow_offset_y=-10,    # Move the eyebrow up 9 px
    mobile_title_offset_x=50,
    mobile_title_offset_y=-10,      # Move the large Litlas lettering up 12 px
    mobile_ornament_width=90,       # Thin decorative line
    mobile_ornament_offset_x=10,
    mobile_ornament_offset_y=-12,   # Move the line up
    mobile_subtitle_offset_x=13,    # Where stories meet the world
    mobile_subtitle_offset_y=-12,   # Move “Where stories meet the world” up
    mobile_header_bottom_gap=-90,    # Pull the mobile navigation up toward the header
)

# Handle a book-editing request from the map only once.
requested_book_id = st.query_params.get("edit_book")

if requested_book_id:
    st.session_state["pending_edit_book_id"] = requested_book_id
    st.session_state.library_tool = "Edit a Book"
    del st.query_params["edit_book"]

def render_owner_access_message(button_label, callback):
    st.html("""
        <div style="
            margin: 35px auto 0;
            text-align: center;
            font-family: Georgia, serif;
        ">
            <div style="
                font-size: 22px;
                font-weight: 600;
                color: #58412F;
                margin-bottom: 8px;
            ">
                Owner's Library
            </div>
            <div style="
                font-size: 16px;
                font-style: italic;
                color: #81776E;
            ">
                This page is reserved for its creator.
            </div>
        </div>
    """)

    with st.container(
        key="litlas_owner_access_action",
        horizontal=True,
        horizontal_alignment="center",
    ):
        st.button(button_label, on_click=callback)
        
# Local SQLite: preserve existing Library Management access.
# Cloud PostgreSQL: require authenticated owner access.
# Local SQLite: preserve existing Library Management access.
# Cloud PostgreSQL: require authenticated owner access.
if is_postgres():
    auth_config = st.secrets.get("auth", {})
    admin_email = str(st.secrets.get("admin_email", "")).strip().casefold()

    if not auth_config or not admin_email:
        st.error("Library Management authentication is not configured.")
        st.stop()

    if not getattr(st.user, "is_logged_in", False):
        render_owner_access_message("Log in with Google", st.login)
        st.stop()

    user_email = str(st.user.get("email", "")).strip().casefold()
    email_verified = st.user.get("email_verified") is True

    if not email_verified or user_email != admin_email:
        render_owner_access_message("Log out", st.logout)
        st.stop()

    user_email = str(st.user.get("email", "")).strip().casefold()
    email_verified = st.user.get("email_verified") is True

    if not email_verified or user_email != admin_email:
        st.markdown(
            dedent("""
            <div style="font-family: Georgia, serif; color: #58412F; margin-top: 20px;">
                <div style="font-size: 26px; font-weight: bold; margin-bottom: 18px;">
                    Owner's Library
                </div>
                <p style="font-size: 17px; line-height: 1.7; color: #8B634B;">
                    Library Management is reserved for the owner of Litlas.
                    This account does not have permission to manage the literary collection.
                </p>
                <p style="font-size: 14px; color: #81776E; margin-top: 22px;">
                    🔒 Owner access only.
                </p>
            </div>
            """),
            unsafe_allow_html=True,
        )

        st.button("Log out", on_click=st.logout)
        st.stop()

# ---------------------------------------------------------
# Library Management tools
# ---------------------------------------------------------


TOOLS = [
    ("Add a Book", "📚"),
    ("Edit a Book", "📖"),
    ("Echoes", "🪶"),
    ("Explore Author", "✒️"),
    ("Discover Authors", "🔍"),
    ("Favourites", "🤎"),
    ("Unforgotten", "📜"),
]


st.markdown(
    """
    <style>
    /* ==========================================
       1. LIBRARY MANAGEMENT NAVIGATION
       ========================================== */

    div[class*="st-key-tool_"]
        button:is([kind="secondary"], [kind="primary"]) {
        position: relative !important;
        background: #E8DCC9;
        border: 1px solid #C5AA87;
        border-radius: 8px;
        height: 100px !important;
        min-height: 100px !important;
        width: 100%;
        box-shadow: none;
    }

    /* Icon above the label */
    div[class*="st-key-tool_"]
    button:is([kind="secondary"], [kind="primary"])
    span[data-has-shortcut="false"] {
        display: flex !important;
        flex-direction: column !important;
        align-items: center !important;
        justify-content: center !important;
        gap: 22px !important;
    }

    /* Large navigation icons */
    div[class*="st-key-tool_"]
    button:is([kind="secondary"], [kind="primary"])
    span[data-has-shortcut="false"] > span:first-child,
    div[class*="st-key-tool_"]
    button:is([kind="secondary"], [kind="primary"])
    span[data-has-shortcut="false"] > span:first-child span {
        font-size: 55px !important;
        line-height: 1 !important;
    }

    /* Navigation labels */
    div[class*="st-key-tool_"]
    button:is([kind="secondary"], [kind="primary"])
    [data-testid="stMarkdownContainer"] p {
        position: absolute !important;
        bottom: 2px !important;
        left: 0 !important;
        width: 100% !important;
        margin: 0 !important;
        text-align: center !important;
        font-family: Georgia, serif !important;
        font-size: 17px !important;
        color: #58412F !important;
    }

    /* Hover */
    div[class*="st-key-tool_"]
    button:is([kind="secondary"], [kind="primary"]):hover {
        background: #DDC9AE !important;
        border-color: #A47B43 !important;
    }

    /* Selected navigation card */
    div[class*="st-key-tool_"] button[kind="primary"] {
        background: #D6C0A3 !important;
        border-color: #A47B43 !important;
        color: #58412F !important;
    }


    /* ==========================================
       2. VINTAGE EDITOR CARD
       ========================================== */

    .st-key-litlas_editor_card {
        background: #F7F0E4 !important;
        border: 1px solid #D4C1A7 !important;
        border-radius: 10px !important;
        padding: 16px 20px 8px !important;
    }


    /* ==========================================
       3. INPUT FIELDS
       ========================================== */

    /* Selectboxes */
    .st-key-litlas_editor_card
    [data-testid="stSelectbox"]
    .react-aria-ComboBox [role="group"] {
        background: #FFFCF7 !important;
        border: 1px solid #D4C1A7 !important;
        border-radius: 7px !important;
    }

    .st-key-litlas_editor_card
    [data-testid="stSelectbox"]
    .react-aria-ComboBox input,
    .st-key-litlas_editor_card
    [data-testid="stSelectbox"]
    .react-aria-ComboBox button {
        background: transparent !important;
        color: #58412F !important;
    }

    .st-key-litlas_editor_card
    [data-testid="stSelectbox"]
    .react-aria-ComboBox [role="group"]:focus-within {
        border-color: #A47B43 !important;
        box-shadow: 0 0 0 1px #A47B43 !important;
    }

    /* Number of pages */
    .st-key-litlas_editor_card
    [data-testid="stNumberInputContainer"] {
        background: #FFFCF7 !important;
        border: 1px solid #D4C1A7 !important;
        border-radius: 7px !important;
        overflow: hidden;
    }

    .st-key-litlas_editor_card
    [data-testid="stNumberInput"] input,
    .st-key-litlas_editor_card
    [data-testid="stNumberInput"] button {
        background: #FFFCF7 !important;
        color: #58412F !important;
    }

    .st-key-litlas_editor_card
    [data-testid="stNumberInputContainer"]:focus-within {
        border-color: #A47B43 !important;
        box-shadow: 0 0 0 1px #A47B43 !important;
    }

    /* Date read — match the other Litlas fields */
    .st-key-add_book_date [data-testid="stDateInputField"] {
        background: #FFFCF7 !important;
        color: #58412F !important;
    }

    .st-key-add_book_date [data-testid="stDateInputRootElement"],
    .st-key-add_book_date .react-aria-DateField [role="group"],
    .st-key-add_book_date .react-aria-DatePicker [role="group"] {
        background: #FFFCF7 !important;
        border: 1px solid #D4C1A7 !important;
        border-radius: 7px !important;
        box-shadow: none !important;
    }

    .st-key-add_book_date input {
        background: transparent !important;
        color: #58412F !important;
    }

    /* All text inputs — vintage ivory styling */
    .st-key-litlas_editor_card
    [data-testid="stTextInputRootElement"] {
        background: #FFFCF7 !important;
        border: 1px solid #D4C1A7 !important;
        border-radius: 7px !important;
        box-shadow: none !important;
        outline: none !important;
    }

    .st-key-litlas_editor_card
    [data-testid="stTextInputField"] {
        background: transparent !important;
        color: #58412F !important;
        border: none !important;
        outline: none !important;
        box-shadow: none !important;
    }

    /* Bronze focus for all text inputs */
    .st-key-litlas_editor_card
    [data-testid="stTextInputRootElement"]:focus-within {
        border-color: #A47B43 !important;
        outline: none !important;
        box-shadow: 0 0 0 1px #A47B43 !important;
    }

    .st-key-litlas_editor_card
    [data-testid="stTextInputField"]::placeholder {
        color: #81776E !important;
    }

    /* Browser autofill — preserve the vintage ivory background */
    .st-key-litlas_editor_card
    [data-testid="stTextInputField"]:is(:-webkit-autofill, :autofill) {
        -webkit-box-shadow: 0 0 0 1000px #FFFCF7 inset !important;
        -webkit-text-fill-color: #58412F !important;
        caret-color: #58412F !important;
    }
    /* ==========================================
       4. DROPDOWN LISTS
       ========================================== */

    div[role="listbox"] {
        background: #FFFCF7 !important;
        border: 1px solid #D4C1A7 !important;
        border-radius: 10px !important;
        box-shadow: 0 4px 14px rgba(88, 65, 47, 0.10) !important;
    }

    div[role="option"] {
        background: #FFFCF7 !important;
        color: #58412F !important;
        font-family: Georgia, serif !important;
        font-size: 16px !important;
        padding: 10px 14px !important;
    }

    div[role="option"]:hover,
    div[role="option"][data-focused="true"],
    div[role="option"][aria-selected="true"] {
        background: #F0E6D7 !important;
    }

    div[role="listbox"]::-webkit-scrollbar {
        width: 10px;
    }

    div[role="listbox"]::-webkit-scrollbar-thumb {
        background: #D4C1A7;
        border-radius: 8px;
    }


    /* ==========================================
       5. SAVE BUTTON
       ========================================== */

    [data-testid="stForm"] {
        padding-bottom: 12px !important;
    }

    [data-testid="stFormSubmitButton"] {
        display: flex;
        justify-content: center;
    }

    [data-testid="stFormSubmitButton"] button {
        background: #8B634B !important;
        border: 1px solid #8B634B !important;
        color: #FFF9F1 !important;
        font-family: Georgia, serif !important;
        font-size: 15px !important;
        border-radius: 6px !important;
        width: 200px !important;
        min-height: 42px !important;
    }
        
    [data-testid="stFormSubmitButton"] button:hover {
        background: #6E4B3A !important;
        border-color: #6E4B3A !important;
        color: #FFF9F1 !important;
    }

    /* Permanent deletion confirmation only */
    .st-key-author_confirm_delete_button button {
        background: #653B35 !important;
        border-color: #653B35 !important;
        color: #FFF9F1 !important;
    }

    .st-key-author_confirm_delete_button button:hover {
        background: #4E2B27 !important;
        border-color: #4E2B27 !important;
    }

    .st-key-author_confirm_delete_button button:disabled {
        opacity: 0.45 !important;
    }
    /* Reduce space between Literary Collection heading and author list */
    .st-key-literary_collection {
        gap: 0 !important;
    }

    .st-key-literary_collection [data-testid="stMarkdown"] h3 {
        margin-bottom: 0 !important;
    }

    /* Compact Goodreads action */
    .st-key-goodreads_check_changes button {
        width: 190px !important;
        min-width: 190px !important;
        height: 38px !important;
        min-height: 38px !important;
        padding: 6px 14px !important;

        background: #8B634B !important;
        border: 1px solid #8B634B !important;
        border-radius: 6px !important;
        box-shadow: none !important;
    }

    .st-key-goodreads_check_changes button,
    .st-key-goodreads_check_changes button * {
        color: #FFF9F1 !important;
        font-family: Georgia, serif !important;
        font-size: 14px !important;
        font-weight: 400 !important;
    }

    .st-key-goodreads_check_changes button:hover {
        background: #6E4B3A !important;
        border-color: #6E4B3A !important;
    }

    .st-key-litlas_library_navigation {
        margin-top: -100px !important;
    }


/* ==========================================
   LIBRARY NAVIGATION — MOBILE ONLY
   ========================================== */

@media screen and (max-width: 640px) {

.st-key-litlas_editor_card {
    padding: 10px 10px 6px !important;
}

.st-key-litlas_editor_card:has(.st-key-litlas_author_navigation),
.st-key-litlas_editor_card:has(.st-key-litlas_add_book_identity) {
    row-gap: 4px !important;
}
    /* Hide desktop tool navigation on mobile */
    .st-key-litlas_library_navigation {
        display: none !important;
    }

    /* Keep all five Streamlit columns in one row */
    .st-key-litlas_library_navigation
    [data-testid="stHorizontalBlock"] {
        display: grid !important;
        grid-template-columns: repeat(3, minmax(0, 1fr)) !important;
        gap: 6px !important;
    }

    .st-key-litlas_library_navigation
    [data-testid="stHorizontalBlock"]
    > [data-testid="stColumn"] {
        width: 100% !important;
        min-width: 0 !important;
        flex: none !important;
    }

    /* Compact navigation buttons */
    .st-key-litlas_library_navigation
    div[class*="st-key-tool_"]
    button:is([kind="secondary"], [kind="primary"]) {
        height: 72px !important;
        min-height: 72px !important;
        padding: 5px 2px !important;
        overflow: hidden !important;
    }

    /* Smaller icons, closer to their labels */
    .st-key-litlas_library_navigation
    div[class*="st-key-tool_"]
    button:is([kind="secondary"], [kind="primary"])
    span[data-has-shortcut="false"] {
        gap: 5px !important;
    }

    .st-key-litlas_library_navigation
    div[class*="st-key-tool_"]
    button:is([kind="secondary"], [kind="primary"])
    span[data-has-shortcut="false"] > span:first-child,
    .st-key-litlas_library_navigation
    div[class*="st-key-tool_"]
    button:is([kind="secondary"], [kind="primary"])
    span[data-has-shortcut="false"] > span:first-child span {
        font-size: 25px !important;
    }

    /* Labels fit into narrow cards */
    .st-key-litlas_library_navigation
    div[class*="st-key-tool_"]
    button:is([kind="secondary"], [kind="primary"])
    [data-testid="stMarkdownContainer"] p {
        font-size: 10px !important;
        line-height: 1.15 !important;
        bottom: 5px !important;
        padding: 0 2px !important;
        white-space: normal !important;
    }

    /* Unforgotten — smaller mobile label */
    .st-key-litlas_library_navigation
    div[class*="st-key-tool_unforgotten_details"]
    button:is([kind="secondary"], [kind="primary"])
    [data-testid="stMarkdownContainer"] p {
        font-size: 9px !important;
        letter-spacing: -0.2px !important;
        white-space: nowrap !important;
    }

    /* Scale down the custom Add a Book illustration */
    .st-key-litlas_library_navigation
    .st-key-tool_add_book
    span[data-has-shortcut="false"] > span:first-child {
        width: 33px !important;
        height: 30px !important;
        background-size: contain !important;
    }
}
/* Add a Book — mobile spacing only */
@media screen and (max-width: 640px) {

    .st-key-litlas_editor_card
    [data-testid="stVerticalBlock"] {
        gap: 5px !important;
    }

    .st-key-litlas_editor_card
    [data-testid="stHorizontalBlock"] {
        gap: 0px !important;
    }

    .st-key-litlas_editor_card
    [data-testid="stWidgetLabel"] {
        margin-bottom: 0px !important;
    }
}

/* ==========================================
   ADD A BOOK — COMPACT MOBILE FORM
   ========================================== */

@media screen and (max-width: 640px) {

    /* Row 1: title full width
       Row 2: author and country side by side */
    .st-key-litlas_add_book_identity
    [data-testid="stHorizontalBlock"] {
        display: grid !important;
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
        gap: 10px 8px !important;
        align-items: start !important;
    }

    .st-key-litlas_add_book_identity
    [data-testid="stHorizontalBlock"]
    > [data-testid="stColumn"] {
        width: 100% !important;
        min-width: 0 !important;
        flex: none !important;
    }

    /* Book title occupies both columns */
    .st-key-litlas_add_book_identity
    [data-testid="stHorizontalBlock"]
    > [data-testid="stColumn"]:first-child {
        grid-column: 1 / -1;
    }

    /* Rating | Pages | Date */
    .st-key-litlas_add_book_details
    [data-testid="stHorizontalBlock"] {
        display: grid !important;
        grid-template-columns: repeat(2, minmax(0, 1fr)) !important;
        gap: 6px !important;
        align-items: start !important;
    }

    .st-key-litlas_add_book_details [data-testid="stHorizontalBlock"] > [data-testid="stColumn"]:nth-child(3) {
    grid-column: 1 / -1 !important;
    }
    
    .st-key-litlas_add_book_details
    [data-testid="stHorizontalBlock"]
    > [data-testid="stColumn"] {
        width: 100% !important;
        min-width: 0 !important;
        flex: none !important;
    }

    /* Compact gaps inside both field groups */
    .st-key-litlas_add_book_identity
    [data-testid="stVerticalBlock"],
    .st-key-litlas_add_book_details
    [data-testid="stVerticalBlock"] {
        gap: 4px !important;
    }

    /* Allow inputs to shrink with their columns */
    .st-key-litlas_add_book_identity
    [data-testid="stColumn"] *,
    .st-key-litlas_add_book_details
    [data-testid="stColumn"] * {
        min-width: 0;
    }

    /* Smaller field labels */
    .st-key-litlas_add_book_identity
    [data-testid="stWidgetLabel"] p,
    .st-key-litlas_add_book_details
    [data-testid="stWidgetLabel"] p {
        font-size: 12px !important;
        line-height: 1.25 !important;
    }
}
/* Literary Collection — desktop retains original appearance */
.litlas-desktop-favourite-collection {
    display: block;
}

.litlas-mobile-favourite-collection {
    display: none;
}

@media screen and (max-width: 640px) {

    .litlas-desktop-favourite-collection {
        display: none !important;
    }

    .litlas-mobile-favourite-collection {
        display: block !important;
    }

    .litlas-mobile-favourite-section {
        border-bottom: 1px solid #D4C1A7;
        font-family: Georgia, serif;
        color: #58412F;
    }

    .litlas-mobile-favourite-section summary {
        display: flex;
        align-items: center;
        justify-content: space-between;
        gap: 8px;
        padding: 12px 3px;
        cursor: pointer;
        list-style: none;
    }

    .litlas-mobile-favourite-section summary::-webkit-details-marker {
        display: none;
    }

    .litlas-mobile-favourite-heading {
        display: flex;
        align-items: baseline;
        flex-wrap: wrap;
        gap: 10px;
        font-size: 18px;
        font-weight: bold;
        color: #58412F;
    }

    .litlas-mobile-favourite-heading small {
        font-family: Georgia, serif;
        font-size: 12px;
        font-weight: normal;
        color: #81776E;
    }

    .litlas-mobile-favourite-chevron {
        font-size: 22px;
        color: #A47B43;
        transition: transform 0.2s ease;
    }

    .litlas-mobile-favourite-section[open]
    .litlas-mobile-favourite-chevron {
        transform: rotate(180deg);
    }

    .litlas-mobile-favourite-list {
        padding: 0 12px 14px;
    }

    .litlas-mobile-favourite-author {
        font-family: Georgia, serif;
        font-size: 14px;
        line-height: 1.6;
        padding: 3px 0;
        color: #58412F;
    }

}

/* Compact mobile dropdown menus */
@media screen and (max-width: 640px) {

    div[role="listbox"] {
        max-height: 190px !important;
        overflow-y: auto !important;
    }

    div[role="option"] {
        height: 32px !important;
        min-height: 32px !important;
        padding: 3px 8px !important;
        font-size: 13px !important;
        line-height: 1.2 !important;
        box-sizing: border-box !important;
    }
}
/* Library Management — compact mobile dropdowns */
@media screen and (max-width: 640px) {

    div[role="listbox"] {
        max-height: 240px !important;
        overflow-y: auto !important;
        -webkit-text-size-adjust: 100% !important;
        text-size-adjust: 100% !important;
    }

    div[role="option"] {
        height: 34px !important;
        min-height: 34px !important;
        padding: 3px 8px !important;
        font-family: Georgia, serif !important;
        font-size: 13px !important;
        line-height: 1.2 !important;
        box-sizing: border-box !important;
        -webkit-text-size-adjust: none !important;
        text-size-adjust: none !important;
    }

    div[role="option"] * {
        font-size: inherit !important;
        line-height: inherit !important;
    }
}
/* ==========================================
   AUTHOR EDITOR — COMPACT VINTAGE DESIGN
   ========================================== */

   /* ==========================================
   AUTHOR NAVIGATION
   ========================================== */

   /* ==========================================
   AUTHOR NAVIGATION
   ========================================== */
/* Both navigation options */
.st-key-litlas_author_navigation button {
    background: transparent !important;
    border: none !important;
    border-bottom: 2px solid transparent !important;
    border-radius: 0 !important;
    box-shadow: none !important;

    width: auto !important;
    min-height: 34px !important;
    padding: 2px 0 7px !important;

    color: #99836C !important;
}

/* Typography */
.st-key-litlas_author_navigation button p {
    font-family: Georgia, serif !important;
    font-size: 19px !important;
    font-style: italic !important;
    font-weight: normal !important;
    color: inherit !important;
    margin: 0 !important;
    white-space: nowrap !important;
}

/* Active section */
.st-key-litlas_author_navigation
button[kind="primary"] {
    background: transparent !important;
    border-bottom: 2px solid #A98160 !important;
    color: #795740 !important;
}

.st-key-litlas_author_navigation
button[kind="primary"] p {
    font-weight: 600 !important;
}

/* Hover */
.st-key-litlas_author_navigation button:hover {
    background: transparent !important;
    color: #795740 !important;
}

/* Mobile */
@media screen and (max-width: 640px) {

.st-key-litlas_author_navigation
button[kind="primary"] {
    border-bottom: none !important;
    padding: 2px 0 4px !important;
}

.st-key-author_nav_discover
button[kind="primary"] {
    padding-bottom: 0 !important;
    min-height: 24px !important;
}

.st-key-litlas_author_navigation
button[kind="primary"] p {
    font-family: Georgia, serif !important;
    font-size: 21px !important;
    font-style: italic !important;
    font-weight: 600 !important;
    color: #795740 !important;
}

    .st-key-litlas_author_navigation {
        gap: 12px !important;
        margin-bottom: 2px !important;
    }

    .st-key-litlas_author_navigation button {
        min-height: 28px !important;
        padding: 2px 0 5px !important;
    }

    .st-key-litlas_author_navigation button p {
        font-size: 14px !important;
    }
}

.st-key-litlas_author_navigation
[data-testid="stSegmentedControl"] {
    width: 100% !important;
}

.st-key-litlas_author_navigation button {
    background: transparent !important;
    border: none !important;
    border-bottom: 2px solid transparent !important;
    border-radius: 0 !important;
    box-shadow: none !important;
    padding: 6px 12px 10px !important;
}

.st-key-litlas_author_navigation button p {
    font-family: Georgia, serif !important;
    font-size: 19px !important;
    font-style: italic !important;
    font-weight: normal !important;
    color: #99836C !important;
}

/* Desktop author headings */
@media screen and (min-width: 641px) {

    .st-key-litlas_author_navigation
    button[kind="primary"] {
        border-bottom: none !important;
        padding: 0 !important;
        min-height: 28px !important;
    }

    .st-key-litlas_author_navigation
    button[kind="primary"] p {
        font-size: 25px !important;
        color: #795740 !important;
    }
}

/* ==========================================
   AUTHORS TO DISCOVER
   ========================================== */
/* Discovery collection grid */

.st-key-litlas_discovery_grid
[data-testid="stHorizontalBlock"] {
    gap: 20px !important;
    align-items: flex-start !important;
}

.st-key-litlas_discovery_optional_details
[data-testid="stHorizontalBlock"] {
    gap: 10px !important;
}

.st-key-litlas_discovery_optional_details
[data-testid="stTextArea"] textarea {
    background: #FFFCF7 !important;
    color: #58412F !important;
    border: 1px solid #D4C1A7 !important;
    border-radius: 7px !important;
}

.st-key-litlas_discovery_optional_details
[data-testid="stTextArea"] textarea::placeholder {
    color: #81776E !important;
}

.litlas-discovery-card {
    display: flex;
    align-items: flex-start;
    gap: 14px;
    padding: 10px 0 4px;
    font-family: Georgia, serif;
}

.litlas-discovery-portrait,
.litlas-discovery-placeholder {
    width: 65px;
    height: 85px;
    flex-shrink: 0;
    border-radius: 5px;
    border: 1px solid #D4C1A7;
}

.litlas-discovery-portrait {
    object-fit: cover;
}

.litlas-discovery-placeholder {
    display: flex;
    align-items: center;
    justify-content: center;
    background: #EBE1D2;
    color: #A98160;
    font-size: 28px;
}

.litlas-discovery-information {
    flex: 1;
    min-width: 0;
}

.litlas-discovery-name {
    font-size: 21px;
    font-weight: 600;
    color: #795740;
    line-height: 1.25;
}

.litlas-discovery-country,
.litlas-discovery-lifespan {
    font-size: 13px;
    color: #99836C;
    line-height: 1.5;
}

.litlas-discovery-source {
    font-size: 13px;
    font-style: italic;
    color: #906A52;
    margin-top: 5px;
}

.litlas-discovery-book {
    font-size: 14px;
    color: #795740;
    margin-top: 3px;
}

.litlas-discovery-note {
    font-size: 13px;
    color: #81776E;
    line-height: 1.5;
    margin-top: 4px;
    white-space: pre-wrap;
}

div[class*="st-key-discovery_card_"] {
    border-bottom: 1px solid #D4C1A7;
    padding-bottom: 10px;
}
/* Selected section */
.st-key-litlas_author_navigation
button[aria-pressed="true"] {
    background: transparent !important;
    border-bottom: 2px solid #A98160 !important;
}

.st-key-litlas_author_navigation
button[aria-pressed="true"] p {
    color: #795740 !important;
    font-weight: 600 !important;
}

.st-key-litlas_author_navigation button:hover p {
    color: #795740 !important;
}

/* Discovery expanders */

.st-key-litlas_author_discoveries
[data-testid="stExpander"] details {
    background: transparent !important;
    border: 1px solid #D4C1A7 !important;
    border-radius: 7px !important;
}

.st-key-litlas_author_discoveries
[data-testid="stExpander"] summary {
    background: transparent !important;
    padding: 6px 10px !important;
}

.st-key-litlas_author_discoveries
[data-testid="stExpander"] summary p {
    font-family: Georgia, serif !important;
    font-size: 13px !important;
    color: #795740 !important;
}

.st-key-litlas_author_discoveries
[data-testid="stWidgetLabel"] p {
    font-family: Georgia, serif !important;
    font-size: 13px !important;
    color: #906A52 !important;
}

/* Save actions */

.st-key-discovery_save button,
div[class*="st-key-discovery_update_"] button {
    background: #8B634B !important;
    border: 1px solid #8B634B !important;
    color: #FFF9F1 !important;
    border-radius: 6px !important;
    min-height: 34px !important;
    width: auto !important;
    padding: 5px 14px !important;
    box-shadow: none !important;
}

/* Subtle removal action */

div[class*="st-key-discovery_remove_"] button {
    background: transparent !important;
    border: none !important;
    color: #906A52 !important;
    box-shadow: none !important;
}

.st-key-discovery_save button p,
div[class*="st-key-discovery_update_"] button p,
div[class*="st-key-discovery_remove_"] button p {
    font-family: Georgia, serif !important;
    font-size: 13px !important;
    color: inherit !important;
}

/* Mobile */

@media screen and (max-width: 640px) {

    .st-key-litlas_author_navigation button {
        padding: 5px 4px 8px !important;
    }

    .st-key-litlas_author_navigation button p {
        font-size: 14px !important;
        white-space: nowrap !important;
    }

    .litlas-discovery-card {
        gap: 9px;
        padding-top: 6px;
    }

    .litlas-discovery-portrait,
    .litlas-discovery-placeholder {
        width: 48px;
        height: 64px;
    }

    .litlas-discovery-name {
        font-size: 18px;
        overflow-wrap: break-word;
    }
}
/* Expander */
.st-key-litlas_author_editor
[data-testid="stExpander"] details {
    border: 1px solid #D4C1A7 !important;
    border-radius: 8px !important;
    background: transparent !important;
}

.st-key-litlas_author_editor
[data-testid="stExpander"] summary {
    background: transparent !important;
    color: #795740 !important;
    padding: 8px 12px !important;
}

.st-key-litlas_author_editor
[data-testid="stExpander"] summary p {
    font-family: Georgia, serif !important;
    font-size: 14px !important;
    color: #795740 !important;
}

/* Reduce internal padding and vertical spacing */
.st-key-litlas_author_editor
[data-testid="stExpanderDetails"] {
    padding: 10px 12px !important;
}

.st-key-litlas_author_editor
[data-testid="stVerticalBlock"] {
    gap: 8px !important;
}

/* Country / author name labels */
.st-key-litlas_author_editor
[data-testid="stWidgetLabel"] p {
    font-family: Georgia, serif !important;
    color: #906A52 !important;
    font-size: 13px !important;
}

/* Country and Rename on one row */
.st-key-litlas_author_edit_identity
[data-testid="stHorizontalBlock"] {
    display: grid !important;
    grid-template-columns: minmax(0, 1fr) max-content !important;
    gap: 10px !important;
    align-items: end !important;
}

.st-key-litlas_author_edit_identity
[data-testid="stColumn"] {
    width: 100% !important;
    min-width: 0 !important;
    flex: none !important;
}

/* Rename / Cancel — outlined secondary action */
.st-key-author_rename_toggle button {
    background: transparent !important;
    border: 1px solid #D4C1A7 !important;
    border-radius: 6px !important;
    color: #906A52 !important;
    box-shadow: none !important;
    width: auto !important;
    min-height: 34px !important;
    padding: 5px 12px !important;
}

.st-key-author_rename_toggle button:hover {
    background: #EDE3D4 !important;
    border-color: #A98160 !important;
}

/* Save and Delete row */
.st-key-litlas_author_edit_actions
[data-testid="stHorizontalBlock"] {
    display: flex !important;
    justify-content: space-between !important;
    align-items: center !important;
    gap: 8px !important;
}

.st-key-litlas_author_edit_actions
[data-testid="stColumn"] {
    flex: 0 1 auto !important;
    width: auto !important;
    min-width: 0 !important;
}

/* Save Changes — primary action */
.st-key-author_save_button button {
    background: #8B634B !important;
    border: 1px solid #8B634B !important;
    border-radius: 6px !important;
    color: #FFF9F1 !important;
    width: auto !important;
    min-height: 34px !important;
    padding: 5px 18px !important;
    box-shadow: none !important;
}

.st-key-author_save_button button:hover {
    background: #6E4B3A !important;
    border-color: #6E4B3A !important;
}

/* Delete Author — subtle text action */
.st-key-author_delete_button button {
    background: transparent !important;
    border: none !important;
    color: #906A52 !important;
    box-shadow: none !important;
    width: auto !important;
    min-height: 30px !important;
    padding: 4px 0 !important;
}

.st-key-author_delete_button button:hover:not(:disabled) {
    background: transparent !important;
    color: #653B35 !important;
}

.st-key-author_delete_button button:disabled {
    opacity: 0.5 !important;
    cursor: not-allowed !important;
}

/* Consistent typography */
.st-key-author_rename_toggle button p,
.st-key-author_save_button button p,
.st-key-author_delete_button button p {
    font-family: Georgia, serif !important;
    font-size: 13px !important;
    font-weight: normal !important;
    color: inherit !important;
}

/* Deletion availability note */
.litlas-author-deletion-note {
    font-family: Georgia, serif;
    font-size: 12px;
    font-style: italic;
    color: #99836C;
    margin: 0;
    padding: 0;
}

/* Mobile refinements */
@media screen and (max-width: 640px) {


    .st-key-litlas_author_editor
    [data-testid="stExpanderDetails"] {
        padding: 8px !important;
    }

    .st-key-litlas_author_editor
    [data-testid="stVerticalBlock"] {
        gap: 5px !important;
    }

    .st-key-litlas_author_edit_identity
    [data-testid="stHorizontalBlock"] {
        gap: 6px !important;
    }

    .st-key-litlas_author_edit_actions
    [data-testid="stHorizontalBlock"] {
        flex-wrap: nowrap !important;
        gap: 6px !important;
    }
}
/* ==========================================
   DISCOVERY — COMPACT LOOKUP AND APPROVAL
   ========================================== */
/* Identity selection and manual QID lookup */
.st-key-discovery_select_identity button,
.st-key-discovery_lookup_qid button {
    background: transparent !important;
    border: 1px solid #D4C1A7 !important;
    border-radius: 6px !important;
    color: #906A52 !important;
    box-shadow: none !important;
    min-height: 32px !important;
    padding: 4px 12px !important;
}

/* Subtle alternative actions */
.st-key-discovery_enter_qid button,
.st-key-discovery_reject_matches button,
.st-key-discovery_manual_fallback button {
    background: transparent !important;
    border: none !important;
    color: #906A52 !important;
    box-shadow: none !important;
    min-height: 30px !important;
    padding: 4px 8px !important;
}

/* Consistent typography */
.st-key-discovery_select_identity button p,
.st-key-discovery_lookup_qid button p,
.st-key-discovery_enter_qid button p,
.st-key-discovery_reject_matches button p,
.st-key-discovery_manual_fallback button p,
.st-key-discovery_selected_qid
[data-testid="stMarkdownContainer"] p {
    font-family: Georgia, serif !important;
    font-size: 13px !important;
    color: #906A52 !important;
}

/* Disabled identity selection */
.st-key-discovery_select_identity button:disabled {
    opacity: 0.45 !important;
}

/* Keep actions close together */
.st-key-litlas_discovery_lookup_actions
[data-testid="stHorizontalBlock"],
.st-key-litlas_discovery_approval_actions
[data-testid="stHorizontalBlock"] {
    display: flex !important;
    justify-content: flex-start !important;
    align-items: center !important;
    flex-wrap: wrap !important;
    gap: 12px !important;
}

.st-key-litlas_discovery_lookup_actions
[data-testid="stColumn"],
.st-key-litlas_discovery_approval_actions
[data-testid="stColumn"] {
    flex: 0 0 auto !important;
    width: auto !important;
    min-width: 0 !important;
}

/* Look up and Approve — vintage outlined buttons */
.st-key-discovery_lookup_button button,
.st-key-discovery_approve_identity button {
    background: transparent !important;
    border: 1px solid #D4C1A7 !important;
    border-radius: 6px !important;
    color: #906A52 !important;
    box-shadow: none !important;
    min-height: 32px !important;
    width: auto !important;
    padding: 4px 12px !important;
}

.st-key-discovery_lookup_button button:hover,
.st-key-discovery_approve_identity button:hover {
    background: #EDE3D4 !important;
    border-color: #A98160 !important;
}

/* Manual entry and rejection — subtle text actions */
.st-key-discovery_manual_button button,
.st-key-discovery_reject_identity button {
    background: transparent !important;
    border: none !important;
    color: #906A52 !important;
    box-shadow: none !important;
    min-height: 30px !important;
    width: auto !important;
    padding: 4px 8px !important;
}

.st-key-discovery_manual_button button:hover,
.st-key-discovery_reject_identity button:hover {
    color: #58412F !important;
    background: transparent !important;
}

/* Consistent button typography */
.st-key-discovery_lookup_button button p,
.st-key-discovery_approve_identity button p,
.st-key-discovery_manual_button button p,
.st-key-discovery_reject_identity button p {
    font-family: Georgia, serif !important;
    font-size: 13px !important;
    font-weight: normal !important;
    color: inherit !important;
}

/* Vintage spinner text */
.st-key-litlas_author_discoveries
[data-testid="stSpinner"] p {
    font-family: Georgia, serif !important;
    font-size: 13px !important;
    font-style: italic !important;
    color: #906A52 !important;
    margin: 0 !important;
}

/* Discovery form — warm ivory inputs */

/* Discovery author selector — warm parchment */

.st-key-discovery_author_name [data-baseweb="select"] > div,
.st-key-discovery_author_name [data-baseweb="select"] > div > div,
.st-key-discovery_author_name [data-baseweb="input"],
.st-key-discovery_author_name input {
    background-color: #F7F1E5 !important;
}

.st-key-litlas_author_discoveries
[data-baseweb="select"] > div,
.st-key-litlas_author_discoveries
[data-baseweb="input"],
.st-key-litlas_author_discoveries
[data-baseweb="base-input"],
.st-key-litlas_author_discoveries
[data-baseweb="textarea"],
.st-key-litlas_author_discoveries input,
.st-key-litlas_author_discoveries textarea {
    background-color: #FBF7EF !important;
}
/* Breathing room above identity confirmation */

.st-key-discovery_confirm_similar {
    padding-top: 8px !important;
}

/* Separation between optional heading and fields */

.st-key-litlas_discovery_optional_details
[data-testid="stCaptionContainer"] {
    padding-bottom: 8px !important;
}

/* Reduce vertical spacing throughout discovery */
.st-key-litlas_author_discoveries,
.st-key-litlas_author_discoveries
[data-testid="stVerticalBlock"] {
    gap: 7px !important;
}

/* Compact expander interior */
.st-key-litlas_author_discoveries
[data-testid="stExpanderDetails"] {
    padding: 10px 12px !important;
}

/* Reduce caption spacing */
.st-key-litlas_author_discoveries
[data-testid="stCaptionContainer"] p {
    font-family: Georgia, serif !important;
    font-size: 13px !important;
    color: #906A52 !important;
    margin: 0 !important;
}

/* Mobile refinements */
@media screen and (max-width: 640px) {

.st-key-litlas_discovery_grid {

    padding-top: 10px !important;
}
    .st-key-litlas_author_discoveries,
    .st-key-litlas_author_discoveries
    [data-testid="stVerticalBlock"] {
        gap: 5px !important;
    }

    .st-key-litlas_author_discoveries
    [data-testid="stExpanderDetails"] {
        padding: 8px !important;
    }

    .st-key-litlas_discovery_lookup_actions
    [data-testid="stHorizontalBlock"],
    .st-key-litlas_discovery_approval_actions
    [data-testid="stHorizontalBlock"] {
        gap: 8px !important;
    }
}
/* ==========================================
   ECHOES — LITERARY QUOTATION COLLECTION
   ========================================== */

div[class*="st-key-echo_card_"] {
    background: #FFFCF7 !important;
    border: 1px solid #D4C1A7 !important;
    border-radius: 8px !important;
    padding: 14px 18px 8px !important;
}

/* Quotation heading */

.litlas-echo-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
}

.litlas-echo-title {
    font-family: Georgia, serif;
    font-size: 19px;
    font-weight: 600;
    color: #795740;
}

.litlas-echo-source {
    font-family: Georgia, serif;
    font-size: 13px;
    color: #99836C;
    margin-top: 3px;
}

/* Preserve the original poetry formatting */

.litlas-echo-quotation {
    font-family: Georgia, serif;
    font-size: 18px;
    font-style: italic;
    line-height: 1.65;
    color: #58412F;
    white-space: pre-wrap;
    overflow-wrap: break-word;
    margin-top: 12px;
    padding: 2px 0 6px;
}

/* Private quotation indicator */

.litlas-echo-private {
    font-size: 11px;
    color: #99836C;
    font-style: italic;
}

/* Subtle editing and deletion actions */

div[class*="st-key-echo_actions_"] button {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: #906A52 !important;
    min-height: 28px !important;
    padding: 2px 6px !important;
}

div[class*="st-key-echo_actions_"] button p {
    font-family: Georgia, serif !important;
    font-size: 13px !important;
    color: inherit !important;
}

div[class*="st-key-echo_actions_"] button:hover {
    color: #58412F !important;
    background: #F0E6D7 !important;
}

/* ==========================================
   ECHOES — COMPACT MANAGEMENT COLLECTION
   ========================================== */

div[class*="st-key-echo_card_"] {
    background: transparent !important;
    border: none !important;
    border-bottom: 1px solid #D4C1A7 !important;
    border-radius: 0 !important;
    padding: 6px 4px 10px !important;
    gap: 2px !important;
}

.litlas-echo-heading {
    display: flex;
    align-items: center;
    gap: 8px;
}

.litlas-echo-title {
    font-family: Georgia, serif;
    font-size: 16px;
    font-weight: 600;
    color: #795740;
}

.litlas-echo-source {
    font-family: Georgia, serif;
    font-size: 12px;
    color: #99836C;
    margin-top: 1px;
}

.litlas-echo-quotation {
    font-family: Georgia, serif;
    font-size: 16px;
    font-style: italic;
    line-height: 1.45;
    color: #58412F;
    white-space: pre-wrap;
    overflow-wrap: break-word;
    margin-top: 5px;
    padding: 0;
}

.litlas-echo-private {
    font-size: 11px;
    color: #99836C;
    font-style: italic;
}

/* Compact action icons */

div[class*="st-key-echo_actions_"] button {
    background: transparent !important;
    border: none !important;
    box-shadow: none !important;
    color: #906A52 !important;
    min-height: 28px !important;
    min-width: 28px !important;
    width: 28px !important;
    padding: 2px !important;
}

div[class*="st-key-echo_actions_"] button:hover {
    background: #EDE3D4 !important;
    color: #58412F !important;
}

/* Mobile */

@media screen and (max-width: 640px) {

    div[class*="st-key-echo_card_"] {
        padding: 5px 0 8px !important;
    }

    .litlas-echo-title {
        font-size: 15px;
    }

    .litlas-echo-source {
        font-size: 11px;
    }

    .litlas-echo-quotation {
        font-size: 14px;
        line-height: 1.45;
    }

    div[class*="st-key-echo_card_"]
    > [data-testid="stVerticalBlock"]
    > [data-testid="stHorizontalBlock"] {
        flex-wrap: nowrap !important;
    }
}
    </style>
    """,
    unsafe_allow_html=True,
)

add_book_icon_b64 = image_to_base64(ADD_BOOK_ICON)

st.markdown(
    f"""
    <style>
    /* Vintage stacked books on the Add a Book button */
    .st-key-tool_add_book
    span[data-has-shortcut="false"] > span:first-child {{
        font-size: 0 !important;
        display: block !important;
        width: 70px !important;
        height: 65px !important;
        background-image: url("data:image/png;base64,{add_book_icon_b64}") !important;
        background-position: center !important;
        background-repeat: no-repeat !important;
        background-size: contain !important;
    }}

    .st-key-tool_add_book
    span[data-has-shortcut="false"] > span:first-child span {{
        visibility: hidden !important;
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

edit_book_icon_b64 = image_to_base64(EDIT_BOOK_ICON)

st.markdown(
    f"""
    <style>
    /* Vintage open book on the Edit a Book button */
    .st-key-tool_edit_book
    span[data-has-shortcut="false"] > span:first-child {{
        font-size: 0 !important;
        display: block !important;
        width: 100px !important;
        height: 85px !important;
        background-image: url("data:image/png;base64,{edit_book_icon_b64}") !important;
        background-position: center !important;
        background-repeat: no-repeat !important;
        background-size: contain !important;
    }}

    /* Hide the original emoji */
    .st-key-tool_edit_book
    span[data-has-shortcut="false"] > span:first-child span {{
        visibility: hidden !important;
    }}

    /* Mobile illustration size */
    @media screen and (max-width: 640px) {{
        .st-key-tool_edit_book
        span[data-has-shortcut="false"] > span:first-child {{
            width: 33px !important;
            height: 30px !important;
        }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


author_icon_b64 = image_to_base64(AUTHOR_ICON)

discover_icon_b64 = image_to_base64(illustration_path("discover"))

st.markdown(
    f"""
    <style>
    .st-key-tool_author_details
    span[data-has-shortcut="false"] > span:first-child {{
        background-image: url("data:image/png;base64,{author_icon_b64}") !important;
    }}
    .st-key-tool_discover_details
    span[data-has-shortcut="false"] > span:first-child {{
        background-image: url("data:image/png;base64,{discover_icon_b64}") !important;
    }}
    :is(.st-key-tool_author_details, .st-key-tool_discover_details)
    span[data-has-shortcut="false"] > span:first-child {{
        font-size: 0 !important;
        display: block !important;
        width: 80px !important;
        height: 60px !important;
        background-position: center !important;
        background-repeat: no-repeat !important;
        background-size: contain !important;
    }}

    /* Hide the original emoji */
    :is(.st-key-tool_author_details, .st-key-tool_discover_details)
    span[data-has-shortcut="false"] > span:first-child span {{
        visibility: hidden !important;
    }}

    /* Mobile illustration size */
    @media screen and (max-width: 640px) {{
        :is(.st-key-tool_author_details, .st-key-tool_discover_details)
        span[data-has-shortcut="false"] > span:first-child {{
            width: 33px !important;
            height: 30px !important;
        }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)


favourite_icon_b64 = image_to_base64(FAVOURITE_ICON)

st.markdown(
    f"""
    <style>
    /* Vintage author illustration on the Author Details button */
    .st-key-tool_favourite_details
    span[data-has-shortcut="false"] > span:first-child {{
        font-size: 0 !important;
        display: block !important;
        width: 80px !important;
        height: 60px !important;
        background-image: url("data:image/png;base64,{favourite_icon_b64}") !important;
        background-position: center !important;
        background-repeat: no-repeat !important;
        background-size: contain !important;
    }}

    /* Hide the original emoji */
    .st-key-tool_favourite_details
    span[data-has-shortcut="false"] > span:first-child span {{
        visibility: hidden !important;
    }}

    /* Mobile illustration size */
    @media screen and (max-width: 640px) {{
        .st-key-tool_favourite_details
        span[data-has-shortcut="false"] > span:first-child {{
            width: 33px !important;
            height: 30px !important;
        }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)

unforgotten_icon_b64 = image_to_base64(UNFORGOTTEN_ICON)

st.markdown(
    f"""
    <style>
    /* Vintage author illustration on the Author Details button */
    .st-key-tool_unforgotten_details
    span[data-has-shortcut="false"] > span:first-child {{
        font-size: 0 !important;
        display: block !important;
        width: 80px !important;
        height: 60px !important;
        background-image: url("data:image/png;base64,{unforgotten_icon_b64}") !important;
        background-position: center !important;
        background-repeat: no-repeat !important;
        background-size: contain !important;
    }}

    /* Hide the original emoji */
    .st-key-tool_unforgotten_details
    span[data-has-shortcut="false"] > span:first-child span {{
        visibility: hidden !important;
    }}

    /* Mobile illustration size */
    @media screen and (max-width: 640px) {{
        .st-key-tool_unforgotten_details
        span[data-has-shortcut="false"] > span:first-child {{
            width: 33px !important;
            height: 30px !important;
        }}
    }}
    </style>
    """,
    unsafe_allow_html=True,
)
if "library_tool" not in st.session_state:
    st.session_state.library_tool = None


with st.container(key="litlas_library_navigation"):

    author_views = {
        "Explore Author": "Explore an Author",
        "Discover Authors": "Authors to Discover",
    }
    columns = st.columns(len(TOOLS), gap="small")

    for column, (name, symbol) in zip(columns, TOOLS):
        with column:
            view = author_views.get(name)
            tool = "Author" if view else name
            selected = st.session_state.library_tool == tool
            if view:
                selected = selected and st.session_state.get(
                    "litlas_author_view", "Explore an Author"
                ) == view
            if st.button(
                {
                    "Explore Author": "Explore",
                    "Discover Authors": "Discover",
                    "Favourites": "Favourite",
                }.get(name, name),
                icon=symbol,
                key={
                    "Add a Book": "tool_add_book",
                    "Edit a Book": "tool_edit_book",
                    "Explore Author": "tool_author_details",
                    "Discover Authors": "tool_discover_details",
                    "Favourites": "tool_favourite_details",
                    "Unforgotten": "tool_unforgotten_details",
                    "Echoes": "tool_echoes",
                }.get(name, f"tool_{name}"),
                type="primary" if selected else "secondary",
                width="stretch",
            ):
                st.session_state.library_tool = None if selected else tool
                if view:
                    st.session_state["litlas_author_view"] = view
                st.rerun()


selected_tool = st.session_state.library_tool

if selected_tool:
    st.markdown(
        "<hr style='margin: 8px 0 12px; border: none; "
        "border-top: 1px solid #D4C1A7;'>",
        unsafe_allow_html=True,
    )

    if selected_tool == "Echoes":
        if is_mobile:
            render_echoes_editor()
        else:
            editor_col, _ = st.columns([2, 1])

            with editor_col:
                render_echoes_editor()

    elif selected_tool == "Edit a Book":
        with st.container(gap="xxsmall"):

            editor_col, confirm_col = st.columns(
                [2, 1],
                gap="large",
            )

            # Left: existing book editor
            with editor_col:
                with st.container(
                    border=True,
                    key="litlas_editor_card",
                    gap="xxsmall",
                ):
                    st.html("""
                        <div style="
                            font-family: Georgia, serif;
                            font-size: 21px;
                            font-weight: 600;
                            font-style: italic;
                            color: #795740;
                            margin: 0;
                            padding: 0;
                        ">
                            Edit a Book
                        </div>
                    """)

                    st.caption(
                        "Revise your personal book ratings and page counts."
                    )

                    render_book_editor_contents(show_heading=False)

            # Right: deletion confirmation
            with confirm_col:
                request = st.session_state.get("book_delete_request")

                if request:
                    with st.container(border=True):
                        st.markdown("#### Delete book?")

                        st.write(
                            f'Permanently delete "{request["title"]}" '
                            f'by {request["author"]}?'
                        )

                        confirmed = st.checkbox(
                            "I understand this cannot be undone.",
                            key="confirm_delete_book_checkbox",
                        )

                        if st.button(
                            "Confirm Deletion",
                            disabled=not confirmed,
                            type="primary",
                            use_container_width=True,
                            key="confirm_book_delete",
                        ):
                            try:
                                deleted_title = (
                                    get_repository().delete_book(
                                        request["id"]
                                    )
                                )
                            except ValueError as exc:
                                st.error(str(exc))
                            else:
                                st.session_state.pop(
                                    "book_delete_request", None
                                )
                                st.session_state["book_deleted"] = deleted_title
                                st.session_state["reset_book_selection"] = True
                                st.session_state["reset_delete_confirmation"] = True
                                st.rerun()

                        if st.button(
                            "Cancel",
                            use_container_width=True,
                            key="cancel_book_delete",
                        ):
                            st.session_state.pop(
                                "book_delete_request", None
                            )
                            st.session_state.pop(
                                "confirm_delete_book_checkbox", None
                            )
                            st.rerun()

    elif selected_tool == "Add a Book":

        editor_col, _ = st.columns([2, 1], gap="large")

        with editor_col:
            with st.container(
                border=True,
                key="litlas_editor_card",
            ):
                st.html("""
                    <div style="
                        font-family: Georgia, serif;
                        font-size: 21px;
                        font-weight: 600;
                        font-style: italic;
                        color: #795740;
                        margin: 0;
                        padding: 0;
                    ">
                        Add a Book
                    </div>
                """)

                st.caption(
                    "Add books directly to your literary collection."
                )

                render_add_book()

    elif selected_tool == "Favourites":
        st.subheader("Favourites")
        st.caption("A special place for the authors you treasure.")

        editor_col, collection_col = st.columns(
            [1.2, 1.8],
            gap="large",
        )

        with editor_col:
            with st.container(border=True, key="litlas_editor_card"):
                render_author_favourites()

        with collection_col:
            with st.container(key="literary_collection", gap="small"):
                st.markdown(
                    """
                    <h3 style="
                        margin: -50px 0 0;
                        padding: 0;
                        color: #58412F;
                    ">
                        My Literary Collection
                    </h3>
                    """,
                    unsafe_allow_html=True,
                )

                render_favourite_collection()

    elif selected_tool == "Author":

        editor_col, _ = st.columns(
            [2, 1],
            gap="large",
        )

        with editor_col:
            with st.container(
                border=True,
                key="litlas_editor_card",
            ):
                # Author navigation
                if "litlas_author_view" not in st.session_state:
                    st.session_state["litlas_author_view"] = (
                        "Explore an Author"
                    )

                with st.container(
                    key="litlas_author_navigation",
                    horizontal=True,
                    horizontal_alignment="left",
                    gap="small",
                ):
                    author_view = st.session_state["litlas_author_view"]
                    st.button(
                        author_view,
                        key="author_nav_discover" if author_view == "Authors to Discover"
                        else "author_nav_explore",
                        type="primary",
                        width="content",
                    )

                # Authors to Discover
                if author_view == "Authors to Discover":
                    with st.container(
                        key="litlas_author_discoveries",
                        gap="small",
                    ):
                        render_author_discoveries(is_mobile=is_mobile)

                # Explore an Author
                else:
                    st.caption(
                        "Rediscover the authors' journey."
                        if is_mobile
                        else "Rediscover the authors and stories along your literary journey."
                    )

                    render_author_details()


    elif selected_tool == "Unforgotten":
         render_unforgotten_editor()
        # st.subheader("Goodreads Library Sync")
        # st.caption(
        #     "Compare your latest Goodreads export with Litlas. "
        #     "No database changes will be made."
        # )


        # if st.button(
        #     "Check for changes",
        #     key="goodreads_check_changes",
        #     type="secondary",
        # ):
        #     try:
        #         st.session_state["goodreads_preview"] = (
        #             preview_goodreads_import()
        #         )
        #     except (ValueError, OSError) as exc:
        #         st.session_state.pop("goodreads_preview", None)
        #         st.error(str(exc))


        # preview = st.session_state.get("goodreads_preview")

        # message = st.session_state.pop(
        #     "goodreads_resolution_message", None
        # )
        # if message:
        #     st.success(message)

        # if preview is not None:
        #     source_name = Path(preview["source"]).name

        #     st.caption(f"Source: {source_name}")

        #     # ---------------------------------------------
        #     # Compact import summary
        #     # ---------------------------------------------
        #     summary = [
        #         ("New books", len(preview["new_books"])),
        #         ("Updates", len(preview["changed_books"])),
        #         ("Date conflicts", len(preview["date_conflicts"])),
        #         ("Unchanged", len(preview["unchanged_books"])),
        #     ]

        #     summary_html = "".join(
        #         f"""
        #         <div style="flex:1; text-align:center;">
        #             <div style="
        #                 font-family:Georgia,serif;
        #                 font-size:21px;
        #                 color:#58412F;
        #                 line-height:1.2;
        #             ">{count}</div>
        #             <div style="
        #                 font-size:12px;
        #                 color:#81776E;
        #                 margin-top:3px;
        #             ">{escape(label)}</div>
        #         </div>
        #         """
        #         for label, count in summary
        #     )

        #     st.markdown(
        #         f"""
        #         <div style="
        #             display:flex;
        #             gap:12px;
        #             padding:12px 16px;
        #             background:#F7F0E4;
        #             border:1px solid #D4C1A7;
        #             border-radius:8px;
        #         ">
        #             {summary_html}
        #         </div>
        #         """,
        #         unsafe_allow_html=True,
        #     )

        #     # ---------------------------------------------
        #     # Compact date-conflict review
        #     # ---------------------------------------------
        #     conflicts = preview["date_conflicts"]

        #     if conflicts:
        #         with st.expander(
        #             f"Reading-date conflicts ({len(conflicts)})",
        #             expanded=False,):
        #             rows = []

        #             for conflict in conflicts:
        #                 litlas_date = pd.to_datetime(
        #                     conflict["litlas_date"],
        #                     errors="coerce",
        #                 )
        #                 goodreads_date = pd.to_datetime(
        #                     conflict["goodreads_date"],
        #                     errors="coerce",
        #                 )

        #                 def format_date(value):
        #                     if pd.isna(value):
        #                         return "Not recorded"
        #                     return (
        #                         f"{value.day} "
        #                         f"{value.strftime('%B %Y')}"
        #                     )

        #                 title = escape(conflict["title"])
        #                 litlas_text = escape(
        #                     format_date(litlas_date)
        #                 )
        #                 goodreads_text = escape(
        #                     format_date(goodreads_date)
        #                 )

        #                 rows.append(
        #                     f"""
        #                     <div style="
        #                         display:grid;
        #                         grid-template-columns:2fr 1fr 1fr;
        #                         gap:14px;
        #                         align-items:center;
        #                         padding:9px 4px;
        #                         border-bottom:1px solid #E4D6C5;
        #                         font-family:Georgia,serif;
        #                         font-size:13px;
        #                         color:#58412F;
        #                     ">
        #                         <div>{title}</div>
        #                         <div>{litlas_text}</div>
        #                         <div>{goodreads_text}</div>
        #                     </div>
        #                     """
        #                 )

        #             table_html = f"""
        #             <div style="
        #                 background:#F7F0E4;
        #                 border-radius:7px;
        #                 padding:6px 12px;
        #             ">
        #                 <div style="
        #                     display:grid;
        #                     grid-template-columns:2fr 1fr 1fr;
        #                     gap:14px;
        #                     padding:8px 4px;
        #                     border-bottom:1px solid #C5AA87;
        #                     color:#81776E;
        #                     font-size:12px;
        #                 ">
        #                     <div>Book</div>
        #                     <div>Litlas</div>
        #                     <div>Goodreads</div>
        #                 </div>
        #                 {''.join(rows)}
        #             </div>
        #             """

        #             st.markdown(
        #                 " ".join(dedent(table_html).split()),
        #                 unsafe_allow_html=True,
        #             )


        #         # -----------------------------------------
        #         # Review and resolve one conflict
        #         # -----------------------------------------
        #         st.markdown("##### Review a conflict")

        #         conflict_options = {
        #             conflict["book_id"]: conflict
        #             for conflict in conflicts
        #         }

        #         selected_book_id = st.selectbox(
        #             "Select a book",
        #             options=list(conflict_options),
        #             format_func=lambda book_id: (
        #                 conflict_options[book_id]["title"]
        #             ),
        #             index=None,
        #             placeholder="Find a book to review...",
        #             key="goodreads_conflict_book",
        #         )

        #         if selected_book_id is not None:
        #             selected = conflict_options[selected_book_id]

        #             litlas_date = pd.to_datetime(
        #                 selected["litlas_date"],
        #                 errors="coerce",
        #             )
        #             goodreads_date = pd.to_datetime(
        #                 selected["goodreads_date"],
        #                 errors="coerce",
        #             )

        #             left, right = st.columns(2)

        #             with left:
        #                 st.caption("Litlas")
        #                 st.write(
        #                     litlas_date.strftime("%d %B %Y")
        #                     if pd.notna(litlas_date)
        #                     else "Not recorded"
        #                 )

        #             with right:
        #                 st.caption("Goodreads")
        #                 st.write(
        #                     goodreads_date.strftime("%d %B %Y")
        #                     if pd.notna(goodreads_date)
        #                     else "Not recorded"
        #                 )

        #             decision = st.radio(
        #                 "Which date is correct?",
        #                 [
        #                     "Keep Litlas date",
        #                     "Use Goodreads date",
        #                     "Decide later",
        #                 ],
        #                 index=2,
        #                 horizontal=True,
        #                 key=f"goodreads_date_choice_{selected_book_id}",
        #             )

        #             decision_codes = {
        #                 "Keep Litlas date": "keep_litlas",
        #                 "Use Goodreads date": "use_goodreads",
        #             }

        #             if decision != "Decide later":
        #                 if st.button(
        #                     "Save this decision",
        #                     key=f"save_date_resolution_{selected_book_id}",
        #                     type="secondary",
        #                 ):
        #                     try:
        #                         resolve_goodreads_date_conflict(
        #                             book_id=selected_book_id,
        #                             litlas_date=selected["litlas_date"],
        #                             goodreads_date=selected["goodreads_date"],
        #                             decision=decision_codes[decision],
        #                             source=preview["source"],
        #                         )
        #                     except ValueError as exc:
        #                         st.error(str(exc))
        #                     else:
        #                         st.session_state["goodreads_preview"] = (
        #                             preview_goodreads_import(
        #                                 preview["source"]
        #                             )
        #                         )
        #                         st.session_state[
        #                             "goodreads_resolution_message"
        #                         ] = (
        #                             f"Resolved: {selected['title']} "
        #                             f"— {decision}"
        #                         )
        #                         st.rerun()


            
        #     elif (
        #         not preview["new_books"]
        #         and not preview["changed_books"]
        #     ):
        #         st.success("No differences found.")

        #     if preview["new_books"]:
        #         with st.expander(
        #             f"New books ({len(preview['new_books'])})"
        #         ):
        #             for book in preview["new_books"]:
        #                 st.write(
        #                     f"{book['Title']} — {book['Author']}"
        #                 )

        #     if preview["changed_books"]:
        #         with st.expander(
        #             f"Other updates ({len(preview['changed_books'])})"
        #         ):
        #             for book in preview["changed_books"]:
        #                 st.write(
        #                     book["title"],
        #                     book["changes"],
        #                 )

        #     if preview["new_authors"]:
        #         with st.expander(
        #             f"New authors ({len(preview['new_authors'])})"
        #         ):
        #             for author in preview["new_authors"]:
        #                 st.write(author)
