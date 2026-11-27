
from pathlib import Path
from sqlalchemy import text
from database import engine

missing_files = []

with engine.connect() as connection:
    documents = connection.execute(
        text("""
            SELECT id, user_id, file_name, file_path
            FROM documents
            ORDER BY id
        """)
    ).fetchall()

    for document in documents:
        file_path = Path(document.file_path)

        if not file_path.is_absolute():
            file_path = Path.cwd() / file_path

        exists = file_path.is_file()

        print(f"\nDocument ID: {document.id}")
        print(f"File: {document.file_name}")
        print(f"Exists: {exists}")

        if not exists:
            missing_files.append(document.id)

print("\n--- FINAL REPORT ---")
print(f"Total documents: {len(documents)}")
print(f"Missing files: {len(missing_files)}")

if missing_files:
    print("Missing document IDs:", missing_files)
else:
    print("All document files exist!")



