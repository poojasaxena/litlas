"""Minimal interactive literary map. Run: streamlit run app.py"""

import pandas as pd
import streamlit as st
import folium
from branca.element import Element
import math
import base64
from html import escape
from streamlit_folium import st_folium
from litlas.processing.paths import load_config
from litlas.app.popups import flag, pop_html
from litlas.database.connection import database_path
from litlas.db_backend import get_repository, is_postgres
from litlas.app.map_style import (
    create_litlas_map,
    get_map_height,
    LAND_COLOR,
    BORDER_COLOR,
    EXPLORED_COLOR,
)
from litlas.processing.paths import WELCOME_IMAGE, MOBILE_WELCOME_IMAGE
from litlas.processing.countries import (
    country_name,
    country_coordinates,
    sovereign_country_codes,
    litlas_country_features,
    explored_country_codes,
    unrecognized_country_codes,
)
from litlas.app.visualizations.unexplored_lands import (
    add_unexplored_lands_control,
)
from litlas.app.visualizations.reading_density import ReadingDensitySwitch, add_reading_density
from litlas.app.ui import apply_page_style, render_page_header

## Configuration constants for the map and flag display
config = load_config()
map_config = config.get("map", {})

user_agent = st.context.headers.get("user-agent", "").lower()

is_mobile = any(
    device in user_agent
    for device in ("android", "iphone", "ipod", "mobile")
)

FLAG_SIZE = (
    map_config.get("mobile_flag_size", 11)
    if is_mobile
    else map_config.get("flag_size", 14)
)

MAP_TOP_OFFSET = int(map_config.get("top_offset", -25))

st.set_page_config(page_title='Literary Atlas',
                   page_icon="data/assets/illustrations/add_book.png",
                   layout='wide',
                   initial_sidebar_state='collapsed')
apply_page_style()

render_page_header(
    "Literary Atlas",
    "Where stories meet the world",
    illustration="literary_atlas",
    illustration_size=230,
    illustration_top=-42,
    title_height=90,
    ornament_width=170,

    # Mobile illustration on the left
    mobile_illustration_size=100,
    mobile_illustration_top=0,  # Move the illustration up 4 px

    # Mobile layout of the text group
    mobile_heading_gap=10,         # Gap between the illustration and text columns
    mobile_heading_offset_x=-45,  # Move the entire text group left 45 px

    # Individual elements, from top to bottom
    mobile_eyebrow_offset_x=6,    # Move the eyebrow right 2 px
    mobile_eyebrow_offset_y=-9,   # Move the eyebrow up 9 px
    mobile_title_width=290,       # Large decorative page title (Literary Atlas here)
    mobile_title_offset_x=17,
    mobile_title_offset_y=-12,     # Move the large Litlas lettering up 12 px
    mobile_ornament_width=100,     # Thin decorative line
    mobile_ornament_offset_x=12,
    mobile_ornament_offset_y=-12,  # Move the line up
    mobile_subtitle_offset_x=13,   # Where stories meet the world
    mobile_subtitle_offset_y=-12,  # Move “Where stories meet the world” up
    mobile_header_bottom_gap=30,   # Pull the mobile navigation up toward the header
)

# Check whether the authenticated user is the Litlas owner.
owner_email = str(
    st.secrets.get("admin_email", "")
).strip().casefold()

is_owner = (
    bool(owner_email)
    and bool(getattr(st.user, "is_logged_in", False))
    and st.user.get("email_verified") is True
    and str(st.user.get("email", "")).strip().casefold()
    == owner_email
)

