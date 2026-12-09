
"""Reading statistics for Litlas."""

from html import escape
import math
from textwrap import dedent

import plotly.graph_objects as go
import pandas as pd
import streamlit as st
from pathlib import Path
from litlas.app.ui import apply_page_style, is_mobile_browser, render_page_header

from litlas.app.popups import format_rating
from litlas.processing.paths import default_constellation_csv
from litlas.app.visualizations.book_spines import (
    build_rating_spines_figure,
    build_year_spines_figure,
)
from litlas.processing.countries import country_name, explored_country_codes
from litlas.app.visualizations.constellation import (
    load_constellation_books,
    build_constellation_figure,
)
from litlas.app.visualizations.unforgotten import render_unforgotten
from litlas.app.visualizations.rating_popup import render_rating_popup
from litlas.app.nobel import match_nobel_authors, load_literature_laureates
from litlas.app.visualizations.book_of_honour import render_book_of_honour
from litlas.app.visualizations.wanderlust import build_wanderlust_figure

from litlas.db_backend import get_repository, backend_name, is_postgres


## Repository and data access functions
repository = get_repository()
get_favourite_authors = repository.get_favourite_authors
get_country_reading_density = repository.get_country_reading_density
get_reading_summary = repository.get_reading_summary
get_rating_distribution = repository.get_rating_distribution
get_books_read_by_year = repository.get_books_read_by_year
get_top_authors = repository.get_top_authors
get_page_statistics = repository.get_page_statistics
get_books_for_reading_year = repository.get_books_for_reading_year
get_books_for_rating = repository.get_books_for_rating
get_yearly_highlights = repository.get_yearly_highlights
get_constellation_book_details = repository.get_constellation_book_details
get_literary_wanderlust = repository.get_literary_wanderlust


# Cached statistics avoid repeated PostgreSQL queries on page reload.
@st.cache_data(ttl=3600, show_spinner=False)
def load_statistics_data(backend):
    repo = get_repository()

    return {
        "summary": repo.get_reading_summary(),
        "density": repo.get_country_reading_density(),
        "ratings": repo.get_rating_distribution(),
        "history": repo.get_books_read_by_year(),
        "page_stats": repo.get_page_statistics(),
        "highlights": repo.get_yearly_highlights(),
        "favourite_authors": repo.get_favourite_authors(),
        "all_authors": repo.get_top_authors(limit=10000),
        "wanderlust": repo.get_literary_wanderlust(),
    }

@st.cache_data(ttl=3600, show_spinner=False)
def load_constellation_details(backend):
    return get_repository().get_constellation_book_details()

@st.cache_data(ttl=3600, show_spinner=False)
def load_popup_books(read_books):
    books_by_rating = {}
    books_by_year = {}

    for _, book in read_books.iterrows():
        title = str(book["Display Title"])
        author = str(book["Author"])

        rating = (
            float(book["My Rating"])
            if pd.notna(book["My Rating"])
            else 0
        )

        entry = {
            "title": title,
            "author": author,
            "stars_html": format_rating(rating),
            "book_id": str(book["Book Id"]),
        }

        # Rating popup — zero means unrated in Litlas
        if rating > 0:
            key = f"{rating:g}"
        else:
            key = "unrated"

        books_by_rating.setdefault(key, []).append(entry)

        # Reading-year popup
        date_read = book["Date Read"]

        if pd.notna(date_read) and str(date_read).strip():
            year = str(date_read)[:4]
            books_by_year.setdefault(year, []).append(
                (str(date_read).replace("/", "-"), title.lower(), entry)
            )

    # Preserve the reading-year SQL ordering.
    for year, entries in books_by_year.items():
        entries.sort(key=lambda item: item[1])
        entries.sort(key=lambda item: item[0], reverse=True)
        books_by_year[year] = [entry for _, _, entry in entries]

    return books_by_rating, books_by_year

# ---------------------------------------------------------
# Page setup
# ---------------------------------------------------------

st.set_page_config(
    page_title="Reading Statistics · Litlas",
    page_icon="📖",
    layout="wide",
    initial_sidebar_state="collapsed",
)

apply_page_style()
is_mobile = is_mobile_browser()

