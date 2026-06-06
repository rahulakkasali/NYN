// NYN FRONTEND APPLICATION LOGIC

// Default config constants
const DEFAULT_SETTINGS = {
    gemini_key: "",
    smtp_server: "smtp.gmail.com",
    smtp_port: 587,
    smtp_username: "trader@example.com",
    smtp_password: "mock",
    sender_email: "trader@example.com",
    receiver_email: "trader@example.com",
    auto_mail_high_impact: false
};

// Global State
let allEvents = [];
let selectedEvent = null;
let currentSettings = {};
let activeFilter = 'all';

// Initialize App
document.addEventListener('DOMContentLoaded', () => {
    // Start Live Clocks
    setInterval(updateClocks, 1000);
    updateClocks();

    // Load Configurations & News Feed
    loadSettings();
    fetchCalendar();

    // Event Listeners Setup
    setupEventListeners();
    
    // Lucide Icons Initialization
    lucide.createIcons();
});

// CLOCK SYNCHRONIZATION
function updateClocks() {
    const now = new Date();
    
    // Local Time
    document.getElementById('clock-local').textContent = now.toTimeString().split(' ')[0];
    
    // GMT Time
    const gmt = now.toUTCString().split(' ')[4];
    document.getElementById('clock-gmt').textContent = gmt;
    
    // New York / EST (EDT during summer)
    try {
        const estStr = now.toLocaleTimeString("en-US", {
            timeZone: "America/New_York",
            hour12: false,
            hour: "2-digit",
            minute: "2-digit",
            second: "2-digit"
        });
        document.getElementById('clock-est').textContent = estStr;
    } catch (e) {
        document.getElementById('clock-est').textContent = "--:--:--";
    }
}

// RESTORE SETTINGS CONFIG
async function loadSettings() {
    try {
        const response = await fetch('/api/settings');
        if (response.ok) {
            currentSettings = await response.json();
            populateSettingsForm();
            
            // Sync quick-mail default to receiver
            document.getElementById('email-quick-to').value = currentSettings.receiver_email || '';
        }
    } catch (error) {
        showToast('error', 'Failed to load configuration settings.');
    }
}

function populateSettingsForm() {
    document.getElementById('setting-gemini-key').value = currentSettings.gemini_key || '';
    document.getElementById('setting-smtp-server').value = currentSettings.smtp_server || 'smtp.gmail.com';
    document.getElementById('setting-smtp-port').value = currentSettings.smtp_port || 587;
    document.getElementById('setting-smtp-username').value = currentSettings.smtp_username || '';
    document.getElementById('setting-smtp-password').value = currentSettings.smtp_password || '';
    document.getElementById('setting-receiver-email').value = currentSettings.receiver_email || '';
    document.getElementById('setting-auto-mail').checked = !!currentSettings.auto_mail_high_impact;
}

// FETCH CALENDAR FROM BACKEND
async function fetchCalendar() {
    const tableBody = document.getElementById('calendar-events-tbody');
    const loadingEl = document.getElementById('calendar-loading');
    const emptyEl = document.getElementById('calendar-empty');
    const tableEl = document.getElementById('calendar-table');
    const refreshIcon = document.querySelector('#btn-refresh i');

    // Add rotating animation to refresh button
    if (refreshIcon) refreshIcon.classList.add('spin-anim');

    loadingEl.classList.remove('hidden');
    emptyEl.classList.add('hidden');
    tableEl.classList.add('hidden');

    try {
        const response = await fetch('/api/news');
        if (response.ok) {
            allEvents = await response.json();
            renderCalendarTable();
            updateStats();
        } else {
            showToast('error', 'Error response from server while loading calendar.');
            emptyEl.classList.remove('hidden');
        }
    } catch (error) {
        console.error(error);
        showToast('error', 'Failed to reach backend to fetch news.');
        emptyEl.classList.remove('hidden');
    } finally {
        loadingEl.classList.add('hidden');
        if (refreshIcon) {
            setTimeout(() => refreshIcon.classList.remove('spin-anim'), 600);
        }
    }
}