if not is_owner:
    welcome_storage = st.components.v2.component(
        "litlas_welcome_storage",
        js="""
        export default function(component) {
            const { data, setStateValue } = component;

            let dismissed = Boolean(data.dismissed);

            try {
                if (dismissed) {
                    localStorage.setItem(
                        "litlas_welcome_dismissed", "true"
                    );
                }

                dismissed = dismissed || (
                    localStorage.getItem(
                        "litlas_welcome_dismissed"
                    ) === "true"
                );
            } catch (error) {
                // Fall back to the current session.
            }

            setStateValue("dismissed", dismissed);
        }
        """,
    )

    welcome_result = welcome_storage(
        key="litlas_welcome_storage",
        data={
            "dismissed": st.session_state.get(
                "litlas_welcome_dismissed", False
            )
        },
        default={"dismissed": None},
        on_dismissed_change=lambda: None,
    )

    if welcome_result.dismissed is None:
        st.stop()

    if welcome_result.dismissed:
        st.session_state["litlas_welcome_dismissed"] = True
        
# Show the welcome page only to visitors who have not dismissed it.
if not is_owner and not st.session_state.get("litlas_welcome_dismissed", False):
    st.html("""
    <style>
    /* Shared welcome layout */
    .litlas-welcome-intro {
        max-width: 560px;
        margin: 0 auto 12px;
        font-family: Georgia, serif;
        text-align: center;
        color: #58412F;
        display: none;
    }

    .litlas-welcome-intro h2 {
        font-size: 28px !important;
        font-weight: 400;
        font-style: italic;
        margin: 0 0 10px;
    }

    .litlas-welcome-intro p {
        font-size: 16px;
        line-height: 1.5;
        color: #795740;
        margin: 0;
        margin-bottom: 4px;
    }

    /* Desktop: landscape illustration */
    .st-key-litlas_welcome_desktop_image {
        max-width: 780px;
        margin: 0 auto;
    }

    .st-key-litlas_welcome_mobile_image {
        display: none;
    }

    /* Instruction */
    .litlas-welcome-instruction {
        font-family: Georgia, serif;
        font-size: 18px;
        font-style: italic;
        color: #795740;
        text-align: center;
        margin: -35px auto 0;
    }

    /* Entry button */
    .st-key-litlas_enter_atlas button {
        background: #F5EFE4 !important;
        color: #58412F !important;
        border: 1px solid #B29A7C !important;
        border-radius: 6px !important;
        font-family: Georgia, serif !important;
    }

    .st-key-litlas_enter_atlas button p {
        color: #58412F !important;
        font-family: Georgia, serif !important;
    }

    .st-key-litlas_enter_atlas button:hover {
        background: #EDE2D2 !important;
        border-color: #96785D !important;
    }

    /* Mobile adjustments */
    @media screen and (max-width: 640px) {
        .litlas-welcome-intro {
            max-width: 340px;
        }

        .litlas-welcome-instruction {
            margin-top: -20px;
            font-size: 14px;
            line-height: 1.4;
        }

    .st-key-litlas_welcome_desktop_image {
        display: none !important;
    }

    .st-key-litlas_welcome_mobile_image {
        display: flex !important;
        flex-direction: column;
        align-items: center !important;
        width: 100% !important;
        max-width: 100% !important;
        margin: -100px auto 0 !important;
        opacity: 0.8 !important;
    }

    /* Centre Streamlit's inner image wrapper */
    .st-key-litlas_welcome_mobile_image
    [data-testid="stFullScreenFrame"] > div {
        margin-inline: auto !important;
    }

    /* Compensate for asymmetric whitespace in the original image */
    .st-key-litlas_welcome_mobile_image img {
        transform: translateX(15px) !important;
    }


    /* Bring the entry button closer to the instruction */
    .st-key-litlas_enter_atlas {
        margin-top: -25px !important;
    }
    /* Compact, centred entry button on mobile */
    .st-key-litlas_enter_atlas {
        max-width: 190px !important;
        width: 100%;
        margin: -25px auto 0 !important;
    }

    .st-key-litlas_enter_atlas button {
        width: 100% !important;
        min-height: 40px !important;
        padding: 6px 14px !important;
    }

    }
    </style>
    """)

    left, centre, right = st.columns([1, 4, 1])

    with centre:

        st.html("""
        <div class="litlas-welcome-intro">
            <h2>Explore a World of Literature</h2>
            <p>
                Discover the books I've read, the authors I return to,
                and the countries that shape my reading journey.
            </p>
        </div>
        """)

        # Landscape illustration for desktop
        with st.container(key="litlas_welcome_desktop_image"):
            st.image(str(WELCOME_IMAGE), width="stretch")

        # Portrait illustration for mobile
        with st.container(key="litlas_welcome_mobile_image"):
            st.image(str(MOBILE_WELCOME_IMAGE), width="stretch")

        st.html("""
        <p class="litlas-welcome-instruction">
            Welcome to Pooja’s personal reading journey through world literature.
        </p>
        """)

        button_left, button_centre, button_right = st.columns([2, 2, 2])

        with button_centre:
            if st.button(
                "Enter Litlas ⟶",
                key="litlas_enter_atlas",
                use_container_width=True,
            ):
                st.session_state["litlas_welcome_dismissed"] = True
                st.rerun()

    st.stop()

    # Mobile welcome
    with st.container(key="litlas_mobile_welcome"):

        st.html("""
        <div class="litlas-mobile-intro">
            <h2>Explore a World of Literature</h2>
            <p>
                Discover the books I've read, the authors I return to,
                and the countries that shape my reading journey.
            </p>
        </div>
        """)

        st.image(str(MOBILE_WELCOME_IMAGE), width="stretch")

        st.html("""
        <p style="
            text-align:center;
            font-family:Georgia,serif;
            font-size:14px;
            font-style:italic;
            color:#795740;
            margin:4px auto 12px;
        ">
            Select a country's flag to explore its literary journey.
        </p>
        """)

        if st.button(
            "Enter Litlas ⟶",
            key="litlas_enter_atlas_mobile",
            use_container_width=True,
        ):
            st.session_state["litlas_welcome_dismissed"] = True
            st.rerun()

    st.stop()