st.html("""
<style>
.litlas-mini-card {
    background: #F5EFE4;
    border: 1px solid #D4C1A7;
    border-radius: 8px;
    padding: 14px 18px 12px 18px;
    min-height: 128px;
}

.litlas-mini-card .label {
    font-family: Georgia, serif;
    font-size: 0.95rem;
    color: #9A8066;
    margin-bottom: 8px;
}

.litlas-mini-card .value {
    font-family: Georgia, serif;
    font-size: 1.15rem;
    font-weight: 700;
    color: #6E4B3A;
    margin-bottom: 6px;
    line-height: 1.2;
}

.litlas-mini-card .subline {
    font-family: Georgia, serif;
    font-size: 1.05rem;
    font-style: italic;
    color: #58412F;
    line-height: 1.35;
    margin-bottom: 2px;
}

.litlas-mini-card .meta {
    font-family: Georgia, serif;
    font-size: 0.95rem;
    color: #81776E;
    line-height: 1.3;
}

.litlas-mini-card .soft-note {
    font-family: Georgia, serif;
    font-size: 0.92rem;
    color: #81776E;
    line-height: 1.35;
    margin-top: 4px;
}

/* Reading Statistics — summary metrics */

[data-testid="stMetricLabel"] {
    font-family: Georgia, serif !important;
    color: #96785D !important;
}

[data-testid="stMetricValue"] {
    font-family: Georgia, serif !important;
    color: #6E4B3A !important;
    font-weight: 700 !important;
    font-size: 2rem !important;
}

/* Reading Statistics — section headings */
[data-testid="stHeading"] h3 {
    font-family: "Cormorant Garamond", Georgia, serif !important;
    font-style: italic !important;
    font-size: 2rem !important;
    font-weight: 600 !important;
    color: #58412F !important;
}

@media screen and (max-width: 640px) {
    [data-testid="stHeading"] h3 {
        font-size: 1.2rem !important;
    }
}

/* Literary year dialog — parchment styling */
div[data-testid="stDialog"] [role="dialog"],
div[role="dialog"]:has(.st-key-litlas_year_books) {
    background: #FAF7F1 !important;
    color: #58412F !important;
}

/* Dialog title */
[role="dialog"]:has(.st-key-litlas_postcard_year) h2 p {
    font-family: "Cormorant Garamond", Georgia, serif !important;
    font-style: italic !important;
    font-weight: 600 !important;
    color: #58412F !important;
}
[role="dialog"] .st-key-litlas_postcard_controls {
    margin-top: -20px !important;
}
[role="dialog"] .st-key-litlas_postcard_controls :is(
    [data-baseweb="select"] > div,
    button[data-testid="stPopoverButton"],
    .stPopover > button
) {
    background-color: #F5EFE4 !important;
    border-color: #D4C1A7 !important;
    color: #58412F !important;
}

/* Open personalization panel */
[data-testid="stPopoverBody"]:has([class*="st-key-litlas_postcard_note_"]) {
    background-color: #FAF7F1 !important;
    border: 1px solid #D4C1A7 !important;
}

/* Year selector and fields inside the personalization panel */
:is(
    .st-key-litlas_postcard_year,
    [data-testid="stPopoverBody"]:has([class*="st-key-litlas_postcard_note_"])
) :is(
    [data-baseweb="select"],
    [data-baseweb="select"] > div,
    [data-baseweb="input"],
    [data-baseweb="base-input"]
) {
    background-color: #F5EFE4 !important;
    color: #58412F !important;
}

/* The open book-options list */
[data-testid="stMultiSelectDropdown"]:has(
    [role="listbox"][aria-label="Books you’d carry forward"]
) {
    background-color: #FAF7F1 !important;
    border: 1px solid #D4C1A7 !important;
}

/* The visible year and book selector fields */
.st-key-litlas_postcard_year [role="group"]:has([role="combobox"]),
.st-key-litlas_postcard_year button[role="combobox"],
[data-testid="stPopoverBody"]:has([class*="st-key-litlas_postcard_note_"])
    [data-testid="stMultiSelect"] [role="group"]:has([role="combobox"]) {
    background-color: #F5EFE4 !important;
    color: #58412F !important;
}
/* Open list of reading years */
[data-testid="stSelectboxVirtualDropdown"]:has(
    [role="listbox"][aria-label="Reading year"]
) {
    background-color: #FAF7F1 !important;
    border: 1px solid #D4C1A7 !important;
}

/* “A line to remember” field */
[class*="st-key-litlas_postcard_note_"] [data-testid="stTextInputRootElement"],
[class*="st-key-litlas_postcard_note_"] [data-testid="stTextInputField"] {
    background-color: #F5EFE4 !important;
    color: #58412F !important;
}

/* Postcard download button */
[role="dialog"]:has(.st-key-litlas_postcard_controls)
[data-testid="stDownloadButton"] button {
    background: #F5EFE4 !important;
    border: 1px solid #D4C1A7 !important;
    color: #58412F !important;
    border-radius: 8px !important;
    height: 42px !important;
    width: 100% !important;
    font-family: Georgia, serif !important;
}

/* Compact postcard personalization popover */
[data-testid="stPopoverBody"]:has([class*="st-key-litlas_postcard_note_"]) {
    width: 380px !important;
    max-width: calc(100vw - 32px) !important;
    min-width: 0 !important;
}

/* Keep controls inside the popover */
[data-testid="stPopoverBody"]:has([class*="st-key-litlas_postcard_note_"])
[data-testid="stMultiSelect"],
[data-testid="stPopoverBody"]:has([class*="st-key-litlas_postcard_note_"])
[data-testid="stTextInput"] {
    width: 100% !important;
    min-width: 0 !important;
}

/* Selected book tags — Litlas palette */
[data-testid="stPopoverBody"]
[data-testid="stMultiSelect"] [data-baseweb="tag"] {
    background-color: #E8D9C3 !important;
    color: #58412F !important;
    border: 1px solid #CDB699 !important;
    border-radius: 5px !important;
}

/* Text and remove icon inside selected tags */
[data-testid="stPopoverBody"]
[data-testid="stMultiSelect"] [data-baseweb="tag"] * {
    color: #58412F !important;
}

/* Remove the red focus outline */
[data-testid="stPopoverBody"]
[data-testid="stMultiSelect"] [data-baseweb="select"] > div:focus-within {
    border-color: #CDB699 !important;
    box-shadow: none !important;
    outline: none !important;
}

div[role="dialog"]:has(.st-key-litlas_year_books, .st-key-litlas_rating_books)
[data-testid="stDialogHeader"] {
    padding-bottom: 0 !important;
}

div[role="dialog"]:has(.st-key-litlas_year_books, .st-key-litlas_rating_books)
[data-testid="stDialogHeader"] p,
div[role="dialog"]:has(.st-key-litlas_year_books, .st-key-litlas_rating_books)
[data-testid="stDialogHeader"] h2 {
    font-family: Georgia, serif !important;
    color: #58412F !important;
    font-size: 1.2rem !important;
}

/* Compact scrollable book list */
.st-key-litlas_year_books,
.st-key-litlas_rating_books {
    background: #F5EFE4 !important;
    border: 1px solid #D4C1A7 !important;
    border-radius: 7px !important;
    padding: 5px 12px !important;
}

/* Nobel statistic — self-contained, no Streamlit popover or modal */
.litlas-nobel-stat {
    position: relative;
    font-family: Georgia, serif;
    color: #58412F;
}

.litlas-nobel-stat summary {
    display: inline-flex;
    align-items: center;
    gap: 5px;
    list-style: none;
    cursor: pointer;
    color: #96785D;
    font-family: "Source Sans", sans-serif;
    font-size: 0.875rem;
    font-weight: 400;
    line-height: 1.5;
}

.litlas-nobel-stat summary::-webkit-details-marker {
    display: none;
}

.litlas-nobel-stat summary:focus-visible {
    outline: 2px solid #A47B43;
    outline-offset: 3px;
    border-radius: 3px;
}

.litlas-nobel-value {
    font-family: Georgia, serif;
    font-size: 2rem;
    font-weight: 700;
    line-height: 1.2;
    color: #6E4B3A;
    margin-top: 0;
}

/* Anchored literary list — same visual language as Reading Year. */
.litlas-nobel-panel {
    position: absolute;
    top: 28px;
    right: 0;
    z-index: 1000;
    box-sizing: border-box;
    width: 280px;
    max-width: min(280px, calc(100vw - 24px));
    padding: 22px 24px 24px;
    background: #FAF7F1;
    border: 1px solid #E8DED0;
    border-radius: 15px;
    box-shadow: 0 8px 20px rgba(60, 40, 28, 0.14);
}

.litlas-nobel-title {
    font-family: Georgia, serif;
    font-size: 20px;
    font-weight: 600;
    line-height: 1.3;
    color: #58412F;
    margin: 0 0 14px;
}

/* Match the existing Reading Year panel's parchment and row styling. */
.litlas-nobel-list {
    height: 250px;
    overflow-y: auto;
    scrollbar-gutter: stable;
    background: #F5EFE4;
    border: 1px solid #D4C1A7;
    border-radius: 7px;
    padding: 5px 12px;
}

.litlas-nobel-author {
    padding: 5px 2px;
    border-bottom: 1px solid #E2D5C3;
    font-family: Georgia, serif;
    font-size: 13px;
    line-height: 1.3;
    color: #58412F;
}

.litlas-nobel-author:last-child {
    border-bottom: none;
}

.litlas-nobel-empty {
    font-family: Georgia, serif;
    font-size: 13px;
    color: #81776E;
    padding: 8px 2px;
}
.litlas-nobel-caption {
    font-family: Georgia, serif;
    font-size: 13px;
    font-weight: 400;
    color: #96785D;
    margin: 0 0 12px;
}

/* =====================================================
   Page milestones — separate desktop and mobile layouts
   ===================================================== */

.st-key-litlas_desktop_milestones {
    display: block;
}

.st-key-litlas_mobile_milestones {
    display: none;
}

.st-key-litlas_year_postcard button,
.st-key-litlas_year_postcard_mobile button {
    justify-content: flex-start;
    min-height: 64px;
    padding: 4px 10px;
    background: #F5EFE4;
    border: 1px solid #D4C1A7;
    border-radius: 7px;
    color: #6E4B3A;
}

.st-key-litlas_year_postcard button:hover,
.st-key-litlas_year_postcard_mobile button:hover {
    background: #EFE4D4;
    border-color: #A4815D;
    color: #6E4B3A;
}

.st-key-litlas_year_postcard button:focus-visible,
.st-key-litlas_year_postcard_mobile button:focus-visible {
    outline: 2px solid #96785D;
    outline-offset: 2px;
}

/* Desktop Reading Years card */
.st-key-litlas_year_postcard button p {
    display: flex !important;
    flex-wrap: wrap;
    align-items: baseline;
    justify-content: space-between;
    width: 100%;
    margin: 0;
    font: 13px/1.4 Georgia, serif;
    text-align: left;
    color: #96785D;
}

.st-key-litlas_year_postcard button strong {
    margin-left: auto;
    font-size: 21px;
    font-weight: 700;
    color: #6E4B3A;
}

.st-key-litlas_year_postcard button em {
    flex: 0 0 100%;
    margin-top: 5px;
    font-size: 13px;
    font-style: italic;
    color: #58412F;
}

.st-key-litlas_year_postcard_mobile button em {
    flex: 0 0 100%;
    margin-top: 5px;
    font-size: 13px;
    font-style: italic;
    text-align: left;
    color: #58412F;
}

@media screen and (max-width: 640px) {

    /* Mobile postcard button — unchanged */
    .st-key-litlas_year_postcard_mobile button p {
        display: flex;
        flex-wrap: wrap;
        align-items: baseline;
        justify-content: space-between;
        width: 100%;
        margin: 0;
        font: 15px/1.4 Georgia, serif;
        text-align: left;
        color: #96785D;
    }

    .st-key-litlas_year_postcard_mobile button strong {
        margin-left: auto;
        font-weight: 700;
        font-size: 17px;
        color: #6E4B3A;
        }

    [data-testid="stLayoutWrapper"]:has(> .st-key-litlas_desktop_milestones),
    .st-key-litlas_desktop_milestones {
        display: none !important;
    }

    .st-key-litlas_mobile_milestones {
        display: block !important;
        margin-top: 0 !important;
    }

    .st-key-litlas_year_postcard_mobile button {
        min-height: 44px;
    }

    .litlas-mobile-milestones {
        display: grid;
        grid-template-columns: repeat(3, minmax(0, 1fr));
        gap: 5px;
        width: 100%;
    }

    .litlas-mobile-card {
        min-width: 0;
        background: #F5EFE4;
        border: 1px solid #D4C1A7;
        border-radius: 7px;
        padding: 9px 5px;
        text-align: center;
        font-family: Georgia, serif;
        color: #58412F;
    }

.litlas-mobile-label {
    color: #96785D;
    font-size: 11px;
    line-height: 1.2;
    min-height: 0;
    margin-bottom: 2px;
}

.litlas-mobile-number {
    color: #6E4B3A;
    font-size: 17px;
    font-weight: 700;
    line-height: 1.1;
    white-space: nowrap;
}

.litlas-mobile-unit {
    color: #96785D;
    font-size: 10px;
    line-height: 1.1;
    margin-top: 1px;
}

.litlas-mobile-detail {
    color: #58412F;
    font-size: 10px;
    line-height: 1.25;
    margin-top: 5px;

    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    overflow: hidden;
    overflow-wrap: anywhere;
}
}

/* Reading Statistics — mobile summary grid */
@media screen and (max-width: 640px) {

    /* Align custom statistic labels with Books, Authors and Countries */
    .litlas-nobel-stat summary::after,
    .litlas-marathon-stat summary::after {
        transform: translateY(-2px);
    }

    [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat) {
        display: grid !important;
        grid-template-columns: repeat(4, minmax(0, 1fr)) !important;
        column-gap: 6px !important;
        margin-top: -15px !important;
        row-gap: 10px !important;
    }

    [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
    > [data-testid="stColumn"] {
        width: 100% !important;
        min-width: 0 !important;
        flex: none !important;
    }
/* Align all four statistics */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
> [data-testid="stColumn"] {
    display: flex !important;
    flex-direction: column !important;
    justify-content: flex-start !important;
}

/* Standard metric labels */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stMetricLabel"] {
    min-height: 28px !important;
    margin-bottom: 4px !important;
}

/* Align Nobel with the other metric headings */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
.litlas-nobel-stat {
    margin: 0 !important;
    padding: 0 !important;
}

[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
.litlas-nobel-stat summary {
    display: flex !important;
    align-items: flex-start !important;
    justify-content: flex-start !important;
    height: 18px !important;
    min-height: 18px !important;
    padding: 0 !important;
    margin: 0 0 2px !important;
    line-height: 18px !important;
}

/* Four summary numbers — identical typography */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stMetricValue"],
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stMetricValue"] > div,
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stMetricValue"] p,
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
.litlas-nobel-value {
    font-family: Georgia, serif !important;
    font-size: 20px !important;
    font-weight: 700 !important;
    line-height: 1.2 !important;
    color: #6E4B3A !important;
}

/* Nobel label — match the standard metrics */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
.litlas-nobel-stat summary {
    min-height: 28px !important;
    margin-bottom: 4px !important;
    font-size: 0.875rem !important;
    line-height: 1.5 !important;
}

/* Nobel number — match the other three */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
.litlas-nobel-value {
    font-size: 1.8rem !important;
    line-height: 1.2 !important;
    margin-top: 0 !important;
}

/* Compact each standard metric */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stMetric"] {
    display: flex !important;
    flex-direction: column !important;
    gap: 2px !important;
}

/* Remove extra space inside metric labels */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stMetricLabel"] {
    min-height: 0 !important;
    margin: 0 !important;
}

/* Remove extra space around metric values */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stMetricValue"] {
    margin: 0 !important;
    padding: 0 !important;
    line-height: 1.2 !important;
}

/* Compact the Nobel label and value */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
.litlas-nobel-stat summary {
    min-height: 0 !important;
    margin: 0 0 2px !important;
    line-height: 1.2 !important;
}

[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
.litlas-nobel-value {
    margin: 0 !important;
    line-height: 1.2 !important;
}
/* All four metric labels use the same typography */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stMetricLabel"] p,

[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
.litlas-nobel-stat summary span {
    font-family: "Source Sans", sans-serif !important;
    font-size: 14px !important;
    font-weight: 400 !important;
    line-height: 1.5 !important;
    color: #96785D !important;
}

/* Keep the heading and chart together in the Geography column. */
[data-testid="stVerticalBlock"]:has(> [data-testid="stElementContainer"].st-key-litlas_country_density) {
    gap: 14px !important;
}

[data-testid="stColumn"]:has(.st-key-litlas_country_density) [data-testid="stHeading"] h3 {
    line-height: 1.2 !important;
    padding-bottom: 8px !important;
}

/* Hide country chart axis title on mobile */
.st-key-litlas_country_density .ytitle {
    display: none !important;
}

/* Country and Ratings — compact mobile stacking */
[data-testid="stHorizontalBlock"]:has(.st-key-litlas_country_density) {
    gap: 0 !important;
}

/* Mobile — spacing between Latest Reads and Ratings */
[data-testid="stColumn"]:has(.st-key-litlas_ratings) {
    margin-top: 20px !important;
}

/* Reading history — compact mobile spacing */
[data-testid="stVerticalBlock"]:has(
    .st-key-litlas_reading_history
) {
    row-gap: 0 !important;
}

/* Hide the desktop-only constellation on mobile */
.st-key-litlas_constellation_section {
    display: none !important;
}

/* Four compact statistics in one row */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat) {
    align-items: start !important;
    column-gap: 4px !important;
    row-gap: 0 !important;
}

/* Keep all four values compact */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stMetricValue"] p,
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
.litlas-nobel-value {
    font-size: 22px !important;
    line-height: 1.2 !important;
}

/* Replace long labels visually on mobile */
[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stMetricLabel"] p {
    font-size: 0 !important;
    line-height: 18px !important;
}

[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stColumn"]:nth-child(1)
[data-testid="stMetricLabel"] p::after {
    content: "Books";
}

[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stColumn"]:nth-child(2)
[data-testid="stMetricLabel"] p::after {
    content: "Countries";
}

[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stColumn"]:nth-child(3)
[data-testid="stMetricLabel"] p::after {
    content: "Authors";
}

[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
[data-testid="stMetricLabel"] p::after {
    font-family: Georgia, serif;
    font-size: 11px;
    color: #96785D;
}

@media screen and (max-width: 640px) {
    .litlas-nobel-stat summary span,
    .litlas-marathon-stat summary span {
        display: inline !important;
        font-family: Georgia, serif !important;
        font-size: 11px !important;
        color: #96785D !important;
        white-space: nowrap;
    }

    .litlas-nobel-stat summary::after,
    .litlas-marathon-stat summary::after {
        content: "▾" !important;
        font-size: 9px !important;
        color: #96785D !important;
        flex-shrink: 0;
    }

    .litlas-nobel-stat summary,
    .litlas-marathon-stat summary {
        gap: 2px !important;
    }
}

[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
.litlas-nobel-stat summary {
    min-height: 0 !important;
    height: 18px;
    margin-bottom: 2px !important;
}
/* Book title and author on separate lines */
.litlas-mobile-detail {
    margin-top: 5px;
    font-size: 10px;
    line-height: 1.25;
    white-space: normal;
    overflow: hidden;
    text-overflow: clip;
    display: block;
}

.litlas-mobile-book-title {
    color: #58412F;
    overflow-wrap: anywhere;
}

.litlas-mobile-book-author {
    color: #81776E;
    margin-top: 3px;
    overflow-wrap: anywhere;
}


}


/* Literary Marathons — fifth summary statistic */

.litlas-marathon-stat {
    position: relative;
    font-family: Georgia, serif;
    color: #58412F;
}

.litlas-marathon-stat summary {
    display: inline-flex;
    align-items: center;
    list-style: none;
    cursor: pointer;
    font-family: "Source Sans", sans-serif;
    font-size: 0.875rem;
    color: #96785D;
    line-height: 1.5;
}

.litlas-marathon-stat summary::-webkit-details-marker {
    display: none;
}

.litlas-marathon-stat summary:focus-visible {
    outline: 2px solid #A47B43;
    outline-offset: 3px;
}

.litlas-marathon-stat .litlas-nobel-panel {
    right: 0;
}

/* Mobile: five metrics instead of four */

@media screen and (max-width: 640px) {

    [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat) {
        grid-template-columns:
            repeat(5, minmax(0, 1fr)) !important;
    }

    .litlas-marathon-stat summary {
        min-height: 0 !important;
        height: 18px;
        margin: 0 0 2px !important;
        line-height: 1.2 !important;
        display: flex !important;
        align-items: flex-start !important;
    }

    [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
    [data-testid="stMetricLabel"],
    [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
    :is(.litlas-nobel-stat, .litlas-marathon-stat) summary {
        display: flex !important;
        align-items: center !important;
        height: 18px !important;
        min-height: 18px !important;
        line-height: 18px !important;
        margin: 0 !important;
        padding: 0 !important;
    }

    [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
    [data-testid="stMetricLabel"] p,
    [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
    :is(.litlas-nobel-stat, .litlas-marathon-stat) summary::after {
        line-height: 18px !important;
        margin: 0 !important;
    }

    [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
    :is(.litlas-nobel-stat, .litlas-marathon-stat) .litlas-nobel-value {
        margin: 2px 0 0 !important;
        font-size: 22px !important;
        line-height: 1.2 !important;
    }
}

/* Mobile postcard controls — three columns */
@media screen and (max-width: 640px) {
    .st-key-litlas_postcard_controls [data-testid="stHorizontalBlock"] {
        display: grid !important;
        grid-template-columns: 0.85fr 1.2fr 1fr !important;
        gap: 6px !important;
    }

    .st-key-litlas_postcard_controls [data-testid="stColumn"] {
        width: 100% !important;
        min-width: 0 !important;
        flex: none !important;
    }

    .st-key-litlas_postcard_controls button {
        font-size: 12px !important;
        padding-left: 4px !important;
        padding-right: 4px !important;
        white-space: nowrap;
    }

    }

    
@media screen and (max-width: 640px) {
    .st-key-litlas_year_postcard_mobile button p {
        font: 11px/1.2 Georgia, serif !important;
        color: #96785D !important;
        text-align: center !important;
    }

    .st-key-litlas_year_postcard_mobile button strong {
        font-size: 17px !important;
        color: #6E4B3A !important;
    }

    .st-key-litlas_year_postcard_mobile button em {
        font-size: 10px !important;
        color: #58412F !important;
    }
}

/* Mobile: consistent Laureates and Marathons labels */
@media screen and (max-width: 640px) {

    .litlas-nobel-stat summary,
    .litlas-marathon-stat summary {
        display: flex !important;
        align-items: center !important;
        gap: 2px !important;
        min-width: 0 !important;
        white-space: nowrap !important;
    }

[data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
.litlas-nobel-stat summary span,
.litlas-marathon-stat summary span {
        display: inline !important;
        font-family: Georgia, serif !important;
        font-size: 10px !important;
        font-weight: 400 !important;
        line-height: 18px !important;
        color: #96785D !important;
        white-space: nowrap !important;
    }

    .litlas-nobel-stat summary::after,
    .litlas-marathon-stat summary::after {
        content: "▾" !important;
        display: inline-block !important;
        font-size: 8px !important;
        line-height: 18px !important;
        color: #96785D !important;
        transform: none !important;
        flex-shrink: 0 !important;
    }
}



/* Litlas — Show unrated checkbox */

/* Unchecked: warm parchment */
.st-key-litlas_show_unrated
[data-testid="stCheckbox"] label > div:first-of-type {
    background-color: #F5EFE4 !important;
    border: 1px solid #B29A7C !important;
    box-shadow: none !important;
}

/* Checked: antique gold */
.st-key-litlas_show_unrated
[data-testid="stCheckbox"] label:has(input:checked) > div:first-of-type {
    background-color: #A47B43 !important;
    border-color: #A47B43 !important;
}

/* =====================================================
   Reading Statistics — second-row subtitles
   ===================================================== */

@media screen and (max-width: 640px) {
    .litlas-second-row-title {
        font-size: 1.2rem !important;
        font-weight: 600;
    }

    .litlas-second-row-subtitle {
        font-size: 12px !important;
        line-height: 1.3;
        margin-top: 2px;
    }

    .litlas-second-row-header {
        margin-bottom: 3px;
    }

    .litlas-highlight-row:first-child {
        padding-top: 2px;
    }
}

/* Second-row headings: local styling only */
.litlas-second-row-title {
    font-family: "Cormorant Garamond", Georgia, serif;
    font-size: 32px;
    font-weight: 700;
    font-style: italic;
    line-height: 1.2;
    color: #58412F;
    margin: 0;
}

.litlas-second-row-subtitle {
    font-family: "Source Sans 3", sans-serif;
    font-size: 1.05rem;
    font-style: italic;
    font-weight: 400;
    line-height: 1.3;
    color: #7A6858;
    margin: 4px 0 0;
}

.litlas-second-row-header {
    margin: 0 0 8px;
}
/* =====================================================
   Highlights — compact scrollable reading-year list
   ===================================================== */

.litlas-highlights-list {
    max-height: 400px;
    overflow-y: auto;
    overflow-x: hidden;
    scrollbar-width: thin;
    scrollbar-color: #CDB699 transparent;
    padding-right: 5px;
}

.litlas-highlight-row {
    display: grid;
    grid-template-columns: 37px minmax(0, 1fr);
    column-gap: 7px;
    row-gap: 3px;
    padding: 7px 0;
    border-bottom: 1px solid #E2D5C3;
    font-family: Georgia, serif;
    font-size: 13px;
    line-height: 1.35;
    color: #58412F;
}


.litlas-highlight-year {
    color: #96785D;
    white-space: nowrap;
}

.litlas-highlight-title {
    min-width: 0;
    overflow-wrap: anywhere;
}

.litlas-highlight-author {
    color: #81776E;
    font-size: 12px;
    margin-top: 2px;
    overflow-wrap: anywhere;
}

.litlas-highlight-stars {
    grid-column: 2;
    color: #A47B43;
    font-size: 13px;
    white-space: nowrap;
}

/* Highlights — compact mobile layout */
@media screen and (max-width: 640px) {

    .litlas-highlight-row {
        grid-template-columns: 32px minmax(0, 1fr) auto;
        column-gap: 6px;
        row-gap: 0;
        padding: 6px 0;
        align-items: start;
        font-size: 12px;
    }

    .litlas-highlight-year {
        font-size: 11px;
    }

    .litlas-highlight-title {
        min-width: 0;
    }

    .litlas-highlight-author {
        font-size: 11px;
        margin-top: 2px;
    }

    .litlas-highlight-stars {
        grid-column: 3;
        grid-row: 1;
        justify-self: end;
        font-size: 11px;
        white-space: nowrap;
    }
}
</style>
""")

