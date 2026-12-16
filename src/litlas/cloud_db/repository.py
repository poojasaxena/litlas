"""
litlas.cloud_db.repository
Database queries used by the Litlas application.
"""

import pandas as pd

from litlas.cloud_db.connection import connect
from litlas.reading_notes import normalize_reading_note
from litlas.processing.cleaning import clean_title
from litlas.processing.paths import load_config
from difflib import SequenceMatcher
from litlas.processing.countries import country_name
from uuid import uuid4

def _read_dataframe(db, query, params=None):
    """Read a query into pandas using psycopg's dict-row connection."""
    cursor = db.execute(query) if params is None else db.execute(query, params)
    columns = [column.name for column in cursor.description]
    return pd.DataFrame(cursor.fetchall(), columns=columns)


def _lock_author_changes(db):
    """Serialize author mutations, replacing SQLite BEGIN IMMEDIATE."""
    db.execute("SELECT pg_advisory_xact_lock(7142183)")

def update_work_title(work_id, new_title):
    new_title = new_title.strip()
    if not new_title:
        raise ValueError("Book title cannot be empty.")

    with connect() as db:
        rows = db.execute(
            "SELECT goodreads_id FROM books WHERE work_id = %s",
            (work_id,),
        ).fetchall()

        if len(rows) != 1:
            raise ValueError("This title belongs to a multi-book work.")

        db.execute(
            "UPDATE works SET title = %s WHERE id = %s",
            (new_title, work_id),
        )
        db.execute(
            "UPDATE books SET display_title = %s WHERE work_id = %s",
            (new_title, work_id),
        )
        db.commit()

def load_read_books():
    """Return read books with their authors and canonical works."""

    query = """
        SELECT
            b.goodreads_id AS "Book Id",
            b.original_title AS "Title",
            b.display_title AS "Display Title",
            a.name AS "Author",
            COALESCE(a.iso3, '') AS "ISO3",
            COALESCE(a.country, '') AS "Country",
            COALESCE(b.rating_override, b.rating) AS "My Rating",
            b.date_read AS "Date Read",
            b.work_id AS "Work ID",
            COALESCE(w.title, b.display_title) AS "Work Title",
            COALESCE(b.volume_label, '') AS "Volume"
        FROM books AS b
        JOIN authors AS a
            ON a.id = b.author_id
        LEFT JOIN works AS w
            ON w.id = b.work_id
        WHERE b.shelf = 'read'
          AND b.excluded_from_display = 0
        ORDER BY a.name, w.title, b.goodreads_id
    """

    with connect() as db:
        return _read_dataframe(db, query)


def get_authors_for_review(include_provisional=False):
    """Authors requiring birthplace review, prioritised by read books."""

    condition = (
        "(COALESCE(a.iso3, '') = '' " "OR a.status LIKE 'provisional%')"
        if include_provisional
        else "COALESCE(a.iso3, '') = ''"
    )

    query = f"""
        SELECT
            a.id,
            a.name,
            COALESCE(a.country, '') AS country,
            COALESCE(a.iso3, '') AS iso3,
            a.status,
            COALESCE(a.wikidata_id, '') AS wikidata_id,
            COUNT(b.goodreads_id) AS book_count
        FROM authors AS a
        JOIN books AS b ON b.author_id = a.id
        WHERE b.shelf = 'read'
          AND {condition}
          AND a.status NOT LIKE 'verified%'
          AND a.status NOT LIKE 'manual%'
          AND b.excluded_from_display = 0
        GROUP BY a.id
        ORDER BY book_count DESC, LOWER(a.name)
    """

    with connect() as db:
        return [dict(row) for row in db.execute(query)]


def get_author_books(author_id):
    """Get an author's displayed read books to help verify identity."""

    with connect() as db:
        return [
            dict(row)
            for row in db.execute(
                """
                SELECT
                    b.original_title AS title,
                    b.rating AS rating
                FROM books AS b
                WHERE b.author_id = %s
                  AND b.shelf = 'read'
                  AND b.excluded_from_display = 0
                ORDER BY LOWER(b.original_title)
                """,
                (author_id,),
            )
        ]

def get_country_reading_density():
    """Count unique literary works by author's birth country."""

    query = """
        SELECT
            a.iso3 AS iso3,
            COUNT(DISTINCT b.work_id) AS works
        FROM books AS b
        JOIN authors AS a ON a.id = b.author_id
        WHERE b.shelf = 'read'
          AND b.excluded_from_display = 0
          AND COALESCE(a.iso3, '') != ''
        GROUP BY a.iso3
        ORDER BY works DESC
    """

    with connect() as db:
        return _read_dataframe(db, query)


def refresh_display_titles():
    """Reapply title-cleaning rules to existing Goodreads titles."""

    remove_subtitles = load_config().get("cleaning", {}).get("remove_subtitles", False)

    with connect() as db:
        books = db.execute("""
            SELECT goodreads_id, original_title, display_title
            FROM books
        """).fetchall()

        updated = 0

        for book in books:
            cleaned = clean_title(
                book["original_title"],
                remove_subtitles=remove_subtitles,
            )

            if cleaned != book["display_title"]:
                db.execute(
                    """
                    UPDATE books
                    SET display_title = %s
                    WHERE goodreads_id = %s
                    """,
                    (cleaned, book["goodreads_id"]),
                )
                updated += 1

        # Update automatically generated, single-book work titles.
        # Leave curated relationships such as murakami-1q84 alone.
        db.execute("""
            UPDATE works
            SET title = (
                SELECT b.display_title
                FROM books AS b
                WHERE b.work_id = works.id
            )
            WHERE works.id LIKE 'goodreads:%'
              AND (
                  SELECT COUNT(*)
                  FROM books AS b
                  WHERE b.work_id = works.id
              ) = 1
        """)

    return updated