# -------------------------------------------------
# Experiment: receive rating clicks from Folium
# -------------------------------------------------

rating_bridge = st.components.v2.component(
    "litlas_rating_bridge",
    js="""
    export default function(component) {
        const { setTriggerValue } = component;

        function receiveRating(event) {
            const message = event.data;

            if (message?.type === "litlas-popup-probe") {
                setTriggerValue("popup_probe", message.route);
                return;
            }
            
            if (
                !message ||
                message.type !== "litlas-rating-test"
            ) {
                return;
            }

            setTriggerValue("rating", {
                book_id: String(message.book_id),
                rating: Number(message.rating)
            });
        }

        window.addEventListener("message", receiveRating);

        return () => {
            window.removeEventListener("message", receiveRating);
        };
    }
    """,
)

rating_event = rating_bridge(
    key="litlas_rating_bridge",
    on_rating_change=lambda: None,
    on_popup_probe_change=lambda: None,
)

# -------------------------------------------------
# EXPERIMENT: Save ratings for the Morocco test book
# -------------------------------------------------

if rating_event.rating is not None:
    event = rating_event.rating

    try:
        book_id = str(event["book_id"])
        new_rating = float(event["rating"])

        # Only accept valid half-star increments.
        if (
            not math.isfinite(new_rating)
            or not 0.5 <= new_rating <= 5.0
            or new_rating * 2 != int(new_rating * 2)
        ):
            raise ValueError("Invalid rating.")

        # PostgreSQL: only the authenticated owner may edit.
        if is_postgres():
            owner_email = str(
                st.secrets.get("admin_email", "")
            ).strip().casefold()

            is_owner = (
                bool(owner_email)
                and bool(getattr(st.user, "is_logged_in", False))
                and st.user.get("email_verified") is True
                and str(st.user.get("email", "")).strip().casefold()
                == owner_email
            )

            if not is_owner:
                raise PermissionError(
                    "Please log in as the Litlas owner to rate books."
                )

        repository = get_repository()
        books_for_editing = repository.get_editable_books()

        matches = books_for_editing.loc[
            books_for_editing["goodreads_id"].astype(str) == book_id
        ]

        if len(matches) != 1:
            raise ValueError("Book record not found or ambiguous.")

        book = matches.iloc[0]

        original_rating = float(book["rating"])

        # Preserve Goodreads rating when no override is needed.
        rating_override = (
            None
            if new_rating == original_rating
            else new_rating
        )

        # Preserve existing page-count overrides.
        pages_override = (
            None
            if pd.isna(book["pages_override"])
            else int(book["pages_override"])
        )

        repository.update_book_details(
            goodreads_id=book_id,
            display_title=str(book["display_title"]),
            rating_override=rating_override,
            pages_override=pages_override,
        )

    except (ValueError, TypeError, KeyError, PermissionError) as exc:
        st.error(str(exc))

    else:
        st.session_state["litlas_rating_saved"] = {
            "rating": new_rating,
            "title": str(book["display_title"]),
        }


