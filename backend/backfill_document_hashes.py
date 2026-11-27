
import hashlib
from pathlib import Path
from sqlalchemy import text
from database import engine

updated_count = 0

with engine.begin() as connection:

    documents = connection.execute(
        text("""
            SELECT id, file_path
            FROM documents
            WHERE file_hash IS NULL
        """)
    ).fetchall()

    for document in documents:

        file_path = Path(document.file_path)

        if not file_path.is_absolute():
            file_path = Path.cwd() / file_path

        with open(file_path, "rb") as pdf_file:
            file_contents = pdf_file.read()

        file_hash = hashlib.sha256(file_contents).hexdigest()

        connection.execute(
            text("""
                UPDATE documents
                SET file_hash = :file_hash
                WHERE id = :document_id
            """),
            {
                "file_hash": file_hash,
                "document_id": document.id
            }
        )

        updated_count += 1

print(f"Successfully updated {updated_count} documents.")
