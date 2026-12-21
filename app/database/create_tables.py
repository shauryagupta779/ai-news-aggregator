"""Create the database tables declared in app.database.models."""

from app.database.connection import engine
from app.database.models import Base


def create_tables() -> None:
    Base.metadata.create_all(bind=engine)


if __name__ == "__main__":
    create_tables()
    print("Database tables created successfully.")