// RENDER CALENDAR TABLE
function renderCalendarTable() {
    const tableBody = document.getElementById('calendar-events-tbody');
    const emptyEl = document.getElementById('calendar-empty');
    const tableEl = document.getElementById('calendar-table');
    const searchQuery = document.getElementById('calendar-search').value.toLowerCase();

    tableBody.innerHTML = '';

    const filtered = allEvents.filter(ev => {
        // Impact Filter
        if (activeFilter !== 'all' && ev.impact !== activeFilter) {
            return false;
        }
        // Search Query
        if (searchQuery) {
            const matchCurrency = ev.currency.toLowerCase().includes(searchQuery);
            const matchEvent = ev.event.toLowerCase().includes(searchQuery);
            return matchCurrency || matchEvent;
        }
        return true;
    });

    if (filtered.length === 0) {
        emptyEl.classList.remove('hidden');
        tableEl.classList.add('hidden');
        return;
    }

    emptyEl.classList.add('hidden');
    tableEl.classList.remove('hidden');

    filtered.forEach(ev => {
        const tr = document.createElement('tr');
        tr.dataset.id = ev.id;
        
        if (selectedEvent && selectedEvent.id === ev.id) {
            tr.classList.add('active-row');
        }

        // Determine if deviation is positive or negative for color highlights
        const deviationClass = getDeviationClass(ev);

        tr.innerHTML = `
            <td class="event-date-col">
                <div>${ev.date}</div>
                <div class="event-time-col">${ev.time}</div>
            </td>
            <td class="event-currency-col">${ev.currency}</td>
            <td>
                <span class="event-impact-badge ${ev.impact.toLowerCase()}">${ev.impact}</span>
            </td>
            <td class="event-name-col">${ev.event}</td>
            <td class="value-col value-actual ${deviationClass}">${ev.actual || '-'}</td>
            <td class="value-col">${ev.forecast || '-'}</td>
            <td class="value-col">${ev.previous || '-'}</td>
            <td>
                <button class="btn btn-secondary btn-sm btn-quick-analyze" data-id="${ev.id}">
                    <i data-lucide="scan-face" style="width:12px; height:12px;"></i> Analyze
                </button>
            </td>
        `;

        tr.addEventListener('click', (e) => {
            // Check if clicking the actual button to avoid double triggering
            if (e.target.closest('.btn-quick-analyze')) return;
            selectEventItem(ev, tr);
        });

        tableBody.appendChild(tr);
    });

    // Re-bind click event on action buttons
    tableBody.querySelectorAll('.btn-quick-analyze').forEach(btn => {
        btn.addEventListener('click', (e) => {
            e.stopPropagation();
            const id = btn.dataset.id;
            const ev = allEvents.find(x => x.id === id);
            const tr = btn.closest('tr');
            selectEventItem(ev, tr);
        });
    });

    lucide.createIcons();
}

function getDeviationClass(ev) {
    if (!ev.actual || !ev.forecast) return 'neutral';
    
    // Parse floats
    const cleanAct = parseNumber(ev.actual);
    const cleanFcst = parseNumber(ev.forecast);
    
    if (cleanAct === null || cleanFcst === null) return 'neutral';
    
    const diff = cleanAct - cleanFcst;
    if (Math.abs(diff) < 0.0001) return 'neutral';

    let higherIsBullish = true;
    const nameLower = ev.event.toLowerCase();
    if (nameLower.includes("unemployment") || nameLower.includes("claims") || nameLower.includes("jobless") || nameLower.includes("deficit")) {
        higherIsBullish = false;
    }

    if (higherIsBullish) {
        return diff > 0 ? 'bullish' : 'bearish';
    } else {
        return diff < 0 ? 'bullish' : 'bearish';
    }
}

function parseNumber(valStr) {
    if (!valStr) return null;
    const cleaned = valStr.replace(/[^\d.-]/g, '');
    const val = parseFloat(cleaned);
    return isNaN(val) ? null : val;
}

