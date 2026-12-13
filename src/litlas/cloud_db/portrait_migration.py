"""
litlas.cloud_db.portrait_migration

One-time migration of local author portraits and TOML
metadata into Neon PostgreSQL.

Existing local files remain untouched.
"""

from collections import Counter

from litlas.cloud_db.connection import connect
from litlas.cloud_db.repository import save_author_portrait

from litlas.enrichment.author_portraits import load_metadata
from litlas.processing.paths import author_portrait_dir


def migrate() -> dict[str, int]:
    """Migrate existing author portraits in one transaction."""

    metadata = load_metadata()
    portrait_dir = author_portrait_dir()

    if not metadata:
        raise RuntimeError("No local portrait metadata found.")

    counts = Counter()

    with connect() as db:

        # Serialize author-related database changes.
        db.execute("SELECT pg_advisory_xact_lock(7142183)")

        # Protect existing cloud portraits.
        existing = db.execute("""
            SELECT COUNT(*) AS n
            FROM author_portraits
        """).fetchone()["n"]

        if existing:
            raise RuntimeError(
                f"Portrait table already contains {existing} records. "
                "Migration cancelled."
            )

        # Retrieve current author identities from Neon.
        authors = db.execute("""
            SELECT id, name, wikidata_id
            FROM authors
            WHERE wikidata_id ~ '^Q[0-9]+$'
        """).fetchall()

        author_lookup = {}

        for author in authors:
            qid = author["wikidata_id"]

            if qid in author_lookup:
                raise ValueError(
                    f"Duplicate Wikidata identity: {qid}"
                )

            author_lookup[qid] = author

        # Migrate images and metadata.
        for qid, entry in metadata.items():

            if entry.get("wikidata_id") != qid:
                raise ValueError(
                    f"Metadata identity mismatch: {qid}"
                )

            author = author_lookup.get(qid)

            if author is None:
                raise ValueError(
                    f"No matching Neon author: {qid}"
                )

            status = entry["portrait_status"]
            image_data = None

            if status == "collected":

                filename = entry.get("portrait")

                if not filename:
                    raise ValueError(
                        f"Missing portrait filename: {qid}"
                    )

                path = portrait_dir / filename

                if not path.is_file():
                    raise FileNotFoundError(path)

                image_data = path.read_bytes()

                if not image_data:
                    raise ValueError(
                        f"Empty portrait file: {path}"
                    )

            save_author_portrait(
                author_id=author["id"],
                metadata=entry,
                image_data=image_data,
                db=db,
            )

            counts[status] += 1

        # Verify the migration before committing.
        actual = db.execute("""
            SELECT COUNT(*) AS n
            FROM author_portraits
        """).fetchone()["n"]

        if actual != len(metadata):
            raise RuntimeError(
                f"Migration count mismatch: "
                f"expected {len(metadata)}, got {actual}"
            )

    return dict(counts)


if __name__ == "__main__":

    results = migrate()

    print("Author portrait migration completed.")
    print("-" * 40)

    for status, count in sorted(results.items()):
        print(f"{status:22s}: {count}")

    print("-" * 40)
    print(f"{'Total':22s}: {sum(results.values())}")