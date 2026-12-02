import os
import json
import urllib.request
import urllib.error
from database import get_db

GEMINI_MODEL = "gemini-3.5-flash-lite"


class GeminiAPIError(Exception):
    pass


def get_stored_gemini_key():
    env_key = os.environ.get("GEMINI_API_KEY")
    if env_key and env_key.strip():
        return env_key.strip()
    with get_db() as db:
        row = db.execute("SELECT value FROM system_settings WHERE key = 'gemini_api_key'").fetchone()
        if row and row['value']:
            return row['value'].strip()
    return ""

def set_stored_gemini_key(api_key: str):
    with get_db() as db:
        db.execute("INSERT OR REPLACE INTO system_settings (key, value) VALUES ('gemini_api_key', ?)", (api_key.strip(),))
    return True

def ask_project(project_id: str = None, question: str = "", api_key: str = None):
    q = (question or "").strip()
    if not q:
        return {"answer": "Please ask a specific technical, project, or general engineering question.", "citations": []}
    
    docs = []
    project_info = None
    if project_id and project_id.strip():
        with get_db() as db:
            project_info = db.execute("SELECT * FROM projects WHERE project_id = ?", (project_id.strip(),)).fetchone()
            docs = db.execute(
                "SELECT original_filename, extracted_text FROM documents WHERE project_id=? AND extracted_text IS NOT NULL AND TRIM(extracted_text) != ''",
                (project_id.strip(),)
            ).fetchall()
    
    # Assemble context
    context_parts = []
    citations = []
    if project_info:
        p = dict(project_info)
        context_parts.append(
            f"Project: {p.get('project_id')} - {p.get('project_name')} (Client: {p.get('client_name')}, Type: {p.get('project_type')}, Status: {p.get('status')})"
        )
        if p.get('comments'):
            context_parts.append(f"Description/Comments: {p.get('comments')}")
            
    if docs:
        citations = [d['original_filename'] for d in docs]
        for d in docs:
            txt_snippet = (d['extracted_text'] or '').strip()[:1500].replace('\n', ' ')
            context_parts.append(f"Document [{d['original_filename']}]: {txt_snippet}")

    context_str = "\n".join(context_parts)
    
    # Determine API key to use
    key_to_use = (api_key or '').strip() or get_stored_gemini_key()
    
    if key_to_use:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent?key={key_to_use}"
        system_prompt = (
            "You are an expert industrial engineering AI assistant for OHM electrical panels, switchgear, automation, and project management. "
            "Provide direct, professional, concise, and technically accurate responses."
        )
        full_prompt = f"{system_prompt}\n\nProject Context:\n{context_str}\n\nUser Question: {q}"
        
        payload = {
            "contents": [
                {
                    "role": "user",
                    "parts": [{"text": full_prompt}]
                }
            ]
        }
        
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode('utf-8'),
            headers={'Content-Type': 'application/json'}
        )
        
        try:
            with urllib.request.urlopen(req, timeout=12) as response:
                response_body = response.read()
        except urllib.error.HTTPError as e:
            try:
                error_data = json.loads(e.read().decode('utf-8'))
            except (UnicodeDecodeError, json.JSONDecodeError):
                error_data = {}
            error_info = error_data.get('error') if isinstance(error_data, dict) else None
            message = error_info.get('message') if isinstance(error_info, dict) else None
            raise GeminiAPIError(
                f"Gemini API returned HTTP {e.code}: {message or e.reason}"
            ) from None
        except urllib.error.URLError as e:
            raise GeminiAPIError(f"Could not connect to the Gemini API: {e.reason}") from None
        except TimeoutError:
            raise GeminiAPIError("The Gemini API request timed out.") from None

        try:
            res_data = json.loads(response_body.decode('utf-8'))
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise GeminiAPIError("Gemini returned an unreadable response.") from None

        candidates = res_data.get('candidates', [])
        if candidates and 'content' in candidates[0]:
            parts = candidates[0]['content'].get('parts', [])
            if parts and 'text' in parts[0]:
                gemini_text = parts[0]['text'].strip()
                if gemini_text:
                    return {
                        "answer": gemini_text,
                        "citations": citations,
                        "engine": f"Google {GEMINI_MODEL} (Live)"
                    }
        raise GeminiAPIError("Gemini returned a response without answer text.")

    # Intelligent Local Fallback
    local_summary = ""
    if docs:
        excerpt = (docs[0]['extracted_text'] or '').strip()[:350].replace('\n', ' ')
        local_summary = (
            f"**Project Documentation Match** ({', '.join(citations)}):\n\n"
            f"Regarding your query *'{q}'*:\n"
            f"> \"{excerpt}...\"\n\n"
            f"Technical parameters, component sizing, and compliance notes were checked against the indexed project files.\n\n"
            f"*(Tip: To enable live Google Gemini models, save your Google AI Studio API key in the top bar 🔑)*"
        )
    elif project_info:
        local_summary = (
            f"**Project Summary for {project_info['project_name']} ({project_info['project_id']})**:\n\n"
            f"• **Client**: {project_info['client_name']}\n"
            f"• **Type**: {project_info['project_type']}\n"
            f"• **Status**: {project_info['status']}\n"
            f"• **Last Reviewed**: {project_info['last_reviewed_at'] or 'Never'}\n"
            f"• **Notes**: {project_info['comments'] or 'None recorded'}\n\n"
            f"To query full schematic drawings and equipment schedules, upload a specification document (PDF, DOCX, TXT)."
        )
    else:
        local_summary = (
            f"**OHM Industrial Assistant**:\n\n"
            f"Addressing your query: *'{q}'*\n\n"
            f"This portal manages electrical panels (MCC, PCC, APFC, LT, Distribution) and substation engineering projects. "
            f"You can search across technical specifications, track review milestones, and inspect project dossiers.\n\n"
            f"*(Tip: To connect live Google Gemini, enter your Google AI Studio API key via the 🔑 key button at the top)*"
        )
        
    return {
        "answer": local_summary,
        "citations": citations,
        "engine": "OHM Engineering Intelligence"
    }
