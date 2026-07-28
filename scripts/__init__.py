"""Create the schema and install the append-only guards.

Run once before seeding:  python -m scripts.init_db
Safe to run again; existing tables and triggers are left in place.
"""
from app.database import Base, engine
from app.db.triggers import apply_append_only_guards
import app.models  # noqa: F401  (registers every model on the metadata)


def main():
    Base.metadata.create_all(engine)
    apply_append_only_guards(engine)
    table_count = len(Base.metadata.tables)
    print(f"Schema ready: {table_count} tables, append-only guards installed.")


if __name__ == "__main__":
    main()