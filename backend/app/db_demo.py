import os
from sqlalchemy import create_engine, text

engine = create_engine(os.environ["DATABASE_URL"])


def insert_message(content: str) -> None:
    # Card 3: insert a row of text
    with engine.begin() as conn:  # begin() commits automatically on success
        conn.execute(
            text("INSERT INTO messages (content) VALUES (:content)"),
            {"content": content},
        )


def read_messages() -> list:
    # Card 4: read rows back
    with engine.connect() as conn:
        result = conn.execute(text("SELECT id, content FROM messages ORDER BY id"))
        return result.fetchall()


if __name__ == "__main__":
    insert_message("hello :3")
    for row in read_messages():
        print(row)
