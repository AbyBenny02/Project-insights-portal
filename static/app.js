// --- Theme Management ---
const themeToggle = document.getElementById('theme-toggle');
const htmlEl = document.documentElement;
let currentTheme = localStorage.getItem('theme') || 'light';
htmlEl.setAttribute('data-theme', currentTheme);

themeToggle.addEventListener('click', () => {
    currentTheme = currentTheme === 'light' ? 'dark' : 'light';
    htmlEl.setAttribute('data-theme', currentTheme);
    localStorage.setItem('theme', currentTheme);
});

// --- Sidebar Menu Toggle (Amazon Seller Central style) ---
const menuToggleBtn = document.getElementById('menu-toggle');
const sidebarEl = document.getElementById('sidebar');

menuToggleBtn.addEventListener('click', () => {
    sidebarEl.classList.toggle('collapsed');
});

// --- Modals & Drawer Event Listeners ---
const previewModal = document.getElementById('preview-modal');
const reviewModal = document.getElementById('review-modal');
const apiKeyModal = document.getElementById('api-key-modal');
const aiDrawer = document.getElementById('ai-drawer');

document.getElementById('close-modal').addEventListener('click', () => previewModal.close());
if (document.getElementById('close-review-modal')) {
    document.getElementById('close-review-modal').addEventListener('click', () => reviewModal.close());
}
if (document.getElementById('close-drawer')) {
    document.getElementById('close-drawer').addEventListener('click', () => aiDrawer.classList.remove('open'));
}

window.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') {
        if (aiDrawer.classList.contains('open')) aiDrawer.classList.remove('open');
        if (previewModal.open) previewModal.close();
        if (reviewModal && reviewModal.open) reviewModal.close();
        if (apiKeyModal && apiKeyModal.open) apiKeyModal.close();
    }
});

// Top bar AI Search Bar listeners
const topAiQuery = document.getElementById('top-ai-query');
const topAiSubmit = document.getElementById('top-ai-submit');

function triggerTopAi() {
    const q = (topAiQuery.value || '').trim();
    if (!q) return;
    document.getElementById('ai-question').value = q;
    document.getElementById('ai-drawer-title').innerText = 'AI Assistant';
    aiDrawer.classList.add('open');
    submitAI();
}

topAiSubmit.addEventListener('click', triggerTopAi);
topAiQuery.addEventListener('keydown', (e) => {
    if (e.key === 'Enter') triggerTopAi();
});

// --- State & API Helper ---
const API_BASE = '/api';
let activeProjectId = null;
let stagedImportRows = [];
let searchDebounceTimer = null;

// Filter state for Project Register
let currentPillStatus = '';
let currentReviewFilter = '';

function getToken() { return localStorage.getItem('token'); }

function setSession(token, name) {
    localStorage.setItem('token', token);
    localStorage.setItem('username', name);
    document.getElementById('user-badge').innerText = `👤 ${name}`;
    document.getElementById('sidebar').style.display = 'block';
    document.getElementById('logout-btn').style.display = 'inline-block';
    document.getElementById('ai-top-bar').style.display = 'flex';
}

function clearSession() {
    localStorage.clear();
    document.getElementById('user-badge').innerText = '';
    document.getElementById('sidebar').style.display = 'none';
    document.getElementById('logout-btn').style.display = 'none';
    document.getElementById('ai-top-bar').style.display = 'none';
}

async function apiCall(endpoint, method = 'GET', body = null) {
    const headers = { 'Authorization': `Bearer ${getToken()}` };
    if (body && !(body instanceof FormData)) {
        headers['Content-Type'] = 'application/json';
        body = JSON.stringify(body);
    }
    const res = await fetch(`${API_BASE}${endpoint}`, { method, headers, body });
    if (res.status === 401) {
        logout();
        throw new Error('Unauthorized');
    }
    const data = await res.json();
    if (!res.ok) {
        throw new Error(data.detail || data.error || 'Request failed');
    }
    return data;
}

// --- Router ---
window.addEventListener('hashchange', router);

function router() {
    const root = document.getElementById('app-root');
    if (!getToken()) return renderAuthView(root);
    
    const hash = window.location.hash || '#dashboard';
    document.querySelectorAll('.nav-link').forEach(link => {
        link.classList.toggle('active', link.getAttribute('href') === hash);
    });

    if (hash === '#dashboard') renderDashboard(root);
    else if (hash === '#projects') renderProjects(root);
    else if (hash === '#import') renderImportView(root);
    else if (hash.startsWith('#project/')) renderProjectDetails(root, hash.split('/')[1]);
    else if (hash === '#reports') renderReports(root);
    else renderDashboard(root);
}

// Navigation helper with filters
function navigateToFilteredProjects(filterType, filterVal) {
    if (filterType === 'review') {
        currentReviewFilter = filterVal;
        currentPillStatus = '';
    } else if (filterType === 'status') {
        currentPillStatus = filterVal;
        currentReviewFilter = '';
    } else {
        currentPillStatus = '';
        currentReviewFilter = '';
    }
    if (window.location.hash === '#projects') {
        renderProjects(document.getElementById('app-root'));
    } else {
        window.location.hash = '#projects';
    }
}

// --- Auth Views (Login & Register) ---
let authMode = 'login';

function renderAuthView(root) {
    clearSession();
    if (authMode === 'register') {
        root.innerHTML = `
            <div class="card" style="max-width: 420px; margin: 3rem auto;">
                <div style="text-align:center; margin-bottom:1rem;">
                    <img src="/static/ohm_logo.jpg" alt="OHM" style="height:48px; border-radius:6px;">
                    <h2 style="margin:0.5rem 0 0 0;">Create Account</h2>
                    <p style="color:var(--text-secondary); font-size:0.85rem;">Register for OHM Project Insights Workspace</p>
                </div>
                <div id="auth-err" style="color:crimson; margin-bottom:0.75rem; font-size:0.85rem;"></div>
                <input type="text" id="reg-name" placeholder="Full Name (e.g. Aby Benny)" style="width: 100%; margin-bottom:0.75rem;"><br>
                <input type="text" id="reg-user" placeholder="Username" style="width: 100%; margin-bottom:0.75rem;"><br>
                <input type="password" id="reg-pass" placeholder="Password" style="width: 100%; margin-bottom:1rem;"><br>
                <button class="primary" style="width: 100%; margin-bottom:0.75rem;" onclick="register()">Register Account</button>
                <div style="text-align: center; font-size:0.85rem;">
                    Already have an account? <a href="javascript:void(0)" onclick="toggleAuthMode('login')">Log in</a>
                </div>
            </div>
        `;
    } else {
        root.innerHTML = `
            <div class="card" style="max-width: 420px; margin: 3rem auto;">
                <div style="text-align:center; margin-bottom:1rem;">
                    <img src="/static/ohm_logo.jpg" alt="OHM" style="height:48px; border-radius:6px;">
                    <h2 style="margin:0.5rem 0 0 0;">Sign In</h2>
                    <p style="color:var(--text-secondary); font-size:0.85rem;">OHM Project Insights Portal</p>
                </div>
                <div id="auth-err" style="color:crimson; margin-bottom:0.75rem; font-size:0.85rem;"></div>
                <input type="text" id="l-user" placeholder="Username" style="width: 100%; margin-bottom:0.75rem;"><br>
                <input type="password" id="l-pass" placeholder="Password" style="width: 100%; margin-bottom:1rem;"><br>
                <div style="display:flex; gap:0.5rem; margin-bottom:1rem;">
                    <button class="primary" style="flex:1;" onclick="login()">Login</button>
                    <button class="secondary" style="flex:1;" onclick="demoLogin()">Demo Login</button>
                </div>
                <div style="text-align: center; font-size:0.85rem;">
                    Need an account? <a href="javascript:void(0)" onclick="toggleAuthMode('register')">Register here</a>
                </div>
            </div>
        `;
    }
}