saved_rating = st.session_state.pop(
    "litlas_rating_saved", None
)

if saved_rating is not None:
    st.html("""
        <style>
        @keyframes litlas-rating-fade {
            0% {
                opacity: 0;
                transform: translate(-50%, 8px);
            }
            12% {
                opacity: 1;
                transform: translate(-50%, 0);
            }
            80% {
                opacity: 1;
            }
            100% {
                opacity: 0;
            }
        }

        .litlas-rating-confirmation {
            position: fixed;
            bottom: 38px;
            left: 50%;
            z-index: 99999;

            background: #F7F0E4;
            border: 1px solid #D4C1A7;
            border-radius: 7px;
            padding: 9px 20px;

            color: #58412F;
            font-family: Georgia, serif;
            font-size: 14px;
            white-space: nowrap;

            box-shadow: 0 3px 12px rgba(88, 65, 47, 0.12);
            animation: litlas-rating-fade 3s ease forwards;
            pointer-events: none;
        }
        </style>
    """)

    st.html(
        '<div class="litlas-rating-confirmation" '
        'style="text-align:center;white-space:normal;'
        'max-width:min(340px,85vw);">'
        f'★ Rating saved · {saved_rating["rating"]:g}/5'
        f'<div style="font-size:12px;margin-top:3px;'
        f'color:#81776E;overflow-wrap:anywhere;">'
        f'{escape(saved_rating["title"])}'
        '</div>'
        '</div>'
    )

# SQLite requires a local database file; PostgreSQL does not.
if not is_postgres():
    source = database_path()

    if not source.is_file():
        st.warning("Litlas database not found. Initialise and import the database first.")
        st.stop()

try:
    books = get_repository().load_read_books()

except Exception as exc:
    st.error("Could not read the Litlas database.")
    st.stop()

unknown = unrecognized_country_codes(books["ISO3"])

if unknown:
    st.warning(
        "Litlas country validation warning: "
        f"Unrecognized country codes: {', '.join(sorted(unknown))}. "
        "These countries are not included in the map statistics. "
        "Please review the country policy."
    )

books["My Rating"] = pd.to_numeric(books["My Rating"], errors="coerce").fillna(0)

mapped = books[books["ISO3"].astype(bool)].copy()

m = create_litlas_map(mobile_focus=True)
flag_layer = folium.FeatureGroup(name="Countries explored").add_to(m)

## Highlight countries that have been read
read_countries = explored_country_codes(books["ISO3"])


## Load country boundaries for the map
geojson = {
    "type": "FeatureCollection",
    "features": litlas_country_features(),
}


for feature in geojson["features"]:
    iso = feature["properties"].get("ISO3166-1-Alpha-3")

    if iso and iso != "-99":
        feature["properties"]["litlas_country_name"] = country_name(iso)
    else:
        feature["properties"]["litlas_country_name"] = (
            feature["properties"].get("name") or "Unknown"
        )


