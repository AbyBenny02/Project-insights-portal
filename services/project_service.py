from database import get_db
import datetime

PROJECT_STATUSES = ("Completed", "In progress", "Not started", "On hold")


def normalize_project_status(status):
    normalized = " ".join(str(status or "").strip().lower().replace("-", " ").split())
    return {
        "completed": "Completed",
        "in progress": "In progress",
        "pending approval": "In progress",
        "review": "In progress",
        "not started": "Not started",
        "planning": "Not started",
        "on hold": "On hold"
    }.get(normalized)


def parse_date(date_val):
    if not date_val:
        return None
    try:
        clean = str(date_val).replace('T', ' ').split('.')[0].strip()
        if len(clean) == 10:
            return datetime.datetime.strptime(clean, '%Y-%m-%d')
        return datetime.datetime.strptime(clean, '%Y-%m-%d %H:%M:%S')
    except Exception:
        return None

def compute_review_status(status: str, last_reviewed_at):
    if (status or '').strip().lower() == 'completed':
        return {"status": "completed", "label": "Completed", "days": None}
    
    dt = parse_date(last_reviewed_at)
    if not dt:
        return {"status": "missing", "label": "Review date missing", "days": None}
    
    days = (datetime.datetime.utcnow() - dt).days
    if days < 0:
        days = 0
        
    if days < 7:
        return {"status": "up_to_date", "label": f"Up to date ({days}d)", "days": days}
    elif 7 <= days <= 14:
        return {"status": "due_soon", "label": f"Review due soon ({days}d)", "days": days}
    else:
        return {"status": "overdue", "label": f"Status review overdue ({days}d)", "days": days}

def get_dashboard_metrics():
    with get_db() as db:
        total = db.execute("SELECT COUNT(*) as c FROM projects").fetchone()['c']
        
        # Project status distribution
        status_dist_raw = db.execute("SELECT status, COUNT(*) as count FROM projects GROUP BY status").fetchall()
        status_map = dict.fromkeys(PROJECT_STATUSES, 0)
        
        for r in status_dist_raw:
            normalized = normalize_project_status(r['status'])
            if normalized:
                status_map[normalized] += r['count']
            
        status_dist = [{"status": k, "count": v} for k, v in status_map.items() if v > 0]
        
        # Review Aging Logic - CRITICAL: Exclude completed projects!
        aging = {
            "Up to Date": 0,
            "Review Due Soon": 0,
            "Overdue": 0,
            "Review Date Missing": 0
        }
        
        projects = db.execute("SELECT status, last_reviewed_at FROM projects WHERE LOWER(status) != 'completed'").fetchall()
        for p in projects:
            rev_info = compute_review_status(p['status'], p['last_reviewed_at'])
            if rev_info["status"] == "up_to_date":
                aging["Up to Date"] += 1
            elif rev_info["status"] == "due_soon":
                aging["Review Due Soon"] += 1
            elif rev_info["status"] == "overdue":
                aging["Overdue"] += 1
            elif rev_info["status"] == "missing":
                aging["Review Date Missing"] += 1
            
        return {"total": total, "status_distribution": status_dist, "review_aging": aging}