def get_literary_wanderlust() -> pd.DataFrame:
    """Count first encounters and returns to authors by reading year.

    The earliest dated book by each author is a discovery.
    Subsequent books by that author are returns.
    """
    query = """
        WITH dated_books AS (
            SELECT
                goodreads_id,
                author_id,
                REPLACE(date_read, '/', '-') AS reading_date,
                SUBSTR(date_read, 1, 4) AS year
            FROM books
            WHERE shelf = 'read'
              AND excluded_from_display = 0
              AND date_read IS NOT NULL
              AND TRIM(date_read) != ''
              AND SUBSTR(date_read, 1, 4)
                  ~ '^[0-9]{4}$'
              AND SUBSTR(date_read, 5, 1) IN ('/', '-')
        ),
        reading_order AS (
            SELECT
                year,
                ROW_NUMBER() OVER (
                    PARTITION BY author_id
                    ORDER BY reading_date, goodreads_id
                ) AS author_encounter
            FROM dated_books
        )
        SELECT
            year,
            SUM(
                CASE WHEN author_encounter = 1 THEN 1 ELSE 0 END
            ) AS new_authors,
            SUM(
                CASE WHEN author_encounter > 1 THEN 1 ELSE 0 END
            ) AS returning_authors,
            COUNT(*) AS total_books
        FROM reading_order
        GROUP BY year
        ORDER BY year
    """

    with connect() as db:
        return _read_dataframe(db, query)


def get_books_read_by_year():
    """Count displayed read books by recorded reading year."""

    query = """
        SELECT
            SUBSTR(date_read, 1, 4) AS year,
            COUNT(*) AS books
        FROM books
        WHERE shelf = 'read'
          AND excluded_from_display = 0
          AND date_read IS NOT NULL
          AND TRIM(date_read) != ''
          AND SUBSTR(date_read, 1, 4) ~ '^[0-9]{4}$'
          AND SUBSTR(date_read, 5, 1) IN ('/', '-')
        GROUP BY SUBSTR(date_read, 1, 4)
        ORDER BY year
    """

    with connect() as db:
        return _read_dataframe(db, query)
    
def get_page_statistics():
    """Return page totals and the longest and shortest read books."""

    with connect() as db:
        summary = db.execute("""
            SELECT
                COUNT(*) AS total_books,
                COUNT(COALESCE(pages_override, pages)) AS books_with_pages,
                SUM(COALESCE(pages_override, pages)) AS total_pages
            FROM books
            WHERE shelf = 'read'
              AND excluded_from_display = 0
        """).fetchone()

        long_books = db.execute("""
            SELECT
                b.display_title AS title,
                a.name AS author,
                COALESCE(b.pages_override, b.pages) AS pages
            FROM books b
            JOIN authors a ON a.id = b.author_id
            WHERE b.shelf = 'read'
              AND b.excluded_from_display = 0
              AND COALESCE(b.pages_override, b.pages) > 500
            ORDER BY pages DESC, title
        """).fetchall()

        longest = db.execute("""
            SELECT
                b.display_title AS title,
                a.name AS author,
                COALESCE(b.pages_override, b.pages) AS pages
            FROM books b
            JOIN authors a ON a.id = b.author_id
            WHERE b.shelf = 'read'
              AND b.excluded_from_display = 0
              AND COALESCE(b.pages_override, b.pages) IS NOT NULL
            ORDER BY pages DESC, title
            LIMIT 1
        """).fetchone()

        shortest = db.execute("""
            SELECT
                b.display_title AS title,
                a.name AS author,
                COALESCE(b.pages_override, b.pages) AS pages
            FROM books b
            JOIN authors a ON a.id = b.author_id
            WHERE b.shelf = 'read'
              AND b.excluded_from_display = 0
              AND COALESCE(b.pages_override, b.pages) IS NOT NULL
            ORDER BY pages ASC, title
            LIMIT 1
        """).fetchone()

        missing_pages = db.execute("""
            SELECT
                b.display_title AS title,
                a.name AS author,
                COALESCE(b.pages_override, b.pages) AS pages
            FROM books b
            JOIN authors a ON a.id = b.author_id
            WHERE b.shelf = 'read'
            AND b.excluded_from_display = 0
            AND COALESCE(b.pages_override, b.pages) < 50
            ORDER BY pages ASC, title
        """).fetchall()

    return {
        "total_books": summary["total_books"],
        "books_with_pages": summary["books_with_pages"],
        "total_pages": summary["total_pages"] or 0,
        "longest": dict(longest) if longest else None,
        "shortest": dict(shortest) if shortest else None,
        "missing_pages": [dict(row) for row in missing_pages],
        "long_books": [dict(row) for row in long_books],
    }



def get_reading_notes(book_ids):
    """Return notes for the selected book IDs. Call only from owner views."""
    if not book_ids:
        return {}

    with connect() as db:
        rows = db.execute(
            "SELECT goodreads_id, reading_note FROM books WHERE goodreads_id = ANY(%s)",
            (book_ids,),
        )
        return {
            str(row["goodreads_id"]): row["reading_note"]
            for row in rows
            if row["reading_note"]
        }


def get_editable_books():
    """Return tracked books for the Library Editor."""

    query = """
        SELECT
            b.goodreads_id,
            b.display_title,
            b.original_title,
            b.date_read,
            b.reading_note,
            a.name AS author,
            b.rating,
            b.rating_override,
            COALESCE(b.rating_override, b.rating) AS effective_rating,
            b.pages,
            b.pages_override,
            COALESCE(b.pages_override, b.pages) AS effective_pages
        FROM books AS b
        JOIN authors AS a ON a.id = b.author_id
        WHERE b.shelf = 'read'
          AND b.excluded_from_display = 0
        ORDER BY LOWER(a.name), LOWER(b.display_title)
    """

    with connect() as db:
        return _read_dataframe(db, query)


def update_book_details(
    goodreads_id,
    display_title,
    rating_override,
    pages_override,
    *,
    reading_note: str | None = None,
):
    """Save locally curated book details without changing Goodreads data."""

    reading_note = normalize_reading_note(reading_note)

    display_title = display_title.strip()

    if not display_title:
        raise ValueError("Book title cannot be empty.")

    if rating_override is not None:
        rating_override = float(rating_override)
        if not 0 <= rating_override <= 5:
            raise ValueError("Rating must be between 0 and 5.")

    if pages_override is not None:
        pages_override = int(pages_override)
        if pages_override <= 0:
            raise ValueError("Page count must be positive.")

    with connect() as db:
        cursor = db.execute(
            """
            UPDATE books
            SET display_title = %s,
                rating_override = %s,
                pages_override = %s,
                reading_note = COALESCE(%s, reading_note)
            WHERE goodreads_id = %s
              AND shelf = 'read'
              AND excluded_from_display = 0
            """,
            (
                display_title,
                rating_override,
                pages_override,
                reading_note,
                goodreads_id,
            ),
        )

        if cursor.rowcount != 1:
            raise ValueError("Book not found or excluded.")

        db.execute(
            """
            UPDATE works
            SET title = %s
            WHERE id = (
                SELECT work_id
                FROM books
                WHERE goodreads_id = %s
            )
            AND (
                SELECT COUNT(*)
                FROM books
                WHERE work_id = works.id
            ) = 1
            """,
            (display_title, goodreads_id),
        )