folium.GeoJson(
    geojson,
    style_function=lambda feature: {
        "fillColor": (
            EXPLORED_COLOR
            if feature["properties"].get("ISO3166-1-Alpha-3") in read_countries
            else LAND_COLOR
        ),
        "fillOpacity": 1,
        "color": BORDER_COLOR,
        "weight": 0.5,
        "opacity": 1,
    },
    tooltip=folium.GeoJsonTooltip(
        fields=["litlas_country_name"],
        aliases=[""],
        labels=False,
        sticky=True,
    ),
).add_to(flag_layer)

placed = 0

for iso, group in mapped.groupby("ISO3", sort=True):
    position = country_coordinates(iso)

    if not position:
        continue

    name = country_name(iso)

    html = f"""
    <div style="
        width: 20px;
        height: 20px;
        display: flex;
        align-items: center;
        justify-content: center;
        font-size: {FLAG_SIZE}px;
        line-height: 1;
    ">
        {flag(iso)}
    </div>
    """

    popup_content = pop_html(group, name, iso)

    folium.Marker(
        location=position,
        icon=folium.DivIcon(
            html=html,
            class_name="",
            icon_size=(20, 20),
            icon_anchor=(10, 10),
        ),
        popup=folium.Popup(
            popup_content,
            max_width=400,
            auto_pan=True,
            auto_pan_padding_top_left=(20, 20),
            auto_pan_padding_bottom_right=(65, 20),
        ),
        tooltip=name,
    ).add_to(flag_layer)

    placed += 1



add_unexplored_lands_control(
    m,
    read_countries,
)

# -------------------------------------------------
# Literary Journey — compact map information panel
# -------------------------------------------------

TOTAL_COUNTRIES = len(sovereign_country_codes())

explored_count = len(read_countries)
unexplored_count = max(0, TOTAL_COUNTRIES - explored_count)


ABOUT_ICON = """
<svg xmlns="http://www.w3.org/2000/svg"
     viewBox="0 0 24 24"
     fill="none"
     stroke="#795740"
     stroke-width="1.5"
     stroke-linecap="round"
     stroke-linejoin="round">
    <rect width="8" height="18" x="3" y="3" rx="1"/>
    <path d="M7 3v18"/>
    <path d="M20.4 18.9c.2.5 0 1.1-.6 1.3l-1.9.7c-.5.2-1.1 0-1.3-.6L11.6 5.1c-.2-.5 0-1.1.6-1.3l1.9-.7c.5-.2 1.1 0 1.3.6Z"/>
</svg>
"""

ABOUT_ICON_IMAGE = base64.b64encode(
    ABOUT_ICON.encode("utf-8")
).decode("ascii")

MOBILE_ABOUT_ICON = """
<svg xmlns="http://www.w3.org/2000/svg"
     viewBox="0 0 24 24"
     fill="#795740">
    <path d="M12 2C6.48 2 2 6.48 2 12s4.48 10
             10 10 10-4.48 10-10S17.52 2 12 2z
             M13 17h-2v-6h2v6z
             M13 9h-2V7h2v2z"/>
</svg>
"""

MOBILE_ABOUT_ICON_IMAGE = base64.b64encode(
    MOBILE_ABOUT_ICON.encode("utf-8")
).decode("ascii")