// UPDATE STATS COUNTS
function updateStats() {
    document.getElementById('stat-total-events').textContent = allEvents.length;
    
    const highCount = allEvents.filter(x => x.impact === 'High').length;
    document.getElementById('stat-high-impact').textContent = highCount;

    // Load logged emails count
    updateEmailsSentCount();
}

async function updateEmailsSentCount() {
    try {
        const res = await fetch('/api/logs');
        if (res.ok) {
            const data = await res.json();
            // Count number of dividers in log file
            const count = (data.content.match(/TIMESTAMP:/g) || []).length;
            document.getElementById('stat-emails-sent').textContent = count;
        }
    } catch (e) {
        console.error("Failed to load logs count", e);
    }
}

// SELECT CALENDAR EVENT FOR ANALYSIS
function selectEventItem(ev, rowElement) {
    selectedEvent = ev;
    
    // Highlight row
    document.querySelectorAll('.calendar-table tbody tr').forEach(r => r.classList.remove('active-row'));
    rowElement.classList.add('active-row');

    // Run News Analysis
    triggerAnalysis(ev);
}

// TRIGGER AGENTIC AI ANALYSIS
async function triggerAnalysis(event) {
    const defaultState = document.getElementById('console-default-state');
    const analysisState = document.getElementById('console-analysis-state');
    const badge = document.getElementById('console-status-badge');

    defaultState.classList.add('hidden');
    analysisState.classList.remove('hidden');
    badge.textContent = "ANALYZING";
    badge.className = "console-badge analyzing";

    // Set UI loading states
    document.getElementById('brief-title').textContent = event.event;
    document.getElementById('brief-currency').textContent = event.currency;
    document.getElementById('brief-datetime').textContent = `${event.date} ${event.time}`;
    document.getElementById('brief-impact-badge').textContent = `${event.impact} IMPACT`;
    document.getElementById('brief-impact-badge').className = `badge event-impact-badge ${event.impact.toLowerCase()}`;
    
    document.getElementById('val-actual').textContent = event.actual || 'Pending';
    document.getElementById('val-forecast').textContent = event.forecast || 'N/A';
    document.getElementById('val-previous').textContent = event.previous || 'N/A';
    
    document.getElementById('brief-rendered-body').innerHTML = '<div class="spinner"></div><p style="text-align:center; margin-top:10px;">Agent is analyzing variables...</p>';
    document.getElementById('brief-raw-md').value = 'Analyzing...';
    document.getElementById('brief-assets-list').innerHTML = '';

    try {
        const response = await fetch('/api/analyze', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                event: event,
                geminiKey: currentSettings.gemini_key || ''
            })
        });

        if (response.ok) {
            const data = await response.json();
            renderAnalysisResults(data.metrics, data.reportMd);
            
            // If Auto Mail High Impact is true and it's a High Impact release
            if (currentSettings.auto_mail_high_impact && event.impact === 'High') {
                showToast('info', 'Auto-Automation: High Impact release detected. Dispatching brief...');
                sendBriefEmail(event, data.reportMd);
            }
        } else {
            showToast('error', 'Agent could not process analysis request.');
            badge.textContent = "ERROR";
            badge.className = "console-badge";
        }
    } catch (e) {
        showToast('error', 'Network failure contacting analysis module.');
        badge.textContent = "ERROR";
        badge.className = "console-badge";
    }
}