def delete_book(goodreads_id: str) -> str:
    """Delete a book and remove its work only if no dependencies remain."""

    with connect() as db:
        _lock_author_changes(db)

        book = db.execute(
            """
            SELECT goodreads_id, display_title, work_id
            FROM books
            WHERE goodreads_id = %s
            FOR UPDATE
            """,
            (goodreads_id,),
        ).fetchone()

        if book is None:
            raise ValueError("Book not found.")

        # 1. Delete the book.
        db.execute(
            "DELETE FROM books WHERE goodreads_id = %s",
            (goodreads_id,),
        )

        # 2. Delete the work only if nothing references it.
        if book["work_id"] is not None:
            db.execute(
                """
                DELETE FROM works
                WHERE id = %s
                  AND NOT EXISTS (
                      SELECT 1
                      FROM books
                      WHERE work_id = works.id
                  )
                  AND NOT EXISTS (
                      SELECT 1
                      FROM echoes
                      WHERE work_id = works.id
                  )
                  AND NOT EXISTS (
                      SELECT 1
                      FROM unforgotten_characters
                      WHERE work_id = works.id
                  )
                """,
                (book["work_id"],),
            )

        return book["display_title"]
    

def get_top_authors(limit=10):
    """Return most-read authors using effective Litlas ratings."""

    query = """
        SELECT
            a.name AS author,
            COUNT(*) AS books,
            COUNT(
                NULLIF(COALESCE(b.rating_override, b.rating), 0)
            ) AS rated_books,
            ROUND(
                AVG(
                    NULLIF(COALESCE(b.rating_override, b.rating), 0)
                )::NUMERIC,
                2
            ) AS avg_rating
        FROM books AS b
        JOIN authors AS a ON a.id = b.author_id
        WHERE b.shelf = 'read'
          AND b.excluded_from_display = 0
        GROUP BY a.id, a.name
        ORDER BY books DESC, avg_rating DESC, LOWER(a.name)
        LIMIT %s
    """

    with connect() as db:
        return _read_dataframe(db, query, (limit,))


def get_rating_distribution():
    """Count read books by effective personal rating."""

    query = """
        SELECT
            COALESCE(b.rating_override, b.rating) AS rating,
            COUNT(*) AS books
        FROM books AS b
        WHERE b.shelf = 'read'
          AND b.excluded_from_display = 0
          AND COALESCE(b.rating_override, b.rating) > 0
        GROUP BY COALESCE(b.rating_override, b.rating)
        ORDER BY rating
    """

    with connect() as db:
        return _read_dataframe(db, query)




def add_book(
    author_id: int | None,
    title: str,
    rating: float = 0,
    pages: int | None = None,
    shelf: str = "read",
    date_read: str | None = None,
    new_author_name: str | None = None,
    new_author_iso3: str | None = None,
    confirm_similar: bool = False,
    *,
    reading_note: str | None = None,
) -> str:
    """Add a book independently of Goodreads."""

    title = title.strip()
    reading_note = normalize_reading_note(reading_note) or None

    if not title:
        raise ValueError("Book title cannot be empty.")

    if rating not in (0, 1, 1.5, 2, 2.5, 3, 3.5, 4, 4.5, 5):
        raise ValueError("Invalid rating.")

    if pages is not None and pages <= 0:
        raise ValueError("Page count must be positive.")

    if shelf not in ("read", "currently-reading", "to-read"):
        raise ValueError("Invalid reading status.")

    # Generate identifiers for the new book and literary work.
    record_id = uuid4().hex
    book_id = f"litlas:{record_id}"
    work_id = f"litlas:{record_id}"

    with connect() as db:
        _lock_author_changes(db)

        if new_author_name is not None:
            name = " ".join(new_author_name.split())

            if not name:
                raise ValueError("Author name cannot be empty.")

            if not new_author_iso3:
                raise ValueError("Please select a country.")

            existing_authors = db.execute(
                "SELECT id, name FROM authors"
            ).fetchall()

            normalized = name.casefold()

            for author in existing_authors:
                existing_name = " ".join(
                    author["name"].split()
                ).casefold()

                if normalized == existing_name:
                    raise ValueError(
                        f"Author already exists: {author['name']}"
                    )

                similarity = SequenceMatcher(
                    None,
                    normalized,
                    existing_name,
                ).ratio()

                if similarity >= 0.80 and not confirm_similar:
                    raise ValueError(
                        f"Similar author found: {author['name']}. "
                        "Please confirm this is a different person."
                    )

            cursor = db.execute(
                """
                INSERT INTO authors
                    (name, country, iso3, status, source)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
                """,
                (
                    name,
                    country_name(new_author_iso3),
                    new_author_iso3,
                    "manual",
                    "manual entry",
                ),
            )

            author_id = cursor.fetchone()["id"]

        else:
            author = db.execute(
                "SELECT id FROM authors WHERE id = %s",
                (author_id,),
            ).fetchone()

            if author is None:
                raise ValueError("Selected author does not exist.")



        # Prevent accidental duplicate books for the same author.
        normalized_title = " ".join(title.split()).casefold()

        existing_books = db.execute(
            """
            SELECT goodreads_id, display_title, original_title
            FROM books
            WHERE author_id = %s
              AND excluded_from_display = 0
            """,
            (author_id,),
        ).fetchall()

        for book in existing_books:
            existing_titles = {
                " ".join(str(value).split()).casefold()
                for value in (
                    book["display_title"],
                    book["original_title"],
                )
                if value
            }

            if normalized_title in existing_titles:
                raise ValueError(
                    f"'{title}' already exists in your library. "
                    "Use Edit a Book to modify its details "
                    "or reading note."
                )

        # A literary work must exist for country statistics
        # and unique-work counting.
        db.execute(
            """
            INSERT INTO works (id, title, author_id)
            VALUES (%s, %s, %s)
            """,
            (work_id, title, author_id),
        )

        # Goodreads rating is integer-valued in the schema.
        # Preserve half-star ratings as Litlas overrides.
        base_rating = int(rating) if float(rating).is_integer() else 0
        rating_override = rating if rating != base_rating else None

        db.execute(
            """
            INSERT INTO books (
                goodreads_id,
                author_id,
                work_id,
                original_title,
                display_title,
                rating,
                rating_override,
                pages,
                shelf,
                date_read,
                reading_note,
                excluded_from_display
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 0)
            """,
            (
                book_id,
                author_id,
                work_id,
                title,
                title,
                base_rating,
                rating_override,
                pages,
                shelf,
                date_read,
                reading_note,
            ),
        )

    return book_id