render_page_header(
    "Reading Statistics",
    "A life in books and numbers" if is_mobile else "A life in books, told through numbers and patterns",
    illustration="reading_statistics",
    illustration_size=230,
    illustration_top=-42,

    illustration_left=0,
    heading_gap=5,
    title_height=90,
    ornament_width=260,

    # Mobile illustration on the left
    mobile_title_svg="statistics.svg",
    mobile_illustration_size=100,
    mobile_illustration_top=0,  # Move the illustration up 4 px

    # Mobile layout of the text group
    mobile_heading_gap=0,         # Gap between the illustration and text columns
    mobile_heading_offset_x=-45, # Move the entire text group left 45 px

    # Individual elements, from top to bottom
    mobile_eyebrow_offset_x=18,
    mobile_eyebrow_offset_y=-14,   # Move the eyebrow up 9 px
    mobile_title_width=190,        # Large decorative page title (Literary Atlas here)
    mobile_title_offset_x=38,
    mobile_title_offset_y=-16,     # Move the large Litlas lettering up 12 px
    mobile_ornament_width=90,      # Thin decorative line
    mobile_ornament_offset_x=18,
    mobile_ornament_offset_y=-15,  # Move the line up
    mobile_subtitle_offset_x=16,   # Where stories meet the world
    mobile_subtitle_offset_y=-16,  # Move “Where stories meet the world” up
    mobile_header_bottom_gap=10,  # Pull the mobile navigation up toward the header
)