journey_html = f"""
<div class="litlas-journey-card" style="
    position:fixed;
    bottom:4px;
    right:4px;
    width:160px;
    padding:6px 8px;
    background:rgba(250,247,241,0.93);
    border:1px solid #D4C1A7;
    border-radius:7px;
    box-shadow:0 2px 8px rgba(0,0,0,0.12);
    z-index:1000;
    font-family:Georgia,serif;
    color:#58412F;
    pointer-events:none;
">
    <div style="
        font-size:14px;
        font-style:italic;
        text-align:center;
        margin-bottom:0;
    ">
    <span class="journey-desktop-title">My Literary Journey</span>
    <span class="journey-mobile-title">Literary Journey</span>
    </div>

    <div style="
        display:flex;
        justify-content:space-around;
        text-align:center;
    ">
        <div>
            <div style="font-size:23px;color:#8B634B;">
                {explored_count}
            </div>
            <div style="font-size:11px;color:#81776E;">
                Explored
            </div>
        </div>

        <div>
            <div style="font-size:23px;color:#8B634B;">
                {unexplored_count}
            </div>
            <div style="font-size:11px;color:#81776E;">
                Awaiting
            </div>
        </div>
    </div>

</div>
"""

# -------------------------------------------------
# Interactive popup stars — event experiment
# -------------------------------------------------

m.get_root().script.add_child(Element("""
window.litlasRatingFromPointer = function(event, element) {
    const rect = element.getBoundingClientRect();

    const position = Math.max(
        0,
        Math.min(1, (event.clientX - rect.left) / rect.width)
    );

    return Math.max(
        0.5,
        Math.min(5, Math.ceil(position * 10) / 2)
    );
};

window.litlasPreviewRating = function(event, element) {
    const rating = litlasRatingFromPointer(event, element);

    element.style.setProperty(
        "--rating-fill",
        (rating / 5 * 100) + "%"
    );

    element.title = rating + " out of 5 stars";
};

window.litlasRestoreRating = function(element) {
    element.style.setProperty(
        "--rating-fill",
        element.dataset.originalFill
    );
};

window.litlasSendRating = function(event, element) {
    const rating = litlasRatingFromPointer(event, element);

    // Temporary: send event only, do not save.
    window.top.postMessage({
        type: "litlas-rating-test",
        book_id: element.dataset.bookId,
        rating: rating
    }, "*");

    element.style.setProperty(
        "--rating-fill",
        (rating / 5 * 100) + "%"
    );
};
"""))

m.get_root().html.add_child(Element(journey_html))
m.get_root().header.add_child(Element("""
<style>
@media screen and (max-width: 640px) {

    .litlas-journey-card {
        bottom: 2px !important;
        right: 2px !important;
        width: 100px !important;
        padding: 3px 4px !important;
        box-sizing: border-box !important;
        background: rgba(250, 247, 241, 0.98) !important;
    }

    /* Main heading */
    .litlas-journey-card > div:first-child {
        font-size: 10px !important;
        line-height: 1.1 !important;
        white-space: nowrap !important;
    }

    /* Numbers */
    .litlas-journey-card > div:nth-child(2) > div > div:first-child {
        font-size: 12px !important;
        line-height: 1.1 !important;
    }

    /* Explored and Awaiting labels */
    .litlas-journey-card > div:nth-child(2) > div > div:last-child {
        font-size: 9px !important;
        line-height: 1.1 !important;
    }
}
</style>
"""))

