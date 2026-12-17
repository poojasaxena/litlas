"""Shared Streamlit styling for Litlas."""


import base64
from pathlib import Path
from html import escape
import streamlit as st

from litlas.processing.paths import load_config, HEADER_DIR, HEADER_FILES

def load_logo_path() -> Path | None:
    """Return the original Vault logo path, if available."""
    config = load_config()
    path = Path(config["branding"]["logo"]).expanduser()
    return path if path.is_file() else None
from litlas.processing.paths import illustration_path

def apply_page_style():
    """Apply consistent styling across all Litlas pages."""
    st.markdown(
        """
<style>
/* ============================================================
   LITLAS — SHARED THEME
   One definition per component; desktop first, mobile last.
   Requires HTML classes: litlas-home-heading, litlas-section-heading,
   litlas-svg-title, litlas-eyebrow, litlas-home-tagline,
   litlas-home-ornament.
   ============================================================ */

/* App background and Streamlit chrome */
[data-testid="stHeader"] {
    background: transparent !important;
    box-shadow: none !important;
}

.block-container {
    padding-top: 0.7rem !important;
    padding-bottom: 1rem !important;
    max-width: 1550px;
}

.stApp { background-color: #FAF7F1 !important; }
#MainMenu, footer { visibility: hidden; }
h1 { margin-top: 0 !important; padding-top: 0 !important; padding-bottom: 0.2rem !important; }

/* Vintage alerts */
div[data-testid="stAlert"] {
    background-color: #F0E6D7 !important;
    border: 1px solid #D4C1A7 !important;
    border-radius: 8px !important;
}
div[data-testid="stAlert"] > div,
div[data-testid="stAlert"] [data-baseweb="notification"] {
    background-color: transparent !important;
    border-color: transparent !important;
}
div[data-testid="stAlert"] p,
div[data-testid="stAlert"] svg {
    color: #58412F !important;
    fill: #58412F !important;
}
div[data-testid="stAlert"] [data-testid="stIconMaterial"] {
    color: #A47B43 !important;
    font-size: 25px !important;
}

/* Header illustration and personal signature */
.litlas-logo {
    position: absolute;
    top: -30px;
    right: 0;
    width: 178px;
    height: 178px;
    object-fit: contain;
    pointer-events: none;
    z-index: 2;
}
.litlas-page-illustration {
    position: absolute;
    top: -45px;
    left: 0;
    object-fit: contain;
    pointer-events: none;
    z-index: 2;
}

/* Shared SVG title: no browser Vivaldi font is needed */
.litlas-heading { min-height: 110px; }
.litlas-heading .litlas-svg-title {
    margin: 0 !important;
    padding: 0 !important;
    line-height: 0 !important;
}
.litlas-heading .litlas-svg-title img {
    display: block;
    height: 85px;
    width: auto;
    max-width: 100%;
    object-fit: contain;
}
/* Fallback h1 when an SVG is missing */
.litlas-heading h1:not(.litlas-svg-title) {
    font-family: Georgia, serif;
    font-size: 3rem;
    color: #58412F;
    font-weight: 400;
    margin: 0;
}

/* Ordinary section headers keep their long, beloved underline */
.litlas-section-heading .litlas-svg-title::after,
.litlas-section-heading h1:not(.litlas-svg-title)::after {
    content: "";
    display: block;
    width: 570px;
    max-width: 100%;
    height: 2px;
    margin: 5px 0 0 10px;
    background: #B29A7C;
}
.litlas-section-heading p {
    margin: 7px 0 0;
    padding-left: 10px;
    font-family: Georgia, serif;
    font-size: 0.95rem;
    font-style: italic;
    color: #81776E;
}

/* Home-page identity: eyebrow / wordmark / tagline / short line */
.litlas-home-heading {
    min-height: 155px;
    width: min(650px, 58%);
    margin: 0 auto;
    padding: 0;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: flex-start;
    text-align: center;
    gap: 2px;
    position: relative;
    top: -25px;
    margin-bottom: -20px;
}
.litlas-eyebrow {
    font-family: Georgia, serif;
    font-size: 11px;
    letter-spacing: 0.7px;
    color: #A47B63;
}
.litlas-home-heading .litlas-svg-title img {
    height: var(--title-height, 90px);
}
.litlas-home-tagline {
    font-family: Georgia, serif;
    font-size: 16px;
    font-style: italic;
    color: #81776E;
}
.litlas-home-heading .litlas-home-ornament {
    transform: translateY(var(--ornament-offset-y, 0px));
}

.litlas-home-heading .litlas-home-tagline {
    transform: translateY(var(--subtitle-offset-y, 0px));
}

.litlas-home-ornament {
    width: min(100%, var(--ornament-width, 170px));
    height: 1px;
    background: #B29A7C;
    margin-top: 2px;
}
/* Shared header element order — desktop and mobile */
.litlas-home-heading .litlas-eyebrow {
    order: 0;
}

.litlas-home-heading .litlas-svg-title {
    order: 1;
}

.litlas-home-heading .litlas-home-ornament {
    order: 2;
}

.litlas-home-heading .litlas-home-tagline {
    order: 3;
}
/* Sticky header shell */
[data-testid="stMainBlockContainer"] > [data-testid="stVerticalBlock"] {
    position: relative;
}
[data-testid="stLayoutWrapper"]:has(> .st-key-litlas_sticky_header) {
    position: sticky !important;
    top: 30px !important;
    z-index: 100 !important;
    background: #FAF7F1 !important;
}
[data-testid="stLayoutWrapper"]:has(> .st-key-litlas_sticky_header)::before {
    content: "";
    position: absolute;
    top: -45px;
    left: 0;
    right: 0;
    height: 45px;
    background: #FAF7F1;
    pointer-events: none;
}
.st-key-litlas_sticky_header {
    position: relative !important;
    background: #FAF7F1 !important;
    min-height: 100px;
    padding-bottom: 15px !important;
}

/* Chapter navigation */
.st-key-litlas_sticky_header a[data-testid="stPageLink-NavLink"] {
    background: transparent !important;
    border: none !important;
    border-radius: 0 !important;
    padding: 0 !important;
    min-height: 0 !important;
    width: auto !important;
    color: #96785D !important;
}
.st-key-litlas_sticky_header a[data-testid="stPageLink-NavLink"] p {
    color: #96785D !important;
    font-family: Georgia, serif !important;
    font-size: 13px !important;
    font-weight: 400 !important;
}
.st-key-litlas_sticky_header a[data-testid="stPageLink-NavLink"]:hover,
.st-key-litlas_sticky_header a[data-testid="stPageLink-NavLink"]:hover p {
    color: #58412F !important;
    background: transparent !important;
}
.st-key-litlas_sticky_header a[data-testid="stPageLink-NavLink"][aria-current="page"],
.st-key-litlas_sticky_header a[data-testid="stPageLink-NavLink"][aria-current="page"] p,
.st-key-litlas_sticky_header [data-testid="stPageLink"] a[aria-disabled="true"],
.st-key-litlas_sticky_header [data-testid="stPageLink"] a[aria-disabled="true"] p {
    color: #58412F !important;
    font-weight: 700 !important;
    text-decoration: underline !important;
    text-underline-offset: 4px;
    opacity: 1 !important;
    background: transparent !important;
}
.st-key-litlas_sticky_header .litlas-chapter-separator {
    color: #B29A7C !important;
    font-family: Georgia, serif;
    font-size: 15px;
    padding-inline: 3px;

}
.st-key-litlas_sticky_header [data-testid="stPageLink"] p,
.st-key-litlas_sticky_header .litlas-chapter-separator {
    margin: 0 !important;
}

/* Hide Streamlit Community Cloud controls on mobile */
[data-testid="stToolbar"],
#GithubIcon {
    display: none !important;
}

/* Hide sidebar and mobile-only navigation on desktop */
[data-testid="stSidebar"],
[data-testid="stSidebarCollapsedControl"],
[data-testid="stSidebarCollapseButton"] { display: none !important; }
.st-key-litlas_mobile_nav { display: none !important; }

    /* Preserve existing desktop positioning */
    .litlas-header-composition {
        display: contents;
    }

/* ============================================================
   MOBILE — <= 640px
   ============================================================ */
@media screen and (max-width: 640px) {
    .stApp .block-container {
        padding-top: 0 !important;
        padding-left: 8px !important;
        padding-right: 8px !important;
    }
    [data-testid="stLayoutWrapper"]:has(> .st-key-litlas_sticky_header) {
        position: relative !important;
        top: 0 !important;
    }
    [data-testid="stLayoutWrapper"]:has(> .st-key-litlas_sticky_header)::before {
        display: none !important;
    }


    .st-key-litlas_sticky_header {
        min-height: 0 !important;
        padding-top: 0 !important;
        padding-bottom: 0 !important;
        margin-top: 0 !important;
        margin-bottom: var(--mobile-header-bottom-gap, 0px) !important;
        row-gap: 8px !important;
    }

    /* Compact spacing between the header and page content */
    .stApp [data-testid="stMainBlockContainer"]
    > [data-testid="stVerticalBlock"] {
        gap: 0.75rem !important;
    }

    /* =====================================================
        LITLAS — UNIFIED MOBILE HEADER
    ===================================================== */

    .litlas-header-composition {
        display: grid;
        grid-template-columns:
            var(--mobile-illustration-size, 90px)
            minmax(0, 1fr);
        align-items: center;
        column-gap: var(--mobile-heading-gap, 8px);
        width: 100%;
    }

    .litlas-header-composition:not(:has(> .litlas-page-illustration)) {
        grid-template-columns: 1fr;
    }

    /* Illustration */
    .litlas-header-composition .litlas-page-illustration {
        position: static !important;
        width: var(--mobile-illustration-size, 90px) !important;
        height: var(--mobile-illustration-size, 90px) !important;
        object-fit: contain;
        transform: translate(
            var(--mobile-illustration-left, 0px),
            var(--mobile-illustration-top, 0px)
        ) !important;
    }

    /* Heading group */
    .litlas-header-composition .litlas-home-heading {
        position: static !important;
        box-sizing: border-box;
        width: 100% !important;
        min-width: 0;
        min-height: 100px !important;
        margin: 0 !important;
        padding: 0 !important;

        display: flex;
        flex-direction: column;
        align-items: center !important;
        justify-content: center;
        gap: 3px;
        text-align: center !important;
        transform: translateX(
            var(--mobile-heading-offset-x, 0px)
        ) !important;
    }

    /* Eyebrow */
    .litlas-header-composition .litlas-eyebrow {
        order: 0;
        font-size: 8px;
        text-align: center;
        transform: translate(
            var(--mobile-eyebrow-offset-x, 0px),
            var(--mobile-eyebrow-offset-y, 0px)
        ) !important;    }

    /* SVG title */
    .litlas-header-composition .litlas-svg-title {
        order: 1;
        width: 100%;
        display: flex;
        justify-content: center;
        align-items: center;
    }

    .litlas-header-composition .litlas-svg-title picture {
        display: contents;
    }
    .litlas-header-composition .litlas-svg-title img {
        width: min(100%, var(--mobile-title-width, 190px)) !important;
        height: auto !important;
        max-width: 100%;
        transform: translate(
            var(--mobile-title-offset-x, 0px),
            var(--mobile-title-offset-y, 0px)
        ) !important;
    }

    /* Decorative line */
    .litlas-header-composition .litlas-home-ornament {
        order: 2;
        width: var(--mobile-ornament-width, 120px) !important;
        margin: 3px auto 5px !important;
        /* Decorative line */
        transform: translate(
            var(--mobile-ornament-offset-x, 0px),
            var(--mobile-ornament-offset-y, 0px)
        ) !important;
}

    /* Subtitle */
    .litlas-header-composition .litlas-home-tagline {
        order: 3;
        max-width: 100%;
        margin: 0;
        font-size: 11px;
        line-height: 1.3;
        text-align: center !important;
        /* Subtitle */
        transform: translate(
            var(--mobile-subtitle-offset-x, 0px),
            var(--mobile-subtitle-offset-y, 0px)
        ) !important;        }

    /* Hide personal signature on mobile */
.st-key-litlas_sticky_header .litlas-logo {
    display: none !important;
}

/* Hide desktop navigation on mobile */
.st-key-litlas_desktop_nav {
    display: none !important;
}

/* Fixed mobile bottom navigation */

.st-key-litlas_mobile_nav {
    display: grid !important;
    grid-template-columns: repeat(5, minmax(0, 1fr)) !important;
    align-items: center !important;

    position: fixed !important;
    left: 0;
    right: 0;
    bottom: 0;

    z-index: 1000;
    box-sizing: border-box;
    width: 100% !important;

    padding: 7px 8px calc(7px + env(safe-area-inset-bottom));
    margin: 0 !important;
    gap: 0 !important;

    background: #F5EFE4;
    border-top: 1px solid #D4C1A7;
    box-shadow: 0 -3px 12px rgba(88, 65, 47, 0.08);
}

/* Equal width for all five destinations */

.st-key-litlas_mobile_nav > div {
    width: 100% !important;
    min-width: 0 !important;
    margin: 0 !important;
    padding: 0 !important;
}

/* Shared navigation appearance */

.st-key-litlas_mobile_nav
a[data-testid="stPageLink-NavLink"],
.st-key-litlas_mobile_ledger_button button {
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;

    gap: 3px !important;
    width: 100% !important;
    min-width: 0 !important;
    min-height: 46px !important;

    padding: 4px 0 !important;
    margin: 0 !important;

    border: none !important;
    border-radius: 7px !important;
    background: transparent !important;
    box-shadow: none !important;

    color: #96785D !important;
    text-decoration: none !important;
}

/* Ledger button — compact vertical alignment */

.st-key-litlas_mobile_ledger_button button {
    height: 46px !important;
    min-height: 46px !important;
    padding: 4px 0 !important;
    margin: 0 !important;
    color: #96785D !important; 
}

.st-key-litlas_mobile_ledger_button button
span[data-has-shortcut] {
    display: flex !important;
    flex-direction: column !important;
    align-items: center !important;
    justify-content: center !important;
    gap: 3px !important;
    padding: 0 !important;
    margin: 0 !important;
    height: auto !important;
}

.st-key-litlas_mobile_ledger_button
[data-testid="stIconMaterial"] {
    font-size: 16px !important;
    line-height: 16px !important;
    height: 16px !important;
    margin: 0 !important;
    padding: 0 !important;
    color: #96785D !important;
    transform: translateY(1px);
}

.st-key-litlas_mobile_ledger_button
[data-testid="stMarkdownContainer"] {
    display: flex !important;
    align-items: center !important;
    margin: 0 !important;
    padding: 0 !important;
    height: 12px !important;
}

.st-key-litlas_mobile_ledger_button button p {
    color: #96785D !important;
    line-height: 12px !important;
    margin: 0 !important;
    padding: 0 !important;
}
/* Shared typography */

.st-key-litlas_mobile_nav
a[data-testid="stPageLink-NavLink"] p,
.st-key-litlas_mobile_ledger_button button p {
    margin: 0 !important;
    padding: 0 !important;

    font-family: Georgia, serif !important;
    font-size: 10px !important;
    line-height: 1.2 !important;
    color: inherit !important;
    white-space: nowrap !important;
}

/* Active destination */

.st-key-litlas_mobile_nav a[aria-current="page"],
.st-key-litlas_mobile_nav a[aria-disabled="true"] {
    background: #E8D9C3 !important;
    color: #58412F !important;
    font-weight: 700 !important;
}
/* Keep the bottom of each page accessible */
.stApp .block-container {
    padding-bottom: calc(85px + env(safe-area-inset-bottom)) !important;
}

.st-key-litlas_mobile_menu_links a[data-testid="stPageLink-NavLink"],
.st-key-litlas_mobile_menu_links a[data-testid="stPageLink-NavLink"] p {
    color: #58412F;
    font-family: Georgia, serif;
    font-size: 0.875rem;
}
/* Control spacing within the mobile header */
.st-key-litlas_sticky_header [data-testid="stVerticalBlock"] {
    gap: 0 !important;
}
/* Unified golden mobile navigation */

.st-key-litlas_mobile_nav a,
.st-key-litlas_mobile_nav a *,
.st-key-litlas_mobile_nav button,
.st-key-litlas_mobile_nav button *,
.st-key-litlas_mobile_nav a[aria-current="page"],
.st-key-litlas_mobile_nav a[aria-current="page"] *,
.st-key-litlas_mobile_nav a[aria-disabled="true"],
.st-key-litlas_mobile_nav a[aria-disabled="true"] * {
    color: #96785D !important;
}

} /* End mobile media query */

</style>
""",
        unsafe_allow_html=True,
    )

