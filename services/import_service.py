import csv, io, openpyxl, datetime
from database import get_db
from services.project_service import normalize_project_status, PROJECT_STATUSES

def normalize_header(h):
    if not h:
        return ""
    return str(h).strip().lower().replace("_", "").replace(" ", "").replace("-", "")

def find_column_val(row_dict, candidate_names):
    norm_map = {normalize_header(k): v for k, v in row_dict.items() if k is not None}
    for cand in candidate_names:
        norm_cand = normalize_header(cand)
        if norm_cand in norm_map and norm_map[norm_cand] is not None:
            return norm_map[norm_cand]
    return None

def parse_import_date(raw_val):
    if not raw_val:
        return None
    val_str = str(raw_val).strip()
    if not val_str or val_str.lower() in ('none', 'null', '—', '-'):
        return None
    # Try various date formats
    for fmt in ('%Y-%m-%d', '%Y/%m/%d', '%d-%m-%Y', '%d/%m/%Y', '%Y-%m-%d %H:%M:%S', '%d %b %Y', '%d %B %Y'):
        try:
            dt = datetime.datetime.strptime(val_str.split('T')[0].split('.')[0], fmt)
            return dt.strftime('%Y-%m-%d')
        except Exception:
            continue
    return val_str

def preview_import(file):
    content = file.file.read()
    filename = file.filename or ""
    ext = filename.split('.')[-1].lower() if '.' in filename else ""
    rows, errors = [], []
    
    if ext not in ('csv', 'xlsx'):
        return {"error": f"Unsupported file type '.{ext}'. Please upload a valid .csv or .xlsx file."}
    
    try:
        data = []
        if ext == 'csv':
            decoded = content.decode('utf-8-sig', errors='replace')
            reader = csv.DictReader(io.StringIO(decoded))
            data = list(reader)
        elif ext == 'xlsx':
            wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
            ws = wb.active
            headers = [cell.value for cell in ws[1]]
            for row in ws.iter_rows(min_row=2, values_only=True):
                if any(v is not None and str(v).strip() != '' for v in row):
                    data.append(dict(zip(headers, row)))
        
        with get_db() as db:
            existing = {r['project_id'] for r in db.execute("SELECT project_id FROM projects").fetchall()}
            
        for idx, row in enumerate(data):
            raw_pid = find_column_val(row, ['project_id', 'project id', 'id', 'projectid'])
            pid = str(raw_pid).strip() if raw_pid is not None else ""
            if pid.lower() in ('none', 'null', ''):
                pid = ""
                
            if not pid:
                errors.append(f"Row {idx+1}: Missing required Project ID")
                continue
            if pid in existing:
                errors.append(f"Row {idx+1}: Duplicate project ID '{pid}' already exists in registry")
                continue
                
            pname = find_column_val(row, ['project_name', 'project name', 'name', 'title'])
            cname = find_column_val(row, ['client_name', 'client name', 'client'])
            ptype = find_column_val(row, ['project_type', 'project type', 'type', 'category'])
            pstatus = find_column_val(row, ['status', 'project status', 'projectstatus'])
            prev_at = find_column_val(row, ['last_reviewed_at', 'last reviewed at', 'last review date', 'reviewed date', 'last reviewed'])
            comments = find_column_val(row, ['comments', 'comment', 'description', 'project description', 'notes'])
            
            pname_str = str(pname).strip() if pname is not None else 'Unnamed Project'
            cname_str = str(cname).strip() if cname is not None else 'Unknown Client'
            ptype_str = str(ptype).strip() if ptype is not None else 'General'
            raw_status = str(pstatus).strip() if pstatus is not None else ''
            status_str = normalize_project_status(raw_status) if raw_status else 'Not started'
            if not status_str:
                errors.append(
                    f"Row {idx+1}: Unsupported project status '{raw_status}'. "
                    f"Choose one of: {', '.join(PROJECT_STATUSES)}"
                )
                continue

            existing.add(pid) # Prevents duplicate IDs within the batch
            clean_date = parse_import_date(prev_at)
            comments_str = str(comments).strip() if comments is not None else ''
            
            rows.append({
                "project_id": pid,
                "project_name": pname_str,
                "client_name": cname_str,
                "project_type": ptype_str,
                "status": status_str,
                "last_reviewed_at": clean_date,
                "comments": comments_str
            })
            
        return {"valid_rows": rows, "errors": errors}
    except Exception as e:
        return {"error": f"Failed to parse file: {str(e)}"}

def confirm_import(valid_rows):
    if not isinstance(valid_rows, list):
        return {"error": "Invalid rows format"}
    
    rows_to_import = []
    for row in valid_rows:
        if not isinstance(row, dict):
            return {"error": "Invalid project row format"}

        pid = str(row.get('project_id', '')).strip()
        if not pid:
            continue

        raw_status = str(row.get('status') or '').strip()
        status = normalize_project_status(raw_status) if raw_status else 'Not started'
        if not status:
            return {
                "error": f"Unsupported project status '{raw_status}' for project '{pid}'. "
                         f"Choose one of: {', '.join(PROJECT_STATUSES)}"
            }
        rows_to_import.append((row, pid, status))

    imported = 0
    with get_db() as db:
        for row, pid, status in rows_to_import:
            try:
                db.execute(
                    """INSERT INTO projects (project_id, project_name, client_name, project_type, status, last_reviewed_at, comments) 
                       VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        pid,
                        row.get('project_name', 'Unnamed Project'),
                        row.get('client_name', 'Unknown Client'),
                        row.get('project_type', 'General'),
                        status,
                        row.get('last_reviewed_at') or None,
                        row.get('comments') or ''
                    )
                )
                imported += 1
            except Exception as e:
                print(f"Skipping duplicate/invalid row {pid}: {e}")
                
    return {"message": f"Successfully imported {imported} projects"}