def get_author_reading_collection(author_id: int):
    """Return an author's personal reading collection."""

    query = """
        SELECT
            b.goodreads_id AS book_id,
            b.display_title AS title,
            COALESCE(
                b.rating_override, b.rating
            ) AS rating,
            b.date_read,
            COALESCE(
                b.pages_override, b.pages
            ) AS pages,
            b.work_id
        FROM books AS b
        WHERE b.author_id = %s
          AND b.shelf = 'read'
          AND b.excluded_from_display = 0
        ORDER BY
            COALESCE(b.rating_override, b.rating, 0) DESC,
            LOWER(b.display_title),
            b.goodreads_id
    """

    with connect() as db:
        return _read_dataframe(db, query, (author_id,))
    
def get_reading_summary():
    """Return overall statistics for displayed read books."""

    query = """
        SELECT
            COUNT(*) AS books,
            COUNT(DISTINCT work_id) AS works,
            COUNT(DISTINCT author_id) AS authors,
            COUNT(DISTINCT NULLIF(a.iso3, '')) AS countries
        FROM books AS b
        JOIN authors AS a ON a.id = b.author_id
        WHERE b.shelf = 'read'
          AND b.excluded_from_display = 0
    """

    with connect() as db:
        return dict(db.execute(query).fetchone())

    
def get_authors_for_favourites():
    """Retrieve authors and their personal literary categories."""
    with connect() as db:
        return db.execute(
            """
            SELECT id, name, favourite_tier
            FROM authors
            ORDER BY LOWER(name)
            """
        ).fetchall()


def set_author_favourite(author_id: int, tier: int) -> None:
    """Save an author's literary category."""

    if tier not in (0, 1, 2, 3):
        raise ValueError("Invalid favourite category.")

    with connect() as db:
        cursor = db.execute(
            """
            UPDATE authors
            SET favourite_tier = %s
            WHERE id = %s
            """,
            (tier, author_id),
        )

        if cursor.rowcount == 0:
            raise ValueError("Author not found.")

def delete_author(author_id: int) -> str:
    """Delete an author only when no literary dependencies exist."""

    with connect() as db:
        _lock_author_changes(db)

        author = db.execute(
            "SELECT name FROM authors WHERE id = %s",
            (author_id,),
        ).fetchone()

        if author is None:
            raise ValueError("Author not found.")

        books, works, echoes = get_author_dependencies(
            author_id,
            db=db,
        )

        if books or works or echoes:
            raise ValueError(
                f"Cannot delete {author['name']}: "
                f"{books} book(s), "
                f"{works} work(s) and "
                f"{echoes} echo(es) are linked."
            )

        db.execute(
            "DELETE FROM authors WHERE id = %s",
            (author_id,),
        )

        return author["name"]
    

def get_yearly_highlights():
    """Return one highest-rated completed book per reading year."""

    query = """
        WITH ranked AS (
            SELECT
                SUBSTR(b.date_read, 1, 4) AS year,
                b.display_title AS title,
                a.name AS author,
                COALESCE(b.rating_override, b.rating) AS rating,
                ROW_NUMBER() OVER (
                    PARTITION BY SUBSTR(b.date_read, 1, 4)
                    ORDER BY
                        COALESCE(b.rating_override, b.rating) DESC,
                        COALESCE(b.pages_override, b.pages, 0) DESC,
                        REPLACE(b.date_read, '/', '-') DESC,
                        LOWER(b.display_title) ASC,
                        b.goodreads_id ASC
                ) AS position
            FROM books AS b
            JOIN authors AS a ON a.id = b.author_id
            WHERE b.shelf = 'read'
              AND b.excluded_from_display = 0
              AND b.date_read IS NOT NULL
              AND SUBSTR(b.date_read, 1, 4)
                  ~ '^[0-9]{4}$'
              AND SUBSTR(b.date_read, 5, 1) IN ('/', '-')
              AND COALESCE(b.rating_override, b.rating) > 0
        )
        SELECT year, title, author, rating
        FROM ranked
        WHERE position = 1
        ORDER BY year DESC
    """

    with connect() as db:
        return _read_dataframe(db, query)


def get_books_for_rating(rating: float):
    """Return read books with the specified effective personal rating."""

    query = """
        SELECT
            b.display_title AS title,
            a.name AS author,
            COALESCE(b.rating_override, b.rating) AS rating
        FROM books AS b
        JOIN authors AS a ON a.id = b.author_id
        WHERE b.shelf = 'read'
          AND b.excluded_from_display = 0
          AND COALESCE(b.rating_override, b.rating) = %s
        ORDER BY LOWER(b.display_title)
    """

    with connect() as db:
        return _read_dataframe(db, query, (float(rating),))
    

def get_books_for_reading_year(year: str):
    """Return all books completed in a given year."""

    query = """
        SELECT
            b.display_title AS title,
            a.name AS author,
            b.date_read,
            COALESCE(b.rating_override, b.rating) AS rating
            b.date_read AS "Date Read",
        FROM books AS b
        JOIN authors AS a ON a.id = b.author_id
        WHERE b.shelf = 'read'
          AND b.excluded_from_display = 0
          AND SUBSTR(b.date_read, 1, 4) = %s
        ORDER BY
            REPLACE(b.date_read, '/', '-') DESC,
            LOWER(b.display_title)
    """

    with connect() as db:
        return _read_dataframe(db, query, (str(year),))



def get_constellation_book_details():
    """Read authoritative metadata for curated constellation books."""

    query = """
        SELECT
            SUBSTR(b.date_read, 1, 4) AS year,
            b.display_title AS title,
            a.name AS author,
            COALESCE(b.rating_override, b.rating) AS rating,
            COALESCE(b.pages_override, b.pages) AS pages
        FROM books AS b
        JOIN authors AS a ON a.id = b.author_id
        WHERE b.shelf = 'read'
          AND b.excluded_from_display = 0
          AND b.date_read IS NOT NULL
          AND SUBSTR(b.date_read, 1, 4)
              ~ '^[0-9]{4}$'
          AND SUBSTR(b.date_read, 5, 1) IN ('/', '-')
    """

    with connect() as db:
        return _read_dataframe(db, query)