# Rating editing is restricted to the owner on PostgreSQL.
if is_postgres():
    owner_email = str(
        st.secrets.get("admin_email", "")
    ).strip().casefold()

    can_edit_ratings = (
        bool(owner_email)
        and bool(getattr(st.user, "is_logged_in", False))
        and st.user.get("email_verified") is True
        and str(st.user.get("email", "")).strip().casefold()
        == owner_email
    )
else:
    can_edit_ratings = True


## Load reading statistics
stats = load_statistics_data(backend_name())

# ---------------------------------------------------------
# Reading summary
# ---------------------------------------------------------

summary = stats["summary"]

# Automatically compare completed-book authors with Nobel laureates.

read_books = repository.load_read_books()
read_countries = explored_country_codes(read_books["ISO3"])

cached_ratings, cached_years = load_popup_books(read_books)

read_authors = read_books["Author"].dropna().unique()

nobel_authors = match_nobel_authors(read_authors)
nobel_data_available = bool(load_literature_laureates())

if not is_mobile:
    st.html("""
    <style>

    @media screen and (min-width: 641px) {

    .litlas-nobel-stat summary span::after,
    .litlas-marathon-stat summary span::after {
        content: " ▾";
        color: #A47B43;
        font-size: 18px;
    }

        [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
        > [data-testid="stColumn"]:nth-child(1) [data-testid="stMetricLabel"] p {
            --litlas-stat-icon: "book_2";
        }

        [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
        > [data-testid="stColumn"]:nth-child(2) [data-testid="stMetricLabel"] p {
            --litlas-stat-icon: "public";
        }

        [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
        > [data-testid="stColumn"]:nth-child(3) [data-testid="stMetricLabel"] p {
            --litlas-stat-icon: "person_edit";
        }

        .litlas-nobel-stat summary {
            --litlas-stat-icon: "workspace_premium";
        }

        .litlas-marathon-stat summary {
            --litlas-stat-icon: "hourglass_bottom";
        }

        :is(.litlas-nobel-stat, .litlas-marathon-stat) summary {
            gap: 0;
        }

        [data-testid="stHorizontalBlock"]:has(.litlas-nobel-stat)
        [data-testid="stMetricLabel"] p::before,
        :is(.litlas-nobel-stat, .litlas-marathon-stat) summary::before {
            content: var(--litlas-stat-icon, none) / "";
            display: inline-block;
            width: 1em;
            flex: 0 0 1em;
            margin-right: 5px;
            overflow: hidden;
            white-space: nowrap;
            vertical-align: -0.15em;
            font: normal 16px/1 "Material Symbols Rounded";
            font-feature-settings: "liga";
            color: #96785D;
        }
    }

/* Four reading milestones in one mobile row */
.st-key-litlas_mobile_milestones
[data-testid="stHorizontalBlock"] {
    flex-direction: row !important;
    flex-wrap: nowrap !important;
    gap: 5px !important;
    align-items: stretch !important;
}

.st-key-litlas_mobile_milestones
[data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
    flex: 1 1 0 !important;
    width: 0 !important;
    min-width: 0 !important;
}

/* Compact milestone cards */
.st-key-litlas_mobile_milestones .litlas-mobile-card {
    padding: 8px 3px;
    height: 100%;
}

.st-key-litlas_mobile_milestones .litlas-mobile-number {
    font-size: 15px;
}

/* Fourth card — postcard button */
.st-key-litlas_year_postcard_mobile button {
    width: 100% !important;
    min-height: 100px !important;
    height: 100% !important;
    padding: 7px 3px !important;
    justify-content: center !important;
    text-align: center !important;
}

.st-key-litlas_year_postcard_mobile button p {
    display: block !important;
    font: 11px/1.5 Georgia, serif !important;
    text-align: center !important;
    white-space: normal !important;
    margin: 0 !important;
}

/* Four milestone cards — one horizontal row on mobile */
.st-key-litlas_mobile_milestones
[data-testid="stHorizontalBlock"] {
    display: grid !important;
    grid-template-columns: repeat(4, minmax(0, 1fr)) !important;
    gap: 5px !important;
}

.st-key-litlas_mobile_milestones
[data-testid="stColumn"] {
    width: 100% !important;
    min-width: 0 !important;
    flex: none !important;
}

/* Consistent card height */
.st-key-litlas_mobile_milestones .litlas-mobile-card,
.st-key-litlas_year_postcard_mobile button {
    min-height: 112px !important;
    box-sizing: border-box;
}

/* Postcard typography */
.st-key-litlas_year_postcard_mobile button {
    padding: 6px 3px !important;
    justify-content: center !important;
}

.st-key-litlas_year_postcard_mobile button p {
    font: 11px/1.35 Georgia, serif !important;
    text-align: center !important;
    white-space: normal !important;
    overflow-wrap: anywhere;
}

.st-key-litlas_year_postcard_mobile button strong {
    font-size: 17px;
    color: #6E4B3A;
}
    </style>
    """)


st.html("""
<style>
@media screen and (max-width: 640px) {

    /* Keep all four milestones in one row */
    .st-key-litlas_mobile_milestones
    [data-testid="stHorizontalBlock"] {
        display: grid !important;
        grid-template-columns: repeat(4, minmax(0, 1fr)) !important;
        gap: 5px !important;
        align-items: stretch !important;
    }

    .st-key-litlas_mobile_milestones
    [data-testid="stHorizontalBlock"] > [data-testid="stColumn"] {
        width: 100% !important;
        min-width: 0 !important;
        flex: none !important;
    }

/* Four milestone cards — identical height */
.st-key-litlas_mobile_milestones .litlas-mobile-card,
.st-key-litlas_year_postcard_mobile button {
    height: 120px !important;
    min-height: 120px !important;
    box-sizing: border-box !important;
}

/* Prevent long book details from stretching the cards */
.st-key-litlas_mobile_milestones .litlas-mobile-card {
    overflow: hidden;
}

.st-key-litlas_mobile_milestones .litlas-mobile-book-title {
    display: -webkit-box;
    -webkit-box-orient: vertical;
    -webkit-line-clamp: 2;
    overflow: hidden;
}

/* Fourth card — centred horizontally, aligned at top */
.st-key-litlas_year_postcard_mobile button {
    width: 100% !important;
    height: 120px!important;
    padding: 9px 3px !important;
    justify-content: center !important;
    align-items: flex-start !important;
    text-align: center !important;
    overflow: hidden !important;
}

.st-key-litlas_year_postcard_mobile button > div {
    width: 100% !important;
    min-width: 0 !important;
    display: flex !important;
    justify-content: center !important;
    align-items: center !important;
}

    .st-key-litlas_year_postcard_mobile button p {
        display: block !important;
        width: 100% !important;
        margin: 0 !important;
        font: 11px/1.45 Georgia, serif !important;
        text-align: center !important;
        color: #96785D !important;
        white-space: normal !important;
        overflow-wrap: normal !important;
    }

    .st-key-litlas_year_postcard_mobile button strong {
        display: block !important;
        margin: 2px 0 !important;
        font-family: Georgia, serif !important;
        font-size: 17px !important;
        font-weight: 700 !important;
        line-height: 1.2 !important;
        white-space: nowrap !important;
        color: #6E4B3A !important;
    }

    .st-key-litlas_year_postcard_mobile button strong::after {
        content: "years";
        display: block;
        font-size: 10px;
        font-weight: 400;
        line-height: 1.1;
        color: #96785D;
        margin-top: 1px;
    }
    .st-key-litlas_year_postcard_mobile button em {
        display: block !important;
        margin: 8px 0 0 !important;
        font-size: 10px !important;
        font-style: italic !important;
        text-align: center !important;
        color: #58412F !important;
    }

.st-key-litlas_year_postcard_mobile button em:first-of-type {
    margin-top: 5px !important;
    font-style: italic !important;
    color: #58412F !important;
}

.st-key-litlas_year_postcard_mobile button em:last-of-type {
    margin-top: 2px !important;
    font-style: normal !important;
    color: #81776E !important;
}

}
</style>
""")

