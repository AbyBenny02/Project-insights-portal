from fastapi import FastAPI, Depends, HTTPException, Header, UploadFile, File, Form, Query
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse
from pathlib import Path
import hashlib, secrets, datetime, sqlite3, os
from pydantic import BaseModel
from typing import Optional, List, Literal
from database import init_db, get_db
from services import project_service, document_service, import_service, ai_service

app = FastAPI(title="Project Insights Portal")
init_db()

# Serve Frontend
STATIC_DIR = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

@app.get("/")
def home():
    return FileResponse(STATIC_DIR / "index.html")

def verify_token_str(token: str):
    if not token:
        return None
    with get_db() as db:
        user = db.execute(
            "SELECT u.user_id, u.full_name, u.username FROM user_sessions s JOIN users u ON s.user_id = u.user_id WHERE s.token = ? AND s.expires_at > CURRENT_TIMESTAMP",
            (token,)
        ).fetchone()
        return dict(user) if user else None

def get_current_user(authorization: str = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    token = authorization.split(" ")[1]
    user = verify_token_str(token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    return user

class RegisterRequest(BaseModel):
    full_name: str
    username: str
    password: str

class LoginRequest(BaseModel):
    username: str
    password: str

class StatusUpdateRequest(BaseModel):
    status: Literal["Completed", "In progress", "Not started", "On hold"]

class ReviewRequest(BaseModel):
    notes: Optional[str] = ""

class ImportConfirmRequest(BaseModel):
    valid_rows: List[dict]

class AskAIRequest(BaseModel):
    project_id: Optional[str] = None
    question: str
    api_key: Optional[str] = None

class AIConfigRequest(BaseModel):
    gemini_api_key: str

@app.post("/api/auth/register")
def register(payload: RegisterRequest):
    fname = payload.full_name.strip()
    uname = payload.username.strip()
    pwd = payload.password.strip()
    if not uname or not pwd:
        raise HTTPException(status_code=400, detail="Username and password are required")
        
    salt = secrets.token_hex(16)
    hashed = hashlib.pbkdf2_hmac('sha256', pwd.encode(), salt.encode(), 100000).hex()
    with get_db() as db:
        try:
            db.execute("INSERT INTO users (full_name, username, password_hash, salt) VALUES (?, ?, ?, ?)", 
                       (fname or uname, uname, hashed, salt))
            return {"message": "Registration successful"}
        except sqlite3.IntegrityError:
            raise HTTPException(status_code=400, detail="Username already exists")

@app.post("/api/auth/login")
def login(payload: LoginRequest):
    with get_db() as db:
        user = db.execute("SELECT user_id, password_hash, salt, full_name, username FROM users WHERE username = ?", (payload.username.strip(),)).fetchone()
        if user:
            hashed = hashlib.pbkdf2_hmac('sha256', payload.password.encode(), user['salt'].encode(), 100000).hex()
            if hashed == user['password_hash']:
                token = secrets.token_hex(32)
                expires = datetime.datetime.utcnow() + datetime.timedelta(days=7)
                db.execute("INSERT INTO user_sessions (token, user_id, expires_at) VALUES (?, ?, ?)", (token, user['user_id'], expires))
                return {"token": token, "name": user['username'], "full_name": user['full_name']}
        raise HTTPException(status_code=401, detail="Invalid credentials")

# Routes delegating to services
@app.get("/api/dashboard")
def dashboard(user: dict = Depends(get_current_user)):
    return project_service.get_dashboard_metrics()

@app.get("/api/projects")
def search_projects(
    q: str = "",
    status: str = "",
    project_type: str = "",
    review_status: str = "",
    client_name: str = "",
    doc_filename: str = "",
    doc_text: str = "",
    category: str = "",
    user: dict = Depends(get_current_user)
):
    return project_service.search_projects(
        query=q,
        status=status,
        project_type=project_type,
        review_status=review_status,
        client_name=client_name,
        doc_filename=doc_filename,
        doc_text=doc_text,
        category=category
    )

@app.post("/api/projects/{project_id}/status")
def update_status(project_id: str, payload: StatusUpdateRequest, user: dict = Depends(get_current_user)):
    res = project_service.update_status(project_id, payload.status, user['user_id'])
    if "error" in res:
        raise HTTPException(status_code=404, detail=res["error"])
    return res

@app.post("/api/projects/{project_id}/review")
def mark_reviewed(project_id: str, payload: ReviewRequest, user: dict = Depends(get_current_user)):
    res = project_service.mark_reviewed(project_id, payload.notes or '', user['user_id'])
    if "error" in res:
        raise HTTPException(status_code=404, detail=res["error"])
    return res

@app.get("/api/projects/{project_id}/timeline")
def get_timeline(project_id: str, user: dict = Depends(get_current_user)):
    res = project_service.get_unified_timeline(project_id)
    if isinstance(res, dict) and "error" in res:
        raise HTTPException(status_code=404, detail=res["error"])
    return res

@app.get("/api/projects/{project_id}/documents")
def get_documents(project_id: str, user: dict = Depends(get_current_user)):
    return document_service.get_project_documents(project_id)

@app.get("/api/documents/{document_id}/preview")
def preview_document(document_id: int, user: dict = Depends(get_current_user)):
    doc = document_service.get_document_by_id(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
    return doc

@app.get("/api/documents/{document_id}/download")
def download_document(
    document_id: int,
    token: Optional[str] = Query(None),
    authorization: str = Header(None)
):
    # Support token in query string or Bearer Header for reliable direct browser download
    auth_token = token
    if not auth_token and authorization and authorization.startswith("Bearer "):
        auth_token = authorization.split(" ")[1]
        
    if not auth_token:
        raise HTTPException(status_code=401, detail="Unauthorized")
        
    user = verify_token_str(auth_token)
    if not user:
        raise HTTPException(status_code=401, detail="Invalid session")
        
    doc = document_service.get_document_by_id(document_id)
    if not doc:
        raise HTTPException(status_code=404, detail="Document not found")
        
    file_path = os.path.join(document_service.UPLOAD_DIR, doc['stored_path'])
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Stored file not found on disk")
        
    return FileResponse(
        file_path,
        filename=doc['original_filename'],
        media_type="application/octet-stream"
    )

@app.post("/api/import/preview")
def import_preview(file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    res = import_service.preview_import(file)
    if "error" in res:
        raise HTTPException(status_code=400, detail=res["error"])
    return res

@app.post("/api/import/confirm")
def import_confirm(payload: ImportConfirmRequest, user: dict = Depends(get_current_user)):
    return import_service.confirm_import(payload.valid_rows)

@app.post("/api/documents/upload")
def upload_document(project_id: str = Form(...), category: str = Form(...), file: UploadFile = File(...), user: dict = Depends(get_current_user)):
    res = document_service.process_and_store(project_id, category, file)
    if "error" in res:
        raise HTTPException(status_code=400, detail=res["error"])
    return res

@app.post("/api/ai/ask")
def ask_ai(payload: AskAIRequest, user: dict = Depends(get_current_user)):
    try:
        return ai_service.ask_project(payload.project_id, payload.question, payload.api_key)
    except ai_service.GeminiAPIError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e

@app.get("/api/ai/config")
def get_ai_config(user: dict = Depends(get_current_user)):
    key = ai_service.get_stored_gemini_key()
    return {
        "is_configured": bool(key),
        "masked_key": f"{key[:4]}...{key[-4:]}" if len(key) >= 8 else ("Configured" if key else "")
    }

@app.post("/api/ai/config")
def set_ai_config(payload: AIConfigRequest, user: dict = Depends(get_current_user)):
    ai_service.set_stored_gemini_key(payload.gemini_api_key)
    return {"message": "Gemini API key saved successfully."}
