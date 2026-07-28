// ─────────────────────────────────────────────────────────────────────────────
// Global State
// ─────────────────────────────────────────────────────────────────────────────
let chartInstances = {};
let chatHistory = [];

// Data Grid State
let allRecords = [];
let filteredRecords = [];
let gridSortCol = 'item_name';
let gridSortDir = 'asc';
let gridPage = 1;
const GRID_PAGE_SIZE = 12;

// Active Chart Filter State
let activeChartFilter = null;

// Scenario Simulator Baseline
let scenarioBaseline = {
    totalPipeline: 0,
    avgDealSize: 0,
    delayedValue: 0,
    closedRevenue: 0
};

// Speech Recognition
let speechRecognition = null;
let isListening = false;

// Currency Setting
let currentCurrency = 'INR';

// ─────────────────────────────────────────────────────────────────────────────
// Initialization
// ─────────────────────────────────────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    fetchStatus();
    loadDashboardData();

    document.getElementById('btnSyncMonday').addEventListener('click', () => syncData('monday'));
    document.getElementById('btnSyncLocal').addEventListener('click', () => syncData('local'));
    document.getElementById('btnRefreshMetrics').addEventListener('click', () => loadDashboardData());
    document.getElementById('btnExportPDF').addEventListener('click', downloadPDFReport);

    // Currency Toggle
    document.getElementById('currencySelect').addEventListener('change', (e) => {
        currentCurrency = e.target.value;
        loadDashboardData(); // Re-render the dashboard with new currency
    });

    // Upload Modal
    document.getElementById('btnOpenUploadModal').addEventListener('click', openUploadModal);
    document.getElementById('btnCloseModal').addEventListener('click', closeUploadModal);
    document.getElementById('btnCancelModal').addEventListener('click', closeUploadModal);
    document.getElementById('uploadForm').addEventListener('submit', handleUploadSubmit);
    setupDropzones();

    // Grid Filters
    document.getElementById('gridSearch').addEventListener('input', () => applyFilters());
    document.getElementById('filterType').addEventListener('change', () => applyFilters());
    document.getElementById('filterSector').addEventListener('change', () => applyFilters());
    document.getElementById('filterStatus').addEventListener('change', () => applyFilters());
    document.getElementById('btnClearFilters').addEventListener('click', clearAllFilters);

    // Pagination
    document.getElementById('pagFirst').addEventListener('click', () => goToPage(1));
    document.getElementById('pagPrev').addEventListener('click', () => goToPage(gridPage - 1));
    document.getElementById('pagNext').addEventListener('click', () => goToPage(gridPage + 1));
    document.getElementById('pagLast').addEventListener('click', () => goToPage(Math.ceil(filteredRecords.length / GRID_PAGE_SIZE)));

    // Sortable columns
    document.querySelectorAll('.sortable').forEach(th => {
        th.addEventListener('click', () => {
            const col = th.dataset.col;
            if (gridSortCol === col) {
                gridSortDir = gridSortDir === 'asc' ? 'desc' : 'asc';
            } else {
                gridSortCol = col;
                gridSortDir = 'asc';
            }
            renderGridPage();
            updateSortIcons(col);
        });
    });

    // Scenario Sliders
    ['sliderWinRate', 'sliderDealSize', 'sliderDelayRes'].forEach(id => {
        document.getElementById(id).addEventListener('input', updateScenario);
    });
    document.getElementById('btnResetScenario').addEventListener('click', resetScenario);

    // Voice Input Setup
    setupVoiceInput();
});