def get_author_dependencies(
    author_id: int,
    *,
    db=None,
) -> tuple[int, int, int]:
    """Count books, works and echoes linked to an author."""

    if db is None:
        with connect() as connection:
            return get_author_dependencies(
                author_id,
                db=connection,
            )

    row = db.execute(
        """
        SELECT
            (SELECT COUNT(*) FROM books
             WHERE author_id = %s) AS books,

            (SELECT COUNT(*) FROM works
             WHERE author_id = %s) AS works,

            (SELECT COUNT(*) FROM echoes
             WHERE author_id = %s) AS echoes
        """,
        (author_id, author_id, author_id),
    ).fetchone()

    return row["books"], row["works"], row["echoes"]

def update_author_details(
    author_id: int,
    name: str,
    country: str,
    iso3: str,
) -> None:
    """Correct an existing author's name and country."""

    name = " ".join(name.split())

    if not name:
        raise ValueError("Author name cannot be empty.")

    if not country or not iso3:
        raise ValueError("Please select a country.")

    with connect() as db:
        _lock_author_changes(db)

        authors = db.execute(
            "SELECT id, name FROM authors"
        ).fetchall()

        for author in authors:
            if author["id"] == author_id:
                continue

            existing = " ".join(author["name"].split()).casefold()

            if existing == name.casefold():
                raise ValueError(
                    f"Another author already uses this name: "
                    f"{author['name']}"
                )

        cursor = db.execute(
            """
            UPDATE authors
            SET name = %s,
                country = %s,
                iso3 = %s,
                status = 'manual',
                source = 'manual correction'
            WHERE id = %s
            """,
            (name, country, iso3, author_id),
        )

        if cursor.rowcount != 1:
            raise ValueError("Author not found.")
        

def add_author(
    name: str,
    country: str,
    iso3: str,
    confirm_similar: bool = False,
    *,
    wikidata_id: str | None = None,
    db=None,
) -> int:
    """Add an author with duplicate protection."""

    from difflib import SequenceMatcher
    import re

    if db is None:
        with connect() as connection:
            return add_author(
                name=name,
                country=country,
                iso3=iso3,
                confirm_similar=confirm_similar,
                wikidata_id=wikidata_id,
                db=connection,
            )

    name = " ".join(name.split())
    wikidata_id = (wikidata_id or "").strip() or None

    if not name:
        raise ValueError("Author name cannot be empty.")

    if not country or not iso3:
        raise ValueError("Please select a country.")

    if wikidata_id and not re.fullmatch(r"Q[1-9]\d*", wikidata_id):
        raise ValueError("Invalid Wikidata ID.")

    normalized = name.casefold()

    # Serialize duplicate checks and insertion.
    _lock_author_changes(db)

    existing = db.execute(
        """
        SELECT id, name, wikidata_id
        FROM authors
        """
    ).fetchall()

    for author in existing:

        existing_name = " ".join(
            author["name"].split()
        ).casefold()

        if wikidata_id and author["wikidata_id"] == wikidata_id:
            raise ValueError(
                f"Wikidata identity already belongs to: "
                f"{author['name']}"
            )

        if normalized == existing_name:
            raise ValueError(
                f"Author already exists: {author['name']}"
            )

        similarity = SequenceMatcher(
            None, normalized, existing_name
        ).ratio()

        if similarity >= 0.80 and not confirm_similar:
            raise ValueError(
                f"Similar author found: {author['name']}. "
                "Please confirm this is a different person."
            )

    cursor = db.execute(
        """
        INSERT INTO authors (
            name,
            country,
            iso3,
            status,
            source,
            wikidata_id
        )
        VALUES (%s, %s, %s, %s, %s, %s)
        RETURNING id
        """,
        (
            name,
            country,
            iso3,
            "manual",
            "manual entry",
            wikidata_id,
        ),
    )

    return cursor.fetchone()["id"]

def get_favourite_authors():
    """Return all classified authors, grouped by literary tier."""
    with connect() as db:
        return db.execute(
            """
            SELECT id, name, favourite_tier
            FROM authors
            WHERE favourite_tier BETWEEN 1 AND 3
            ORDER BY favourite_tier, LOWER(name)
            """
        ).fetchall()

def verify_author_country(author_id, country, iso3):
    """Save a manually verified country without overwriting prior verification."""

    with connect() as db:
        cursor = db.execute(
            """
            UPDATE authors
            SET country = %s,
                iso3 = %s,
                status = 'verified birthplace',
                source = 'manual review'
            WHERE id = %s
              AND status NOT LIKE 'verified%%'
              AND status NOT LIKE 'manual%%'
            """,
            (country, iso3, author_id),
        )

        if cursor.rowcount != 1:
            raise ValueError("Author not found or already manually verified.")



# ============================================================
# THE UNFORGOTTEN — Literary Character Collection
# ============================================================

REFLECTION_TYPES = ("personal", "quotation")


def get_unforgotten_characters(include_hidden: bool = False) -> list[dict]:
    """Return characters with their literary work and author details.

    Public views receive visible characters only.
    Library Management can request all characters.
    """
    visibility_filter = "" if include_hidden else "WHERE uc.is_visible = TRUE"

    query = f"""
        SELECT
            uc.id,
            uc.work_id,
            uc.name,
            uc.familiar_name,
            uc.reflection,
            uc.reflection_type,
            uc.display_order,
            uc.is_visible,
            w.title AS book,
            a.name AS author
        FROM unforgotten_characters AS uc
        JOIN works AS w ON w.id = uc.work_id
        JOIN authors AS a ON a.id = w.author_id
        {visibility_filter}
        ORDER BY
            uc.display_order,
            uc.id
    """

    with connect() as db:
        return [dict(row) for row in db.execute(query)]