def search_projects(
    query: str = "",
    status: str = "",
    project_type: str = "",
    review_status: str = "",
    client_name: str = "",
    doc_filename: str = "",
    doc_text: str = "",
    category: str = ""
):
    with get_db() as db:
        # Base query with doc_count
        sql = """
            SELECT p.*, COUNT(d.document_id) as doc_count 
            FROM projects p 
            LEFT JOIN documents d ON p.project_id = d.project_id 
            WHERE 1=1
        """
        params = []
        
        # Universal search
        q = (query or "").strip()
        if q:
            param = f"%{q}%"
            sql += """ AND (
                p.project_name LIKE ? OR 
                p.client_name LIKE ? OR 
                p.project_id LIKE ? OR 
                p.project_type LIKE ? OR 
                (p.comments IS NOT NULL AND p.comments LIKE ?) OR 
                (d.extracted_text IS NOT NULL AND d.extracted_text LIKE ?) OR
                (d.original_filename IS NOT NULL AND d.original_filename LIKE ?)
            )"""
            params.extend([param, param, param, param, param, param, param])
            
        # Specific filters
        if status and status.strip() and status.strip() != "Any status":
            sql += " AND LOWER(p.status) = LOWER(?)"
            params.append(status.strip())
            
        if project_type and project_type.strip() and project_type.strip() != "Any type":
            sql += " AND LOWER(p.project_type) = LOWER(?)"
            params.append(project_type.strip())
            
        if category and category.strip() and category.strip() != "All Categories":
            sql += " AND (LOWER(p.project_type) = LOWER(?) OR LOWER(d.category) = LOWER(?))"
            params.extend([category.strip(), category.strip()])
            
        if client_name and client_name.strip():
            sql += " AND p.client_name LIKE ?"
            params.append(f"%{client_name.strip()}%")
            
        if doc_filename and doc_filename.strip():
            sql += " AND d.original_filename LIKE ?"
            params.append(f"%{doc_filename.strip()}%")
            
        if doc_text and doc_text.strip():
            sql += " AND d.extracted_text LIKE ?"
            params.append(f"%{doc_text.strip()}%")

        sql += " GROUP BY p.project_id ORDER BY p.project_id ASC"
        
        rows = [dict(r) for r in db.execute(sql, tuple(params)).fetchall()]
        
        # Decorate each row with computed review status
        result = []
        for r in rows:
            rev_info = compute_review_status(r.get('status', ''), r.get('last_reviewed_at'))
            r['review_status_key'] = rev_info['status']
            r['review_status_label'] = rev_info['label']
            r['review_days'] = rev_info['days']
            
            # Post-filter by review_status if requested
            if review_status and review_status.strip() and review_status.strip() != "Any review status":
                rs = review_status.strip().lower()
                # Accept both key ('up_to_date', 'due_soon', 'overdue', 'missing') or labels
                if rs in ('up_to_date', 'up to date', 'uptodate'):
                    if rev_info['status'] != 'up_to_date': continue
                elif rs in ('due_soon', 'review due soon', 'due soon'):
                    if rev_info['status'] != 'due_soon': continue
                elif rs in ('overdue',):
                    if rev_info['status'] != 'overdue': continue
                elif rs in ('missing', 'review date missing'):
                    if rev_info['status'] != 'missing': continue
                elif rs in ('completed',):
                    if rev_info['status'] != 'completed': continue
                    
            result.append(r)
            
        return result

def update_status(project_id: str, new_status: str, user_id: int):
    if new_status not in PROJECT_STATUSES:
        raise ValueError(f"Status must be one of: {', '.join(PROJECT_STATUSES)}")

    with get_db() as db:
        curr = db.execute("SELECT status FROM projects WHERE project_id = ?", (project_id,)).fetchone()
        if not curr:
            return {"error": "Project not found"}
        
        db.execute("UPDATE projects SET status = ? WHERE project_id = ?", (new_status, project_id))
        db.execute("INSERT INTO status_history (project_id, previous_status, new_status, actor_id) VALUES (?, ?, ?, ?)",
                   (project_id, curr['status'], new_status, user_id))
    return {"message": "Status updated"}

def mark_reviewed(project_id: str, notes: str, user_id: int):
    with get_db() as db:
        curr = db.execute("SELECT status FROM projects WHERE project_id = ?", (project_id,)).fetchone()
        if not curr:
            return {"error": "Project not found"}
            
        now = datetime.datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')
        db.execute("UPDATE projects SET last_reviewed_at = ? WHERE project_id = ?", (now, project_id))
        db.execute("INSERT INTO review_history (project_id, reviewed_status, actor_id, notes) VALUES (?, ?, ?, ?)",
                   (project_id, curr['status'], user_id, notes or ''))
    return {"message": "Project reviewed"}

def get_unified_timeline(project_id: str):
    with get_db() as db:
        curr = db.execute("SELECT project_id FROM projects WHERE project_id = ?", (project_id,)).fetchone()
        if not curr:
            return {"error": "Project not found"}
            
        timeline = []
        statuses = db.execute("SELECT 'status' as type, previous_status, new_status, changed_at as ts FROM status_history WHERE project_id=?", (project_id,)).fetchall()
        reviews = db.execute("SELECT 'review' as type, reviewed_status, notes, reviewed_at as ts FROM review_history WHERE project_id=?", (project_id,)).fetchall()
        docs = db.execute("SELECT 'document' as type, original_filename, category, uploaded_at as ts FROM documents WHERE project_id=?", (project_id,)).fetchall()
        
        for s in statuses:
            prev = f"from {s['previous_status']} " if s['previous_status'] else ""
            timeline.append({"type": s['type'], "desc": f"Status moved {prev}to {s['new_status']}", "ts": s['ts'] or ''})
        for r in reviews:
            note_str = f" - Notes: {r['notes']}" if r['notes'] else ""
            timeline.append({"type": r['type'], "desc": f"Reviewed (Status: {r['reviewed_status']}){note_str}", "ts": r['ts'] or ''})
        for d in docs:
            timeline.append({"type": d['type'], "desc": f"Document uploaded: {d['original_filename']} ({d['category']})", "ts": d['ts'] or ''})
        
        return sorted(timeline, key=lambda x: str(x['ts'] or ''), reverse=True)
