from sqlalchemy import text

from app.database import engine


def create_table() -> None:
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE IF NOT EXISTS messages (id serial PRIMARY KEY, content text NOT NULL)"))


def insert_message(content: str) -> None:
    with engine.begin() as conn:
        conn.execute(text("INSERT INTO messages (content) VALUES (:content)"), {"content": content})


def read_messages() -> list:
    with engine.connect() as conn:
        return conn.execute(text("SELECT id, content FROM messages ORDER BY id")).fetchall()


if __name__ == "__main__":
    create_table()
    insert_message("hello :3")
    for row in read_messages():
        print(row)