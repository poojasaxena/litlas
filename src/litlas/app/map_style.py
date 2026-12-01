
"""Shared Folium styling for Litlas maps."""

import folium
from branca.element import Element
from string import Template
from branca.element import MacroElement
from jinja2 import Template as JinjaTemplate
import streamlit as st

from litlas.processing.paths import load_config

# Shared vintage map palette
OCEAN_COLOR = "#E6DDD0"
LAND_COLOR = "#F6F0E6"
BORDER_COLOR = "#C9BBA6"
EXPLORED_COLOR = "#B5A17F"

DENSITY_COLORS = [
    "#F3E6CA",
    "#E3C895",
    "#C9A678",
    "#A98160",
    "#855C45",
    "#603E33",
]



def get_map_height() -> int:
    config = load_config()["map"]

    user_agent = st.context.headers.get("user-agent", "").lower()

    is_mobile = any(
        device in user_agent
        for device in ("android", "iphone", "ipod", "mobile")
    )

    return config["mobile_height"] if is_mobile else config["height"]


def apply_map_style(m: folium.Map) -> None:
    """Apply Litlas's vintage map and popup styling."""

    m.get_root().header.add_child(Element(Template("""
    <style>
        .leaflet-container {
            background-color: $ocean_color !important;
        }

        /* Popup body */
        .leaflet-popup-content-wrapper {
            background: #FAF7F1 !important;
            color: #58412F !important;
            border: 1px solid #C9BBA6;
            border-radius: 10px !important;
            box-shadow: 0 3px 12px rgba(85, 63, 42, 0.12);
        }

        /* Popup content */
        .leaflet-popup-content {
            color: #58412F;
        }

        /* Subtle popup title styling */
        .leaflet-popup-content h3,
        .leaflet-popup-content h4 {
            color: #58412F !important;
        }

        @media (max-width: 640px) {
            .leaflet-popup-content:has(.litlas-country-popup) {
                margin-right: 10px;
            }
        }
        /* Remove popup and tooltip pointers */
        .leaflet-popup-tip-container,
        .leaflet-popup-tip,
        .leaflet-tooltip::before,
        .leaflet-tooltip::after {
            display: none !important;
        }

        @media screen and (max-width: 640px) {
            .leaflet-control-scale-line {
                font-size: 10px !important;
                line-height: 1.1 !important;
                padding: 2px 4px !important;
            }
        }

        /* Remove Leaflet's rectangular focus outline */
        .leaflet-interactive:focus {
            outline: none !important;
        }

        /* Compact country tooltips on mobile */
        @media screen and (max-width: 640px) {
            .leaflet-tooltip {
                font-size: 10px !important;
                font-family: Georgia, serif !important;
                padding: 3px 5px !important;
                line-height: 1.2 !important;
            }
        }
        /* Vintage country tooltip styling */
        .leaflet-tooltip {
            background: #FAF7F1 !important;
            color: #58412F !important;
            border: 1px solid #D4C1A7 !important;
            border-radius: 4px !important;
        }
        
    /* Geographical attribution inside the map */
    .litlas-map-attribution {
        position: absolute;
        bottom: 2px;
        left: 2px;
        transform: none;
        width: max-content;
        max-width: 90%;
        z-index: 1000;
        font-family: Georgia, serif;
        font-size: 14px;
        font-style: italic;
        color: #795740;
        text-align: left;
        line-height: 1.4;
        pointer-events: none;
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

    .litlas-map-attribution {
        font-size: 11px;
        bottom: 2px;
        left: 8px;
        transform: none;
        width: calc(100% - 145px);
        text-align: left;
        line-height: 1.3;
    }
}

    </style>
    """).substitute(ocean_color=OCEAN_COLOR)))

    m.get_root().html.add_child(Element("""
        <div class="litlas-map-attribution">
            <span class="litlas-desktop-text">
                Geographical attribution is based on authors’ countries of birth
            </span>
            <span class="litlas-mobile-text">
               By authors’ birthplaces
            </span>
        </div>
    """))

class ResponsiveInitialView(MacroElement):
    def __init__(self):
        super().__init__()
        self._name = "ResponsiveInitialView"
        self._template = JinjaTemplate("""
        {% macro script(this, kwargs) %}
            var litlasMap = {{ this._parent.get_name() }};

            if (litlasMap.getContainer().clientWidth <= 640) {
                litlasMap.setView([40, 0], 1, {animate: false});

                // Let one-finger swipes scroll the Streamlit page.
                litlasMap.dragging.disable();

                // Preserve two-finger pinch zoom.
                litlasMap.touchZoom.enable();

                // Prevent wheel-based map zoom on mobile.
                litlasMap.scrollWheelZoom.disable();

            } else {
                litlasMap.fitBounds(
                    [[-55, -170], [75, 180]],
                    {
                        paddingTopLeft: [0, 50],
                        paddingBottomRight: [0, 0],
                        animate: false
                    }
                );
            }
        {% endmacro %}
        """)

def create_litlas_map(mobile_focus=False) -> folium.Map:
    """Create a Litlas map with shared settings and styling."""

    m = folium.Map(
        location=[15, 0],
        zoom_start=2,
        tiles=None,
        control_scale=False,
        prefer_canvas=False,
        world_copy_jump=True,
        zoom_control=True,
    )

    apply_map_style(m)

    if mobile_focus:
        m.add_child(ResponsiveInitialView())
    else:
        m.fit_bounds([[-55, -170], [75, 180]])

    return m

def create_litlas_map_obsolete(
    fit_world=True,
    initial_zoom=2,
) -> folium.Map:
    """Create a Litlas map with shared settings and styling."""

    m = folium.Map(
        location=[15, 10],
        zoom_start=initial_zoom,
        tiles=None,
        control_scale=True,
        prefer_canvas=False,
        world_copy_jump=True,
        zoom_control=True,
    )

    apply_map_style(m)
    if fit_world:
        m.fit_bounds([[-55, -170], [75, 180]])    


    return m