def add_unforgotten_character(
    work_id: str,
    name: str,
    reflection: str,
    familiar_name: str | None = None,
    reflection_type: str = "personal",
    display_order: int | None = None,
    is_visible: bool = True,
) -> int:
    """Add a memorable character linked to an existing Litlas work."""

    work_id = str(work_id).strip()
    name = " ".join(name.split())
    familiar_name = (
        " ".join(familiar_name.split()) if familiar_name else None
    )
    reflection = reflection.strip()

    if not work_id:
        raise ValueError("Please select a book.")

    if not name:
        raise ValueError("Character name cannot be empty.")

    if not reflection:
        raise ValueError("Reflection cannot be empty.")

    if reflection_type not in REFLECTION_TYPES:
        raise ValueError("Invalid reflection type.")

    with connect() as db:
        work = db.execute(
            "SELECT id FROM works WHERE id = %s",
            (work_id,),
        ).fetchone()

        if work is None:
            raise ValueError("Selected literary work does not exist.")

        if display_order is None:
            # Serialize automatic ordering across concurrent additions.
            db.execute(
                "SELECT pg_advisory_xact_lock(7142184)"
            )
            row = db.execute(
                """
                SELECT COALESCE(MAX(display_order), 0) + 1 AS next_order
                FROM unforgotten_characters
                """
            ).fetchone()
            display_order = row["next_order"]

        cursor = db.execute(
            """
            INSERT INTO unforgotten_characters (
                work_id,
                name,
                familiar_name,
                reflection,
                reflection_type,
                display_order,
                is_visible
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                work_id,
                name,
                familiar_name,
                reflection,
                reflection_type,
                int(display_order),
                bool(is_visible),
            ),
        )

        return cursor.fetchone()["id"]


def update_unforgotten_character(
    character_id: int,
    work_id: str,
    name: str,
    reflection: str,
    familiar_name: str | None = None,
    reflection_type: str = "personal",
    display_order: int = 0,
    is_visible: bool = True,
) -> None:
    """Update an existing character's details."""

    work_id = str(work_id).strip()
    name = " ".join(name.split())
    familiar_name = (
        " ".join(familiar_name.split()) if familiar_name else None
    )
    reflection = reflection.strip()

    if not work_id:
        raise ValueError("Please select a book.")

    if not name:
        raise ValueError("Character name cannot be empty.")

    if not reflection:
        raise ValueError("Reflection cannot be empty.")

    if reflection_type not in REFLECTION_TYPES:
        raise ValueError("Invalid reflection type.")

    with connect() as db:
        cursor = db.execute(
            """
            UPDATE unforgotten_characters
            SET
                work_id = %s,
                name = %s,
                familiar_name = %s,
                reflection = %s,
                reflection_type = %s,
                display_order = %s,
                is_visible = %s
            WHERE id = %s
            """,
            (
                work_id,
                name,
                familiar_name,
                reflection,
                reflection_type,
                int(display_order),
                bool(is_visible),
                int(character_id),
            ),
        )

        if cursor.rowcount != 1:
            raise ValueError("Character not found.")


def delete_unforgotten_character(character_id: int) -> str:
    """Delete a character and return its name."""

    with connect() as db:
        row = db.execute(
            """
            DELETE FROM unforgotten_characters
            WHERE id = %s
            RETURNING name
            """,
            (int(character_id),),
        ).fetchone()

        if row is None:
            raise ValueError("Character not found.")

        return row["name"]

# ============================================================
# AUTHOR PORTRAITS — Permanent portrait and biography storage
# ============================================================

PORTRAIT_STATUSES = (
    "collected",
    "missing",
    "review_required",
)

def get_author_portrait(author_id: int) -> dict | None:
    """Retrieve an author's portrait and biographical metadata."""

    with connect() as db:
        row = db.execute(
            """
            SELECT p.*
            FROM author_portraits AS p
            JOIN authors AS a
                ON a.id = p.author_id
               AND a.wikidata_id = p.wikidata_id
            WHERE p.author_id = %s
            """,
            (int(author_id),),
        ).fetchone()

    return dict(row) if row else None
def load_author_portrait_metadata() -> dict:
    """Retrieve portrait metadata without loading binary images."""

    with connect() as db:
        rows = db.execute(
            """
            SELECT
                p.author_id,
                a.name,
                p.wikidata_id,
                p.wikidata_label,
                p.birth_year,
                p.death_year,
                p.portrait_status,
                p.mime_type,
                p.commons_filename,
                p.source,
                p.license,
                p.license_url,
                p.artist,
                p.credit,
                p.attribution,
                p.modifications,
                p.updated_at,
                p.image_data IS NOT NULL AS has_portrait
            FROM author_portraits AS p
            JOIN authors AS a
                ON a.id = p.author_id
               AND a.wikidata_id = p.wikidata_id
            """
        ).fetchall()

    return {
        row["wikidata_id"]: dict(row)
        for row in rows
    }

def save_author_portrait(
    author_id: int,
    metadata: dict,
    image_data: bytes | None = None,
    *,
    db=None,
) -> None:
    """Save an author's portrait and biographical metadata."""

    qid = metadata["wikidata_id"]
    status = metadata["portrait_status"]

    if status not in PORTRAIT_STATUSES:
        raise ValueError(f"Invalid portrait status: {status}")

    if status == "collected" and not image_data:
        raise ValueError("Collected portrait requires image data.")

    if status != "collected" and image_data is not None:
        raise ValueError("Unexpected image data for portrait status.")

    # Allow callers to reuse an existing transaction.
    if db is None:
        with connect() as connection:
            save_author_portrait(
                author_id,
                metadata,
                image_data,
                db=connection,
            )
        return

    _lock_author_changes(db)

    # Verify that the portrait belongs to the correct author.
    author = db.execute(
        """
        SELECT wikidata_id
        FROM authors
        WHERE id = %s
        FOR UPDATE
        """,
        (int(author_id),),
    ).fetchone()

    if author is None:
        raise ValueError("Author not found.")

    if author["wikidata_id"] != qid:
        raise ValueError(
            f"Wikidata identity mismatch for author {author_id}."
        )

    db.execute(
        """
        INSERT INTO author_portraits (
            author_id,
            wikidata_id,
            wikidata_label,
            birth_year,
            death_year,
            portrait_status,
            image_data,
            mime_type,
            commons_filename,
            source,
            license,
            license_url,
            artist,
            credit,
            attribution,
            modifications
        )
        VALUES (
            %s, %s, %s, %s, %s, %s, %s, %s,
            %s, %s, %s, %s, %s, %s, %s, %s
        )
        ON CONFLICT (author_id) DO UPDATE SET
            wikidata_id = EXCLUDED.wikidata_id,
            wikidata_label = EXCLUDED.wikidata_label,
            birth_year = EXCLUDED.birth_year,
            death_year = EXCLUDED.death_year,
            portrait_status = EXCLUDED.portrait_status,
            image_data = EXCLUDED.image_data,
            mime_type = EXCLUDED.mime_type,
            commons_filename = EXCLUDED.commons_filename,
            source = EXCLUDED.source,
            license = EXCLUDED.license,
            license_url = EXCLUDED.license_url,
            artist = EXCLUDED.artist,
            credit = EXCLUDED.credit,
            attribution = EXCLUDED.attribution,
            modifications = EXCLUDED.modifications,
            updated_at = CURRENT_TIMESTAMP
        """,
        (
            int(author_id),
            qid,
            metadata.get("wikidata_label"),
            metadata.get("birth_year"),
            metadata.get("death_year"),
            status,
            image_data,
            "image/webp" if image_data else None,
            metadata.get("commons_filename"),
            metadata.get("source"),
            metadata.get("license"),
            metadata.get("license_url"),
            metadata.get("artist"),
            metadata.get("credit"),
            metadata.get("attribution"),
            metadata.get("modifications"),
        ),
    )

# ============================================================
# AUTHORS TO DISCOVER — Future literary encounters
# ============================================================

def add_author_for_discovery(
    name: str,
    country: str,
    iso3: str,
    discovery_source: str = "",
    note: str = "",
    suggested_book: str = "",
    confirm_similar: bool = False,
    *,
    wikidata_id: str | None = None,
) -> int:
    """Create an author and discovery entry atomically."""

    with connect() as db:

        author_id = add_author(
            name=name,
            country=country,
            iso3=iso3,
            confirm_similar=confirm_similar,
            wikidata_id=wikidata_id,
            db=db,
        )

        db.execute(
            """
            INSERT INTO author_discoveries (
                author_id,
                discovery_source,
                note,
                suggested_book
            )
            VALUES (%s, %s, %s, %s)
            """,
            (
                author_id,
                discovery_source.strip() or None,
                note.strip() or None,
                suggested_book.strip() or None,
            ),
        )

        return author_id
    
def get_authors_to_discover() -> list[dict]:
    """Return saved authors whose books have not yet been read."""

    query = """
        SELECT
            a.id AS author_id,
            a.name,
            a.country,
            a.iso3,
            a.wikidata_id,
            d.discovery_source,
            d.note,
            d.suggested_book,
            d.added_at
        FROM author_discoveries AS d
        JOIN authors AS a
            ON a.id = d.author_id
        WHERE NOT EXISTS (
            SELECT 1
            FROM books AS b
            WHERE b.author_id = a.id
              AND b.shelf = 'read'
              AND b.excluded_from_display = 0
        )
        ORDER BY
            d.added_at DESC,
            LOWER(a.name)
    """

    with connect() as db:
        return [
            dict(row)
            for row in db.execute(query)
        ]

def get_discovery_candidates() -> list[dict]:
    """Return unread authors not already in the discovery collection."""

    query = """
        SELECT
            a.id,
            a.name,
            a.country,
            a.iso3,
            a.wikidata_id
        FROM authors AS a
        WHERE NOT EXISTS (
            SELECT 1
            FROM books AS b
            WHERE b.author_id = a.id
              AND b.shelf = 'read'
              AND b.excluded_from_display = 0
        )
        AND NOT EXISTS (
            SELECT 1
            FROM author_discoveries AS d
            WHERE d.author_id = a.id
        )
        ORDER BY LOWER(a.name)
    """

    with connect() as db:
        return [
            dict(row)
            for row in db.execute(query)
        ]

def link_author_identity(author_id: int, qid: str) -> None:
    """Link an approved Wikidata identity independently."""

    import re

    if not re.fullmatch(r"Q[1-9][0-9]*", qid):
        raise ValueError("Invalid Wikidata ID.")

    with connect() as db:
        _lock_author_changes(db)

        row = db.execute(
            """
            SELECT wikidata_id
            FROM authors
            WHERE id = %s
            FOR UPDATE
            """,
            (author_id,),
        ).fetchone()

        if row is None:
            raise ValueError("Author not found.")

        if row["wikidata_id"] == qid:
            return

        if row["wikidata_id"]:
            raise ValueError(
                "This author already has a different identity."
            )

        if db.execute(
            "SELECT id FROM authors WHERE wikidata_id = %s",
            (qid,),
        ).fetchone():
            raise ValueError(
                "Another author already uses this identity."
            )

        db.execute(
            """
            UPDATE authors
            SET wikidata_id = %s
            WHERE id = %s
            """,
            (qid, author_id),
        )
        
def save_author_discovery(
    author_id: int,
    discovery_source: str = "",
    note: str = "",
    suggested_book: str = "",
    *,
    link_wikidata_id: str | None = None,
) -> None:
    """Add or update an author's discovery information."""

    with connect() as db:
        _lock_author_changes(db)

        author = db.execute(
            """
            SELECT id, wikidata_id
            FROM authors
            WHERE id = %s
            """,
            (int(author_id),),
        ).fetchone()

        if author is None:
            raise ValueError("Author not found.")

        already_read = db.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM books
                WHERE author_id = %s
                  AND shelf = 'read'
                  AND excluded_from_display = 0
            ) AS already_read
            """,
            (int(author_id),),
        ).fetchone()["already_read"]

        if already_read:
            raise ValueError(
                "This author is already part of your reading collection."
            )

        if link_wikidata_id:
            import re
            qid = link_wikidata_id.strip()
            if not re.fullmatch(r"Q[1-9][0-9]*", qid):
                raise ValueError("Invalid Wikidata ID.")
            if author["wikidata_id"] and author["wikidata_id"] != qid:
                raise ValueError("This author already has a different Wikidata ID.")
            if not author["wikidata_id"]:
                duplicate = db.execute(
                    "SELECT id FROM authors WHERE wikidata_id = %s AND id <> %s",
                    (qid, int(author_id)),
                ).fetchone()
                if duplicate:
                    raise ValueError("Another author already uses this Wikidata ID.")
                db.execute(
                    "UPDATE authors SET wikidata_id = %s WHERE id = %s",
                    (qid, int(author_id)),
                )

        db.execute(
            """
            INSERT INTO author_discoveries (
                author_id,
                discovery_source,
                note,
                suggested_book
            )
            VALUES (%s, %s, %s, %s)

            ON CONFLICT (author_id) DO UPDATE SET
                discovery_source = EXCLUDED.discovery_source,
                note = EXCLUDED.note,
                suggested_book = EXCLUDED.suggested_book
            """,
            (
                int(author_id),
                discovery_source.strip() or None,
                note.strip() or None,
                suggested_book.strip() or None,
            ),
        )
        
def save_author_discovery_obsolete(
    author_id: int,
    discovery_source: str = "",
    note: str = "",
    suggested_book: str = "",
) -> None:
    """Add or update an author's discovery information."""

    with connect() as db:
        _lock_author_changes(db)

        author = db.execute(
            """
            SELECT id
            FROM authors
            WHERE id = %s
            """,
            (int(author_id),),
        ).fetchone()

        if author is None:
            raise ValueError("Author not found.")

        already_read = db.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM books
                WHERE author_id = %s
                  AND shelf = 'read'
                  AND excluded_from_display = 0
            ) AS already_read
            """,
            (int(author_id),),
        ).fetchone()["already_read"]

        if already_read:
            raise ValueError(
                "This author is already part of your reading collection."
            )

        db.execute(
            """
            INSERT INTO author_discoveries (
                author_id,
                discovery_source,
                note,
                suggested_book
            )
            VALUES (%s, %s, %s, %s)

            ON CONFLICT (author_id) DO UPDATE SET
                discovery_source = EXCLUDED.discovery_source,
                note = EXCLUDED.note,
                suggested_book = EXCLUDED.suggested_book
            """,
            (
                int(author_id),
                discovery_source.strip() or None,
                note.strip() or None,
                suggested_book.strip() or None,
            ),
        )
def remove_author_discovery(author_id: int) -> None:
    """Remove a discovery without deleting the author."""

    with connect() as db:
        cursor = db.execute(
            """
            DELETE FROM author_discoveries
            WHERE author_id = %s
            """,
            (int(author_id),),
        )

        if cursor.rowcount != 1:
            raise ValueError("Discovery entry not found.")


# ============================================================
# ECHOES — Words that stayed with us
# ============================================================
        
def get_echoes(
    author_id: int | None = None,
    work_id: str | None = None,
    include_hidden: bool = False,
) -> list[dict]:
    """Return literary quotations with author and work metadata."""

    conditions = []
    params = []

    if not include_hidden:
        conditions.append("e.is_visible = TRUE")

    if author_id is not None:
        conditions.append("e.author_id = %s")
        params.append(int(author_id))

    if work_id is not None:
        conditions.append("e.work_id = %s")
        params.append(str(work_id))

    where_clause = (
        "WHERE " + " AND ".join(conditions)
        if conditions else ""
    )

    query = f"""
        SELECT
            e.*,
            a.name AS author,
            a.country,
            a.iso3,
            a.wikidata_id,
            COALESCE(
                w.title,
                e.work_title_fallback
            ) AS work_title
        FROM echoes AS e
        JOIN authors AS a
            ON a.id = e.author_id
        LEFT JOIN works AS w
            ON w.id = e.work_id
        {where_clause}
        ORDER BY
            e.created_at DESC,
            e.id DESC
    """

    with connect() as db:
        return [
            dict(row)
            for row in db.execute(query, tuple(params))
        ]


def get_works_for_echoes(author_id: int) -> list[dict]:
    """Return available literary works for the selected author."""

    with connect() as db:
        return [
            dict(row)
            for row in db.execute(
                """
                SELECT id, title
                FROM works
                WHERE author_id = %s
                ORDER BY LOWER(title)
                """,
                (int(author_id),),
            )
        ]
def _validate_echo(
    db,
    author_id: int,
    work_id: str | None,
    quote_text: str,
    language: str,
) -> None:
    """Validate quotation content and literary associations."""

    if not quote_text.strip():
        raise ValueError("Quotation cannot be empty.")

    if not language.strip():
        raise ValueError("Please select a language.")

    author = db.execute(
        "SELECT id FROM authors WHERE id = %s",
        (author_id,),
    ).fetchone()

    if author is None:
        raise ValueError("Selected author does not exist.")

    if work_id is not None:
        work = db.execute(
            """
            SELECT id
            FROM works
            WHERE id = %s
              AND author_id = %s
            """,
            (work_id, author_id),
        ).fetchone()

        if work is None:
            raise ValueError(
                "Selected work does not belong to this author."
            )

def add_echo(
    author_id: int,
    quote_text: str,
    language: str,
    work_id: str | None = None,
    source_title: str | None = None,
    translation: str | None = None,
    personal_note: str | None = None,
    attribution: str | None = None,
    is_visible: bool = True,
    work_title_fallback: str | None = None,
) -> int:
    """Preserve a new literary quotation."""

    with connect() as db:
        _lock_author_changes(db)

        _validate_echo(
            db, author_id, work_id, quote_text, language
        )

        row = db.execute(
            """
            INSERT INTO echoes (
                author_id,
                work_id,
                work_title_fallback,
                source_title,
                quote_text,
                language,
                translation,
                personal_note,
                attribution,
                is_visible
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                int(author_id),
                work_id,
                (work_title_fallback or "").strip() or None,
                (source_title or "").strip() or None,
                quote_text.strip(),
                language.strip().lower(),
                (translation or "").strip() or None,
                (personal_note or "").strip() or None,
                (attribution or "").strip() or None,
                bool(is_visible),
            ),
        ).fetchone()

        return row["id"]

