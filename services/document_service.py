import os, uuid, fitz, docx
from database import get_db

UPLOAD_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'data', 'uploads')
os.makedirs(UPLOAD_DIR, exist_ok=True)

MAGIC_BYTES = {
    b'%PDF': 'pdf', b'\x89PNG': 'png', b'\xff\xd8\xff': 'jpeg', b'PK\x03\x04': 'docx'
}

def process_and_store(project_id: str, category: str, file):
    with get_db() as db:
        proj = db.execute("SELECT project_id FROM projects WHERE project_id = ?", (project_id,)).fetchone()
        if not proj:
            return {"error": f"Project '{project_id}' not found"}

    filename = file.filename or "unknown"
    ext = filename.split('.')[-1].lower() if '.' in filename else ""
    content = file.file.read()
    
    # Magic Byte Sniffing
    header = content[:4]
    valid = any(header.startswith(magic) for magic in MAGIC_BYTES.keys())
    if not valid and ext != 'txt':
        return {"error": f"Unsupported or invalid file format for '.{ext}'. Allowed types: PDF, DOCX, TXT, PNG, JPEG"}

    stored_name = f"{uuid.uuid4()}.{ext}"
    path = os.path.join(UPLOAD_DIR, stored_name)
    
    with open(path, 'wb') as f:
        f.write(content)
    
    # Text Extraction
    extracted = ""
    try:
        if ext == 'pdf':
            doc = fitz.open(path)
            try:
                extracted = "\n".join(page.get_text() for page in doc)
            finally:
                doc.close()
        elif ext == 'docx':
            doc = docx.Document(path)
            extracted = "\n".join(p.text for p in doc.paragraphs)
        elif ext == 'txt':
            extracted = content.decode('utf-8', errors='ignore')
    except Exception as e:
        print(f"Extraction failed: {e}")

    with get_db() as db:
        db.execute("INSERT INTO documents (project_id, original_filename, stored_path, category, extracted_text) VALUES (?, ?, ?, ?, ?)",
                   (project_id, filename, stored_name, category, extracted))
    
    return {"message": "Uploaded successfully", "extracted": bool(extracted.strip())}

def get_project_documents(project_id: str):
    with get_db() as db:
        rows = db.execute(
            "SELECT document_id, project_id, original_filename, stored_path, category, LENGTH(extracted_text) as char_count, uploaded_at FROM documents WHERE project_id = ? ORDER BY document_id DESC",
            (project_id,)
        ).fetchall()
        return [dict(r) for r in rows]

def get_document_by_id(document_id: int):
    with get_db() as db:
        row = db.execute(
            "SELECT document_id, project_id, original_filename, stored_path, category, extracted_text, uploaded_at FROM documents WHERE document_id = ?",
            (document_id,)
        ).fetchone()
        return dict(row) if row else None
