"""
litlas.enrichment.author_portraits

Collect author portraits and biographical metadata
from Wikidata and Wikimedia Commons.
"""

import argparse
import re
import time
import tomllib

from html import unescape
from io import BytesIO
from litlas.cloud_db.repository import (
    save_author_portrait,
    load_author_portrait_metadata,
)

import requests
import tomli_w

from PIL import Image, ImageOps

from litlas.db_backend import connect

from litlas.processing.paths import (
    author_portrait_dir,
    author_metadata_path,
)

from litlas.enrichment.wikidata import (
    HEADERS,
    candidate,
    get_author_biography,
    WikidataRateLimit,
)


COMMONS_API = "https://commons.wikimedia.org/w/api.php"

IMAGE_SIZE = (300, 400)


# ---------------------------------------------------------
# Database
# ---------------------------------------------------------

def load_authors(favourites_only=False):
    """Retrieve authors with displayed read books."""

    condition = (
        "AND a.favourite_tier BETWEEN 1 AND 3"
        if favourites_only
        else ""
    )

    with connect() as db:
        rows = db.execute(f"""
            SELECT
                a.id,
                a.name,
                a.iso3,
                a.wikidata_id,
                a.favourite_tier
            FROM authors AS a
            WHERE EXISTS (
                SELECT 1
                FROM books AS b
                WHERE b.author_id = a.id
                  AND b.shelf = 'read'
                  AND b.excluded_from_display = 0
            )
            {condition}
            ORDER BY
                CASE
                    WHEN a.favourite_tier BETWEEN 1 AND 3
                    THEN a.favourite_tier
                    ELSE 4
                END,
                LOWER(a.name)
        """).fetchall()

    return [dict(row) for row in rows]


# ---------------------------------------------------------
# Metadata
# ---------------------------------------------------------

def load_metadata():
    """Load existing author profile metadata."""

    path = author_metadata_path()

    if not path.exists():
        return {}

    with path.open("rb") as file:
        return tomllib.load(file)


def save_metadata(metadata):
    """Write metadata atomically."""

    path = author_metadata_path()
    path.parent.mkdir(parents=True, exist_ok=True)

    temporary_path = path.with_suffix(".tmp")

    with temporary_path.open("wb") as file:
        tomli_w.dump(metadata, file)

    temporary_path.replace(path)


# ---------------------------------------------------------
# Wikimedia Commons
# ---------------------------------------------------------

def clean_html(value):
    """Remove HTML markup from Commons metadata."""

    return unescape(
        re.sub(r"<[^>]*>", "", value or "")
    ).strip()


def commons_request(params):
    """Retrieve Wikimedia Commons data."""

    response = requests.get(
        COMMONS_API,
        params={"format": "json", **params},
        headers=HEADERS,
        timeout=30,
    )

    if response.status_code == 429:
        raise WikidataRateLimit(
            "Wikimedia Commons rate limit reached."
        )

    response.raise_for_status()

    data = response.json()

    if "error" in data:
        raise RuntimeError(str(data["error"]))

    return data


def get_commons_metadata(filename):
    """Retrieve image URL and licensing information."""

    data = commons_request({
        "action": "query",
        "titles": f"File:{filename}",
        "prop": "imageinfo",
        "iiprop": "url|extmetadata|mime",
        "iiurlwidth": 600,
        "redirects": 1,
    })

    pages = data.get("query", {}).get("pages", {})

    for page in pages.values():

        images = page.get("imageinfo", [])

        if not images:
            continue

        image = images[0]
        metadata = image.get("extmetadata", {})

        def field(name):
            return clean_html(
                metadata.get(name, {}).get("value", "")
            )

        return {
            "image_url": (
                image.get("thumburl")
                or image.get("url")
                or ""
            ),
            "source": image.get("descriptionurl", ""),
            "license": field("LicenseShortName"),
            "license_url": field("LicenseUrl"),
            "artist": field("Artist"),
            "credit": field("Credit"),
            "attribution": field("Attribution"),
            "restrictions": field("Restrictions"),
        }

    raise ValueError(f"Commons image not found: {filename}")


def supported_license(license_name):
    """Screen for commonly reusable image licences."""

    license_name = " ".join(
        (license_name or "").upper().split()
    )

    if license_name in {
        "PUBLIC DOMAIN",
        "PDM",
        "CC0",
        "CC0 1.0",
        "CC BY 3.0 IGO",
        "CC BY-SA 3.0 IGO",
    }:
        return True

    return bool(
        re.fullmatch(
            r"CC BY(?:-SA)? [1-4]\.\d",
            license_name,
        )
    )

# ---------------------------------------------------------
# Image processing
# ---------------------------------------------------------

def download_portrait(image_url) -> bytes:
    """Download, resize and convert a portrait to WebP in memory."""

    response = requests.get(
        image_url,
        headers=HEADERS,
        timeout=60,
    )

    if response.status_code == 429:
        raise WikidataRateLimit(
            "Wikimedia image download rate limit reached."
        )

    response.raise_for_status()

    buffer = BytesIO()

    with Image.open(BytesIO(response.content)) as image:

        image = ImageOps.exif_transpose(image)
        image = image.convert("RGB")

        image.thumbnail(
            IMAGE_SIZE,
            Image.Resampling.LANCZOS,
        )

        image.save(
            buffer,
            format="WEBP",
            quality=85,
            method=6,
        )

    return buffer.getvalue()


# ---------------------------------------------------------
# Author identity
# ---------------------------------------------------------