# About Litlas invitation and geographical attribution
# Map instructions and About Litlas invitation
st.html("""
<style>
.litlas-map-intro {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 12px;
}

.litlas-map-instruction {
    font-family: Georgia, serif;
    font-size: 13px;
    font-style: italic;
    color: #795740;
    text-align: left;
    line-height: 1.3;
}

.litlas-about-hint {
    font-family: Georgia, serif;
    font-size: 13px;
    font-style: italic;
    color: #896A50;
    text-align: right;
    white-space: nowrap;
    margin: 0;
    padding: 0;
    line-height: 1.2;
}

.litlas-about-hint a {
    color: #795740;
    font-weight: 600;
    text-decoration: none;
    margin-left: 5px;
}

.litlas-about-hint a:hover {
    text-decoration: underline;
}

/* Mobile map introduction */
@media screen and (max-width: 640px) {
    .litlas-map-intro {
        flex-direction: row;
        justify-content: space-between;
        align-items: center;
        gap: 6px;
        margin-top: -15px;
    }

    .litlas-map-instruction {
        font-size: 11px;
        text-align: left;
        white-space: nowrap;
        line-height: 1.3;
    }

    .litlas-about-hint {
        font-size: 11px;
        text-align: right;
        white-space: nowrap;
    }

    .litlas-about-hint a {
        margin-left: 2px;
        font-size: 11px !important;
        font-weight: 400;
    }
}

.litlas-mobile-text {
    display: none;
}

@media screen and (max-width: 640px) {
    .litlas-desktop-text {
        display: none;
    }

    .litlas-mobile-text {
        display: inline;
    }
}
.litlas-mobile-about-icon {
    display: none;
}

@media screen and (max-width: 640px) {
    .litlas-desktop-about-icon {
        display: none !important;
    }

    .litlas-mobile-about-icon {
        display: inline-flex !important;
        align-items: center;
        justify-content: center;
        width: 12px;
        height: 12px;
        border: 1.4px solid currentColor;
        border-radius: 50%;
        box-sizing: border-box;
        font-family: Arial, sans-serif;
        font-size: 9px;
        font-weight: 700;
        font-style: normal;
        line-height: 1;
        vertical-align: 0px;
        margin-right: 2px;
        color: #795740;
    }
}
</style>

<div class="litlas-map-intro">

    <div class="litlas-map-instruction">
        <span class="litlas-desktop-text">
            Select a country's flag to explore its literary journey.
        </span>
        <span class="litlas-mobile-text">
            Tap a flag to explore.
        </span>
    </div>

    <div class="litlas-about-hint">
        <span class="litlas-desktop-text">
            Curious about the story behind this atlas?
        </span>
        <span class="litlas-mobile-text">
            Behind the atlas —
        </span>
        <a href="/About_Litlas">
            <img class="litlas-desktop-about-icon"
                src="data:image/svg+xml;base64,ABOUT_ICON_PLACEHOLDER"
                width="13"
                height="13"
                alt=""
                style="vertical-align: -3px;">

                <span class="litlas-mobile-about-icon"
                    aria-hidden="true">i</span>

            About Litlas
        </a>
    </div>

</div>

""".replace("ABOUT_ICON_PLACEHOLDER", ABOUT_ICON_IMAGE).replace("MOBILE_ICON_PLACEHOLDER", MOBILE_ABOUT_ICON_IMAGE))

density_layer = add_reading_density(m, books, show=False)
if density_layer is not None:
    ReadingDensitySwitch(flag_layer, density_layer, compact=True).add_to(m)

with st.container(key="litlas_main_map"):
    st_folium(
        m,
        height=get_map_height(),
        width="stretch",
        returned_objects=[],
        key="literarymap",
    )

st.html(f"""
<style>
/* Desktop map positioning */
@media screen and (min-width: 641px) {{

    .litlas-map-intro {{
        transform: translateY({MAP_TOP_OFFSET}px);
    }}

    .st-key-litlas_main_map {{
        margin-top: {MAP_TOP_OFFSET - 12}px !important;
    }}
}}

/* Mobile map positioning */
@media screen and (max-width: 640px) {{

    .st-key-litlas_main_map {{
        margin-top: -10px !important;
    }}
}}
</style>
""")


if mapped.empty:
    st.info('No author birth countries assigned yet. Run `litlas-prepare` in your terminal, then refresh this page.')
elif placed==0:
    st.warning('Authors have country codes, but map coordinates were unavailable. Check Vault/Personal/Learning/Library/authors.csv.')

missing=books.loc[~books['ISO3'].astype(bool),'Author'].nunique()
#st.caption(f'{len(books)} read books · {books["Author"].nunique()} authors · {placed} mapped countries · {missing} authors still without a mapped birth country. Birth-country matches are provisional until reviewed.')