st.html("""
<style>
.st-key-litlas_enter_atlas button {
    background-color: #F5EFE4 !important;
    color: #58412F !important;
    border: 1px solid #B29A7C !important;
    border-radius: 6px !important;
    font-family: Georgia, serif !important;
    font-size: 14px !important;
}

.st-key-litlas_enter_atlas button:hover {
    background-color: #EDE2D2 !important;
    color: #58412F !important;
    border-color: #96785D !important;
}

.st-key-litlas_enter_atlas button p {
    color: #58412F !important;
    font-family: Georgia, serif !important;
}
</style>
""")

def litlas_info(message: str) -> None:
    """Display a vintage-styled informational message."""
    st.markdown(
        f"""
        <div style="
            display:flex;
            align-items:center;
            gap:14px;
            padding:18px 20px;
            background:#F0E6D7;
            border:1px solid #D4C1A7;
            border-radius:8px;
            color:#58412F;
            font-family:Georgia,serif;
            font-style:italic;
            font-size: 0.95rem;
            font-weight: 400;
            color: #81776E;
        ">
            <span style="
                display:inline-flex;
                align-items:center;
                justify-content:center;
                flex-shrink:0;
                width:25px;
                height:25px;
                border:2px solid #A47B43;
                border-radius:50%;
                color:#A47B43;
                font-size:17px;
                font-weight:bold;
                font-family:Georgia,serif;
                font-style:italic;
            ">i</span>
            <span>{escape(message)}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )
  

def load_illustration_path(name: str) -> Path | None:
    """Resolve a page illustration from the Vault."""
    config = load_config()
    value = config.get("illustrations", {}).get(name)

    if not value:
        return None

    path = Path(value).expanduser()
    return path if path.is_file() else None


@st.dialog("Ledger", width="small")
def render_mobile_ledger():

    # Change between 3 and 4 to compare layouts
    n_columns = 3

    tools = [
        ("Add a Book", "📚", "Add a Book", None),
        ("Edit a Book", "📖", "Edit a Book", None),
        ("Echoes", "🪶", "Echoes", None),
        ("Explore Author", "🏛️", "Author", "Explore an Author"),
        ("Discover Authors", "🔍", "Author", "Authors to Discover"),
        ("Favourites", "💌", "Favourites", None),
        ("Unforgotten", "🏮", "Unforgotten", None),
    ]

    circle_size = 76 if n_columns == 3 else 62
    icon_size = 34 if n_columns == 3 else 28
    label_size = 13 if n_columns == 3 else 12

    icon_css = ""

    illustrations = {
        "Add a Book": "add_book",
        "Edit a Book": "edit_book",
        "Explore Author": "author",
        "Discover Authors": "discover",
        "Favourites": "favourite",
        "Unforgotten": "unforgotten",
        "Echoes": "echoes",
    }

    for index, (label, icon, _, _) in enumerate(tools):

        asset = illustrations.get(label)

        if asset:
            image_path = Path(illustration_path(asset))

            image_b64 = base64.b64encode(
                image_path.read_bytes()
            ).decode("ascii")

            icon_css += f"""
                .st-key-ledger_tile_{index} button::before {{
                    content: "";
                    background-image: url(
                        "data:image/png;base64,{image_b64}"
                    );
                    background-size: 70% 70%;
                    background-position: center;
                    background-repeat: no-repeat;
                }}
            """

        else:
            icon_css += f"""
                .st-key-ledger_tile_{index} button::before {{
                    content: "{icon}";
                }}
            """

    st.html(f"""
        <style>

        /* Main bottom sheet */

        [role="dialog"]:has(.st-key-litlas_ledger_sheet) {{
            position: fixed !important;
            bottom: 0 !important;
            top: auto !important;
            left: 0 !important;
            right: 0 !important;

            width: 100% !important;
            max-width: 100% !important;
            max-height: 85dvh !important;
            overflow-y: auto !important;

            margin: 0 !important;
            padding-bottom: env(safe-area-inset-bottom);

            background: #FAF7F1 !important;
            border: 1px solid #D4C1A7 !important;
            border-radius: 24px 24px 0 0 !important;

            box-shadow: 0 -8px 30px rgba(88,65,47,0.12);

            animation: litlasSlideUp 0.25s ease-out;
        }}

        @keyframes litlasSlideUp {{
            from {{ transform: translateY(100%); }}
            to {{ transform: translateY(0); }}
        }}

        /* Ledger heading */

        /* Hide Ledger heading */

        [role="dialog"]:has(.st-key-litlas_ledger_sheet)
        [data-testid="stDialogTitle"],
        [role="dialog"]:has(.st-key-litlas_ledger_sheet) h2,
        [role="dialog"]:has(.st-key-litlas_ledger_sheet)
        [role="heading"] {{
            display: none !important;
        }}

        /* Tile rows */

        .st-key-litlas_ledger_sheet
        [data-testid="stHorizontalBlock"] {{
            display: flex !important;
            flex-direction: row !important;
            flex-wrap: nowrap !important;
            justify-content: center !important;
            align-items: flex-start !important;
            gap: 0 !important;
        }}

        .st-key-litlas_ledger_sheet
        [data-testid="stColumn"] {{
            flex: 0 0 {100 / n_columns}% !important;
            width: {100 / n_columns}% !important;
            min-width: 0 !important;
            max-width: {100 / n_columns}% !important;
            padding: 0 !important;
        }}

        /* Invisible clickable tile */

        .st-key-litlas_ledger_sheet button {{
            display: flex !important;
            flex-direction: column !important;
            align-items: center !important;
            justify-content: flex-start !important;

            width: 100% !important;
            min-width: 0 !important;

            gap: 7px !important;
            padding: 4px 2px !important;
            margin: 0 !important;

            background: transparent !important;
            border: none !important;
            box-shadow: none !important;

            color: #795740 !important;
            overflow: visible !important;
        }}

        /* Circular illustration background */

        .st-key-litlas_ledger_sheet button::before {{
            display: flex;
            justify-content: center;
            align-items: center;

            width: {circle_size}px;
            height: {circle_size}px;
            flex-shrink: 0;

            border-radius: 50%;
            background-color: #EFE5D5;

            font-size: {icon_size}px;
            line-height: 1;

            transition: background 0.18s ease,
                        transform 0.18s ease;
        }}

        /* Individual illustrations */

        {icon_css}

        /* Labels below illustrations */

        .st-key-litlas_ledger_sheet button p {{
            font-family: Georgia, serif !important;
            font-size: {label_size}px !important;
            font-weight: normal !important;
            color: #654832 !important;

            text-align: center !important;
            line-height: 1.25 !important;
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;

            margin: 0 !important;
            padding: 0 !important;
        }}

        .st-key-litlas_ledger_sheet button
        [data-testid="stMarkdownContainer"] {{
            white-space: normal !important;
            overflow: visible !important;
            text-overflow: clip !important;
            width: 100% !important;
        }}

        /* Touch feedback */

        .st-key-litlas_ledger_sheet button:hover::before {{
            background-color: #E5D4BB;
            transform: scale(1.04);
        }}

        .st-key-litlas_ledger_sheet button:active::before {{
            transform: scale(0.94);
        }}

        </style>
    """)

    with st.container(
        key="litlas_ledger_sheet",
        gap="small",
    ):
        for start in range(0, len(tools), n_columns):

            row = tools[start:start + n_columns]

            columns = st.columns(
                len(row),
                gap="small",
            )

            for offset, (column, item) in enumerate(
                zip(columns, row)
            ):
                label, icon, tool, author_view = item

                with column:
                    display_label = {
                        "Add a Book": "Add",
                        "Edit a Book": "Edit",
                        "Explore Author": "Explore",
                        "Discover Authors": "Discover",
                        "Favourites": "Favourite",
                    }.get(label, label)

                    if st.button(
                        display_label,
                        key=f"ledger_tile_{start + offset}",
                        width="stretch",
                    ):
                        st.session_state.library_tool = tool

                        if author_view:
                            st.session_state[
                                "litlas_author_view"
                            ] = author_view

                        st.switch_page(
                            "pages/3_Library_Management.py"
                        )

def render_chapter_navigation(active_page: str) -> None:
    """Render the centred literary chapter navigation."""

    pages = [
        ("Litlas", "main.py", ""),
        #("Reading Density", "pages/1_Reading_Density.py", "Reading_Density"),
        ("Reading Statistics", "pages/2_Reading_Statistics.py", "Reading_Statistics"),
        ("Library Management", "pages/3_Library_Management.py", "Library_Management"),
        ("Ink & Verse", "pages/4_Ink_&_Verse.py", "Ink_&_Verse"),
        ("About Litlas", "pages/5_About_Litlas.py", "About_Litlas"),
    ]

    active_route = next(
        (
            route for label, _, route in pages
            if label == active_page
            or (label == "Litlas" and active_page == "Literary Atlas")
        ),
        None,
    )
    # Highlight the active page using its navigation URL.
    st.markdown(
        f"""
        <style>
        .st-key-litlas_sticky_header
        a[data-testid="stPageLink-NavLink"][href="{active_route}"],
        .st-key-litlas_sticky_header
        a[data-testid="stPageLink-NavLink"][href="{active_route}"] p {{
            color: #58412F !important;
            font-weight: 700 !important;
            text-decoration: underline !important;
            text-underline-offset: 4px;
        }}
        </style>
        """,
        unsafe_allow_html=True,
    )

    # Existing desktop navigation
    with st.container(
        key="litlas_desktop_nav",
        horizontal=True,
        horizontal_alignment="center",
        gap="small",
    ):
        for index, (label, path, _) in enumerate(pages):
            if index:
                st.markdown(
                    '<span class="litlas-chapter-separator">❦</span>',
                    unsafe_allow_html=True,
                )

            st.page_link(path, label=label)


    mobile_tabs = [
        ("Litlas", "main.py", ":material/menu_book:"),
        ("Stats", "pages/2_Reading_Statistics.py", ":material/bar_chart:"),
        ("Ledger", "pages/3_Library_Management.py", ":material/library_books:"),
        ("Ink & Verse", "pages/4_Ink_&_Verse.py", ":material/ink_pen:"),
        ("About", "pages/5_About_Litlas.py", ":material/info:"),
    ]

    with st.container(
        key="litlas_mobile_nav",
        horizontal=True,
        gap="small",
    ):
        for label, path, icon in mobile_tabs:

            if label == "Ledger":

                if st.button(
                    label,
                    icon=icon,
                    key="litlas_mobile_ledger_button",
                    type="tertiary",
                    width="content",
                ):
                    st.html("""
                        <style>
                        @media screen and (max-width: 640px) {

                            [data-testid="stDialog"]:not(
                                :has(.st-key-litlas_ledger_sheet)
                            ),
                            [data-baseweb="modal"]:not(
                                :has(.st-key-litlas_ledger_sheet)
                            ),
                            [role="dialog"]:not(
                                :has(.st-key-litlas_ledger_sheet)
                            ) {
                                opacity: 0 !important;
                                pointer-events: none !important;
                            }

                        }
                        </style>
                    """)

                    render_mobile_ledger()

            else:
                st.page_link(
                    path,
                    label=label,
                    icon=icon,
                )

def is_mobile_browser() -> bool:
    user_agent = st.context.headers.get("user-agent", "").lower()
    return any(
        device in user_agent
        for device in ("android", "iphone", "ipod", "mobile")
    )

def render_header_title(
    title: str, mobile_title_svg: str | None = None
) -> str:
    """Return the Vivaldi SVG heading, falling back to text."""

    filename = HEADER_FILES.get(title)

    if not filename:
        return f"<h1>{escape(title)}</h1>"

    svg_path = HEADER_DIR / filename

    # print(
    #     f"HEADER DEBUG: title={title!r}, "
    #     f"filename={filename!r}, "
    #     f"path={svg_path}, "
    #     f"exists={svg_path.is_file()}"
    # )

    if not svg_path.is_file():
        return f"<h1>{escape(title)}</h1>"

    svg_content = svg_path.read_text(encoding="utf-8")
    svg_content = svg_content.replace("#000000", "#58412F")

    encoded = base64.b64encode(
        svg_content.encode("utf-8")
    ).decode("ascii")

    image = (
        f'<img src="data:image/svg+xml;base64,{encoded}" '
        f'alt="{escape(title, quote=True)}">'
    )

    if mobile_title_svg:
        mobile_path = HEADER_DIR / mobile_title_svg
        if mobile_path.is_file():
            mobile_svg = mobile_path.read_text(encoding="utf-8")
            mobile_svg = mobile_svg.replace("#000000", "#58412F")
            mobile_encoded = base64.b64encode(
                mobile_svg.encode("utf-8")
            ).decode("ascii")

            image = (
                '<picture>'
                '<source media="(max-width: 640px)" '
                f'srcset="data:image/svg+xml;base64,{mobile_encoded}">'
                f'{image}'
                '</picture>'
            )

    return f'<h1 class="litlas-svg-title">{image}</h1>'

def render_page_header(
    title: str,
    subtitle: str,
    illustration: str | None = None,
    illustration_size: int = 110,
    illustration_top: int = -45,
    illustration_left: int = 0,
    heading_gap: int = 5,
    title_height: int = 90,
    ornament_width: int = 170,
    mobile_illustration_size: int = 90,
    mobile_illustration_top: int = 0,
    mobile_illustration_left: int = 0,
    mobile_heading_gap: int = 8,
    mobile_heading_offset_x: int = 0,
    mobile_title_width: int = 190,
    mobile_title_offset_x: int = 0,
    mobile_ornament_width: int = 120,
    mobile_ornament_offset_x: int = 0,
    mobile_eyebrow_offset_x: int = 0,
    mobile_subtitle_offset_x: int = 0,
    mobile_header_bottom_gap: int = 12,
    mobile_eyebrow_offset_y: int = -6,
    mobile_title_offset_y: int = 0,
    mobile_ornament_offset_y: int = 0,
    mobile_subtitle_offset_y: int = 0,
    mobile_title_svg: str | None = None,
    ornament_offset_y: int = 0,
    subtitle_offset_y: int = 0,
) -> None:
    """Render the shared sticky vintage Litlas heading."""

    logo_html = ""
    logo = load_logo_path()    
    
    if logo:
        encoded = base64.b64encode(
            logo.read_bytes()
        ).decode("ascii")

        mime_type = "image/svg+xml" if logo.suffix.lower() == ".svg" else "image/png"

        logo_html = (
            f'<img class="litlas-logo" '
            f'src="data:{mime_type};base64,{encoded}" '
            f'alt="Personal signature">'
        )

    image_html = ""
    left_padding = 0

    if illustration:
        image_path = load_illustration_path(illustration)

        if image_path:
            if image_path.suffix.lower() == ".svg":
                svg_content = image_path.read_text(encoding="utf-8")

                # Vintage Litlas palette
                svg_content = svg_content.replace("#1F355E", "#58412F")
                svg_content = svg_content.replace("#243B65", "#58412F")
                svg_content = svg_content.replace("#000000", "#58412F")

                encoded = base64.b64encode(
                    svg_content.encode("utf-8")
                ).decode("ascii")

                mime_type = "image/svg+xml"

            else:
                encoded = base64.b64encode(
                    image_path.read_bytes()
                ).decode("ascii")

                mime_type = "image/png"

            mime_types = {
                ".png": "image/png",
                ".svg": "image/svg+xml",
                ".jpg": "image/jpeg",
                ".jpeg": "image/jpeg",
                ".webp": "image/webp",
            }

            mime_type = mime_types.get(image_path.suffix.lower())

            if mime_type is None:
                raise ValueError(f"Unsupported illustration format: {image_path.suffix}")

            image_html = (
                f'<img class="litlas-page-illustration" '
                f'src="data:{mime_type};base64,{encoded}" '
                f'style="width:{illustration_size}px;'
                f'height:{illustration_size}px;'
                f'top:{illustration_top}px;'
                f'left:{illustration_left}px;" '
                f'alt="">'
            )

            left_padding = (
                illustration_left
                + illustration_size
                + heading_gap
            )

    title_html = render_header_title(title, mobile_title_svg=mobile_title_svg)

    tagline = subtitle

    heading_html = (
        '<div class="litlas-heading litlas-home-heading" '
        f'style="--title-height:{title_height}px; '
        f'--ornament-width:{ornament_width}px;">'
        '<div class="litlas-eyebrow">'
        '✦ A PERSONAL LITERARY ATLAS ✦'
        '</div>'
        f'{title_html}'
        f'<div class="litlas-home-tagline">{escape(tagline)}</div>'
        '<div class="litlas-home-ornament"></div>'
        '</div>'
    )

    header_html = f"""
    <div class="litlas-header-composition"
         style="
            --mobile-illustration-size: {mobile_illustration_size}px;
            --mobile-illustration-top: {mobile_illustration_top}px;
            --mobile-illustration-left: {mobile_illustration_left}px;
            --mobile-heading-gap: {mobile_heading_gap}px;
            --mobile-title-width: {mobile_title_width}px;
            --mobile-title-offset-x: {mobile_title_offset_x}px;
            --mobile-ornament-width: {mobile_ornament_width}px;
            --mobile-ornament-offset-x: {mobile_ornament_offset_x}px;
            --mobile-eyebrow-offset-x: {mobile_eyebrow_offset_x}px;
            --mobile-subtitle-offset-x: {mobile_subtitle_offset_x}px;
            --mobile-heading-offset-x: {mobile_heading_offset_x}px;
            --mobile-eyebrow-offset-y: {mobile_eyebrow_offset_y}px;
            --mobile-title-offset-y: {mobile_title_offset_y}px;
            --mobile-ornament-offset-y: {mobile_ornament_offset_y}px;
            --mobile-subtitle-offset-y: {mobile_subtitle_offset_y}px;  
            --ornament-offset-y: {ornament_offset_y}px;
            --subtitle-offset-y: {subtitle_offset_y}px;
         ">
        {image_html}
        {heading_html}
    </div>
    {logo_html}
    """

    with st.container(key="litlas_sticky_header"):
        st.html(
            f"""
            <style>
            @media screen and (max-width: 640px) {{
                .st-key-litlas_sticky_header {{
                    --mobile-header-bottom-gap: {mobile_header_bottom_gap}px;
                }}
            }}
            </style>
            """
        )
        st.markdown(
            header_html,
            unsafe_allow_html=True,
        )

        render_chapter_navigation(active_page=title)