// ─────────────────────────────────────────────────────────────────────────────
// Utility: Format Currency
// ─────────────────────────────────────────────────────────────────────────────
function formatCurrency(num) {
    if (!num || isNaN(num)) return currentCurrency === 'INR' ? "₹0.00" : "$0.00";
    const absNum = Math.abs(num);
    
    if (currentCurrency === 'INR') {
        // Indian numbering system format (Crores and Lakhs)
        if (absNum >= 10000000) return `₹${(num / 10000000).toFixed(2)}Cr`; // Crores
        if (absNum >= 100000) return `₹${(num / 100000).toFixed(2)}L`; // Lakhs
        if (absNum >= 1000) return `₹${(num / 1000).toFixed(2)}K`;
        return `₹${num.toFixed(2)}`;
    } else {
        // Standard USD formatting
        if (absNum >= 1000000000) return `$${(num / 1000000000).toFixed(2)}B`;
        if (absNum >= 1000000) return `$${(num / 1000000).toFixed(2)}M`;
        if (absNum >= 1000) return `$${(num / 1000).toFixed(2)}K`;
        return `$${num.toFixed(2)}`;
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// API Status & Sync
// ─────────────────────────────────────────────────────────────────────────────
async function fetchStatus() {
    try {
        const res = await fetch('/api/status');
        const data = await res.json();
        const badgeText = document.getElementById('sourceText');
        badgeText.textContent = data.data_loaded ? `Active Source: ${data.active_source}` : 'No Data Sync';
    } catch (err) {
        document.getElementById('sourceText').textContent = 'Server Offline';
    }
}

async function syncData(sourceType) {
    const badgeText = document.getElementById('sourceText');
    const overlay = document.getElementById('globalLoader');
    badgeText.textContent = 'Syncing...';
    
    if (overlay) overlay.classList.add('active');

    try {
        const res = await fetch('/api/sync', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ source: sourceType })
        });
        const data = await res.json();
        if (res.ok) {
            badgeText.textContent = `Active Source: ${data.source}`;
            await loadDashboardData();
        } else {
            alert(`Sync Failed: ${data.detail}`);
            fetchStatus();
        }
    } catch (err) {
        alert(`Error syncing data: ${err.message}`);
        fetchStatus();
    } finally {
        if (overlay) overlay.classList.remove('active');
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Dashboard Data Loading
// ─────────────────────────────────────────────────────────────────────────────
async function loadDashboardData() {
    await Promise.all([loadSummary(), loadCharts(), loadPredictive(), loadRecords()]);
}

async function loadSummary() {
    try {
        const res = await fetch('/api/summary');
        if (!res.ok) return;
        const data = await res.json();

        const pipe = data.pipeline_snapshot || {};
        const rev = data.revenue_snapshot || {};
        const ops = data.operational_snapshot || {};

        document.getElementById('valPipeline').textContent = formatCurrency(pipe.total_pipeline_value);
        document.getElementById('subPipeline').textContent = `${pipe.total_deals || 0} active deals`;

        document.getElementById('valClosedRev').textContent = formatCurrency(rev.closed_deals_revenue);
        document.getElementById('subClosedRev').textContent = `${rev.closed_deals_count || 0} deals won`;

        document.getElementById('valOngoingWork').textContent = formatCurrency(rev.ongoing_work_value);
        document.getElementById('subOngoingWork').textContent = `${ops.total_projects || 0} total projects`;

        document.getElementById('valDelayed').textContent = ops.delayed_projects_count || 0;
        document.getElementById('subDelayed').textContent = formatCurrency(ops.delayed_projects_value || 0) + ' value';

        // Update scenario baseline
        scenarioBaseline.totalPipeline = pipe.total_pipeline_value || 0;
        scenarioBaseline.avgDealSize = pipe.total_deals > 0 ? (pipe.total_pipeline_value / pipe.total_deals) : 0;
        scenarioBaseline.delayedValue = ops.delayed_projects_value || 0;
        scenarioBaseline.closedRevenue = rev.closed_deals_revenue || 0;
        updateScenario();
    } catch (err) {
        console.error("Failed to load summary:", err);
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Feature 1: Predictive Analytics
// ─────────────────────────────────────────────────────────────────────────────
async function loadPredictive() {
    try {
        const res = await fetch('/api/analytics/predictive');
        if (!res.ok) return;
        const data = await res.json();

        const fc = data.forecast || {};
        document.getElementById('forecast30').textContent = formatCurrency(fc.forecast_30_days);
        document.getElementById('forecast60').textContent = formatCurrency(fc.forecast_60_days);
        document.getElementById('forecast90').textContent = formatCurrency(fc.forecast_90_days);
        document.getElementById('forecastWeighted').textContent = formatCurrency(fc.weighted_pipeline_value);
        document.getElementById('forecastAvgProb').textContent = `Avg prob: ${(fc.avg_probability || 0).toFixed(1)}%`;

        const risks = data.risks || {};
        const riskItems = risks.risk_items || [];

        const panel = document.getElementById('riskAlertsPanel');
        const list = document.getElementById('riskAlertsList');
        const badge = document.getElementById('riskCount');

        if (riskItems.length > 0) {
            panel.classList.remove('hidden');
            badge.textContent = riskItems.length;
            list.innerHTML = riskItems.map(r => {
                const sevClass = { CRITICAL: 'risk-critical', HIGH: 'risk-high', MEDIUM: 'risk-medium' }[r.severity] || 'risk-medium';
                return `
                    <div class="risk-item ${sevClass}">
                        <div class="risk-item-header">
                            <span class="risk-sev-badge">${r.severity}</span>
                            <span class="risk-category">${r.category}</span>
                        </div>
                        <div class="risk-title">${r.title}</div>
                        <div class="risk-desc">${r.description}</div>
                    </div>`;
            }).join('');
        } else {
            panel.classList.add('hidden');
        }
    } catch (err) {
        console.error("Failed to load predictive analytics:", err);
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Feature 2: Interactive Data Grid
// ─────────────────────────────────────────────────────────────────────────────
async function loadRecords() {
    try {
        const res = await fetch('/api/records');
        if (!res.ok) return;
        const data = await res.json();
        allRecords = data.records || [];

        // Populate filter dropdowns
        populateFilterDropdowns();
        applyFilters();
    } catch (err) {
        console.error("Failed to load records:", err);
    }
}

function populateFilterDropdowns() {
    const sectors = [...new Set(allRecords.map(r => r.Sector).filter(Boolean))].sort();
    const statuses = [...new Set(allRecords.map(r => r.Stage_Status).filter(Boolean))].sort();

    const sectorSel = document.getElementById('filterSector');
    sectorSel.innerHTML = '<option value="">All Sectors</option>' + sectors.map(s => `<option value="${s}">${s}</option>`).join('');

    const statusSel = document.getElementById('filterStatus');
    statusSel.innerHTML = '<option value="">All Stages/Status</option>' + statuses.map(s => `<option value="${s}">${s}</option>`).join('');
}

function applyFilters() {
    const search = document.getElementById('gridSearch').value.toLowerCase();
    const typeFilter = document.getElementById('filterType').value;
    const sectorFilter = document.getElementById('filterSector').value;
    const statusFilter = document.getElementById('filterStatus').value;

    filteredRecords = allRecords.filter(r => {
        if (search && !(r.item_name?.toLowerCase().includes(search) || r.Sector?.toLowerCase().includes(search))) return false;
        if (typeFilter && r.type !== typeFilter) return false;
        if (sectorFilter && r.Sector !== sectorFilter) return false;
        if (statusFilter && r.Stage_Status !== statusFilter) return false;
        if (activeChartFilter) {
            const { filterType: ft, filterValue: fv } = activeChartFilter;
            if (ft === 'Sector' && r.Sector !== fv) return false;
            if (ft === 'Stage_Status' && r.Stage_Status !== fv) return false;
        }
        return true;
    });

    gridPage = 1;
    renderGridPage();

    // Show/hide active filter badge
    const hasFilter = search || typeFilter || sectorFilter || statusFilter || activeChartFilter;
    document.getElementById('activeFilterBadge').classList.toggle('hidden', !hasFilter);
    document.getElementById('btnClearFilters').classList.toggle('hidden', !hasFilter);
    if (activeChartFilter) {
        document.getElementById('activeFilterText').textContent = `${activeChartFilter.filterType}: ${activeChartFilter.filterValue}`;
    }
}

function clearAllFilters() {
    document.getElementById('gridSearch').value = '';
    document.getElementById('filterType').value = '';
    document.getElementById('filterSector').value = '';
    document.getElementById('filterStatus').value = '';
    activeChartFilter = null;
    document.getElementById('activeFilterBadge').classList.add('hidden');
    document.getElementById('btnClearFilters').classList.add('hidden');
    applyFilters();
}

function renderGridPage() {
    // Sort
    const sortedRecords = [...filteredRecords].sort((a, b) => {
        let aVal = a[gridSortCol] ?? '';
        let bVal = b[gridSortCol] ?? '';
        if (typeof aVal === 'number' && typeof bVal === 'number') {
            return gridSortDir === 'asc' ? aVal - bVal : bVal - aVal;
        }
        aVal = String(aVal).toLowerCase();
        bVal = String(bVal).toLowerCase();
        return gridSortDir === 'asc' ? aVal.localeCompare(bVal) : bVal.localeCompare(aVal);
    });

    const totalPages = Math.max(1, Math.ceil(sortedRecords.length / GRID_PAGE_SIZE));
    gridPage = Math.min(Math.max(1, gridPage), totalPages);
    const start = (gridPage - 1) * GRID_PAGE_SIZE;
    const pageRecords = sortedRecords.slice(start, start + GRID_PAGE_SIZE);

    const tbody = document.getElementById('gridBody');
    if (pageRecords.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" class="grid-empty">No records match current filters</td></tr>';
    } else {
        tbody.innerHTML = pageRecords.map(r => {
            const typeClass = r.type === 'Deal' ? 'badge-deal' : 'badge-work';
            const prob = r.Probability != null ? `${r.Probability}%` : '—';
            const date = r.Date ? r.Date : '—';
            return `<tr class="grid-row">
                <td class="grid-name">${escapeHtml(r.item_name)}</td>
                <td><span class="type-badge ${typeClass}">${r.type}</span></td>
                <td>${escapeHtml(r.Sector)}</td>
                <td class="grid-value">${formatCurrency(r.Value)}</td>
                <td><span class="status-pill">${escapeHtml(r.Stage_Status)}</span></td>
                <td class="grid-prob">${prob}</td>
                <td class="grid-date">${date}</td>
            </tr>`;
        }).join('');
    }

    // Update pagination info
    document.getElementById('gridPagInfo').textContent = `${filteredRecords.length} records${activeChartFilter ? ' (filtered)' : ''}`;
    document.getElementById('pagPageIndicator').textContent = `${gridPage} / ${totalPages}`;
    document.getElementById('pagFirst').disabled = gridPage <= 1;
    document.getElementById('pagPrev').disabled = gridPage <= 1;
    document.getElementById('pagNext').disabled = gridPage >= totalPages;
    document.getElementById('pagLast').disabled = gridPage >= totalPages;
}

function goToPage(page) {
    gridPage = page;
    renderGridPage();
}

function updateSortIcons(activeCol) {
    document.querySelectorAll('.sortable').forEach(th => {
        const icon = th.querySelector('.sort-icon');
        if (th.dataset.col === activeCol) {
            icon.className = `fa-solid ${gridSortDir === 'asc' ? 'fa-sort-up' : 'fa-sort-down'} sort-icon`;
        } else {
            icon.className = 'fa-solid fa-sort sort-icon';
        }
    });
}

function escapeHtml(str) {
    if (!str) return '';
    return String(str).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

// Chart click -> filter grid
function applyChartFilter(filterType, filterValue) {
    activeChartFilter = { filterType, filterValue };
    document.getElementById('filterSector').value = '';
    document.getElementById('filterStatus').value = '';
    applyFilters();
    // Scroll to data grid
    document.querySelector('.data-grid-wrapper').scrollIntoView({ behavior: 'smooth', block: 'start' });
}

// ─────────────────────────────────────────────────────────────────────────────
// Charts
// ─────────────────────────────────────────────────────────────────────────────
async function loadCharts() {
    try {
        const res = await fetch('/api/charts');
        if (!res.ok) return;
        const data = await res.json();

        renderBarChart('chartPipelineSector', data.pipeline_by_sector, 'Sector', 'Value', '#6366f1', (label) => applyChartFilter('Sector', label));
        renderBarChart('chartPipelineStage', data.pipeline_by_stage, 'Stage', 'Value', '#06b6d4', (label) => applyChartFilter('Stage_Status', label));
        renderDoughnutChart('chartWorkStatus', data.work_by_status, 'Status', 'count', (label) => applyChartFilter('Stage_Status', label));
        renderBarChart('chartWorkSector', data.work_by_sector, 'Sector', 'Value', '#f59e0b', (label) => applyChartFilter('Sector', label));
    } catch (err) {
        console.error("Failed to load charts:", err);
    }
}

function renderBarChart(canvasId, dataset, labelKey, valueKey, barColor, onClickCallback) {
    const ctx = document.getElementById(canvasId).getContext('2d');
    if (chartInstances[canvasId]) chartInstances[canvasId].destroy();
    if (!dataset || dataset.length === 0) return;

    const labels = dataset.map(d => d[labelKey] || 'Unknown');
    const values = dataset.map(d => d[valueKey] || 0);

    chartInstances[canvasId] = new Chart(ctx, {
        type: 'bar',
        data: {
            labels,
            datasets: [{
                data: values,
                backgroundColor: barColor,
                borderRadius: 8,
                borderSkipped: false,
                hoverBackgroundColor: barColor + 'cc'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            onClick: (event, elements) => {
                if (elements.length > 0 && onClickCallback) {
                    const index = elements[0].index;
                    onClickCallback(labels[index]);
                }
            },
            plugins: {
                legend: { display: false },
                tooltip: {
                    callbacks: {
                        label: ctx => ' ' + formatCurrency(ctx.parsed.y)
                    }
                }
            },
            scales: {
                x: {
                    grid: { display: false },
                    ticks: { color: '#94a3b8', font: { family: 'Outfit', size: 11 } }
                },
                y: {
                    grid: { color: 'rgba(255,255,255,0.05)' },
                    ticks: {
                        color: '#94a3b8',
                        font: { family: 'Outfit', size: 11 },
                        callback: val => formatCurrency(val)
                    }
                }
            }
        }
    });
}

function renderDoughnutChart(canvasId, dataset, labelKey, valueKey, onClickCallback) {
    const ctx = document.getElementById(canvasId).getContext('2d');
    if (chartInstances[canvasId]) chartInstances[canvasId].destroy();
    if (!dataset || dataset.length === 0) return;

    const labels = dataset.map(d => d[labelKey] || 'Unknown');
    const values = dataset.map(d => d[valueKey] || 0);
    const colorPalette = ['#10b981', '#06b6d4', '#f59e0b', '#ef4444', '#6366f1', '#8b5cf6'];

    chartInstances[canvasId] = new Chart(ctx, {
        type: 'doughnut',
        data: {
            labels,
            datasets: [{
                data: values,
                backgroundColor: colorPalette.slice(0, values.length),
                borderWidth: 2,
                borderColor: '#0f172a'
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            onClick: (event, elements) => {
                if (elements.length > 0 && onClickCallback) {
                    const index = elements[0].index;
                    onClickCallback(labels[index]);
                }
            },
            plugins: {
                legend: {
                    position: 'right',
                    labels: { color: '#94a3b8', font: { family: 'Outfit', size: 11 }, boxWidth: 12 }
                }
            },
            cutout: '70%'
        }
    });
}

// ─────────────────────────────────────────────────────────────────────────────
// Feature 3: PDF Export
// ─────────────────────────────────────────────────────────────────────────────
async function downloadPDFReport() {
    const btn = document.getElementById('btnExportPDF');
    btn.disabled = true;
    btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Generating...';
    try {
        const res = await fetch('/api/export-pdf');
        if (!res.ok) {
            const err = await res.json();
            alert(`PDF Error: ${err.detail}`);
            return;
        }
        const blob = await res.blob();
        const url = window.URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = `executive_bi_report_${new Date().toISOString().slice(0, 10)}.pdf`;
        document.body.appendChild(a);
        a.click();
        a.remove();
        window.URL.revokeObjectURL(url);
    } catch (err) {
        alert(`PDF generation failed: ${err.message}`);
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<i class="fa-solid fa-file-pdf"></i> Export PDF';
    }
}

// ─────────────────────────────────────────────────────────────────────────────
// Feature 4: What-If Scenario Calculator
// ─────────────────────────────────────────────────────────────────────────────
function updateScenario() {
    const winRateAdj = parseFloat(document.getElementById('sliderWinRate').value) / 100;
    const dealSizeAdj = parseFloat(document.getElementById('sliderDealSize').value) / 100;
    const delayRes = parseFloat(document.getElementById('sliderDelayRes').value) / 100;

    document.getElementById('winRateVal').textContent = (winRateAdj >= 0 ? '+' : '') + Math.round(winRateAdj * 100) + '%';
    document.getElementById('dealSizeVal').textContent = (dealSizeAdj >= 0 ? '+' : '') + Math.round(dealSizeAdj * 100) + '%';
    document.getElementById('delayResVal').textContent = Math.round(delayRes * 100) + '%';

    const base = scenarioBaseline;
    if (!base.totalPipeline) return;

    const adjustedPipeline = base.totalPipeline * (1 + dealSizeAdj) * (1 + winRateAdj);
    const revenueImpact = adjustedPipeline * 0.55; // Approx expected close rate
    const recoveredDelay = base.delayedValue * delayRes;
    const delta = (adjustedPipeline + recoveredDelay) - base.totalPipeline;

    document.getElementById('scenPipeline').textContent = formatCurrency(adjustedPipeline);
    document.getElementById('scenRevenue').textContent = formatCurrency(revenueImpact);
    document.getElementById('scenDelayed').textContent = formatCurrency(recoveredDelay);

    const deltaEl = document.getElementById('scenDelta');
    deltaEl.textContent = (delta >= 0 ? '+' : '') + formatCurrency(delta);
    deltaEl.style.color = delta >= 0 ? '#10b981' : '#ef4444';
}

function resetScenario() {
    document.getElementById('sliderWinRate').value = 0;
    document.getElementById('sliderDealSize').value = 0;
    document.getElementById('sliderDelayRes').value = 50;
    updateScenario();
}

// ─────────────────────────────────────────────────────────────────────────────
// Feature 5: Voice Assistant (Speech-to-Text & Text-to-Speech)
// ─────────────────────────────────────────────────────────────────────────────
function setupVoiceInput() {
    const SpeechRecognitionAPI = window.SpeechRecognition || window.webkitSpeechRecognition;
    const voiceBtn = document.getElementById('btnVoiceInput');

    if (!SpeechRecognitionAPI) {
        voiceBtn.title = 'Voice input not supported in this browser';
        voiceBtn.style.opacity = '0.4';
        voiceBtn.style.cursor = 'not-allowed';
        return;
    }

    speechRecognition = new SpeechRecognitionAPI();
    speechRecognition.continuous = false;
    speechRecognition.interimResults = false;
    speechRecognition.lang = 'en-US';

    speechRecognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        document.getElementById('chatInput').value = transcript;
        stopListening();
    };

    speechRecognition.onerror = () => stopListening();
    speechRecognition.onend = () => stopListening();

    voiceBtn.addEventListener('click', () => {
        if (isListening) stopListening();
        else startListening();
    });
}

function startListening() {
    if (!speechRecognition) return;
    isListening = true;
    speechRecognition.start();
    const voiceBtn = document.getElementById('btnVoiceInput');
    voiceBtn.classList.add('voice-active');
    voiceBtn.title = 'Listening... Click to stop';
}

function stopListening() {
    isListening = false;
    if (speechRecognition) {
        try { speechRecognition.stop(); } catch (e) {}
    }
    const voiceBtn = document.getElementById('btnVoiceInput');
    voiceBtn.classList.remove('voice-active');
    voiceBtn.title = 'Voice Input';
}

function speakText(text) {
    if (!window.speechSynthesis) return;
    window.speechSynthesis.cancel();
    // Strip markdown
    const cleanText = text.replace(/[#*_`>\[\]]/g, '').replace(/\n+/g, ' ').trim();
    const utterance = new SpeechSynthesisUtterance(cleanText);
    utterance.rate = 0.95;
    utterance.pitch = 1.0;
    window.speechSynthesis.speak(utterance);
}

// ─────────────────────────────────────────────────────────────────────────────
// Chat Logic
// ─────────────────────────────────────────────────────────────────────────────
function sendQuickQuery(queryText) {
    document.getElementById('chatInput').value = queryText;
    document.getElementById('chatForm').dispatchEvent(new Event('submit', { cancelable: true, bubbles: true }));
}

async function handleChatSubmit(e) {
    e.preventDefault();
    const inputEl = document.getElementById('chatInput');
    const query = inputEl.value.trim();
    if (!query) return;

    inputEl.value = '';
    appendMessage('user', query);
    chatHistory.push({ role: 'user', content: query });

    const typingId = showTypingIndicator();
    const provider = document.getElementById('selectProvider').value;

    try {
        const res = await fetch('/api/query', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ query, provider, chat_history: chatHistory.slice(-10) })
        });
        removeTypingIndicator(typingId);

        const data = await res.json();
        if (res.ok) {
            appendMessage('assistant', data.response, data.context_used);
            chatHistory.push({ role: 'assistant', content: data.response });
        } else {
            appendMessage('assistant', `🚨 Error: ${data.detail}`);
        }
    } catch (err) {
        removeTypingIndicator(typingId);
        appendMessage('assistant', `🚨 Failed to connect to server: ${err.message}`);
    }
}

function appendMessage(role, text, contextUsed = []) {
    const container = document.getElementById('chatMessages');
    const msgDiv = document.createElement('div');
    msgDiv.className = `message ${role}`;

    let parsedText = typeof marked !== 'undefined' ? marked.parse(text) : text;

    let toolBadges = '';
    if (contextUsed && contextUsed.length > 0) {
        toolBadges = `<div style="margin-top: 6px;">` +
            contextUsed.map(t => `<span class="tool-badge"><i class="fa-solid fa-wrench"></i> ${t}</span>`).join(' ') +
            `</div>`;
    }

    // Speaker button for TTS
    const speakerBtn = role === 'assistant' ? `
        <button class="tts-btn" title="Read aloud" onclick="speakText(${JSON.stringify(text)})">
            <i class="fa-solid fa-volume-high"></i>
        </button>` : '';

    msgDiv.innerHTML = `
        <div class="message-bubble">
            ${parsedText}
            ${toolBadges}
            ${speakerBtn}
        </div>
    `;

    container.appendChild(msgDiv);
    container.scrollTop = container.scrollHeight;
}

function showTypingIndicator() {
    const container = document.getElementById('chatMessages');
    const id = 'typing_' + Date.now();
    const typingDiv = document.createElement('div');
    typingDiv.id = id;
    typingDiv.className = 'message assistant';
    typingDiv.innerHTML = `
        <div class="message-bubble">
            <div class="typing-indicator">
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
                <div class="typing-dot"></div>
            </div>
        </div>
    `;
    container.appendChild(typingDiv);
    container.scrollTop = container.scrollHeight;
    return id;
}

function removeTypingIndicator(id) {
    const el = document.getElementById(id);
    if (el) el.remove();
}

// ─────────────────────────────────────────────────────────────────────────────
// Upload Modal
// ─────────────────────────────────────────────────────────────────────────────
function openUploadModal() {
    document.getElementById('uploadModal').classList.remove('hidden');
}

function closeUploadModal() {
    document.getElementById('uploadModal').classList.add('hidden');
    const msg = document.getElementById('uploadStatusMessage');
    msg.className = 'upload-status-msg hidden';
    msg.textContent = '';
}

function setupDropzones() {
    const setupZone = (dropzoneId, inputId, textId) => {
        const zone = document.getElementById(dropzoneId);
        const input = document.getElementById(inputId);
        const text = document.getElementById(textId);
        if (!zone || !input) return;

        input.addEventListener('change', () => {
            if (input.files && input.files[0]) {
                zone.classList.add('has-file');
                text.innerHTML = `Selected: <strong>${input.files[0].name}</strong>`;
            } else {
                zone.classList.remove('has-file');
                text.innerHTML = `Drag & drop file or <strong>Browse</strong>`;
            }
        });

        ['dragenter', 'dragover'].forEach(evt => {
            zone.addEventListener(evt, (e) => { e.preventDefault(); zone.classList.add('dragover'); });
        });
        ['dragleave', 'drop'].forEach(evt => {
            zone.addEventListener(evt, (e) => { e.preventDefault(); zone.classList.remove('dragover'); });
        });
        zone.addEventListener('drop', (e) => {
            const dt = e.dataTransfer;
            if (dt && dt.files && dt.files.length > 0) {
                input.files = dt.files;
                zone.classList.add('has-file');
                text.innerHTML = `Selected: <strong>${dt.files[0].name}</strong>`;
            }
        });
    };

    setupZone('dropzoneDeals', 'fileDeals', 'textDeals');
    setupZone('dropzoneWork', 'fileWork', 'textWork');
}

async function handleUploadSubmit(e) {
    e.preventDefault();
    const dealsFile = document.getElementById('fileDeals').files[0];
    const workFile = document.getElementById('fileWork').files[0];
    const statusMsg = document.getElementById('uploadStatusMessage');
    const submitBtn = document.getElementById('btnSubmitUpload');

    if (!dealsFile && !workFile) {
        statusMsg.className = 'upload-status-msg error';
        statusMsg.textContent = 'Please select at least one Deals or Work Orders file to upload.';
        return;
    }

    const formData = new FormData();
    if (dealsFile) formData.append('deals_file', dealsFile);
    if (workFile) formData.append('work_orders_file', workFile);

    submitBtn.disabled = true;
    submitBtn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Processing Data...';
    statusMsg.className = 'upload-status-msg hidden';

    try {
        const res = await fetch('/api/upload', { method: 'POST', body: formData });
        const data = await res.json();
        if (res.ok) {
            statusMsg.className = 'upload-status-msg success';
            statusMsg.textContent = `Success! Loaded ${data.deals_count} deals & ${data.work_orders_count} work orders.`;
            document.getElementById('sourceText').textContent = `Active Source: ${data.source}`;
            setTimeout(() => {
                closeUploadModal();
                loadDashboardData();
            }, 1200);
        } else {
            statusMsg.className = 'upload-status-msg error';
            statusMsg.textContent = `Upload Error: ${data.detail}`;
        }
    } catch (err) {
        statusMsg.className = 'upload-status-msg error';
        statusMsg.textContent = `Server Connection Failed: ${err.message}`;
    } finally {
        submitBtn.disabled = false;
        submitBtn.innerHTML = '<i class="fa-solid fa-upload"></i> Process & Load Data';
    }
}
