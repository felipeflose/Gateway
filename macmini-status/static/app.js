/**
 * PyMonitor PRO - Dashboard Application Logic
 * Supports Grid Cards View and Table View, Auto-refresh, Process Actions & Live Metrics
 */

document.addEventListener('DOMContentLoaded', () => {
    // State
    let state = {
        processes: [],
        serverPid: null,
        autoRefreshInterval: 2000,
        timerId: null,
        currentFilter: 'all',
        searchTerm: '',
        viewMode: 'cards', // 'cards' or 'table'
        activeLogPid: null
    };

    // DOM Elements
    const cardsContainer = document.getElementById('process-cards-container');
    const tableContainer = document.getElementById('process-table-container');
    const processTableBody = document.getElementById('process-table-body');
    const emptyState = document.getElementById('empty-state');
    
    const searchInput = document.getElementById('search-input');
    const autoRefreshSelect = document.getElementById('auto-refresh-select');
    const btnManualRefresh = document.getElementById('btn-manual-refresh');

    const viewCardsBtn = document.getElementById('view-cards-btn');
    const viewTableBtn = document.getElementById('view-table-btn');

    // Metrics
    const metricActiveCount = document.getElementById('metric-active-count');
    const metricTotalCpu = document.getElementById('metric-total-cpu');
    const metricTotalMem = document.getElementById('metric-total-mem');
    const metricServerPid = document.getElementById('metric-server-pid');

    const kpiActiveBar = document.getElementById('kpi-active-bar');
    const kpiCpuBar = document.getElementById('kpi-cpu-bar');
    const kpiMemBar = document.getElementById('kpi-mem-bar');

    // Modals
    const modalLauncher = document.getElementById('modal-launcher');
    const modalLogs = document.getElementById('modal-logs');
    const modalDetails = document.getElementById('modal-details');

    const btnOpenLauncher = document.getElementById('btn-open-launcher');
    const btnCloseLauncher = document.getElementById('btn-close-launcher');
    const btnCloseLogs = document.getElementById('btn-close-logs');
    const btnCloseDetails = document.getElementById('btn-close-details');
    const btnRefreshLog = document.getElementById('btn-refresh-log');

    const presetList = document.getElementById('preset-list');
    const formCustomLaunch = document.getElementById('form-custom-launch');
    const formCreateScript = document.getElementById('form-create-script');

    const logConsole = document.getElementById('log-console');
    const modalLogPid = document.getElementById('modal-log-pid');
    const logScriptName = document.getElementById('log-script-name');

    // --- API Interactions ---

    async function fetchProcesses() {
        try {
            const res = await fetch('/api/processes');
            const data = await res.json();
            if (data.success) {
                state.processes = data.processes || [];
                state.serverPid = data.server_pid;

                const warningElem = document.getElementById('sandbox-warning');
                if (warningElem) {
                    if (data.ps_permission_error) {
                        warningElem.classList.remove('hidden');
                    } else {
                        warningElem.classList.add('hidden');
                    }
                }

                updateMetrics(data.summary, data.server_pid);
                renderView();
            }
        } catch (err) {
            console.error('Erro ao obter processos:', err);
        }
    }

    async function fetchAvailableScripts() {
        try {
            const res = await fetch('/api/available_scripts');
            const data = await res.json();
            if (data.success) {
                renderPresets(data.scripts || []);
            }
        } catch (err) {
            console.error('Erro ao listar scripts:', err);
        }
    }

    async function stopProcess(pid, force = false) {
        if (!confirm(`Deseja realmente desligar o processo PID #${pid}?`)) {
            return;
        }

        try {
            const res = await fetch('/api/process/stop', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ pid, force })
            });
            const data = await res.json();

            if (data.success) {
                showToast(data.message, 'success');
                fetchProcesses();
            } else {
                showToast(data.error || 'Erro ao encerrar processo.', 'error');
            }
        } catch (err) {
            showToast('Erro de rede ao tentar desligar processo.', 'error');
        }
    }

    async function startScript(scriptPath, args = '', cwd = '') {
        try {
            const res = await fetch('/api/process/start', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ script_path: scriptPath, args, cwd })
            });
            const data = await res.json();

            if (data.success) {
                showToast(data.message, 'success');
                closeLauncherModal();
                fetchProcesses();
            } else {
                showToast(data.error || 'Erro ao iniciar script.', 'error');
            }
        } catch (err) {
            showToast('Erro ao ligar script em segundo plano.', 'error');
        }
    }

    async function fetchLogs(pid) {
        state.activeLogPid = pid;
        modalLogPid.textContent = `PID #${pid}`;
        logConsole.textContent = 'Carregando logs...';
        openLogsModal();

        try {
            const res = await fetch(`/api/process/logs?pid=${pid}`);
            const data = await res.json();

            if (data.success) {
                logConsole.textContent = data.logs || '(Processo rodando em segundo plano. Aguardando saída de logs...)';
                logConsole.scrollTop = logConsole.scrollHeight;
            } else {
                logConsole.textContent = `Erro ao obter logs: ${data.error}`;
            }
        } catch (err) {
            logConsole.textContent = 'Erro ao se conectar para obter os logs.';
        }
    }

    // --- Renderers ---

    function updateMetrics(summary, serverPid) {
        const count = summary ? summary.count : 0;
        const cpu = summary ? summary.total_cpu : 0.0;
        const mem = summary ? summary.total_mem : 0.0;

        metricActiveCount.textContent = count;
        metricTotalCpu.textContent = `${cpu.toFixed(1)}%`;
        metricTotalMem.textContent = `${mem.toFixed(1)}%`;
        metricServerPid.textContent = serverPid ? `#${serverPid}` : '--';

        if (kpiActiveBar) kpiActiveBar.style.width = `${Math.min(count * 20, 100)}%`;
        if (kpiCpuBar) kpiCpuBar.style.width = `${Math.min(cpu, 100)}%`;
        if (kpiMemBar) kpiMemBar.style.width = `${Math.min(mem, 100)}%`;
    }

    function getFilteredProcesses() {
        return state.processes.filter(p => {
            const nameMatch = (p.app_name || '').toLowerCase().includes(state.searchTerm) ||
                              (p.script_name || '').toLowerCase().includes(state.searchTerm) ||
                              (p.command || '').toLowerCase().includes(state.searchTerm) ||
                              p.pid.toString().includes(state.searchTerm);

            let tabMatch = true;
            if (state.currentFilter === 'managed') {
                tabMatch = p.is_managed;
            } else if (state.currentFilter === 'system') {
                tabMatch = !p.is_managed && !p.is_self;
            }

            return nameMatch && tabMatch;
        });
    }

    function renderView() {
        const filtered = getFilteredProcesses();

        if (filtered.length === 0) {
            cardsContainer.innerHTML = '';
            processTableBody.innerHTML = '';
            cardsContainer.classList.add('hidden');
            tableContainer.classList.add('hidden');
            emptyState.classList.remove('hidden');
            return;
        }

        emptyState.classList.add('hidden');

        if (state.viewMode === 'cards') {
            tableContainer.classList.add('hidden');
            cardsContainer.classList.remove('hidden');
            renderCards(filtered);
        } else {
            cardsContainer.classList.add('hidden');
            tableContainer.classList.remove('hidden');
            renderTable(filtered);
        }
    }

    function renderCards(procs) {
        cardsContainer.innerHTML = procs.map(p => {
            let statusBadge = '';
            if (p.is_self) {
                statusBadge = `<span class="chip chip-amber">Servidor Manager</span>`;
            } else if (p.is_managed) {
                statusBadge = `<span class="chip chip-emerald">⚡ 2º Plano</span>`;
            } else {
                statusBadge = `<span class="chip chip-muted">Sistema</span>`;
            }

            const stopBtn = p.is_self ? '' : `
                <button class="btn btn-sm btn-danger btn-stop" data-pid="${p.pid}">
                    Desligar
                </button>
            `;

            return `
                <div class="app-card">
                    <div class="card-top">
                        <div class="card-app-info">
                            <div style="display: flex; align-items: center; gap: 8px;">
                                <span class="card-app-title">${escapeHtml(p.app_name || p.script_name)}</span>
                            </div>
                            <span class="card-app-desc">${escapeHtml(p.description || p.command)}</span>
                        </div>
                        <span class="card-pid-tag">#${p.pid}</span>
                    </div>

                    <div class="card-metrics-row">
                        <div class="metric-mini">
                            <span class="metric-mini-label">CPU</span>
                            <span class="metric-mini-val" style="color: #e100ff;">${p.cpu.toFixed(1)}%</span>
                        </div>
                        <div class="metric-mini">
                            <span class="metric-mini-label">RAM</span>
                            <span class="metric-mini-val" style="color: #34d399;">${p.mem.toFixed(1)}%</span>
                        </div>
                        <div class="metric-mini">
                            <span class="metric-mini-label">UPTIME</span>
                            <span class="metric-mini-val" style="color: #94a3b8; font-family: var(--font-mono);">${p.etime}</span>
                        </div>
                    </div>

                    <div class="card-cmd-preview" title="${escapeHtml(p.command)}">
                        > ${escapeHtml(p.command)}
                    </div>

                    <div class="card-footer">
                        ${statusBadge}
                        <div style="display: flex; gap: 6px;">
                            <button class="btn btn-sm btn-glass btn-details" data-pid="${p.pid}">Detalhes</button>
                            <button class="btn btn-sm btn-glass btn-logs" data-pid="${p.pid}" data-name="${escapeHtml(p.app_name || p.script_name)}">Logs</button>
                            ${stopBtn}
                        </div>
                    </div>
                </div>
            `;
        }).join('');

        attachActionListeners();
    }

    function renderTable(procs) {
        processTableBody.innerHTML = procs.map(p => {
            let statusBadge = '';
            if (p.is_self) {
                statusBadge = `<span class="chip chip-amber">Manager</span>`;
            } else if (p.is_managed) {
                statusBadge = `<span class="chip chip-emerald">2º Plano</span>`;
            } else {
                statusBadge = `<span class="chip chip-muted">Sistema</span>`;
            }

            const stopBtn = p.is_self ? '' : `
                <button class="btn btn-sm btn-danger btn-stop" data-pid="${p.pid}">
                    Desligar
                </button>
            `;

            return `
                <tr>
                    <td>
                        <div style="display: flex; align-items: center; gap: 8px;">
                            <strong style="color: #00f2fe; font-family: var(--font-mono);">#${p.pid}</strong>
                            <strong style="color: #fff;">${escapeHtml(p.app_name || p.script_name)}</strong>
                            ${statusBadge}
                        </div>
                    </td>
                    <td>
                        <span style="color: var(--text-secondary); font-size: 0.84rem;">${escapeHtml(p.description)}</span>
                    </td>
                    <td>
                        <span style="font-family: var(--font-mono); font-size: 0.78rem; color: var(--text-muted);">${escapeHtml(p.command)}</span>
                    </td>
                    <td><strong style="color: #e100ff;">${p.cpu.toFixed(1)}%</strong></td>
                    <td><strong style="color: #34d399;">${p.mem.toFixed(1)}%</strong></td>
                    <td><span style="font-family: var(--font-mono);">${p.etime}</span></td>
                    <td>
                        <div style="display: flex; justify-content: flex-end; gap: 6px;">
                            <button class="btn btn-sm btn-glass btn-details" data-pid="${p.pid}">Detalhes</button>
                            <button class="btn btn-sm btn-glass btn-logs" data-pid="${p.pid}" data-name="${escapeHtml(p.app_name || p.script_name)}">Logs</button>
                            ${stopBtn}
                        </div>
                    </td>
                </tr>
            `;
        }).join('');

        attachActionListeners();
    }

    function attachActionListeners() {
        document.querySelectorAll('.btn-stop').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const pid = e.currentTarget.getAttribute('data-pid');
                stopProcess(pid);
            });
        });

        document.querySelectorAll('.btn-logs').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const pid = e.currentTarget.getAttribute('data-pid');
                const name = e.currentTarget.getAttribute('data-name');
                logScriptName.textContent = `Script: ${name}`;
                fetchLogs(pid);
            });
        });

        document.querySelectorAll('.btn-details').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const pid = parseInt(e.currentTarget.getAttribute('data-pid'), 10);
                showProcessDetails(pid);
            });
        });
    }

    function renderPresets(scripts) {
        if (scripts.length === 0) {
            presetList.innerHTML = '<p style="color: var(--text-muted);">Nenhum script encontrado na pasta scripts/.</p>';
            return;
        }

        presetList.innerHTML = scripts.map(s => `
            <div class="preset-card">
                <div>
                    <strong style="color: #fff; font-size: 0.95rem;">${escapeHtml(s.name)}</strong>
                    <div style="font-size: 0.78rem; color: var(--text-muted);">${escapeHtml(s.relative)}</div>
                </div>
                <button class="btn btn-sm btn-gradient btn-launch-preset" data-path="${escapeHtml(s.path)}" data-args="${escapeHtml(s.args || '')}" data-cwd="${escapeHtml(s.cwd || '')}">
                    ⚡ Ligar Agora
                </button>
            </div>
        `).join('');

        document.querySelectorAll('.btn-launch-preset').forEach(btn => {
            btn.addEventListener('click', (e) => {
                const path = e.currentTarget.getAttribute('data-path');
                const args = e.currentTarget.getAttribute('data-args');
                const cwd = e.currentTarget.getAttribute('data-cwd');
                startScript(path, args, cwd);
            });
        });
    }

    function showProcessDetails(pid) {
        const proc = state.processes.find(p => p.pid === pid);
        if (!proc) return;

        document.getElementById('detail-pid').textContent = `PID #${proc.pid}`;
        document.getElementById('detail-script-name').textContent = proc.app_name || proc.script_name;
        document.getElementById('detail-desc').textContent = proc.description || proc.command;
        document.getElementById('detail-ppid').textContent = proc.ppid ? `#${proc.ppid}` : 'Desconhecido';
        document.getElementById('detail-etime').textContent = proc.etime;
        document.getElementById('detail-resources').textContent = `CPU: ${proc.cpu.toFixed(1)}% | RAM: ${proc.mem.toFixed(1)}%`;
        document.getElementById('detail-full-cmd').textContent = proc.command;

        let statusBadge = '';
        if (proc.is_self) {
            statusBadge = `<span class="chip chip-amber">Servidor Manager</span>`;
        } else if (proc.is_managed) {
            statusBadge = `<span class="chip chip-emerald">⚡ 2º Plano</span>`;
        } else {
            statusBadge = `<span class="chip chip-muted">Sistema</span>`;
        }
        document.getElementById('detail-status-badge').innerHTML = statusBadge;

        modalDetails.classList.remove('hidden');
    }

    // --- Helpers & Modals ---

    function setupAutoRefresh() {
        if (state.timerId) clearInterval(state.timerId);
        if (state.autoRefreshInterval > 0) {
            state.timerId = setInterval(fetchProcesses, state.autoRefreshInterval);
        }
    }

    function openLauncherModal() {
        fetchAvailableScripts();
        modalLauncher.classList.remove('hidden');
    }

    function closeLauncherModal() {
        modalLauncher.classList.add('hidden');
    }

    function openLogsModal() {
        modalLogs.classList.remove('hidden');
    }

    function closeLogsModal() {
        modalLogs.classList.add('hidden');
        state.activeLogPid = null;
    }

    function showToast(message, type = 'success') {
        const container = document.getElementById('toast-container');
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.textContent = message;
        container.appendChild(toast);

        setTimeout(() => {
            toast.style.opacity = '0';
            setTimeout(() => toast.remove(), 300);
        }, 3500);
    }

    function escapeHtml(str) {
        if (!str) return '';
        return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
    }

    // --- Event Listeners ---

    searchInput.addEventListener('input', (e) => {
        state.searchTerm = e.target.value.toLowerCase().trim();
        renderView();
    });

    document.querySelectorAll('.filter-tabs .tab-pill').forEach(btn => {
        btn.addEventListener('click', (e) => {
            document.querySelectorAll('.filter-tabs .tab-pill').forEach(p => p.classList.remove('active'));
            e.target.classList.add('active');
            state.currentFilter = e.target.getAttribute('data-filter');
            renderView();
        });
    });

    viewCardsBtn.addEventListener('click', () => {
        viewCardsBtn.classList.add('active');
        viewTableBtn.classList.remove('active');
        state.viewMode = 'cards';
        renderView();
    });

    viewTableBtn.addEventListener('click', () => {
        viewTableBtn.classList.add('active');
        viewCardsBtn.classList.remove('active');
        state.viewMode = 'table';
        renderView();
    });

    autoRefreshSelect.addEventListener('change', (e) => {
        state.autoRefreshInterval = parseInt(e.target.value, 10);
        setupAutoRefresh();
    });

    btnManualRefresh.addEventListener('click', () => {
        fetchProcesses();
        showToast('Status dos processos atualizado!', 'success');
    });

    const btnRecreateAll = document.getElementById('btn-recreate-all');
    if (btnRecreateAll) {
        btnRecreateAll.addEventListener('click', async () => {
            if (!confirm("Deseja encerrar as instâncias externas soltas e recriar todas as aplicações sob o controle direto do PyMonitor?")) {
                return;
            }
            try {
                const res = await fetch('/api/process/recreate_all', { method: 'POST' });
                const data = await res.json();
                if (data.success) {
                    showToast(data.message, 'success');
                    fetchProcesses();
                } else {
                    showToast(data.error || 'Erro ao recriar aplicações.', 'error');
                }
            } catch (err) {
                showToast('Erro de conexão ao recriar aplicações.', 'error');
            }
        });
    }

    btnOpenLauncher.addEventListener('click', openLauncherModal);
    btnCloseLauncher.addEventListener('click', closeLauncherModal);
    btnCloseLogs.addEventListener('click', closeLogsModal);

    if (btnCloseDetails) {
        btnCloseDetails.addEventListener('click', () => {
            modalDetails.classList.add('hidden');
        });
    }

    btnRefreshLog.addEventListener('click', () => {
        if (state.activeLogPid) {
            fetchLogs(state.activeLogPid);
        }
    });

    // Launcher Tabs
    document.querySelectorAll('.nav-tab').forEach(btn => {
        btn.addEventListener('click', (e) => {
            document.querySelectorAll('.nav-tab').forEach(b => b.classList.remove('active'));
            document.querySelectorAll('.tab-pane').forEach(c => c.classList.remove('active'));
            
            e.target.classList.add('active');
            const tabId = e.target.getAttribute('data-tab');
            document.getElementById(tabId).classList.add('active');
        });
    });

    formCustomLaunch.addEventListener('submit', (e) => {
        e.preventDefault();
        const path = document.getElementById('input-script-path').value.trim();
        const args = document.getElementById('input-script-args').value.trim();
        if (path) {
            startScript(path, args);
        }
    });

    formCreateScript.addEventListener('submit', async (e) => {
        e.preventDefault();
        const filename = document.getElementById('create-filename').value.trim();
        const code = document.getElementById('create-code').value;

        if (!filename.endswith('.py')) {
            showToast('O arquivo deve ter extensão .py', 'error');
            return;
        }

        try {
            const res = await fetch('/api/script/create', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ filename, code })
            });
            const data = await res.json();

            if (data.success) {
                showToast(data.message, 'success');
                startScript(data.path);
            } else {
                showToast(data.error || 'Erro ao criar script.', 'error');
            }
        } catch (err) {
            showToast('Erro de conexão ao salvar script.', 'error');
        }
    });

    // Initial load
    fetchProcesses();
    setupAutoRefresh();
});