col1, col2, col3, col4, col5 = st.columns(5)

with col1:
    st.metric("Books devoured", summary["books"])

with col2:
    st.metric("Countries explored", len(read_countries))

with col3:
    st.metric("Authors discovered", summary["authors"])

with col4:
    if nobel_data_available:
        rows = "".join(
            f'<div class="litlas-nobel-author">'
            f'<span>{escape(author)}</span>'
            f'<span style="float:right;color:#A47B43;">{escape(str(year))}</span>'
            f'</div>'
            for author, year in sorted(
                nobel_authors,
                key=lambda item: int(item[1]),
                reverse=True,
            )
        )
        content = (
            f'<div class="litlas-nobel-list">{rows}</div>'
            if rows
            else '<div class="litlas-nobel-empty">No laureates identified yet.</div>'
        )
    else:
        content = (
            '<div class="litlas-nobel-empty">'
            'Laureate data is temporarily unavailable.'
            '</div>'
        )

    count = str(len(nobel_authors)) if nobel_data_available else "—"

    st.html(
        '<div class="litlas-nobel-stat">'
        '<details>'
        '<summary title="View Nobel laureates">'
        f'<span>{"Laureates" if is_mobile else "Nobel Laureates Read"}</span>'
        '</summary>'
        '<div class="litlas-nobel-panel">'
        '<div class="litlas-nobel-title">Nobel Laureates</div>'
        '<div class="litlas-nobel-caption">'
        'Distinguished voices discovered'
        '</div>'
        f'{content}'
        '</div>'
        '</details>'
        f'<div class="litlas-nobel-value">{count}</div>'
        '</div>'
    )


with col5:
    long_books = stats["page_stats"]["long_books"]

    rows = "".join(
        f'<div class="litlas-nobel-author">'
        f'<span><i>{escape(book["title"])}</i></span>'
        f'<span style="float:right;color:#A47B43;">'
        f'{book["pages"]:,}</span>'
        f'<div style="font-size:11px;color:#81776E;">'
        f'{escape(book["author"])}</div>'
        f'</div>'
        for book in long_books
    )

    content = (
        f'<div class="litlas-nobel-list">{rows}</div>'
        if rows
        else '<div class="litlas-nobel-empty">No literary marathons yet.</div>'
    )

    st.html(
        '<div class="litlas-marathon-stat">'
        '<details>'
        '<summary title="View long books">'
        f'<span>{"Marathons" if is_mobile else "Literary Marathons"}</span>'
        '</summary>'
        '<div class="litlas-nobel-panel">'
        '<div class="litlas-nobel-title">Literary Marathons</div>'
        '<div class="litlas-nobel-caption">'
        'Books exceeding 500 pages'
        '</div>'
        f'{content}'
        '</div>'
        '</details>'
        f'<div class="litlas-nobel-value">{len(long_books)}</div>'
        '</div>'
    )

# ---------------------------------------------------------
# Page milestones
# ---------------------------------------------------------

# Retrieve page statistics from the database.
page_stats = stats["page_stats"]

longest = page_stats["longest"]
shortest = page_stats["shortest"]
total_pages = page_stats["total_pages"]

