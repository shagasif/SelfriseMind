import asyncio

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionLocal
from app.models.subject import Subject

FEATURED_SUBJECTS: list[dict[str, object]] = [
    {"name": "Mathematics", "slug": "mathematics", "is_featured": True, "origin": "seeded"},
    {"name": "English", "slug": "english", "is_featured": True, "origin": "seeded"},
    {"name": "Urdu", "slug": "urdu", "is_featured": True, "origin": "seeded"},
    {"name": "Arabic", "slug": "arabic", "is_featured": True, "origin": "seeded"},
    {"name": "Science", "slug": "science", "is_featured": True, "origin": "seeded"},
    {
        "name": "Computer Science",
        "slug": "computer-science",
        "is_featured": True,
        "origin": "seeded",
    },
    {"name": "Biology", "slug": "biology", "is_featured": True, "origin": "seeded"},
    {"name": "Physics", "slug": "physics", "is_featured": True, "origin": "seeded"},
    {"name": "Chemistry", "slug": "chemistry", "is_featured": True, "origin": "seeded"},
    {"name": "History", "slug": "history", "is_featured": True, "origin": "seeded"},
    {
        "name": "Business Studies",
        "slug": "business-studies",
        "is_featured": True,
        "origin": "seeded",
    },
]


async def seed_featured_subjects(db: AsyncSession) -> int:
    """Idempotently seed the 11 featured subjects from PRD §3."""
    stmt = (
        insert(Subject)
        .values(FEATURED_SUBJECTS)
        .on_conflict_do_nothing(index_elements=["slug"])
    )
    result = await db.execute(stmt)
    await db.commit()
    return result.rowcount or 0


async def _main() -> None:
    async with AsyncSessionLocal() as session:
        inserted = await seed_featured_subjects(session)
        print(f"Seeded {inserted} new featured subjects.")


if __name__ == "__main__":
    asyncio.run(_main())