// RENDER ANALYSIS RESULTS IN PANEL
function renderAnalysisResults(metrics, reportMd) {
    const badge = document.getElementById('console-status-badge');
    badge.textContent = "COMPLETED";
    badge.className = "console-badge";

    // Sentiment alignment score
    const sentimentTxt = document.getElementById('nlp-sentiment-txt');
    const scoreVal = metrics.score; // -1 to 1
    
    let scoreDisplay = scoreVal > 0 ? `+${scoreVal.toFixed(2)}` : scoreVal.toFixed(2);
    sentimentTxt.textContent = `${metrics.sentiment} (${scoreDisplay})`;
    
    // Position fill bar based on score (convert -1...1 range to 0%...100% width)
    const pct = ((scoreVal + 1) / 2) * 100;
    const bar = document.getElementById('nlp-sentiment-bar');
    bar.style.width = `${pct}%`;

    // Style bar based on sentiment direction
    if (metrics.sentiment === 'Bullish') {
        bar.style.background = 'linear-gradient(to right, #64748b, var(--color-bullish))';
    } else if (metrics.sentiment === 'Bearish') {
        bar.style.background = 'linear-gradient(to right, var(--color-bearish), #64748b)';
    } else {
        bar.style.background = '#64748b';
    }

    // Volatility rating
    const volTxt = document.getElementById('volatility-rating');
    const volCard = document.querySelector('.volatility-card');
    const volLevel = metrics.volatility.toLowerCase();
    
    volTxt.textContent = `${metrics.volatility.toUpperCase()} RISK`;
    volTxt.className = `volatility-rating-txt ${volLevel}`;
    volCard.setAttribute('data-level', volLevel);
    
    // Fill rating bars
    const volBars = document.getElementById('volatility-bars');
    volBars.innerHTML = '';
    
    let activeCount = 1;
    if (volLevel === 'medium') activeCount = 2;
    if (volLevel === 'high') activeCount = 3;
    if (volLevel === 'extreme') activeCount = 4;
    
    for (let i = 1; i <= 4; i++) {
        const barSpan = document.createElement('span');
        barSpan.className = 'volbar';
        if (i <= activeCount) {
            barSpan.classList.add('active');
        }
        volBars.appendChild(barSpan);
    }

    // Impacted Assets
    const assetsList = document.getElementById('brief-assets-list');
    assetsList.innerHTML = '';
    metrics.impacted_assets.forEach(asset => {
        const span = document.createElement('span');
        span.className = 'asset-badge';
        span.textContent = asset;
        assetsList.appendChild(span);
    });

    // Render markdown report
    const htmlReport = renderMarkdown(reportMd);
    document.getElementById('brief-rendered-body').innerHTML = htmlReport;
    document.getElementById('brief-raw-md').value = reportMd;
}

// CUSTOM MARKDOWN RENDERING HELPER
function renderMarkdown(md) {
    if (!md) return '';
    let html = md;
    
    // Headers
    html = html.replace(/^#\s+(.*)$/gm, '<h1>$1</h1>');
    html = html.replace(/^##\s+(.*)$/gm, '<h2>$1</h2>');
    html = html.replace(/^###\s+(.*)$/gm, '<h3>$1</h3>');
    
    // Bold
    html = html.replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>');
    
    // Inline code
    html = html.replace(/`(.*?)`/g, '<code>$1</code>');
    
    // Lists
    let lines = html.split('\n');
    let inList = false;
    let newLines = [];
    
    for (let line of lines) {
        let trimmed = line.trim();
        if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
            if (!inList) {
                newLines.push('<ul>');
                inList = true;
            }
            newLines.push(`<li>${trimmed.substring(2)}</li>`);
        } else {
            if (inList) {
                newLines.push('</ul>');
                inList = false;
            }
            newLines.push(line);
        }
    }
    if (inList) newLines.push('</ul>');
    html = newLines.join('\n');
    
    // Paragraphs / line breaks
    html = html.split('\n\n').map(para => {
        if (para.startsWith('<h') || para.startsWith('<ul') || para.startsWith('<li') || para.startsWith('</ul')) {
            return para;
        }
        if (para.trim() === '') return '';
        return `<p>${para.replace(/\n/g, '<br>')}</p>`;
    }).join('\n');
    
    return html;
}

// SEND EMAIL TO TRADER
async function sendBriefEmail(event, reportMd) {
    const toEmail = document.getElementById('email-quick-to').value.trim();
    if (!toEmail) {
        showToast('error', 'Please provide a valid recipient email address.');
        return;
    }

    const btn = document.getElementById('btn-send-brief');
    const origHtml = btn.innerHTML;
    btn.innerHTML = '<div class="spinner" style="width:12px; height:12px; border-width:1.5px;"></div> Sending...';
    btn.disabled = true;

    // Use current form configurations or fallbacks
    const reqSettings = {
        ...currentSettings,
        receiver_email: toEmail
    };

    try {
        const res = await fetch('/api/send-email', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                event: event,
                reportMd: reportMd,
                settings: reqSettings
            })
        });

        if (res.ok) {
            const data = await res.json();
            if (data.status === 'sent') {
                showToast('success', `Brief successfully sent to ${toEmail}`);
            } else {
                showToast('info', `Brief logged locally to email_logs.txt (Simulator Mode)`);
            }
            updateEmailsSentCount();
        } else {
            showToast('error', 'Server error sending email brief.');
        }
    } catch (e) {
        showToast('error', 'Network failure dispatching email.');
    } finally {
        btn.innerHTML = origHtml;
        btn.disabled = false;
    }
}