def make_book_spine_asset(
    name: str,
    base_color: str,
    edge_color: str,
    gold_color: str = "#D8B36A",
) -> str:
    """
    Create a decorative vertical book-spine PNG and return its file path.
    The image has a transparent background and can be placed inside Plotly.
    """
    out_dir = Path(".litlas_assets")
    out_dir.mkdir(exist_ok=True)

    path = out_dir / f"{name}_spine.png"
    if path.exists():
        return str(path)

    width = 180
    height = 900

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    # Main body
    x0, y0, x1, y1 = 20, 20, width - 20, height - 20
    draw.rounded_rectangle(
        [x0, y0, x1, y1],
        radius=18,
        fill=base_color,
        outline=edge_color,
        width=6,
    )

    # Left darker edge
    draw.rounded_rectangle(
        [x0, y0, x0 + 18, y1],
        radius=16,
        fill=edge_color,
    )

    # Right subtle highlight edge
    draw.rounded_rectangle(
        [x1 - 8, y0, x1, y1],
        radius=16,
        fill=(255, 255, 255, 35),
    )

    # Top and bottom bands
    band_h = 44
    draw.rounded_rectangle(
        [x0 + 10, y0 + 24, x1 - 10, y0 + 24 + band_h],
        radius=8,
        fill=None,
        outline=gold_color,
        width=4,
    )
    draw.rounded_rectangle(
        [x0 + 10, y1 - 24 - band_h, x1 - 10, y1 - 24],
        radius=8,
        fill=None,
        outline=gold_color,
        width=4,
    )

    # Center vertical gold strip
    cx = width // 2
    draw.rounded_rectangle(
        [cx - 3, y0 + 160, cx + 3, y1 - 160],
        radius=3,
        fill=gold_color,
    )

    # Decorative central frame
    frame_top = height * 0.36
    frame_bottom = height * 0.64
    draw.rounded_rectangle(
        [x0 + 30, frame_top, x1 - 30, frame_bottom],
        radius=12,
        fill=None,
        outline=gold_color,
        width=4,
    )

    # Little ornaments
    for yy in [height * 0.28, height * 0.50, height * 0.72]:
        draw.ellipse(
            [cx - 7, yy - 7, cx + 7, yy + 7],
            fill=gold_color,
        )
        draw.line(
            [cx - 18, yy, cx + 18, yy],
            fill=gold_color,
            width=3,
        )

    # Faint leather texture
    texture = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    tex_draw = ImageDraw.Draw(texture)
    for y in range(y0 + 12, y1 - 12, 18):
        alpha = 12 if (y // 18) % 2 == 0 else 8
        tex_draw.line(
            [(x0 + 12, y), (x1 - 12, y)],
            fill=(255, 255, 255, alpha),
            width=1,
        )
    texture = texture.filter(ImageFilter.GaussianBlur(0.6))
    img = Image.alpha_composite(img, texture)

    img.save(path)
    return str(path)

def add_rating_book_spines(fig, ratings):
    """Draw decorative book spines for each rating category."""

    leather_colors = [
        "#64735E",  # forest green
        "#98513D",  # burgundy leather
        "#4D657A",  # antique blue
        "#B18A53",  # tan leather
        "#69735B",  # olive
        "#8D6847",  # brown
        "#65506F",  # purple
    ]

    for index, (_, row) in enumerate(ratings.iterrows()):
        rating = float(row["rating"])
        count = float(row["books"])

        if count <= 0:
            continue

        width = 0.34
        x0 = rating - width / 2
        x1 = rating + width / 2

        color = leather_colors[index % len(leather_colors)]

        # Main leather-bound spine
        fig.add_shape(
            type="rect",
            x0=x0,
            x1=x1,
            y0=0,
            y1=count,
            fillcolor=color,
            line=dict(color="#5C4335", width=1.5),
            layer="above",
        )

        # Fine golden lines near the top and bottom
        band_offset = min(3, count * 0.15)

        for y in (band_offset, count - band_offset):
            fig.add_shape(
                type="line",
                x0=x0 + 0.035,
                x1=x1 - 0.035,
                y0=y,
                y1=y,
                line=dict(color="#D6B77B", width=1.5),
                layer="above",
            )

        # Narrow gold vertical decoration
        if count >= 10:
            fig.add_shape(
                type="line",
                x0=rating,
                x1=rating,
                y0=count * 0.30,
                y1=count * 0.70,
                line=dict(color="#C8A66C", width=1),
                layer="above",
            )


def page_milestone(label, value, title="", author=""):
    """Compact, two-line vintage reading milestone."""

    detail = (
        f"<i>{escape(title)}</i>"
        + (f" · {escape(author)}" if author else "")
        if title else ""
    )

    st.html(
        f"""
        <div style="
            background:#F5EFE4;
            border:1px solid #D4C1A7;
            border-radius:7px;
            padding:4px 6px;
            font-family:Georgia,serif;
            color:#58412F;
        ">
            <div style="
                display:flex;
                align-items:baseline;
                justify-content:space-between;
                gap:10px;
                margin-bottom:5px;
            ">
                <span style="
                    font-size:13px;
                    color:#96785D;
                ">{escape(label)}</span>
                <strong style="
                    font-size:21px;
                    color:#6E4B3A;
                    white-space:nowrap;
                ">{escape(value)}</strong>
            </div>

            <div style="
                font-size:13px;
                line-height:1.3;
                overflow:hidden;
                text-overflow:ellipsis;
                white-space:nowrap;
                color:#58412F;
            " title="{escape(title, quote=True)}">
                {detail or "&nbsp;"}
            </div>
        </div>
        """
    )

## Desktop Reading Milestones

reading_years = pd.to_numeric(
    stats["history"]["year"], errors="coerce"
).dropna().astype(int).nunique()


postcard_label = (
    f"A year in books **{reading_years} years**  \n"
    "*Litlas postcards· Explore →*"
)
#postcard_label = "**A Year in Books** *Browse years →*"

with st.container(key="litlas_desktop_milestones"):

    longest_col, pages_col, shortest_col, postcard_col = st.columns(4, gap="medium")

    with longest_col:
        page_milestone(
            "Longest Book",
            f"{longest['pages']:,} pages" if longest else "—",
            longest["title"] if longest else "",
            longest["author"] if longest else "",
        )

    with pages_col:
        page_milestone(
            "Total Pages Read",
            f"{total_pages:,} pages",
            "A lifetime between pages",
        )

    with shortest_col:
        page_milestone(
            "Shortest Book",
            f"{shortest['pages']:,} pages" if shortest else "—",
            shortest["title"] if shortest else "",
            shortest["author"] if shortest else "",
        )

    with postcard_col:
        open_desktop_postcard = st.button(
            postcard_label, key="litlas_year_postcard", width="stretch"
        )


def mobile_milestone(label, number, title="", author="", unit=""):
    return f"""
    <div class="litlas-mobile-card">
        <div class="litlas-mobile-label">{escape(label)}</div>
        <div class="litlas-mobile-number">{escape(str(number))}</div>
        <div class="litlas-mobile-unit">{escape(unit) if unit else "&nbsp;"}</div>
        <div class="litlas-mobile-detail">
            <div class="litlas-mobile-book-title">
                <i>{escape(title)}</i>
            </div>
            <div class="litlas-mobile-book-author">
                {escape(author)}
            </div>
        </div>
    </div>
    """

with st.container(key="litlas_mobile_milestones", gap="xxsmall"):
    mobile_cols = st.columns(4, gap="small")

    with mobile_cols[0]:
        st.html(mobile_milestone(
            "Longest Book",
            f"{longest['pages']:,}" if longest else "—",
            longest["title"] if longest else "",
            longest["author"] if longest else "",
            "pages" if longest else "",
        ))

    with mobile_cols[1]:
        st.html(mobile_milestone(
            "Total Pages Read",
            f"{total_pages:,}",
            "A lifetime in pages",
            "",
            "pages",
        ))

    with mobile_cols[2]:
        st.html(mobile_milestone(
            "Shortest Book",
            f"{shortest['pages']:,}" if shortest else "—",
            shortest["title"] if shortest else "",
            shortest["author"] if shortest else "",
            "pages" if shortest else "",
        ))

    with mobile_cols[3]:
        open_mobile_postcard = st.button(
            f"Postcards **{reading_years}** *A year in books* *Explore →*",
            key="litlas_year_postcard_mobile",
            width="stretch",
        )


if open_desktop_postcard or open_mobile_postcard:
    from litlas.app.visualizations.year_postcard import show_year_postcard

    show_year_postcard(read_books, load_constellation_details(backend_name()))

def add_book_spine_details(fig, x_vals, y_vals):
    """Subtle antique-book details over Plotly bars."""

    gold = "#C7A875"
    pale_gold = "#DDC49A"

    for x, height in zip(x_vals, y_vals):
        height = float(height)
        if height <= 0:
            continue

        half_width = 0.24

        # Subtle leather edge, giving the spine depth.
        fig.add_shape(
            type="rect",
            x0=x - half_width,
            x1=x - half_width + 0.045,
            y0=0,
            y1=height,
            fillcolor="rgba(40,26,20,0.26)",
            line=dict(width=0),
            layer="above",
        )

        # Soft highlight on the opposite edge.
        fig.add_shape(
            type="rect",
            x0=x + half_width - 0.055,
            x1=x + half_width - 0.025,
            y0=0,
            y1=height,
            fillcolor="rgba(255,232,188,0.17)",
            line=dict(width=0),
            layer="above",
        )

        # Short bars need fewer decorative elements.
        if height < 8:
            continue

        inset = 0.085
        left = x - half_width + inset
        right = x + half_width - inset

        # Fine double-ruled bands at each end.
        band_spacing = min(1.0, height * 0.08)
        top_offset = min(2.4, height * 0.19)

        for band_y in (
            top_offset,
            top_offset + band_spacing,
            height - top_offset - band_spacing,
            height - top_offset,
        ):
            fig.add_shape(
                type="line",
                x0=left,
                x1=right,
                y0=band_y,
                y1=band_y,
                line=dict(color=gold, width=0.8),
                layer="above",
            )

        # Small central ornament for taller spines.
        if height >= 25:
            fig.add_annotation(
                x=x,
                y=height * 0.52,
                text="✦",
                showarrow=False,
                font=dict(
                    family="Georgia, serif",
                    size=12,
                    color=pale_gold,
                ),
            )


def add_horizontal_book_stacks(fig, counts):
    """Draw antique books along horizontal chart rows.

    Each row's full illustrated length represents its exact count.
    Decorative books are capped at 12 per row to avoid crowding.
    """
    leather_colors = [
        "#81533C",  # aged brown
        "#A66B47",  # chestnut
        "#667667",  # faded green
        "#596B7D",  # antique blue
        "#956852",  # russet
        "#91764F",  # worn ochre
    ]

    for row_index, count in enumerate(counts):
        count = float(count)

        if count <= 0:
            continue

        number_of_books = min(12, max(1, int(count)))
        book_width = count / number_of_books

        for j in range(number_of_books):
            x0 = j * book_width + book_width * 0.035
            x1 = (j + 1) * book_width - book_width * 0.035

            if x1 <= x0:
                continue

            y0 = row_index - 0.30
            y1 = row_index + 0.30

            color = leather_colors[
                (row_index + j) % len(leather_colors)
            ]

            # Leather book body
            fig.add_shape(
                type="rect",
                xref="x",
                yref="y",
                x0=x0,
                x1=x1,
                y0=y0,
                y1=y1,
                fillcolor=color,
                line=dict(
                    color="#654631",
                    width=1.2,
                ),
                layer="above",
            )

            # Gold decorative upper and lower bands
            for y in (y0 + 0.095, y1 - 0.095):
                fig.add_shape(
                    type="line",
                    xref="x",
                    yref="y",
                    x0=x0,
                    x1=x1,
                    y0=y,
                    y1=y,
                    line=dict(
                        color="#D5B47D",
                        width=1.1,
                    ),
                    layer="above",
                )

            # Subtle spine highlight
            fig.add_shape(
                type="line",
                xref="x",
                yref="y",
                x0=x0 + (x1 - x0) * 0.12,
                x1=x0 + (x1 - x0) * 0.12,
                y0=y0 + 0.13,
                y1=y1 - 0.13,
                line=dict(
                    color="#E8D1A6",
                    width=0.6,
                ),
                layer="above",
            )


# ---------------------------------------------------------
# Row 1: Country distribution and ratings
# ---------------------------------------------------------

country_col, recent_col, ratings_col = st.columns([1.3, 0.8, 0.9], gap="small")

density = stats["density"]
density = density[
    density["iso3"].isin(read_countries)
].copy()

# Group read books by author's country of birth.
country_books = {}

for iso3, group in read_books.groupby("ISO3"):
    if not iso3:
        continue

    entries = []

    for _, book in group.iterrows():
        rating = (
            float(book["My Rating"])
            if pd.notna(book["My Rating"])
            else 0
        )

        entries.append({
            "title": str(book["Display Title"]),
            "author": str(book["Author"]),
            "stars_html": format_rating(rating),
        })

    country_books[str(iso3)] = entries


with country_col:
    st.subheader("Geography" if is_mobile else "Literary Geography")

    if density.empty:
        st.info("No country statistics available yet.")
    else:
        density["country"] = density["iso3"].apply(country_name)

        density["country"] = density["country"].replace({
            "United States": "USA",
            "United Kingdom": "UK",})
        
        top_density = (
            density.sort_values("works", ascending=False)
            .head(15)
            .sort_values("works", ascending=True)
            .copy()
        )

        bar_colors = ["#B79B74"] * len(top_density)

        if len(bar_colors) >= 1:
            bar_colors[-1] = "#6E4B3A"
        if len(bar_colors) >= 2:
            bar_colors[-2] = "#8B634B"
        if len(bar_colors) >= 3:
            bar_colors[-3] = "#A47B43"

        fig = go.Figure(
            go.Bar(
                x=top_density["works"],
                y=top_density["country"],
                orientation="h",
                customdata=top_density["iso3"].tolist(),
                marker=dict(
                    color=bar_colors,
                    line=dict(color="#8E735B", width=1),
                ),
                text=top_density["works"],
                textposition="outside",
                hoverinfo="none",
                # hovertemplate=(
                #     "<b>%{y}</b><br>"
                #     "Unique works: %{x}<extra></extra>"
                # ),
            )
        )

        fig.update_layout(
            height=380,
            margin=dict(l=20, r=40, t=17 if is_mobile else 30, b=45),
            paper_bgcolor="#FAF7F1",
            plot_bgcolor="#F5EFE4",
            font=dict(
                family="Georgia, serif",
                size=14,
                color="#58412F",
            ),
            xaxis=dict(
                #title="Unique works",
                showgrid=True,
                gridcolor="#DDD2C2",
                zeroline=False,
                showline=False,
                range=[0, top_density["works"].max() * 1.20],
            ),
            yaxis=dict(
                title=None,
                showgrid=False,
                tickfont=dict(size=11),
                automargin=True,
            ),
            bargap=0.22,
            showlegend=False,
            hovermode="closest",
        )
        fig.add_annotation(
            xref="paper",
            yref="paper",
            x=-0.01,
            y=1 if is_mobile else 1.08,
            xanchor="left",
            yanchor="bottom" if is_mobile else "top",
            showarrow=False,
            text="Tap a country to see its books" if is_mobile else (
                "✧ Click a country to explore its literary journeys"
            ),
            font=dict(
                family="Georgia, serif",
                size=11,
                color="#96785D",
            ),
        )

        st.plotly_chart(
            fig,
            width="stretch",
            config={"displayModeBar": False},
            key="litlas_country_density",
        )

        country_names = dict(zip(top_density["iso3"], top_density["country"]))

        render_rating_popup(
            {iso: country_books.get(iso, []) for iso in country_names},
            mode="country",
            country_names=country_names,
        )

with recent_col:
    st.subheader("Latest Reads")

    finished = pd.to_datetime(
        read_books["Date Read"]
        .astype("string")
        .str.strip()
        .str.replace("/", "-", regex=False),
        format="%Y-%m-%d",
        errors="coerce",
    )
    recent = (
        read_books.loc[
            finished.notna(),
            ["Book Id", "Display Title", "Author", "ISO3", "Country", "My Rating"],
        ]
        .assign(finished=finished)
        .nlargest(6, "finished")
    )

    if recent.empty:
        st.caption("No books with a recorded finish date yet.")
    else:
        notes = repository.get_reading_notes(recent["Book Id"].astype(str).tolist())
            
        entries = []

        for book_id, title, author, iso, country, rating, date in recent.itertuples(
            index=False, name=None
        ):
            iso = str(iso).strip() if pd.notna(iso) else ""
            country = str(country).strip() if pd.notna(country) else ""
            place = country_name(iso, fallback=country or "Country unknown")
            date_label = date.strftime("%d %b %Y").lstrip("0")
            note = notes.get(str(book_id), "").strip()
            note_html = f'<div class="recent-note">{escape(note)}</div>' if note else ""

            entries.append(
                '<li>'
                '<div class="recent-text">'
                f'<cite>{escape(str(title))}</cite>'
                f'<div class="recent-byline">{escape(str(author))}'
                f' · {escape(place)}</div>'
                '</div>'
                '<div class="recent-meta">'
                f'<time datetime="{date.date().isoformat()}">{date_label}</time>'
                f'{format_rating(rating)}'
                '</div>'
                f'{note_html}'
                '</li>'
            )
        st.html(
            """
            <style>
            .litlas-recent-reads {
                margin: 0;
                padding: 0 12px !important;
                list-style: none;
                background: #F5EFE4;
                border: 1px solid #D4C1A7;
                border-radius: 6px;
                color: #58412F;
                font-family: Georgia, serif;
            }
            .litlas-recent-reads li {
                margin: 0;
                padding: 8px 0;
                overflow-wrap: anywhere;
                display: grid;
                grid-template-columns: minmax(0, 1fr) auto;
                align-items: start;
                column-gap: 10px;
            }
            .litlas-recent-reads li + li {
                border-top: 1px solid #D4C1A7;
            }
            .litlas-recent-reads .recent-byline,
            .litlas-recent-reads .recent-meta {
                color: #81776E;
            }
            .litlas-recent-reads cite {
                display: block;
                font-size: 15px;
                line-height: 1.25;
            }
            .litlas-recent-reads .recent-byline {
                margin-top: 2px;
                color: #746655;
                font-size: 12px;
                line-height: 1.35;
            }
            .litlas-recent-reads .recent-note {
                grid-column: 1 / -1;
                margin-top: 4px;
                color: #746655;
                font-size: 13px;
                font-style: italic;
                line-height: 1.45;
                white-space: pre-line;
            }
            .litlas-recent-reads .recent-meta {
                display: grid;
                justify-items: end;
                align-content: start;
                row-gap: 2px;
                color: #746655;
                font-size: 12px;
                line-height: 1.25;
                white-space: nowrap;
            }

            @media screen and (max-width: 640px) {
                .litlas-recent-reads {
                    max-height: none;
                    overflow: visible;
                }

                /* Show only the three latest books on mobile */
                .litlas-recent-reads li:nth-child(n+4) {
                    display: none;
                }

                [data-testid="stHorizontalBlock"]:has(
                    > [data-testid="stColumn"] .litlas-recent-reads
                ) {
                    flex-direction: column;
                }
                [data-testid="stHorizontalBlock"]:has(
                    > [data-testid="stColumn"] .litlas-recent-reads
                ) > [data-testid="stColumn"] {
                    width: 100% !important;
                    flex: none !important;
                }

                /* Mobile — Ratings header only */

    .st-key-litlas_ratings_header {
        margin-top: 20px !important;
    }

    .st-key-litlas_ratings_header
    [data-testid="stHorizontalBlock"] {
        display: grid !important;
        grid-template-columns: 1fr auto !important;
        align-items: center !important;
        gap: 8px !important;
    }

    .st-key-litlas_ratings_header
    [data-testid="stColumn"] {
        width: 100% !important;
        min-width: 0 !important;
    }

            }
            @media screen and (min-width: 641px) {
                .litlas-recent-reads {
                    margin-top: 24px !important;
                }
                .litlas-recent-reads:has(.recent-note) {
                    max-height: 320px;
                    overflow-y: auto;
                }
            }
            </style>
            """
            + '<ul class="litlas-recent-reads">'
            + "".join(entries)
            + "</ul>"
        )


ratings = stats["ratings"]

books_by_rating = {
    f"{float(rating):g}": cached_ratings.get(
        f"{float(rating):g}", []
    )
    for rating in ratings["rating"]
}
books_by_rating["unrated"] = cached_ratings.get("unrated", [])


with ratings_col:
    with st.container(key="litlas_ratings_header"):
        heading_col, toggle_col = st.columns(
            [3, 2], vertical_alignment="center"
        )

        with heading_col:
            st.subheader("Ratings")

        show_unrated = False

        if can_edit_ratings:
            with toggle_col:
                show_unrated = st.checkbox(
                    "Show unrated",
                    value=False,
                    key="litlas_show_unrated",
                )

    if ratings.empty:
        st.info("No rated books available yet.")

    else:
        # Start with the existing rated books.
        plot_ratings = ratings.copy()

        # Add unrated books only when requested.
        if show_unrated:
            unrated_count = len(
                books_by_rating.get("unrated", [])
            )

            if unrated_count > 0:
                plot_ratings = pd.concat(
                    [
                        plot_ratings,
                        pd.DataFrame({
                            "rating": [0.0],
                            "books": [unrated_count],
                        }),
                    ],
                    ignore_index=True,
                )

        # Existing spine renderer also handles rating 0.
        fig_ratings = build_rating_spines_figure(
            plot_ratings,
            image_height=380,
        )

        # Elegant x-axis labels.
        show_unrated_spine = (
            show_unrated
            and bool(books_by_rating.get("unrated"))
        )

        fig_ratings.update_xaxes(
            tickmode="array",
            tickvals=(
                ([0] if show_unrated_spine else [])
                + [1, 2, 3, 4, 5]
            ),
            ticktext=(
                (["?"] if show_unrated_spine else [])
                + ["1★", "2★", "3★", "4★", "5★"]
            ),
            tickfont=dict(
                family="Georgia, serif",
                size=13,
                color="#A47B43",
            ),
            ticks="",
            title=None,
        )

        fig_ratings.update_layout(
            paper_bgcolor="#FAF7F1",
            plot_bgcolor="#F5EFE4",
        )

        fig_ratings.add_annotation(
            xref="paper",
            yref="paper",
            x=1.0,
            y=1.0,
            xanchor="right",
            yanchor="top",
            showarrow=False,
            align="left",
            text=(
                "Personal Rating Scale<br>"
                "   5 ★  Masterpiece<br>"
                "   4 ★  Excellent<br>"
                "   3 ★  Enjoyed it<br>"
                "   2 ★  Didn't enjoy<br>"
                "   1 ★  Disappointing"
            ),
            font=dict(
                family="Georgia, serif",
                size=11,
                color="#81776E",
            ),
            bgcolor="rgba(0,0,0,0)",
        )

        st.plotly_chart(
            fig_ratings,
            width="stretch",
            config={"displayModeBar": False},
            key="litlas_ratings",
        )

        # Existing rating popup and editing functionality.
        rating_event = render_rating_popup(
            books_by_rating,
            can_edit=can_edit_ratings,
        )

        if rating_event.rating is not None:
            try:
                event = rating_event.rating
                book_id = str(event["book_id"])
                new_rating = float(event["rating"])

                if (
                    not math.isfinite(new_rating)
                    or not 0.5 <= new_rating <= 5.0
                    or new_rating * 2 != int(new_rating * 2)
                ):
                    raise ValueError("Invalid rating.")

                if not can_edit_ratings:
                    raise PermissionError(
                        "Owner login required to edit ratings."
                    )

                repo = get_repository()
                editable = repo.get_editable_books()

                matches = editable.loc[
                    editable["goodreads_id"].astype(str)
                    == book_id
                ]

                if len(matches) != 1:
                    raise ValueError(
                        "Book record not found or ambiguous."
                    )

                book = matches.iloc[0]

                original_rating = (
                    float(book["rating"])
                    if pd.notna(book["rating"])
                    else None
                )

                pages_override = (
                    None
                    if pd.isna(book["pages_override"])
                    else int(book["pages_override"])
                )

                repo.update_book_details(
                    goodreads_id=book_id,
                    display_title=str(book["display_title"]),
                    rating_override=(
                        None
                        if original_rating is not None
                        and new_rating == original_rating
                        else new_rating
                    ),
                    pages_override=pages_override,
                )

            except (
                ValueError,
                TypeError,
                KeyError,
                PermissionError,
            ) as exc:
                st.error(str(exc))

            else:
                load_statistics_data.clear()
                load_popup_books.clear()

                st.session_state["rating_chart_saved"] = (
                    str(book["display_title"]),
                    new_rating,
                )

                st.rerun()


        if saved := st.session_state.pop(
            "rating_chart_saved", None
        ):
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
                text-align: center;

                max-width: min(340px, 85vw);
                white-space: normal;

                box-shadow: 0 3px 12px rgba(88, 65, 47, 0.12);
                animation: litlas-rating-fade 3s ease forwards;
                pointer-events: none;
            }
            </style>
            """)

            st.html(
                '<div class="litlas-rating-confirmation">'
                f'★ Rating saved · {saved[1]:g}/5'
                '<div style="font-size:12px;margin-top:3px;'
                'color:#81776E;overflow-wrap:anywhere;">'
                f'{escape(saved[0])}'
                '</div>'
                '</div>'
            )




# ---------------------------------------------------------
# Row 2: Reading history
# ---------------------------------------------------------

characters_col, history_col, highlights_col = st.columns(
    [1.8, 2.4, 0.9],
    gap="small",
)

history = stats["history"]

books_by_year = {
    str(year): cached_years.get(str(year), [])
    for year in history["year"]
}

# ---------------------------------------------------------
# Unforgettable Characters
# ---------------------------------------------------------

with characters_col:
    render_unforgotten()


with history_col:
    st.html("""
        <div class="litlas-second-row-header">
            <div class="litlas-second-row-title">Timeless Pages</div>
            <div class="litlas-second-row-subtitle">
                A reading journey, year by year.
            </div>
        </div>
    """)

    if history.empty:
        st.info("No books have a recorded reading date yet.")
    else:
        fig_history = build_year_spines_figure(
            history,
            spine_width=0.6 if is_mobile else 0.8,
            image_height=430,
        )

        if is_mobile:
            fig_history.update_xaxes(
                tickangle=-50,
                tickfont_size=10,
                automargin=True,
            )
        fig_history.update_yaxes(title_text=None)

        st.plotly_chart(
            fig_history,
            width="stretch",
            config={"displayModeBar": False},
            key="litlas_reading_history",
        )
        render_rating_popup(books_by_year, mode="year")

        # st.caption(
        #     f"Based on {dated_books} books with recorded reading dates. "
        #     f"{missing_dates} books have no usable Date Read value."
        # )


# ---------------------------------------------------------
# Yearly literary highlights
# ---------------------------------------------------------

# ---------------------------------------------------------
# Yearly literary highlights
# ---------------------------------------------------------

with highlights_col:
    st.html("""
        <div class="litlas-second-row-header">
            <div class="litlas-second-row-title">Highlights</div>
            <div class="litlas-second-row-subtitle">
                Memory, year by year.
            </div>
        </div>
    """)
    highlights = stats["highlights"]

    if highlights.empty:
        st.caption("No rated books with reading dates available.")

    else:
        rows = []

        for _, book in highlights.iterrows():
            year = escape(str(book["year"]))
            title = escape(str(book["title"]))
            author = escape(str(book["author"]))

            rating = float(book["rating"])
            stars = format_rating(rating)

            rows.append(
                f"""
                <div class="litlas-highlight-row">

                    <span class="litlas-highlight-year">
                        {year}
                    </span>

                    <div class="litlas-highlight-title">
                        <i>{title}</i>

                        <div class="litlas-highlight-author">
                            {author}
                        </div>
                    </div>

                    <span class="litlas-highlight-stars">
                        {stars}
                    </span>

                </div>
                """
            )

        if rows:
            st.html(
                '<div class="litlas-highlights-list">'
                + "\n".join(rows)
                + '</div>'
            )
        else:
            st.caption("No books recorded for this year.")

### Constellation Plot
if not is_mobile:
    with st.container(key="litlas_constellation_section"):
        st.divider()
        st.subheader("Literary Constellation")

        try:
            constellation_df = load_constellation_books(
                default_constellation_csv(),
                load_constellation_details(backend_name())
            )

            constellation_fig = build_constellation_figure(
                constellation_df,
                height=530,
            )

            st.plotly_chart(
                constellation_fig,
                width="stretch",
                config={"displayModeBar": False},
            )

        except (ValueError, FileNotFoundError) as exc:
            st.warning(f"Constellation could not be loaded: {exc}")

# ---------------------------------------------------------
# My Literary Book of Honour
# ---------------------------------------------------------

st.divider()

st.subheader("Book of Honour")

favourite_authors = stats["favourite_authors"]

render_book_of_honour(favourite_authors)

# ---------------------------------------------------------
# Row 3: Author statistics
# ---------------------------------------------------------

st.divider()

most_read_col, favourite_col, wanderlust_col = st.columns(
    [1, 1, 1],
    gap="large",
)
# Get a sufficiently large pool of authors, not just the
# ten most-read, so favourite rankings are not biased.
all_authors = stats["all_authors"]

# ---------------------------------------------------------
# Most-read authors: quantity
# ---------------------------------------------------------

with most_read_col:
    st.subheader("Most Read" if is_mobile else "Most-Read Authors")

    if all_authors.empty:
        st.info("No author statistics available yet.")
    else:
        most_read = all_authors.head(10)

        rows = []

        for rank, (_, author) in enumerate(
            most_read.iterrows(), start=1
        )   :
            name = escape(str(author["author"]))
            books = int(author["books"])
            rated = int(author["rated_books"])

            rating = (
                f'{float(author["avg_rating"]):.1f}★'
                if rated > 0
                else "—"
            )

            rows.append(dedent(f"""
            <div style="
                display:grid;
                grid-template-columns:26px minmax(0,1fr) 40px 52px;
                align-items:center;
                gap:8px;
                padding:9px 5px;
                border-bottom:1px solid #D4C1A7;
                font-family:Georgia,serif;
                color:#58412F;
                font-size:13px;
            ">
                <span style="color:#A47B43;">{rank:02d}</span>
                <span>{name}</span>
                <span style="text-align:right;">{books}</span>
                <span style="text-align:right;color:#A47B43;">
                    {rating}
                </span>
            </div>
            """))

        st.markdown(
            dedent("""
            <div style="
                background:#F5EFE4;
                border:1px solid #D4C1A7;
                border-radius:6px;
                padding:12px;
            ">
                <div style="
                    display:grid;
                    grid-template-columns:26px minmax(0,1fr) 40px 52px;
                    gap:8px;
                    padding:0 5px 8px;
                    border-bottom:2px solid #B29A7C;
                    font-family:Georgia,serif;
                    font-size:11px;
                    color:#81776E;
                ">
                    <span>#</span>
                    <span>Author</span>
                    <span style="text-align:right;">Books</span>
                    <span style="text-align:right;">Rating</span>
                </div>
            """)
            + "".join(rows)
            + "</div>",
            unsafe_allow_html=True,
        )

        st.caption(
            "Ranked by books read."
        )


# ---------------------------------------------------------
# Favourite authors: quality with reading confidence
# ---------------------------------------------------------

with favourite_col:
    st.subheader("Favourites" if is_mobile else "Favourite Authors")

    # Only include authors with at least two rated books.
    favourites = all_authors[
        all_authors["rated_books"] >= 2
    ].copy()
    favourites["avg_rating"] = favourites["avg_rating"].astype(float)
    
    if favourites.empty:
        st.info("Not enough rated authors yet.")
    else:
        # Confidence-adjusted average:
        # Three hypothetical 3-star books provide a neutral
        # starting point. Actual ratings gradually outweigh it.
        #
        # This prevents one or two 5-star books from
        # automatically dominating the ranking.
        prior_rating = 3.0
        prior_books = 3

        favourites["favourite_score"] = (
            favourites["avg_rating"] * favourites["rated_books"]
            + prior_rating * prior_books
        ) / (favourites["rated_books"] + prior_books)

        favourites = (
            favourites.sort_values(
                ["favourite_score", "rated_books", "author"],
                ascending=[False, False, True],
            )
            .head(5)
            .reset_index(drop=True)
        )

        roman_ranks = ["I", "II", "III", "IV", "V"]

        cards = []

        for i, author in favourites.iterrows():
            name = escape(str(author["author"]))
            books = int(author["books"])
            rated = int(author["rated_books"])
            average = float(author["avg_rating"])
            score = float(author["favourite_score"])

            # Visual indicator on a 0-5 scale.
            score_width = min(100, max(0, score / 5 * 100))
            
            cards.append(dedent(f"""
            <div style="
                background:#F5EFE4;
                border:1px solid #D4C1A7;
                border-radius:7px;
                padding:{'8px 10px' if is_mobile else '9px 16px'};
                margin-bottom:{'0' if i == len(favourites) - 1 else ('6px' if is_mobile else '10px')};
                font-family:Georgia,serif;
                color:#58412F;
                line-height:{'1.25' if is_mobile else 'normal'};
            ">
                <div style="
                    display:flex;
                    align-items:center;
                    justify-content:space-between;
                    gap:{'6px' if is_mobile else '10px'};
                ">
                    <span style="
                        font-size:{'14px' if is_mobile else '18px'};
                        font-weight:bold;
                    ">{name}</span>

                    <span style="
                        font-size:{'15px' if is_mobile else '19px'};
                        font-style:italic;
                        color:#A47B43;
                    ">{roman_ranks[i]}</span>
                </div>

                <div style="
                    display:flex;
                    justify-content:space-between;
                    gap:{'6px' if is_mobile else '10px'};
                    margin-top:{'3px' if is_mobile else '7px'};
                    font-size:{'11px' if is_mobile else '13px'};
                    color:#81776E;
                ">
                    <span>{books} books · {rated} rated</span>
                    <span style="color:#A47B43;">
                        {score:.2f} score
                    </span>
                </div>

                <div style="
                    background:#E2D5C3;
                    height:{'3px' if is_mobile else '5px'};
                    margin-top:{'6px' if is_mobile else '12px'};
                    border-radius:4px;
                    overflow:hidden;
                ">
                    <div style="
                        width:{score_width:.1f}%;
                        height:100%;
                        background:#A47B43;
                    "></div>
                </div>
            </div>
            """).strip())


        st.html("\n".join(cards))

        # st.caption(
        #     "Ranked by confidence-adjusted average rating. "
        # )


# ---------------------------------------------------------
# Literary Wanderlust
# ---------------------------------------------------------

with wanderlust_col:
    st.subheader("Wanderlust" if is_mobile else "Literary Wanderlust")

    wanderlust = stats["wanderlust"]

    if wanderlust.empty:
        st.info("Not enough reading history available yet.")
    else:
        fig_wanderlust = build_wanderlust_figure(wanderlust)
        # Literary Wanderlust — parchment hover tooltip
        fig_wanderlust.update_layout(
            hoverlabel=dict(
                bgcolor="#FAF7F1",
                bordercolor="#D4C1A7",
                font=dict(
                    family="Georgia, serif",
                    size=13,
                    color="#58412F",
                ),
                align="left",
            )
        )

        st.plotly_chart(
            fig_wanderlust,
            width="stretch",
            config={"displayModeBar": False},
        )
        # st.caption(
        #     "First dated book by an author counts as a discovery; "
        #     "later books count as returns. "
        #     "Based on available reading dates."
        # )
