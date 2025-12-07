# database.py
import psycopg
from psycopg.rows import dict_row
from typing import Optional, List, Dict, Any, Tuple

DB_CONFIG = {
    "host": "localhost",
    "dbname": "database_project_library",
    "user": "postgres",
    "password": "12345",
    "port": 5432
}

def get_connection():
    return psycopg.connect(**DB_CONFIG)

# -------------------------
# Low-level helpers
# -------------------------
def _exec_fetchall(sql: str, params: Optional[tuple] = None) -> List[Dict[str, Any]]:
    conn = get_connection()
    try:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params or ())
            return cur.fetchall()
    finally:
        conn.close()

def _exec_fetchone(sql: str, params: Optional[tuple] = None) -> Optional[Dict[str, Any]]:
    conn = get_connection()
    try:
        with conn.cursor(row_factory=dict_row) as cur:
            cur.execute(sql, params or ())
            return cur.fetchone()
    finally:
        conn.close()

def _exec_commit(sql: str, params: Optional[tuple] = None) -> None:
    conn = get_connection()
    try:
        with conn.cursor() as cur:
            cur.execute(sql, params or ())
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

# -------------------------
# Author helpers
# -------------------------
def fetch_all_authors() -> List[Dict[str, Any]]:
    sql = "SELECT authorID, fullname FROM authors ORDER BY fullname;"
    return _exec_fetchall(sql)

def get_author_by_id(author_id: int) -> Optional[Dict[str, Any]]:
    sql = "SELECT authorID, fullname, bio, dob FROM authors WHERE authorID = %s;"
    return _exec_fetchone(sql, (author_id,))

# -------------------------
# Book helpers (uses book_authors to get authors)
# -------------------------
def fetch_all_books() -> List[Dict[str, Any]]:
    """
    Returns list of books. Each row contains:
    - book_id, title, isbn, publication_year, total_copies, available_copies, genre, description, author (text)
    - authors: comma-separated string of author fullnames (from book_authors)
    - author_ids: list of authorID ints (as returned by PostgreSQL ARRAY)
    """
    sql = """
    SELECT
      b.bookID AS book_id,
      b.title,
      b.isbn,
      b.publication_year,
      b.total_copies,
      b.available_copies,
      b.genre,
      b.description,
      b.author AS primary_author,
      (
        SELECT string_agg(a.fullname, ', ')
        FROM book_authors ba
        JOIN authors a ON ba.authorID = a.authorID
        WHERE ba.bookID = b.bookID
      ) AS authors,
      (
        SELECT coalesce(array_agg(ba.authorID), ARRAY[]::int[])
        FROM book_authors ba
        WHERE ba.bookID = b.bookID
      ) AS author_ids
    FROM books b
    ORDER BY b.bookID;
    """
    return _exec_fetchall(sql)

def search_book(keyword: str) -> List[Dict[str, Any]]:
    sql = """
    SELECT
      b.bookID AS book_id,
      b.title,
      b.isbn,
      b.publication_year,
      b.genre,
      b.description,
      (
        SELECT string_agg(a.fullname, ', ')
        FROM book_authors ba
        JOIN authors a ON ba.authorID = a.authorID
        WHERE ba.bookID = b.bookID
      ) AS authors
    FROM books b
    WHERE b.title ILIKE %s
    ORDER BY b.bookID;
    """
    return _exec_fetchall(sql, (f"%{keyword}%",))

def get_book_by_id(book_id: int) -> Optional[Dict[str, Any]]:
    sql = """
    SELECT
      b.bookID AS book_id,
      b.title,
      b.isbn,
      b.publication_year,
      b.total_copies,
      b.available_copies,
      b.genre,
      b.description,
      b.author AS primary_author,
      (
        SELECT coalesce(array_agg(ba.authorID), ARRAY[]::int[])
        FROM book_authors ba
        WHERE ba.bookID = b.bookID
      ) AS author_ids,
      (
        SELECT string_agg(a.fullname, ', ')
        FROM book_authors ba
        JOIN authors a ON ba.authorID = a.authorID
        WHERE ba.bookID = b.bookID
      ) AS authors
    FROM books b
    WHERE b.bookID = %s;
    """
    return _exec_fetchone(sql, (book_id,))

def _insert_book_and_return_id(title: str, primary_author_name: Optional[str],
                               isbn: Optional[str], year: Optional[int],
                               genre: Optional[str], description: Optional[str],
                               total_copies: int = 1, available_copies: int = 1) -> int:
    sql = """
    INSERT INTO books (title, author, isbn, publication_year, genre, description, total_copies, available_copies)
    VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
    RETURNING bookID;
    """
    row = _exec_fetchone(sql, (title, primary_author_name, isbn, year, genre, description, total_copies, available_copies))
    if not row:
        raise RuntimeError("Failed to insert book")
    # psycopg returns lowercase column names
    return row.get("bookid") or row.get("book_id") or row.get("bookID")

def add_new_book(title: str, author_id: int, isbn: Optional[str], year: Optional[int],
                 genre: Optional[str] = None, description: Optional[str] = None) -> int:
    """
    Adds a book and creates a book_authors link to the provided author_id.
    Also writes the primary author's name into books.author for compatibility with your raw SQL data.
    Returns the new bookID.
    """
    author = get_author_by_id(int(author_id))
    primary_author_name = author["fullname"] if author else None

    # insert book
    book_id = _insert_book_and_return_id(title, primary_author_name, isbn, year, genre, description, 1, 1)

    # link in book_authors
    sql_link = "INSERT INTO book_authors (bookID, authorID) VALUES (%s, %s) ON CONFLICT DO NOTHING;"
    _exec_commit(sql_link, (book_id, int(author_id)))

    return book_id

def update_book(book_id: int, title: str, author_id: int, isbn: Optional[str],
                year: Optional[int], genre: Optional[str] = None, description: Optional[str] = None) -> None:
    """
    Update books row and refresh book_authors links (simple approach: delete existing links and add the selected one).
    """
    # Update primary author name in books.author for backward compatibility
    author = get_author_by_id(int(author_id))
    primary_author_name = author["fullname"] if author else None

    sql_update = """
    UPDATE books
    SET title = %s,
        author = %s,
        isbn = %s,
        publication_year = %s,
        genre = %s,
        description = %s
    WHERE bookID = %s;
    """
    _exec_commit(sql_update, (title, primary_author_name, isbn, year, genre, description, book_id))

    # Refresh links in book_authors: delete existing -> insert new link
    sql_delete_links = "DELETE FROM book_authors WHERE bookID = %s;"
    _exec_commit(sql_delete_links, (book_id,))

    sql_insert_link = "INSERT INTO book_authors (bookID, authorID) VALUES (%s, %s);"
    _exec_commit(sql_insert_link, (book_id, int(author_id)))

def delete_book(book_id: int) -> None:
    # book_authors has ON DELETE CASCADE on bookID, but we'll still delete explicitly for clarity
    sql_del_links = "DELETE FROM book_authors WHERE bookID = %s;"
    _exec_commit(sql_del_links, (book_id,))
    sql_del_book = "DELETE FROM books WHERE bookID = %s;"
    _exec_commit(sql_del_book, (book_id,))