def resolve_author_identity(author):
    """Use existing Wikidata ID or suggest a possible match."""

    qid = str(
        author.get("wikidata_id") or ""
    ).strip()

    if re.fullmatch(r"Q\d+", qid):
        return qid, "existing"

    match = candidate(author["name"])

    if match:
        return match["id"], "review_identity"

    return "", "missing_identity"


# ---------------------------------------------------------
# Individual author
# ---------------------------------------------------------

def collect_author(author, metadata, delay=2.0):
    """Collect and permanently store an author profile in Neon."""

    name = author["name"]
    author_id = int(author["id"])

    qid, identity_status = resolve_author_identity(author)

    if identity_status == "missing_identity":
        print(f"  SKIP: No Wikidata identity for {name}")
        return "missing_identity"

    if identity_status == "review_identity":
        print(
            f"  REVIEW IDENTITY: {name} -> {qid}\n"
            f"  https://www.wikidata.org/wiki/{qid}"
        )
        return "review_identity"

    existing = metadata.get(qid, {})

    if (
        existing.get("has_portrait")
        and existing.get("portrait_status") == "collected"
        and existing.get("author_id") == author_id
    ):
        print(f"  EXISTS: {name}")
        return "existing"

    biography = get_author_biography(qid)

    entry = {
        "name": name,
        "wikidata_id": qid,
        "wikidata_label": biography["wikidata_label"],
    }

    for key in ("birth_year", "death_year"):
        if biography[key] is not None:
            entry[key] = biography[key]

    def persist(image_data=None):
        """Save the collected profile and update batch metadata."""

        save_author_portrait(
            author_id=author_id,
            metadata=entry,
            image_data=image_data,
        )

        metadata[qid] = {
            **entry,
            "author_id": author_id,
            "has_portrait": image_data is not None,
        }

    portraits = biography["portraits"]

    if not portraits:

        entry["portrait_status"] = "missing"

        persist()

        print(f"  NO PORTRAIT: {name}")
        return "missing_portrait"

    # Try available portraits until a suitable one is found.
    for portrait_name in portraits:

        time.sleep(delay)

        commons = get_commons_metadata(portrait_name)

        if (
            not supported_license(commons["license"])
            or commons["restrictions"]
            or not commons["image_url"]
        ):
            continue

        time.sleep(delay)

        image_data = download_portrait(
            commons["image_url"]
        )

        entry.update({
            "portrait_status": "collected",
            "commons_filename": portrait_name,
            "source": commons["source"],
            "license": commons["license"],
            "license_url": commons["license_url"],
            "artist": commons["artist"],
            "credit": commons["credit"],
            "attribution": commons["attribution"],
            "modifications": (
                "Resized and converted to WebP"
            ),
        })

        persist(image_data)

        print(f"  SAVED TO NEON: {name} -> {qid}")
        return "collected"

    entry["portrait_status"] = "review_required"

    persist()

    print(f"  REVIEW PORTRAIT LICENCE: {name}")
    return "review_required"

# ---------------------------------------------------------
# CLI
# ---------------------------------------------------------

def main():

    parser = argparse.ArgumentParser(
        description="Collect Litlas author portraits"
    )

    parser.add_argument(
        "--batch",
        type=int,
        default=20,
        help="Maximum pending authors to inspect",
    )

    parser.add_argument(
        "--favourites",
        action="store_true",
        help="Only collect favourite authors",
    )

    parser.add_argument(
        "--delay",
        type=float,
        default=2.0,
        help="Seconds between author and image lookups",
    )

    parser.add_argument(
        "--retry-unresolved",
        action="store_true",
        help="Retry previously unresolved portraits",
    )

    args = parser.parse_args()

    if args.batch < 1:
        parser.error("--batch must be positive")

    if args.delay < 0:
        parser.error("--delay cannot be negative")

    metadata = load_author_portrait_metadata()

    authors = load_authors(
        favourites_only=args.favourites
    )

    pending = []

    for author in authors:

        qid = author.get("wikidata_id") or ""

        existing = metadata.get(qid, {})

        if existing.get("author_id") != author["id"]:
            existing = {}

        if (
            existing.get("has_portrait")
            and existing.get("portrait_status") == "collected"
        ):
            continue

        if (
            not args.retry_unresolved
            and existing.get("portrait_status") in {
                "missing",
                "review_required",
            }
        ):
            continue

        pending.append(author)

    # Prioritise established identities.
    pending.sort(
        key=lambda author: not bool(
            re.fullmatch(
                r"Q\d+",
                str(author.get("wikidata_id") or ""),
            )
        )
    )

    pending = pending[:args.batch]

    if not pending:
        print("Nothing pending.")
        return

    print(f"\nLooking up {len(pending)} authors\n")

    results = {}

    for idx, author in enumerate(pending, 1):

        print(
            f"[{idx}/{len(pending)}] {author['name']}",
            flush=True,
        )

        try:

            status = collect_author(
                author,
                metadata,
                delay=args.delay,
            )

        except WikidataRateLimit as exc:

            print(f"Rate-limited: {exc}")
            print("Stopping this batch.")
            break

        except (
            requests.RequestException,
            ValueError,
            RuntimeError,
            OSError,
        ) as exc:

            print(f"  ERROR: {exc}")
            status = "error"

        results[status] = results.get(status, 0) + 1

        if idx < len(pending):
            time.sleep(args.delay)

    print("\nAuthor portrait enrichment summary")
    print("-" * 40)

    for status, count in sorted(results.items()):
        print(f"{status:22s}: {count}")

    print("\nStorage: Neon PostgreSQL / author_portraits")


if __name__ == "__main__":
    main()