// SAVE CONFIGURATIONS
async function saveConfigurations() {
    const geminiKey = document.getElementById('setting-gemini-key').value.trim();
    const smtpServer = document.getElementById('setting-smtp-server').value.trim();
    const smtpPort = parseInt(document.getElementById('setting-smtp-port').value);
    const smtpUser = document.getElementById('setting-smtp-username').value.trim();
    const smtpPass = document.getElementById('setting-smtp-password').value.trim();
    const receiverEmail = document.getElementById('setting-receiver-email').value.trim();
    const autoMail = document.getElementById('setting-auto-mail').checked;

    const payload = {
        gemini_key: geminiKey,
        smtp_server: smtpServer,
        smtp_port: smtpPort,
        smtp_username: smtpUser,
        smtp_password: smtpPass,
        sender_email: smtpUser, // Map sender email to username by default
        receiver_email: receiverEmail,
        auto_mail_high_impact: autoMail
    };

    try {
        const response = await fetch('/api/settings', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(payload)
        });

        if (response.ok) {
            showToast('success', 'Configurations saved successfully!');
            currentSettings = payload;
            
            // Sync receiver to quick-mail
            document.getElementById('email-quick-to').value = receiverEmail;
            
            closeDrawer('settings-overlay');
        } else {
            showToast('error', 'Failed to save configurations to server.');
        }
    } catch (e) {
        showToast('error', 'Network failure saving configurations.');
    }
}

// EMAIL LOGS MANAGEMENT
async function loadEmailLogs() {
    const pre = document.getElementById('logs-content');
    pre.textContent = "Loading email logs...";
    
    try {
        const res = await fetch('/api/logs');
        if (res.ok) {
            const data = await res.json();
            pre.textContent = data.content || "No email logs recorded yet. Try sending a news brief!";
        } else {
            pre.textContent = "Error loading logs from server.";
        }
    } catch (e) {
        pre.textContent = "Failed to load logs due to network issue.";
    }
}

async function clearEmailLogs() {
    if (!confirm("Are you sure you want to delete all email logs? This cannot be undone.")) return;

    try {
        const res = await fetch('/api/logs/clear', { method: 'POST' });
        if (res.ok) {
            showToast('success', 'Email logs cleared successfully.');
            loadEmailLogs();
            updateEmailsSentCount();
        } else {
            showToast('error', 'Failed to clear logs.');
        }
    } catch (e) {
        showToast('error', 'Network error clearing logs.');
    }
}

