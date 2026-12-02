# OHM Project Insights Portal — Product Requirements Document

**Status:** Finalized product definition based on the supplied application  
**Product:** OHM Project Insights Portal  
**Audience:** OHM project managers, engineering reviewers, administrators, and developers

## 1. Product summary

The OHM Project Insights Portal is an internal workspace for keeping an engineering-project register, checking project status and review freshness, storing project documents, and preparing a printable portfolio report. It also offers an optional AI assistant that can answer questions using project details and extracted text from uploaded documents.

The portal is intended to make project information easier to find and review. It is a tracking and information-management tool; it does not replace engineering approval, safety verification, document control, or a formal project-management system.

## 2. Problem and goals

Project details, review dates, and technical documents need to be discoverable together. Without a shared register, staff may spend time finding the latest project status, identifying overdue reviews, or locating relevant files.

The product should:

1. Provide one searchable register of projects and their basic details.
2. Make project progress and review freshness visible at a glance.
3. Keep a chronological record of status changes, reviews, and document uploads.
4. Allow authorized users to add project documents and retrieve them later.
5. Support controlled bulk onboarding from a spreadsheet.
6. Produce a readable, printable portfolio report.
7. Offer optional AI-assisted questions about a project, while clearly identifying the limits and sources of its answers.

## 3. Users and access model

### Primary users

- **Project manager:** Finds projects, checks status and review dates, records a review, and prepares reports.
- **Engineering reviewer:** Reads project information and documents, records review notes, and updates status when authorized.
- **Administrator:** Manages user access and application configuration.

### Finalized access requirement

All users must sign in. The production version must distinguish administrators from ordinary users and enforce permissions on the server, not just hide controls in the browser. The current implementation has sign-in and registration but does not yet implement roles or project-level permissions. Until those controls exist, this application should be treated as a trusted internal prototype, not a production system for confidential project data.

## 4. Product scope

### In scope

- Account registration and sign-in.
- Project dashboard and project register.
- Project status and review-date tracking.
- Project search and filters, including document-related search where text has been extracted.
- Project detail page with notes, documents, and timeline.
- Document upload, text preview, download, and text extraction for supported formats.
- CSV/XLSX project import with a validation preview and explicit confirmation.
- Printable executive project dossier.
- Optional Gemini-backed assistant using project metadata and extracted document text.
- Persistent data storage in a relational database.

### Out of scope for this release

- Full project planning, task assignment, resource scheduling, budgets, or invoicing.
- Editing or deleting projects and documents through the interface.
- Automated email, messaging, or calendar reminders.
- OCR or visual understanding of scanned drawings, photographs, or image files.
- AI as an engineering authority, compliance certifier, or substitute for human review.
- Multi-company or client-facing access.
- Native mobile applications or offline editing.

## 5. Functional requirements

### 5.1 Sign-in and accounts

- A user can register with a name, username, and password and sign in with their credentials.
- Passwords must not be stored in plain text.
- Protected API operations require a valid, unexpired session.
- Users can sign out, ending their session.
- Production access must support an administrator role and a standard-user role.
- Demo credentials and seeded sample data are for development/demo use only and must not be enabled as production access.

### 5.2 Project register

Each project has:

- Unique project ID.
- Project name.
- Client name.
- Project type.
- Status.
- Last-reviewed date, if any.
- Comments/description.
- Associated documents and activity history.

The allowed statuses are **Not started**, **In progress**, **On hold**, and **Completed**. Legacy values such as “Planning,” “Review,” and “Pending approval” are normalized to the corresponding supported status when data is imported or migrated.

Users can search by project ID, name, client, type, comments, document filename, and extracted document text. They can filter by project status and review health. The register shows document count and the last review date.

### 5.3 Dashboard and review health

The dashboard displays total projects, project status distribution, and review health for non-completed projects.

Review health is calculated from the last review date:

| Condition | Display |
|---|---|
| Project is completed | Completed; excluded from active review-age totals |
| No review date | Review date missing |
| 0–6 days since review | Up to date |
| 7–14 days since review | Review due soon |
| More than 14 days since review | Overdue |

The dashboard’s counts link to the corresponding filtered register. These thresholds are the current product rule and should be changed only through an explicitly approved product change.

### 5.4 Project details and history

The project detail page shows its metadata, status controls, review action, documents, and unified timeline.

- Changing a status records the previous status, new status, time, and acting user.
- Recording a review updates the project’s last-reviewed date and adds a review-history entry with notes and the recorded status.
- Uploading a document adds a timeline entry.
- Status and review history are append-only and must not be silently edited or deleted.

### 5.5 Document management