function toggleAuthMode(mode) {
    authMode = mode;
    renderAuthView(document.getElementById('app-root'));
}

async function login() {
    const errDiv = document.getElementById('auth-err');
    errDiv.innerText = '';
    const userVal = document.getElementById('l-user').value.trim();
    const passVal = document.getElementById('l-pass').value.trim();
    
    if (!userVal || !passVal) {
        errDiv.innerText = 'Please enter both username and password.';
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/auth/login`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ username: userVal, password: passVal })
        });
        const data = await res.json();
        if (res.ok) {
            setSession(data.token, data.full_name || data.name);
            window.location.hash = '#dashboard';
            router();
        } else {
            errDiv.innerText = data.detail || 'Login failed: Invalid credentials';
        }
    } catch (e) {
        errDiv.innerText = 'Connection error: ' + e.message;
    }
}

async function demoLogin() {
    document.getElementById('l-user').value = 'admin';
    document.getElementById('l-pass').value = 'password123';
    await login();
}

async function register() {
    const errDiv = document.getElementById('auth-err');
    errDiv.innerText = '';
    const fname = document.getElementById('reg-name').value.trim();
    const uname = document.getElementById('reg-user').value.trim();
    const pwd = document.getElementById('reg-pass').value.trim();

    if (!uname || !pwd) {
        errDiv.innerText = 'Username and password are required.';
        return;
    }

    try {
        const res = await fetch(`${API_BASE}/auth/register`, {
            method: 'POST',
            headers: {'Content-Type': 'application/json'},
            body: JSON.stringify({ full_name: fname || uname, username: uname, password: pwd })
        });
        const data = await res.json();
        if (res.ok) {
            alert('Registration successful! Logging you in...');
            setSession(data.token, fname || uname);
            document.getElementById('l-user') ? null : toggleAuthMode('login');
            document.getElementById('l-user').value = uname;
            document.getElementById('l-pass').value = pwd;
            await login();
        } else {
            errDiv.innerText = data.detail || 'Registration failed.';
        }
    } catch (e) {
        errDiv.innerText = 'Connection error: ' + e.message;
    }
}

function logout() {
    clearSession();
    window.location.hash = '';
    router();
}
document.getElementById('logout-btn').addEventListener('click', logout);

// --- SVG Pie Chart Generator ---
function createSvgPieChart(dataSlices, size = 180) {
    const total = dataSlices.reduce((sum, s) => sum + s.value, 0);
    if (total === 0) {
        return `<div style="text-align:center; padding:2rem; color:var(--text-secondary); font-size:0.85rem;">No data available</div>`;
    }

    const radius = size / 2;
    const center = radius;
    let accumulatedAngle = 0;
    const paths = [];

    // If only one non-zero slice, render full circle
    const nonZero = dataSlices.filter(s => s.value > 0);
    if (nonZero.length === 1) {
        return `
            <svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
                <circle cx="${center}" cy="${center}" r="${radius - 10}" fill="${nonZero[0].color}" />
                <circle cx="${center}" cy="${center}" r="${radius - 35}" fill="var(--bg-surface)" />
            </svg>
        `;
    }

    dataSlices.forEach(slice => {
        if (slice.value === 0) return;
        const sliceAngle = (slice.value / total) * 2 * Math.PI;
        const startAngle = accumulatedAngle;
        const endAngle = startAngle + sliceAngle;
        accumulatedAngle = endAngle;

        const x1 = center + (radius - 10) * Math.sin(startAngle);
        const y1 = center - (radius - 10) * Math.cos(startAngle);
        const x2 = center + (radius - 10) * Math.sin(endAngle);
        const y2 = center - (radius - 10) * Math.cos(endAngle);

        const largeArc = sliceAngle > Math.PI ? 1 : 0;
        const pathData = `M ${center} ${center} L ${x1} ${y1} A ${radius - 10} ${radius - 10} 0 ${largeArc} 1 ${x2} ${y2} Z`;

        paths.push(`<path d="${pathData}" fill="${slice.color}" stroke="var(--bg-surface)" stroke-width="2"><title>${slice.label}: ${slice.value} (${Math.round((slice.value / total) * 100)}%)</title></path>`);
    });

    return `
        <svg width="${size}" height="${size}" viewBox="0 0 ${size} ${size}">
            ${paths.join('')}
            <!-- Donut hole -->
            <circle cx="${center}" cy="${center}" r="${radius - 40}" fill="var(--bg-surface)" />
            <text x="${center}" y="${center + 5}" text-anchor="middle" font-size="16" font-weight="700" fill="var(--text-primary)">${total}</text>
        </svg>
    `;
}

// --- Overview Dashboard View ---
async function renderDashboard(root) {
    try {
        const data = await apiCall('/dashboard');
        
        // Status Distribution Pie Slices
        const statusColors = {
            'Completed': '#10B981',
            'In progress': '#3B82F6',
            'Not started': '#64748B',
            'On hold': '#F59E0B'
        };
        const statusSlices = (data.status_distribution || []).map(s => ({
            label: s.status,
            value: s.count,
            color: statusColors[s.status] || '#6366F1'
        }));

        // Review Aging Pie Slices (Non-Completed Only)
        const reviewSlices = [
            { label: 'Up to Date (< 7d)', value: data.review_aging['Up to Date'] || 0, color: '#22C55E' },
            { label: 'Review Due Soon (7-14d)', value: data.review_aging['Review Due Soon'] || 0, color: '#F97316' },
            { label: 'Overdue (> 14d)', value: data.review_aging['Overdue'] || 0, color: '#EF4444' },
            { label: 'Review Date Missing', value: data.review_aging['Review Date Missing'] || 0, color: '#94A3B8' }
        ];

        // Status List Items
        const statusListHtml = statusSlices.map(s => `
            <div class="legend-item">
                <span><span class="legend-dot" style="background:${s.color};"></span><b>${s.label}</b></span>
                <span class="badge" style="background:${s.color}20; color:${s.color}; font-weight:700;">${s.value}</span>
            </div>
        `).join('') || '<p style="color:var(--text-secondary);">No project data available.</p>';

        // Review Aging List Items
        const reviewListHtml = reviewSlices.map(r => `
            <div class="legend-item">
                <span><span class="legend-dot" style="background:${r.color};"></span>${r.label}</span>
                <span class="badge" style="background:${r.color}20; color:${r.color}; font-weight:700;">${r.value}</span>
            </div>
        `).join('');

        root.innerHTML = `
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:1.25rem;">
                <div>
                    <h2 style="margin:0; font-size:1.6rem; letter-spacing:-0.01em;">Executive Dashboard</h2>
                    <p style="margin:0.25rem 0 0 0; color:var(--text-secondary); font-size:0.9rem;">
                        Real-time project inventory, panel review aging & engineering compliance metrics.
                    </p>
                </div>
                <button class="primary" onclick="window.location.hash='#projects'">View All Projects →</button>
            </div>

            <!-- Top Interactive Redirection Cards -->
            <div class="grid-5" style="margin-bottom:1.5rem;">
                <div class="card metric-card" style="border-left-color: var(--accent);" onclick="navigateToFilteredProjects('all', '')" title="Click to view all projects">
                    <h4 style="margin:0; color:var(--text-secondary); font-size:0.85rem;">Total Projects</h4>
                    <h1 style="margin: 0.5rem 0 0 0; font-size:2.2rem; color:var(--text-primary);">${data.total}</h1>
                </div>

                <div class="card metric-card" style="border-left-color: #22C55E;" onclick="navigateToFilteredProjects('review', 'up_to_date')" title="Click to view Up to Date projects (< 7d)">
                    <h4 style="margin:0; color:var(--text-secondary); font-size:0.85rem;">Up to Date (< 7 days)</h4>
                    <h1 style="margin: 0.5rem 0 0 0; font-size:2.2rem; color:#22C55E;">${data.review_aging['Up to Date']}</h1>
                </div>

                <div class="card metric-card" style="border-left-color: #F97316;" onclick="navigateToFilteredProjects('review', 'due_soon')" title="Click to view Review Due Soon projects (7-14d)">
                    <h4 style="margin:0; color:var(--text-secondary); font-size:0.85rem;">Review Due Soon (7-14d)</h4>
                    <h1 style="margin: 0.5rem 0 0 0; font-size:2.2rem; color:#F97316;">${data.review_aging['Review Due Soon']}</h1>
                </div>

                <div class="card metric-card" style="border-left-color: #EF4444;" onclick="navigateToFilteredProjects('review', 'overdue')" title="Click to view Overdue projects (> 14d)">
                    <h4 style="margin:0; color:var(--text-secondary); font-size:0.85rem;">Overdue (> 14 days)</h4>
                    <h1 style="margin: 0.5rem 0 0 0; font-size:2.2rem; color:#EF4444;">${data.review_aging['Overdue']}</h1>
                </div>

                <div class="card metric-card" style="border-left-color: #94A3B8;" onclick="navigateToFilteredProjects('review', 'missing')" title="Click to view projects with missing review dates">
                    <h4 style="margin:0; color:var(--text-secondary); font-size:0.85rem;">Review Date Missing</h4>
                    <h1 style="margin: 0.5rem 0 0 0; font-size:2.2rem; color:#64748B;">${data.review_aging['Review Date Missing']}</h1>
                </div>
            </div>

            <!-- Two Interactive Pie Charts with Expanded Data -->
            <div class="grid-2">
                <!-- Project Status Pie Chart -->
                <div class="card">
                    <h3 style="margin-top:0; font-size:1.1rem;">Project Status Distribution</h3>
                    <p style="color:var(--text-secondary); font-size:0.82rem; margin-top:0;">Breakdown by operational workflow state.</p>
                    <div class="chart-wrapper">
                        ${createSvgPieChart(statusSlices, 190)}
                    </div>
                    <div class="chart-legend">
                        ${statusListHtml}
                    </div>
                </div>

                <!-- Review Health Pie Chart -->
                <div class="card">
                    <h3 style="margin-top:0; font-size:1.1rem;">Review Status Breakdown</h3>
                    <p style="color:var(--text-secondary); font-size:0.82rem; margin-top:0;">Audit timeliness for all active (non-completed) projects.</p>
                    <div class="chart-wrapper">
                        ${createSvgPieChart(reviewSlices, 190)}
                    </div>
                    <div class="chart-legend">
                        ${reviewListHtml}
                    </div>
                </div>
            </div>
        `;
    } catch (e) {
        root.innerHTML = `<div class="card"><p style="color:crimson;">Failed to load dashboard: ${e.message}</p></div>`;
    }
}

// --- Project Register View & Advanced Search ---
async function renderProjects(root) {
    try {
        const queryParams = new URLSearchParams();
        if (currentPillStatus) queryParams.set('status', currentPillStatus);
        if (currentReviewFilter) queryParams.set('review_status', currentReviewFilter);

        const projects = await apiCall(`/projects?${queryParams.toString()}`);

        const pillStatuses = ['All Projects', 'Completed', 'In progress', 'Not started', 'On hold'];

        const pillsHtml = pillStatuses.map(status => {
            const isAll = status === 'All Projects';
            const isActive = isAll ? (!currentPillStatus) : (currentPillStatus.toLowerCase() === status.toLowerCase());
            return `<button class="pill-btn ${isActive ? 'active' : ''}" onclick="filterByPillStatus('${isAll ? '' : status}')">${status}</button>`;
        }).join('');

        root.innerHTML = `
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:0.75rem;">
                <div>
                    <h2 style="margin:0; font-size:1.5rem;">Projects</h2>
                    <p style="margin:0.25rem 0 0 0; color:var(--text-secondary); font-size:0.88rem;">Search, filter, and track registered projects across all clients.</p>
                </div>
                <button class="primary" onclick="importView()">📥 Import CSV / XLSX</button>
            </div>

            <!-- Quick Filter Pills -->
            <div class="filter-pills">
                ${pillsHtml}
            </div>

            <!-- Search and Filter Bar -->
            <div class="card" style="padding: 1.25rem;">
                <div style="display:flex; gap:0.75rem; align-items:flex-end; flex-wrap:wrap;">
                    <div style="flex:2; min-width:240px;">
                        <label style="font-size:0.8rem; font-weight:600; color:var(--text-secondary); display:block; margin-bottom:4px;">Search in projects</label>
                        <input type="text" id="search-box" placeholder="Client name, project name, type or ID" style="width:100%;" onkeyup="onSearchInputKey(event)">
                    </div>

                    <div style="flex:1; min-width:140px;">
                        <label style="font-size:0.8rem; font-weight:600; color:var(--text-secondary); display:block; margin-bottom:4px;">Status</label>
                        <select id="status-filter" style="width:100%;" onchange="runFilters()">
                            <option value="">Any status</option>
                            <option value="Completed" ${currentPillStatus === 'Completed' ? 'selected' : ''}>Completed</option>
                            <option value="In progress" ${currentPillStatus === 'In progress' ? 'selected' : ''}>In progress</option>
                            <option value="Not started" ${currentPillStatus === 'Not started' ? 'selected' : ''}>Not started</option>
                            <option value="On hold" ${currentPillStatus === 'On hold' ? 'selected' : ''}>On hold</option>
                        </select>
                    </div>

                    <div style="flex:1; min-width:140px;">
                        <label style="font-size:0.8rem; font-weight:600; color:var(--text-secondary); display:block; margin-bottom:4px;">Project type</label>
                        <select id="type-filter" style="width:100%;" onchange="runFilters()">
                            <option value="">Any type</option>
                            <option value="MCC Panel">MCC Panel</option>
                            <option value="APFC Panel">APFC Panel</option>
                            <option value="LT Panel">LT Panel</option>
                            <option value="Distribution Panel">Distribution Panel</option>
                            <option value="PCC Panel">PCC Panel</option>
                            <option value="Renewables">Renewables</option>
                            <option value="Infrastructure">Infrastructure</option>
                            <option value="General">General</option>
                        </select>
                    </div>

                    <div style="flex:1; min-width:150px;">
                        <label style="font-size:0.8rem; font-weight:600; color:var(--text-secondary); display:block; margin-bottom:4px;">Review status</label>
                        <select id="review-filter" style="width:100%;" onchange="runFilters()">
                            <option value="">Any review status</option>
                            <option value="up_to_date" ${currentReviewFilter === 'up_to_date' ? 'selected' : ''}>Up to date (< 7d)</option>
                            <option value="due_soon" ${currentReviewFilter === 'due_soon' ? 'selected' : ''}>Review due soon (7-14d)</option>
                            <option value="overdue" ${currentReviewFilter === 'overdue' ? 'selected' : ''}>Overdue (> 14d)</option>
                            <option value="missing" ${currentReviewFilter === 'missing' ? 'selected' : ''}>Review date missing</option>
                        </select>
                    </div>

                    <div style="display:flex; gap:0.5rem;">
                        <button class="primary" onclick="runFilters()">Search</button>
                        <button class="secondary" onclick="clearAllFilters()">Clear</button>
                    </div>
                </div>

                <!-- Collapsible Advanced Filters -->
                <div style="margin-top:0.75rem;">
                    <span class="advanced-filter-toggle" onclick="toggleAdvancedFilters()" style="cursor:pointer; font-size:0.85rem; color:var(--accent);">
                        <span id="adv-arrow">▼</span> ⚙️ Advanced Filters (Filter by project, document category, or filename)
                    </span>

                    <div id="adv-filter-box" class="advanced-filter-content">
                        <div style="display:grid; grid-template-columns: 1fr 1fr; gap:1rem; margin-bottom:1rem;">
                            <div>
                                <label style="font-size:0.8rem; color:var(--text-secondary); display:block; margin-bottom:4px;">Limit to One Project (ID or Name)</label>
                                <input type="text" id="adv-project" placeholder="Type client name, project name, or ID..." style="width:100%;" onkeyup="onSearchInputKey(event)">
                            </div>
                            <div>
                                <label style="font-size:0.8rem; color:var(--text-secondary); display:block; margin-bottom:4px;">Client Name</label>
                                <input type="text" id="adv-client" placeholder="e.g. Bharat Auto or Alpha" style="width:100%;" onkeyup="onSearchInputKey(event)">
                            </div>
                        </div>

                        <div class="card" style="background:rgba(0,0,0,0.015); margin-bottom:0; padding:1rem;">
                            <h4 style="margin:0 0 0.5rem 0; font-size:0.85rem; color:var(--text-secondary);">Document Filters</h4>
                            <div style="display:grid; grid-template-columns: 1fr 1fr 1fr; gap:0.75rem;">
                                <div>
                                    <label style="font-size:0.78rem; color:var(--text-secondary); display:block; margin-bottom:3px;">File name contains</label>
                                    <input type="text" id="adv-doc-name" placeholder="e.g. SLD or Quotation" style="width:100%; font-size:0.85rem;" onkeyup="onSearchInputKey(event)">
                                </div>
                                <div>
                                    <label style="font-size:0.78rem; color:var(--text-secondary); display:block; margin-bottom:3px;">Description contains</label>
                                    <input type="text" id="adv-doc-desc" placeholder="e.g. technical spec" style="width:100%; font-size:0.85rem;" onkeyup="onSearchInputKey(event)">
                                </div>
                                <div>
                                    <label style="font-size:0.78rem; color:var(--text-secondary); display:block; margin-bottom:3px;">Specific text inside document</label>
                                    <input type="text" id="adv-doc-text" placeholder="e.g. 630A ACB or 400V" style="width:100%; font-size:0.85rem;" onkeyup="onSearchInputKey(event)">
                                </div>
                            </div>
                        </div>
                    </div>
                </div>
            </div>

            <!-- Project Register Table matching User Spec -->
            <div class="card" style="padding: 0.5rem 1rem;">
                <table>
                    <thead>
                        <tr>
                            <th>PROJECT ID</th>
                            <th>PROJECT NAME</th>
                            <th>CLIENT</th>
                            <th>TYPE</th>
                            <th>STATUS</th>
                            <th>LAST REVIEWED</th>
                            <th style="text-align:center;">DOCS</th>
                            <th>ACTION</th>
                        </tr>
                    </thead>
                    <tbody id="proj-table-body">
                        ${renderProjectTableRows(projects)}
                    </tbody>
                </table>
            </div>
        `;
    } catch (e) {
        root.innerHTML = `<div class="card"><p style="color:crimson;">Failed to load projects: ${e.message}</p></div>`;
    }
}

function filterByPillStatus(status) {
    currentPillStatus = status;
    runFilters();
}

function toggleAdvancedFilters() {
    const box = document.getElementById('adv-filter-box');
    const arrow = document.getElementById('adv-arrow');
    box.classList.toggle('open');
    arrow.innerText = box.classList.contains('open') ? '▲' : '▼';
}

function onSearchInputKey(e) {
    if (e.key === 'Enter') {
        runFilters();
    } else {
        clearTimeout(searchDebounceTimer);
        searchDebounceTimer = setTimeout(runFilters, 350);
    }
}

async function runFilters() {
    const query = (document.getElementById('search-box')?.value || '').trim();
    const statusVal = document.getElementById('status-filter')?.value || currentPillStatus || '';
    const typeVal = document.getElementById('type-filter')?.value || '';
    const reviewVal = document.getElementById('review-filter')?.value || currentReviewFilter || '';
    
    // Advanced inputs
    const advProject = (document.getElementById('adv-project')?.value || '').trim();
    const advClient = (document.getElementById('adv-client')?.value || '').trim();
    const advDocName = (document.getElementById('adv-doc-name')?.value || '').trim();
    const advDocText = (document.getElementById('adv-doc-text')?.value || '').trim();

    const q = advProject || query;
    const client = advClient;

    const params = new URLSearchParams();
    if (q) params.set('q', q);
    if (statusVal) params.set('status', statusVal);
    if (typeVal) params.set('project_type', typeVal);
    if (reviewVal) params.set('review_status', reviewVal);
    if (client) params.set('client_name', client);
    if (advDocName) params.set('doc_filename', advDocName);
    if (advDocText) params.set('doc_text', advDocText);

    try {
        const projects = await apiCall(`/projects?${params.toString()}`);
        const tbody = document.getElementById('proj-table-body');
        if (tbody) {
            tbody.innerHTML = renderProjectTableRows(projects);
        }
    } catch (e) {
        console.error('Filter execution failed:', e);
    }
}

function clearAllFilters() {
    currentPillStatus = '';
    currentReviewFilter = '';
    renderProjects(document.getElementById('app-root'));
}

// Table Rows formatter according to Point 7
function renderProjectTableRows(projects) {
    if (!projects || projects.length === 0) {
        return `<tr><td colspan="8" style="text-align:center; color:var(--text-secondary); padding:2rem;">No matching projects found.</td></tr>`;
    }

    return projects.map(p => {
        // Status Badge Styling
        const st = (p.status || '').toLowerCase();
        let statusBadgeClass = 'badge-gray';
        if (st === 'completed') statusBadgeClass = 'badge-green';
        else if (st === 'in progress') statusBadgeClass = 'badge-blue';
        else if (st === 'on hold') statusBadgeClass = 'badge-orange';

        // Last Reviewed Date & Relative Badge
        let lastRevDateStr = '—';
        let reviewBadgeHtml = '';

        if (st === 'completed') {
            if (p.last_reviewed_at) {
                lastRevDateStr = formatDate(p.last_reviewed_at);
            }
            reviewBadgeHtml = `<span class="review-pill" style="color:var(--text-secondary); background:rgba(0,0,0,0.03);">Completed</span>`;
        } else {
            if (p.last_reviewed_at) {
                lastRevDateStr = formatDate(p.last_reviewed_at);
                const rKey = p.review_status_key;
                if (rKey === 'up_to_date') {
                    reviewBadgeHtml = `<span class="review-pill review-pill-green">${p.review_status_label}</span>`;
                } else if (rKey === 'due_soon') {
                    reviewBadgeHtml = `<span class="review-pill review-pill-orange">${p.review_status_label}</span>`;
                } else {
                    reviewBadgeHtml = `<span class="review-pill review-pill-red">${p.review_status_label}</span>`;
                }
            } else {
                lastRevDateStr = '—';
                reviewBadgeHtml = `<span class="review-pill review-pill-missing">Review date missing</span>`;
            }
        }

        const docCount = p.doc_count !== undefined ? p.doc_count : 0;

        return `
            <tr>
                <td><a href="#project/${p.project_id}" style="color:var(--accent); font-weight:700; text-decoration:none;">${p.project_id}</a></td>
                <td><a href="#project/${p.project_id}" style="color:var(--text-primary); text-decoration:none; font-weight:600;">${p.project_name}</a></td>
                <td>${p.client_name}</td>
                <td><span style="font-weight:500;">${p.project_type || 'General'}</span></td>
                <td><span class="badge ${statusBadgeClass}">${p.status}</span></td>
                <td>
                    <div>${lastRevDateStr}</div>
                    <div>${reviewBadgeHtml}</div>
                </td>
                <td style="text-align:center;">
                    <span style="font-weight:700; color:${docCount > 0 ? 'var(--text-primary)' : 'var(--text-secondary)'};">${docCount}</span>
                </td>
                <td>
                    <a href="#project/${p.project_id}" style="color:var(--accent); font-weight:600; text-decoration:none;">Inspect →</a>
                </td>
            </tr>
        `;
    }).join('');
}

function formatDate(dateStr) {
    if (!dateStr) return '—';
    try {
        const clean = String(dateStr).replace('T', ' ').split(' ')[0];
        const parts = clean.split('-');
        if (parts.length === 3) {
            const months = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec'];
            const m = parseInt(parts[1], 10) - 1;
            return `${parts[2]} ${months[m]} ${parts[0]}`;
        }
        return dateStr;
    } catch {
        return dateStr;
    }
}

// --- Import CSV / XLSX View (Point 5) ---
function importView() {
    window.location.hash = '#import';
}

function renderImportView(root) {
    stagedImportRows = [];
    root.innerHTML = `
        <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:1rem;">
            <div>
                <h2 style="margin:0; font-size:1.6rem;">Import Projects</h2>
                <p style="margin:0.25rem 0 0 0; color:var(--text-secondary); font-size:0.9rem;">
                    Batch import project registers from CSV or Excel with instant validation and error checking.
                </p>
            </div>
            <button class="secondary" onclick="window.location.hash='#projects'">← Back to Projects</button>
        </div>

        <div class="card" style="padding:1.5rem;">
            <p style="margin-top:0; font-size:0.95rem; line-height:1.5;">
                Choose a project register as a <b>.csv</b> or <b>.xlsx</b> file. You will see a preview first; nothing is saved until you confirm.
            </p>
            <p style="color:var(--text-secondary); font-size:0.85rem; margin-bottom:1.25rem;">
                Required columns: <b>Project ID</b>, <b>Project Name</b>, <b>Client Name</b>, <b>Project Type</b>, <b>Status</b> (Completed, In progress, Not started, or On hold). Optional: <b>Last Reviewed At</b> (use YYYY-MM-DD; leave blank if unknown), <b>Comments</b> (What is this project all about). Existing projects are never overwritten.
            </p>
            
            <label style="font-weight:600; display:block; margin-bottom:0.4rem; font-size:0.9rem;">Project register file</label>
            <div style="display:flex; gap:1rem; align-items:center;">
                <input type="file" id="import-file-input" accept=".csv, .xlsx" style="max-width:400px;">
            </div>

            <div style="margin-top:1rem;">
                <button class="primary" style="background:#2563EB; padding: 0.55rem 1.25rem; font-size:0.9rem;" onclick="previewImportFile()">Check file</button>
            </div>
            
            <div id="import-preview-status" style="margin-top:1rem;"></div>
        </div>

        <div id="import-preview-results"></div>
    `;
}

async function previewImportFile() {
    const fileInput = document.getElementById('import-file-input');
    const statusDiv = document.getElementById('import-preview-status');
    const resultsDiv = document.getElementById('import-preview-results');

    if (!fileInput || !fileInput.files[0]) {
        alert('Please choose a .csv or .xlsx file first.');
        return;
    }

    statusDiv.innerHTML = '<span style="color:var(--text-secondary);">Validating spreadsheet structure...</span>';
    resultsDiv.innerHTML = '';

    const fd = new FormData();
    fd.append('file', fileInput.files[0]);

    try {
        const res = await apiCall('/import/preview', 'POST', fd);
        stagedImportRows = res.valid_rows || [];
        const errors = res.errors || [];

        let errorNotice = '';
        if (errors.length > 0) {
            errorNotice = `
                <div class="card" style="border-left: 4px solid #ef4444;">
                    <h4 style="margin-top:0; color:#ef4444;">Validation Notices (${errors.length})</h4>
                    <ul style="margin-bottom:0; font-size:0.85rem; color:#ef4444;">
                        ${errors.map(err => `<li>${err}</li>`).join('')}
                    </ul>
                </div>
            `;
        }

        statusDiv.innerHTML = `
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <span>✅ <b>${stagedImportRows.length}</b> valid row(s) ready for import.</span>
                ${stagedImportRows.length > 0 ? `<button class="primary" onclick="confirmImport()">Confirm & Import All (${stagedImportRows.length})</button>` : ''}
            </div>
        `;

        resultsDiv.innerHTML = `
            ${errorNotice}
            <div class="card">
                <h3>Validated Import Rows</h3>
                <table>
                    <thead>
                        <tr><th>ID</th><th>Project Name</th><th>Client</th><th>Type</th><th>Status</th><th>Last Review</th><th>Comments</th></tr>
                    </thead>
                    <tbody>
                        ${stagedImportRows.map(r => `
                            <tr>
                                <td><b>${r.project_id}</b></td>
                                <td>${r.project_name}</td>
                                <td>${r.client_name}</td>
                                <td>${r.project_type}</td>
                                <td><span class="badge badge-blue">${r.status}</span></td>
                                <td>${r.last_reviewed_at || '—'}</td>
                                <td><small style="color:var(--text-secondary);">${r.comments || '—'}</small></td>
                            </tr>
                        `).join('')}
                    </tbody>
                </table>
            </div>
        `;
    } catch (e) {
        statusDiv.innerHTML = `<span style="color:crimson;">❌ ${e.message}</span>`;
    }
}

async function confirmImport() {
    if (!stagedImportRows || stagedImportRows.length === 0) {
        alert('No valid rows to import.');
        return;
    }
    try {
        const res = await apiCall('/import/confirm', 'POST', { valid_rows: stagedImportRows });
        alert(res.message || 'Import successful!');
        window.location.hash = '#projects';
    } catch (e) {
        alert('Import confirmation failed: ' + e.message);
    }
}

// --- Project Details View ---
async function renderProjectDetails(root, pid) {
    activeProjectId = pid;
    try {
        const [projects, timeline, documents] = await Promise.all([
            apiCall(`/projects?q=${encodeURIComponent(pid)}`),
            apiCall(`/projects/${encodeURIComponent(pid)}/timeline`),
            apiCall(`/projects/${encodeURIComponent(pid)}/documents`)
        ]);

        const project = projects.find(p => p.project_id === pid) || {
            project_id: pid,
            project_name: 'Project ' + pid,
            client_name: 'Unknown Client',
            status: 'Not started',
            project_type: 'General',
            last_reviewed_at: null,
            comments: ''
        };

        const docsTableRows = documents.length > 0 ? documents.map(d => `
            <tr>
                <td><b>${d.original_filename}</b></td>
                <td><span class="badge badge-blue">${d.category}</span></td>
                <td>${d.char_count ? `${d.char_count} chars` : 'None'}</td>
                <td>${(d.uploaded_at || '').split('T')[0] || 'Recently'}</td>
                <td>
                    <button class="secondary" style="padding:2px 8px; font-size:0.8rem;" onclick="showDocumentPreview(${d.document_id})">Preview Text</button>
                    <button class="primary" style="padding:2px 8px; font-size:0.8rem; margin-left:4px;" onclick="downloadDocFile(${d.document_id}, '${d.original_filename}')">Download</button>
                </td>
            </tr>
        `).join('') : `<tr><td colspan="5" style="text-align:center; color:var(--text-secondary); padding:1.25rem;">No technical documents uploaded yet.</td></tr>`;

        const timelineList = timeline.length > 0 ? timeline.map(t => {
            const dateStr = (t.ts || '').split(' ')[0] || (t.ts || '').split('T')[0] || 'Recent';
            let icon = '📌';
            if (t.type === 'review') icon = '📝';
            else if (t.type === 'document') icon = '📄';
            return `<li style="margin-bottom:0.6rem;"><b>${dateStr}</b>: ${icon} ${t.desc}</li>`;
        }).join('') : `<li style="color:var(--text-secondary);">No history recorded yet.</li>`;

        root.innerHTML = `
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:1rem;">
                <div>
                    <h2 style="margin:0;">${project.project_name} <small style="color:var(--text-secondary); font-size:1rem;">(${project.project_id})</small></h2>
                    <p style="margin:0.25rem 0 0 0; color:var(--text-secondary);">
                        Client: <b>${project.client_name}</b> | Sector: <b>${project.project_type}</b> | Last Reviewed: <b>${project.last_reviewed_at || 'Never'}</b>
                    </p>
                    ${project.comments ? `<p style="margin:0.25rem 0 0 0; font-size:0.85rem; color:var(--text-secondary);">Notes: <i>${project.comments}</i></p>` : ''}
                </div>
                <div>
                    <button class="secondary" onclick="window.location.hash='#projects'">← Back to Register</button>
                    <button class="primary" onclick="openProjectAi('${pid}')">🤖 Ask AI</button>
                </div>
            </div>

            <!-- Action Controls (Status Update & Review Recording) -->
            <div class="card" style="display:flex; flex-wrap:wrap; gap:1.5rem; align-items:center; justify-content:space-between;">
                <div style="display:flex; align-items:center; gap:0.75rem;">
                    <label><strong>Current Status:</strong></label>
                    <select id="update-status-val">
                        <option value="Completed" ${project.status === 'Completed' ? 'selected' : ''}>Completed</option>
                        <option value="In progress" ${project.status === 'In progress' ? 'selected' : ''}>In progress</option>
                        <option value="Not started" ${project.status === 'Not started' ? 'selected' : ''}>Not started</option>
                        <option value="On hold" ${project.status === 'On hold' ? 'selected' : ''}>On hold</option>
                    </select>
                    <button class="primary" onclick="updateProjectStatus('${pid}')">Update Status</button>
                </div>
                <div>
                    <button class="secondary" onclick="openReviewModal('${pid}')">📝 Record Milestone Review</button>
                </div>
            </div>

            <div class="grid-2">
                <!-- Documents & Upload (Point 8 Download Fixed) -->
                <div>
                    <div class="card">
                        <h3 style="margin-top:0;">Upload Specification Document</h3>
                        <p style="color:var(--text-secondary); font-size:0.85rem; margin-top:0;">
                            Supports PDF, DOCX, TXT. Text is indexed for the AI assistant and instant preview.
                        </p>
                        <div style="display:flex; gap:0.5rem; align-items:center; margin-top:0.75rem; flex-wrap:wrap;">
                            <input type="file" id="doc-file" style="flex:1;">
                            <select id="doc-cat" style="width:140px;">
                                <option value="SLD">SLD Diagram</option>
                                <option value="Quotation">Quotation</option>
                                <option value="Specification">Specification</option>
                                <option value="Compliance">Compliance</option>
                            </select>
                            <button class="primary" onclick="uploadDoc()">Upload & Index</button>
                        </div>
                    </div>

                    <div class="card">
                        <h3 style="margin-top:0;">Project Documents Register</h3>
                        <table>
                            <thead>
                                <tr><th>Document Name</th><th>Category</th><th>Indexed</th><th>Uploaded</th><th>Actions</th></tr>
                            </thead>
                            <tbody>${docsTableRows}</tbody>
                        </table>
                    </div>
                </div>

                <!-- Unified Timeline -->
                <div class="card">
                    <h3 style="margin-top:0;">Unified Timeline</h3>
                    <ul style="padding-left:1.2rem; margin-bottom:1rem; max-height:450px; overflow-y:auto;">
                        ${timelineList}
                    </ul>
                </div>
            </div>
        `;
    } catch (e) {
        root.innerHTML = `<div class="card"><p style="color:crimson;">Failed to load project details: ${e.message}</p></div>`;
    }
}

// Update status
async function updateProjectStatus(pid) {
    const newStatus = document.getElementById('update-status-val').value;
    try {
        await apiCall(`/projects/${encodeURIComponent(pid)}/status`, 'POST', { status: newStatus });
        alert(`Status updated to '${newStatus}'`);
        renderProjectDetails(document.getElementById('app-root'), pid);
    } catch (e) {
        alert('Failed to update status: ' + e.message);
    }
}

// Project Review Modal
let reviewingPid = null;
function openReviewModal(pid) {
    reviewingPid = pid;
    document.getElementById('review-notes-input').value = '';
    reviewModal.showModal();
}

async function submitProjectReview() {
    if (!reviewingPid) return;
    const notes = document.getElementById('review-notes-input').value.trim();
    try {
        await apiCall(`/projects/${encodeURIComponent(reviewingPid)}/review`, 'POST', { notes });
        reviewModal.close();
        alert('✅ Review milestone recorded successfully!');
        renderProjectDetails(document.getElementById('app-root'), reviewingPid);
    } catch (e) {
        alert('Failed to record review: ' + e.message);
    }
}

// Document Upload
async function uploadDoc() {
    const fileEl = document.getElementById('doc-file');
    const catEl = document.getElementById('doc-cat');
    const file = fileEl?.files[0];
    const cat = catEl?.value || 'Specification';

    if (!file) {
        alert('Please select a file to upload.');
        return;
    }

    const fd = new FormData();
    fd.append('file', file);
    fd.append('category', cat);
    fd.append('project_id', activeProjectId);

    try {
        const res = await apiCall('/documents/upload', 'POST', fd);
        alert(res.message || 'Document uploaded & indexed!');
        fileEl.value = '';
        renderProjectDetails(document.getElementById('app-root'), activeProjectId);
    } catch (e) {
        alert('Upload failed: ' + e.message);
    }
}

// Document Preview
async function showDocumentPreview(docId) {
    try {
        const doc = await apiCall(`/documents/${docId}/preview`);
        document.getElementById('modal-title').innerText = `Preview: ${doc.original_filename}`;
        const previewContent = doc.extracted_text && doc.extracted_text.trim()
            ? `<pre class="doc-content">${doc.extracted_text}</pre>`
            : `<p style="color:var(--text-secondary);">No extracted text available for this file type or file is empty.</p>`;

        document.getElementById('modal-content').innerHTML = `
            <div style="margin-bottom:0.75rem; font-size:0.85rem; color:var(--text-secondary);">
                Category: <b>${doc.category}</b> | Project: <b>${doc.project_id}</b>
            </div>
            ${previewContent}
        `;
        previewModal.showModal();
    } catch (e) {
        alert('Failed to load preview: ' + e.message);
    }
}

// Point 8: Direct Document Download Fix
function downloadDocFile(docId, filename) {
    const token = getToken();
    const downloadUrl = `/api/documents/${docId}/download?token=${encodeURIComponent(token)}`;
    const a = document.createElement('a');
    a.href = downloadUrl;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
}

// --- AI Assistant Interactions (Point 2) ---
function openProjectAi(pid) {
    activeProjectId = pid;
    document.getElementById('ai-drawer-title').innerText = `Ask Project: ${pid}`;
    aiDrawer.classList.add('open');
}

function openApiKeyModal() {
    apiCall('/ai/config').then(res => {
        const st = document.getElementById('gemini-key-status');
        if (res.is_configured) {
            st.innerHTML = `<span style="color:#16a34a;">✅ Connected (${res.masked_key})</span>`;
        } else {
            st.innerHTML = `<span style="color:var(--text-secondary);">Not configured. Live Google Gemini API is ready to connect.</span>`;
        }
        apiKeyModal.showModal();
    });
}

async function saveGeminiApiKey() {
    const key = document.getElementById('gemini-key-input').value.trim();
    if (!key) {
        alert('Please enter a valid Google AI Studio API key.');
        return;
    }
    try {
        await apiCall('/ai/config', 'POST', { gemini_api_key: key });
        alert('✅ Google Gemini API key saved successfully!');
        apiKeyModal.close();
    } catch (e) {
        alert('Failed to save key: ' + e.message);
    }
}

async function askAI(qText) {
    document.getElementById('ai-question').value = qText;
}

async function submitAI() {
    const qEl = document.getElementById('ai-question');
    const respDiv = document.getElementById('ai-response');
    const question = qEl.value.trim();

    if (!question) {
        alert('Please enter a question.');
        return;
    }

    respDiv.innerHTML = '<span style="color:var(--text-secondary);">Querying AI model & indexed project specs...</span>';

    try {
        const res = await apiCall('/ai/ask', 'POST', {
            project_id: activeProjectId,
            question: question
        });
        const citationsHtml = res.citations && res.citations.length > 0 
            ? `<div style="margin-top:0.5rem; font-size:0.8rem; color:var(--text-secondary);"><b>Sources:</b> ${res.citations.join(', ')}</div>` 
            : '';

        const engineBadge = res.engine 
            ? `<span class="badge" style="background:rgba(37,99,235,0.12); color:#2563eb; font-size:0.7rem; margin-bottom:0.5rem;">${res.engine}</span>` 
            : '';

        respDiv.innerHTML = `
            <div class="card" style="margin-top:0.75rem; padding:1rem; border-left:3px solid var(--accent); background:rgba(0,0,0,0.02);">
                ${engineBadge}
                <div style="white-space:pre-wrap; line-height:1.45; font-size:0.88rem;">${res.answer}</div>
                ${citationsHtml}
            </div>
        `;
    } catch (e) {
        respDiv.innerHTML = `<span style="color:crimson;">❌ AI query error: ${e.message}</span>`;
    }
}

// --- Reports View & Print Rectification (Point 9) ---
async function renderReports(root) {
    try {
        root.innerHTML = `<div class="card"><p style="color:var(--text-secondary);">Loading Executive Dossier data...</p></div>`;
        const [dash, projects] = await Promise.all([
            apiCall('/dashboard'),
            apiCall('/projects')
        ]);

        const dateStr = new Date().toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });
        const timeStr = new Date().toLocaleTimeString('en-US', { hour: '2-digit', minute: '2-digit' });
        const userStr = localStorage.getItem('username') || 'Administrator';

        const tableRows = projects.map((p, idx) => `
            <tr>
                <td><b>${p.project_id}</b></td>
                <td><b>${p.project_name}</b></td>
                <td>${p.client_name}</td>
                <td>${p.project_type || 'General'}</td>
                <td><span class="badge badge-blue">${p.status}</span></td>
                <td>${p.last_reviewed_at ? p.last_reviewed_at.split(' ')[0] : '—'}</td>
                <td>${p.review_status_label || '—'}</td>
                <td style="text-align:center;">${p.doc_count || 0}</td>
                <td><small>${p.comments || '—'}</small></td>
            </tr>
        `).join('');

        root.innerHTML = `
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:1.25rem;" class="no-print">
                <div>
                    <h2 style="margin:0; font-size:1.6rem;">Executive Dossier & Audit Reports</h2>
                    <p style="margin:0.25rem 0 0 0; color:var(--text-secondary); font-size:0.9rem;">
                        Generate and print comprehensive engineering project dossiers for executive reviews and audits.
                    </p>
                </div>
                <button class="primary" style="padding:0.6rem 1.25rem; font-size:0.95rem;" onclick="window.print()">🖨️ Print Executive Dossier</button>
            </div>

            <!-- Printable Dossier Sheet -->
            <div class="card" id="printable-dossier" style="padding: 1.5rem;">
                <div style="display:flex; justify-content:space-between; align-items:flex-start; border-bottom:2px solid var(--border); padding-bottom:1rem; margin-bottom:1.25rem;">
                    <div style="display:flex; align-items:center; gap:0.75rem;">
                        <img src="/static/ohm_logo.jpg" alt="OHM" style="height:44px; width:44px; object-fit:contain; border-radius:4px;">
                        <div>
                            <h2 style="margin:0; font-size:1.35rem;">OHM Project Insights Portal</h2>
                            <p style="margin:0; color:var(--text-secondary); font-size:0.85rem;">Executive Project Inventory & Audit Review Dossier</p>
                        </div>
                    </div>
                    <div style="text-align:right; font-size:0.85rem; color:var(--text-secondary);">
                        <div><b>Generated:</b> ${dateStr} at ${timeStr}</div>
                        <div><b>Prepared by:</b> ${userStr}</div>
                        <div><b>Total Active Registry:</b> ${dash.total} Projects</div>
                    </div>
                </div>

                <!-- Executive Summary Cards -->
                <div class="grid-4" style="margin-bottom:1.5rem;">
                    <div style="border:1px solid var(--border); padding:0.75rem 1rem; border-radius:8px;">
                        <span style="font-size:0.8rem; color:var(--text-secondary); display:block;">Total Projects</span>
                        <h2 style="margin:0.25rem 0 0 0; font-size:1.8rem;">${dash.total}</h2>
                    </div>
                    <div style="border:1px solid var(--border); border-left: 4px solid #22c55e; padding:0.75rem 1rem; border-radius:8px;">
                        <span style="font-size:0.8rem; color:var(--text-secondary); display:block;">Up to Date (< 7d)</span>
                        <h2 style="margin:0.25rem 0 0 0; font-size:1.8rem; color:#22c55e;">${dash.review_aging['Up to Date']}</h2>
                    </div>
                    <div style="border:1px solid var(--border); border-left: 4px solid #f97316; padding:0.75rem 1rem; border-radius:8px;">
                        <span style="font-size:0.8rem; color:var(--text-secondary); display:block;">Review Due Soon (7-14d)</span>
                        <h2 style="margin:0.25rem 0 0 0; font-size:1.8rem; color:#f97316;">${dash.review_aging['Review Due Soon']}</h2>
                    </div>
                    <div style="border:1px solid var(--border); border-left: 4px solid #ef4444; padding:0.75rem 1rem; border-radius:8px;">
                        <span style="font-size:0.8rem; color:var(--text-secondary); display:block;">Overdue (> 14d)</span>
                        <h2 style="margin:0.25rem 0 0 0; font-size:1.8rem; color:#ef4444;">${dash.review_aging['Overdue']}</h2>
                    </div>
                </div>

                <!-- Comprehensive Inventory Table -->
                <h3 style="margin-top:0; font-size:1.1rem; border-bottom:1px solid var(--border); padding-bottom:0.4rem;">Project Audit Register</h3>
                <table>
                    <thead>
                        <tr>
                            <th>ID</th>
                            <th>Project Name</th>
                            <th>Client</th>
                            <th>Type</th>
                            <th>Status</th>
                            <th>Last Review</th>
                            <th>Review Health</th>
                            <th>Docs</th>
                            <th>Comments / Scope</th>
                        </tr>
                    </thead>
                    <tbody>
                        ${tableRows}
                    </tbody>
                </table>

                <div style="margin-top:2rem; font-size:0.8rem; color:var(--text-secondary); text-align:center; border-top:1px solid var(--border); padding-top:0.75rem;">
                    © ${new Date().getFullYear()} OHM Engineering & Project Insights Systems. Confidential Audit Record.
                </div>
            </div>
        `;
    } catch (e) {
        root.innerHTML = `<div class="card"><p style="color:crimson;">Failed to load reports: ${e.message}</p></div>`;
    }
}

// --- App Initialization ---
if (getToken()) {
    setSession(localStorage.getItem('token'), localStorage.getItem('username'));
}
router();