// EVENT LISTENERS & ROUTING INTERFACES
function setupEventListeners() {
    // Refresh Button
    document.getElementById('btn-refresh').addEventListener('click', fetchCalendar);

    // Search and Filters
    document.getElementById('calendar-search').addEventListener('input', renderCalendarTable);
    
    document.querySelectorAll('.filter-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
            btn.classList.add('active');
            activeFilter = btn.dataset.filter;
            renderCalendarTable();
        });
    });

    // Re-Analyze Button
    document.getElementById('btn-reanalyze').addEventListener('click', () => {
        if (selectedEvent) triggerAnalysis(selectedEvent);
    });

    // Send Brief Button
    document.getElementById('btn-send-brief').addEventListener('click', () => {
        if (selectedEvent) {
            const rawMd = document.getElementById('brief-raw-md').value;
            sendBriefEmail(selectedEvent, rawMd);
        }
    });

    // Tabs
    document.querySelectorAll('.tab-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const parent = btn.closest('.brief-tabs-container');
            parent.querySelectorAll('.tab-btn').forEach(b => b.classList.remove('active'));
            parent.querySelectorAll('.tab-pane').forEach(p => p.classList.remove('active'));
            
            btn.classList.add('active');
            const targetPane = btn.dataset.tab;
            document.getElementById(targetPane).classList.add('active');
        });
    });

    // Settings Drawer Toggles
    document.getElementById('btn-settings').addEventListener('click', () => {
        openDrawer('settings-overlay');
    });
    
    document.getElementById('btn-close-settings').addEventListener('click', () => {
        closeDrawer('settings-overlay');
    });
    
    document.getElementById('btn-save-settings').addEventListener('click', (e) => {
        e.preventDefault();
        saveConfigurations();
    });
    
    document.getElementById('btn-reset-settings').addEventListener('click', (e) => {
        e.preventDefault();
        if (confirm("Reset SMTP and key settings to default values?")) {
            currentSettings = { ...DEFAULT_SETTINGS };
            populateSettingsForm();
        }
    });

    // Logs Drawer Toggles
    document.getElementById('btn-logs').addEventListener('click', () => {
        openDrawer('logs-overlay');
        loadEmailLogs();
    });
    
    document.getElementById('btn-close-logs').addEventListener('click', () => {
        closeDrawer('logs-overlay');
    });
    
    document.getElementById('btn-clear-logs').addEventListener('click', clearEmailLogs);

    // Password Visibilities
    setupPasswordToggle('toggle-gemini-visibility', 'setting-gemini-key');
    setupPasswordToggle('toggle-smtp-visibility', 'setting-smtp-password');

    // Click outside drawers to close them
    document.querySelectorAll('.drawer-overlay').forEach(overlay => {
        overlay.addEventListener('click', (e) => {
            if (e.target === overlay) {
                closeDrawer(overlay.id);
            }
        });
    });
}

function openDrawer(overlayId) {
    document.getElementById(overlayId).classList.add('active');
}

function closeDrawer(overlayId) {
    document.getElementById(overlayId).classList.remove('active');
}

function setupPasswordToggle(btnId, inputId) {
    const btn = document.getElementById(btnId);
    const input = document.getElementById(inputId);
    
    btn.addEventListener('click', () => {
        const isPass = input.type === 'password';
        input.type = isPass ? 'text' : 'password';
        btn.innerHTML = isPass ? '<i data-lucide="eye-off"></i>' : '<i data-lucide="eye"></i>';
        lucide.createIcons();
    });
}

// TOAST SYSTEM
function showToast(type, message) {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    
    let icon = 'info';
    if (type === 'success') icon = 'check-circle';
    if (type === 'error') icon = 'alert-octagon';
    
    toast.innerHTML = `
        <i data-lucide="${icon}"></i>
        <div class="toast-message">${message}</div>
        <button class="toast-close"><i data-lucide="x"></i></button>
    `;
    
    container.appendChild(toast);
    lucide.createIcons();
    
    // Auto dismiss after 4 seconds
    const timeout = setTimeout(() => {
        toast.style.transform = 'translateY(-20px)';
        toast.style.opacity = '0';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
    
    toast.querySelector('.toast-close').addEventListener('click', () => {
        clearTimeout(timeout);
        toast.remove();
    });
}