- A user can upload a document to a project and select a category: SLD Diagram, Quotation, Specification, or Compliance.
- The application stores the original filename, a generated storage filename, category, upload date, and extracted text when available.
- Users can preview extracted text and download the original file.
- The intended supported text-extraction formats are PDF, DOCX, and TXT.
- Images and scanned PDFs may be stored only if explicitly supported by the final upload policy; they do not currently provide OCR or searchable text.
- Production must enforce file size limits, validate file content and extension consistently, and prevent unauthorized access to stored files.

### 5.6 Spreadsheet import

- An authorized user selects a CSV or XLSX project register.
- The application parses and validates rows without saving them.
- The preview lists accepted rows and row-level validation notices.
- The user explicitly confirms to add valid rows.
- Existing project IDs are not overwritten. Duplicate IDs within an import are rejected.
- A confirmation result reports how many rows were actually inserted.
- The server must revalidate all submitted rows at confirmation time; a browser preview is not trusted as validation.

Required project fields are project ID, project name, client name, project type, and status. Blank optional review dates and comments are allowed.

### 5.7 Reports

- The Reports page presents an all-project portfolio view, status and review information, document counts, and project notes.
- Users can print the dossier using the browser’s print dialog.
- The generated report is a point-in-time view of current portal data; it is not a signed or immutable audit export.

### 5.8 AI assistant

- A user can ask a general question or select a project and ask a project-specific question.
- When a project is selected, the assistant may use the project’s metadata, comments, and extracted document text as context.
- The AI integration is optional. If no Gemini key is configured, the application provides a limited local response rather than a live model answer.
- AI responses must be labeled as AI-generated and must not be represented as engineering approval or verified compliance advice.
- Answers should identify the documents used as sources and state when the available project data does not support a reliable answer.
- The production implementation must protect the API key, restrict who can configure it, and disclose to users when project data is sent to an external AI provider.

## 6. Main workflows

### A. Sign in and review the portfolio

1. User opens the portal and signs in.
2. The dashboard loads total project count, project status distribution, and review-health counts.
3. User selects a count or “View All Projects.”
4. The project register opens with the applicable status or review-health filter.
5. User searches or refines the filters and opens a project.

### B. Inspect and update a project

1. User searches for a project by ID, name, client, or other supported field.
2. User opens the project detail page.
3. User checks project metadata, document register, and timeline.
4. If authorized, user changes the status; the change is recorded in history.
5. If a review has been performed, user records review notes; the review date and history are updated.

### C. Upload and find a document

1. User opens the relevant project.
2. User selects a supported file and document category.
3. The server validates the upload, stores it, and extracts text where supported.
4. The document appears in the project register and timeline.
5. A user can preview extracted text, download the source file, or search for its filename/text from the project register.

### D. Import a project register

1. User opens **Import Projects** and chooses a CSV or XLSX file.
2. The server parses the file and validates required fields, supported statuses, and duplicate project IDs.
3. User reviews accepted rows and validation notices.
4. User confirms the import.
5. The server rechecks the rows, inserts eligible projects, and reports the inserted count.
6. User returns to the project register to verify the imported projects.

### E. Generate a portfolio dossier

1. User opens **Reports**.
2. The portal loads dashboard metrics and project details.
3. User reviews the displayed snapshot.
4. User selects **Print Executive Dossier** and prints or saves using the browser’s print dialog.

### F. Ask the AI assistant

1. User opens the AI assistant globally or from a project detail page.
2. User enters a question.
3. If project-scoped, the server assembles that project’s metadata and extracted document text.
4. If configured, the server sends the prompt and context to Gemini; otherwise it returns the limited local fallback.
5. The UI displays the answer, engine label, and available document names.
6. User verifies any technical or safety-critical statements against the source documents and qualified engineering review.

## 7. Data and audit model

The current relational model contains:

- **Users and user sessions:** account identity and expiring bearer sessions.
- **Projects:** project register and current project details.
- **Documents:** project association, original filename, stored filename/path, category, extracted text, and upload time.
- **Status history:** append-only status changes and acting user.
- **Review history:** append-only review events, notes, and acting user.
- **System settings:** application-level settings, currently including the Gemini key.

The current database is SQLite (`data/portal.db`). The final deployment must define backup, restore, retention, and migration procedures. The application currently seeds a demo administrator and sample projects during database initialization; production deployment must replace this with a safe, explicit setup process.

## 8. Technology stack

### Current implementation

| Layer | Technology |
|---|---|
| User interface | HTML, CSS, vanilla JavaScript; single-page navigation using URL hashes |
| API/backend | Python 3 application using FastAPI |
| Data validation | Pydantic request models |
| Database | SQLite via Python’s built-in `sqlite3` |
| Authentication | Password hashing with PBKDF2-HMAC-SHA256; random bearer tokens stored in the database; seven-day expiry |
| Document processing | PyMuPDF for PDF text, python-docx for DOCX text, built-in text decoding for TXT |
| Spreadsheet import | openpyxl for XLSX; Python `csv` module for CSV |
| AI integration | Google Gemini REST API called with Python’s standard `urllib`; API key can be read from `GEMINI_API_KEY` or the database setting |
| Static/app serving | FastAPI static files and Uvicorn ASGI server |