def update_echo(
    echo_id: int,
    author_id: int,
    quote_text: str,
    language: str,
    work_id: str | None = None,
    source_title: str | None = None,
    translation: str | None = None,
    personal_note: str | None = None,
    attribution: str | None = None,
    is_visible: bool = True,
    work_title_fallback: str | None = None,
) -> None:
    """Update an existing literary quotation."""

    with connect() as db:
        _lock_author_changes(db)

        _validate_echo(
            db, author_id, work_id, quote_text, language
        )

        cursor = db.execute(
            """
            UPDATE echoes
            SET
                author_id = %s,
                work_id = %s,
                work_title_fallback = %s,
                source_title = %s,
                quote_text = %s,
                language = %s,
                translation = %s,
                personal_note = %s,
                attribution = %s,
                is_visible = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
            """,
            (
                int(author_id),
                work_id,
                (work_title_fallback or "").strip() or None,
                (source_title or "").strip() or None,
                quote_text.strip(),
                language.strip().lower(),
                (translation or "").strip() or None,
                (personal_note or "").strip() or None,
                (attribution or "").strip() or None,
                bool(is_visible),
                int(echo_id),
            ),
        )

        if cursor.rowcount != 1:
            raise ValueError("Quotation not found.")

def delete_echo(echo_id: int) -> None:
    """Explicitly delete a preserved literary quotation."""

    with connect() as db:
        cursor = db.execute(
            """
            DELETE FROM echoes
            WHERE id = %s
            """,
            (int(echo_id),),
        )

        if cursor.rowcount != 1:
            raise ValueError("Quotation not found.")