Pinned Python dependencies in `requirements.txt`: FastAPI 0.103.1, Uvicorn 0.23.2, python-multipart 0.0.6, PyMuPDF 1.23.3, python-docx 0.8.11, and openpyxl 3.1.2.

### Finalized deployment direction

Keep the existing stack for the current single-team MVP. Before production or multi-user expansion, define and implement:

- A production-grade database and migration/backup strategy appropriate to the expected usage.
- HTTPS deployment, secure session storage and revocation, role-based authorization, and password policy.
- Secret management outside the database for API keys and credentials.
- Upload size/type limits, safe file storage, and retention rules.
- Logging, monitoring, recovery, and a tested restore process.

These are launch requirements, not capabilities that the current code already guarantees.

## 9. Non-functional requirements and release gates

1. **Access control:** Every protected operation, including downloads and AI configuration, must verify the user’s permission server-side.
2. **Confidentiality:** Use HTTPS in deployment. Do not expose credentials or API keys in logs, browser storage, reports, or error messages.
3. **File safety:** Set upload-size limits; verify file content against allowed types; store uploads outside executable/public paths; serve them only after authorization.
4. **Data integrity:** Database transactions must keep project updates and corresponding history entries consistent. Imports must be revalidated and atomic or report partial success precisely.
5. **Auditability:** Status and review history must remain append-only, include a reliable timestamp and actor, and be included in backup/retention policy.
6. **AI transparency:** Clearly label model-generated output, disclose external processing, provide available source references, and require human verification for engineering decisions.
7. **Usability:** Provide clear validation and failure messages, empty states, and a usable layout on common desktop and tablet screen sizes.
8. **Operational readiness:** Document environment configuration, startup, database initialization, backups, restore, and supported file types before production use.

## 10. Acceptance criteria

The product is ready for its intended internal MVP when:

- A user can sign in and access only authorized project data and operations.
- Dashboard totals and distributions match the project register.
- The four canonical statuses are handled consistently in the UI, API, imports, and database.
- Review-health buckets follow the specified day thresholds, with completed projects excluded from active aging.
- Search and filters return projects matching the selected project and document criteria.
- Status updates and review records appear in the project timeline with actor and timestamp.
- Supported documents can be uploaded, listed, previewed where extractable, and downloaded only by authorized users.
- Import validation identifies missing/invalid data and duplicates; confirmation revalidates and accurately reports persisted records.
- The printable report reflects the same current project and dashboard data shown in the application.
- AI usage is optional, clearly labeled, and does not imply engineering certification.
- Production secrets, demo access, storage, and backup controls meet the release gates above.

## 11. Known implementation gaps to close before production

The inspected code currently implements the core MVP screens and flows, but the following points need explicit resolution:

- Registration is open to any visitor; there are no roles or per-project permissions.
- The demo login uses a seeded `admin` / `password123` account, and the database seeds sample projects.
- The Gemini key may be stored as plain text in SQLite; the setting is shared application-wide.
- Bearer tokens are kept in browser local storage and there is no server-side logout/revocation endpoint.
- Upload validation accepts some image signatures, while the UI advertises PDF/DOCX/TXT; extension/content consistency and size limits need enforcement. Extraction errors are printed rather than surfaced as a user-visible processing state.
- Extracted text is searched using database `LIKE`; there is no dedicated full-text or semantic index. The AI sends up to 1,500 characters from each associated document, not a relevance-ranked retrieval of the complete document.
- The local AI fallback is a summary/template response, not an actual language model answer.
- The report is browser-printable HTML, not a generated PDF or immutable audit artifact.
- The database bootstrap uses ad hoc `ALTER TABLE` attempts rather than a formal versioned migration system.

These are implementation observations, not claims that the functionality is already complete. They should be prioritized according to the deployment’s data sensitivity and expected users.

## 12. Layman’s explanation

Think of this portal as a shared filing cabinet and status board for OHM projects. The dashboard tells the team how many projects exist and which ones may need a review. The project list lets people find a job quickly. Each project page keeps its notes, status, uploaded files, and a timeline of what happened. A spreadsheet can add many projects at once, but the user gets a chance to check the rows before confirming. The Reports page turns the current register into something printable.

The optional AI assistant is like a helper that can look at the project details and some text extracted from its files, then draft an answer. It is not a qualified engineer, does not understand scanned drawings in this version, and should not be trusted to approve designs or safety decisions. People must check its answers against the real documents.

In short: it helps the team find, track, review, and report project information; it does not run the engineering work or replace human approval.
