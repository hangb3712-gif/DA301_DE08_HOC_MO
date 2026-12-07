const API_BASE = window.AGENT_API_BASE || '';
let currentSessionId = 'sess_' + Math.random().toString(36).slice(2, 10);
let currentRunId = null;
let pollTimer = null;
let latestReportDocx = null;

function downloadBase64Docx() {
  if (!latestReportDocx || !latestReportDocx.b64) return false;
  const bin = atob(latestReportDocx.b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const blob = new Blob([bytes], { type: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document' });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = latestReportDocx.name || 'HocMo_Diagnostic_Report.docx';
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 4000);
  return true;
}

const TAB_TITLES = {
  home: 'Trang chủ – Tổng quan',
  upload: 'Tải dữ liệu & Kiểm tra tự động',
  progress: 'Tiến trình phân tích dữ liệu',
  overview: 'Kết quả kinh doanh tổng quan',
  analytics: 'Phân tích dữ liệu chi tiết',
  diagnosis: 'Chẩn đoán kinh doanh & Đề xuất',
  quality: 'Chất lượng và độ tin cậy dữ liệu',
  reports: 'Tải xuống báo cáo & Tệp kết quả',
};

const FRIENDLY_FILE_NAMES = {
  'source_A.csv': 'Dữ liệu đăng ký khóa học (Nguồn A)',
  'source_B.csv': 'Dữ liệu đăng ký khóa học (Nguồn B)',
  'units.csv': 'Danh sách 30 cơ sở đào tạo',
  'items.csv': 'Danh sách 120 khóa học',
  'parties.csv': 'Danh sách phân nhóm học viên',
  'targets.csv': 'Chỉ tiêu doanh thu tháng – cơ sở 2025',
  'context.csv': 'Thông tin bối cảnh khuyến mại & ngày hoạt động',
  'events.csv': 'Nhật ký tương tác học tập',
  'replay_batch.csv': 'Lô kiểm thử nạp lại (tháng 01/2026)',
};

document.querySelectorAll('.nav-item').forEach(item => {
  item.addEventListener('click', () => {
    switchTab(item.dataset.tab);
    document.getElementById('sidebar').classList.remove('open');
  });
});

function switchTab(tabId) {
  document.querySelectorAll('.nav-item').forEach(el => el.classList.toggle('active', el.dataset.tab === tabId));
  document.querySelectorAll('.tab-section').forEach(el => el.classList.toggle('active', el.id === 'tab-' + tabId));
  document.getElementById('topbarTitle').textContent = TAB_TITLES[tabId] || 'Học Mở AI';
}

document.querySelectorAll('#analyticsPills .pill-btn').forEach(btn => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('#analyticsPills .pill-btn').forEach(b => b.classList.remove('active'));
    document.querySelectorAll('#tab-analytics .sub-panel').forEach(p => p.classList.remove('active'));
    btn.classList.add('active');
    document.getElementById('panel-' + btn.dataset.panel).classList.add('active');
  });
});

function openGlossary() { document.getElementById('glossaryModal').classList.add('open'); }
function closeGlossary() { document.getElementById('glossaryModal').classList.remove('open'); }

function fmt(n, digits = 0) {
  if (n === null || n === undefined || Number.isNaN(Number(n))) return 'Chưa có';
  return Number(n).toLocaleString('vi-VN', { minimumFractionDigits: digits, maximumFractionDigits: digits });
}
function fmtB(vnd) { return vnd == null ? 'Chưa có' : (Number(vnd) / 1e9).toFixed(2).replace('.', ',') + ' tỷ VNĐ'; }
function fmtM(vnd) { return vnd == null ? 'Chưa có' : (Number(vnd) / 1e6).toFixed(2).replace('.', ',') + ' triệu VNĐ'; }

function humanizeError(rawErr) {
  const s = String(rawErr || '');
  const m = s.match(/Tệp\s+([^\s]+)\s+thiếu cột bắt buộc:\s*\[([^\]]+)\]/i);
  if (m) return `File ${m[1]} đang thiếu cột bắt buộc: ${m[2].replace(/['"]/g, '')}. Bạn vui lòng bổ sung trước khi tiếp tục.`;
  if (s.includes('ERR_CONFLICTING_DUPLICATE')) return 'Phát hiện mã đăng ký trùng nhưng khác nội dung. Hệ thống đã tạm dừng để bạn kiểm tra.';
  return 'Hệ thống phát hiện dữ liệu chưa đạt yêu cầu kiểm tra nên đã tạm dừng an toàn.';
}

window.addEventListener('DOMContentLoaded', async () => {
  await checkHealth();
  await refreshUploadStatus();
  await loadRunHistory(true);
  setupDropzone();
});

async function checkHealth() {
  try {
    const r = await fetch(`${API_BASE}/api/v1/health`);
    const d = await r.json();
    document.getElementById('sysHealthText').innerHTML = d.status === 'OK'
      ? '<span style="color:#4b6b4e;font-weight:700;">● Hệ thống đang hoạt động</span>'
      : '<span style="color:#943d44;font-weight:700;">● Hệ thống tạm ngưng</span>';
  } catch {
    document.getElementById('sysHealthText').innerHTML = '<span style="color:#943d44;font-weight:700;">● Chưa kết nối máy chủ</span>';
  }
}

function setupDropzone() {
  const dz = document.getElementById('dropzone');
  const inp = document.getElementById('multiFileInput');
  dz.addEventListener('dragover', e => { e.preventDefault(); dz.classList.add('dragover'); });
  dz.addEventListener('dragleave', () => dz.classList.remove('dragover'));
  dz.addEventListener('drop', e => { e.preventDefault(); dz.classList.remove('dragover'); handleFiles(e.dataTransfer.files); });
  inp.addEventListener('change', e => handleFiles(e.target.files));
}

async function handleFiles(fileList) {
  if (!fileList || !fileList.length) return;
  const filesPayload = [];
  for (const f of fileList) {
    if (!f.name.toLowerCase().endsWith('.csv')) { alert(`Tệp "${f.name}" không phải CSV.`); continue; }
    filesPayload.push({ filename: f.name, content: await f.text() });
  }
  if (!filesPayload.length) return;
  const fallback = document.getElementById('useFallbackChk').checked;
  const resp = await fetch(`${API_BASE}/api/v1/upload`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ session_id: currentSessionId, use_workspace_fallback: fallback, files: filesPayload })
  });
  renderUploadStatus(await resp.json());
}

async function refreshUploadStatus() {
  const fallback = document.getElementById('useFallbackChk').checked;
  const resp = await fetch(`${API_BASE}/api/v1/upload/status?session_id=${currentSessionId}&fallback=${fallback}`);
  renderUploadStatus(await resp.json());
}

async function clearUploadSession() {
  await fetch(`${API_BASE}/api/v1/upload?session_id=${currentSessionId}`, { method: 'DELETE' });
  document.getElementById('multiFileInput').value = '';
  await refreshUploadStatus();
}

function renderUploadStatus(data) {
  const fb = document.getElementById('uploadFeedbackBox');
  const sumEl = document.getElementById('uploadConfirmSummary');
  const coreFiles = (data.files || []).filter(f => f.filename !== 'replay_batch.csv');

  if (data.schema_errors && data.schema_errors.length) {
    fb.innerHTML = `<div class="notice notice-err"><strong>Phát hiện lỗi cấu trúc dữ liệu:</strong><br/>${data.schema_errors.join('<br/>')}</div>`;
    sumEl.innerHTML = 'Có tệp dữ liệu chưa đạt chuẩn. Nếu bắt đầu, hệ thống sẽ tạm dừng để bảo vệ kết quả cũ.';
  } else if (data.missing_required_files && data.missing_required_files.length) {
    fb.innerHTML = `<div class="notice notice-warn"><strong>Thiếu tệp bắt buộc:</strong> ${data.missing_required_files.join(', ')}</div>`;
    sumEl.innerHTML = `Còn thiếu ${data.missing_required_files.length} tệp bắt buộc.`;
  } else {
    fb.innerHTML = `<div class="notice notice-sage"><strong>Tất cả 8 tệp dữ liệu lịch sử năm 2025 đã sẵn sàng và hợp lệ.</strong></div>`;
    sumEl.innerHTML = 'Bộ dữ liệu đã vượt qua kiểm tra ban đầu. Bấm <strong>BẮT ĐẦU PHÂN TÍCH</strong> để hệ thống tự động xử lý.';
  }

  const rows = coreFiles.map(f => {
    const badgeHtml = f.source === 'missing' ? '<span class="badge badge-err">Chưa có tệp</span>'
      : (!f.valid ? '<span class="badge badge-err">Không hợp lệ</span>'
      : (f.source === 'uploaded' ? '<span class="badge badge-ok">Đã nhận · Hợp lệ</span>' : '<span class="badge badge-neutral">Dữ liệu bài thực hành</span>'));
    const noteText = !f.valid && f.missing_columns && f.missing_columns.length
      ? `Thiếu cột: ${f.missing_columns.join(', ')}`
      : (f.source === 'uploaded' ? `${fmt(f.rows)} dòng · ${f.cols} cột` : 'Sẵn sàng trên máy chủ');
    return `<tr><td><strong>${f.filename}</strong><br/><span style="font-size:11.5px;color:var(--slate-muted);">${FRIENDLY_FILE_NAMES[f.filename] || f.description}</span></td><td>${f.size_bytes ? (f.size_bytes / 1024).toFixed(1) + ' KB' : '—'}</td><td>${badgeHtml}</td><td>${noteText}</td></tr>`;
  }).join('');
  document.getElementById('uploadStatusTable').innerHTML = `<table><tr><th>Tệp dữ liệu</th><th>Dung lượng</th><th>Trạng thái</th><th>Chi tiết kiểm tra</th></tr>${rows}</table>`;
}

async function startAnalysis(runMode, useSession) {
  switchTab('progress');
  document.getElementById('goToOverviewBtn').disabled = true;
  document.getElementById('liveProgressBar').style.width = '5%';
  document.getElementById('heroStatusText').textContent = 'ĐANG CHẠY...';
  resetStageCards();

  try {
    const fallback = document.getElementById('useFallbackChk').checked;
    const resp = await fetch(`${API_BASE}/api/v1/runs`, {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ run_mode: runMode, session_id: useSession ? currentSessionId : null, use_workspace_fallback: fallback, sync: false })
    });
    const d = await resp.json();
    currentRunId = d.run_id;
    document.getElementById('activeRunBadge').textContent = `Phiên: ${currentRunId}`;
    // If backend returned full synchronous results (e.g. Vercel serverless), render immediately!
    if (d.state && d.state.status && d.state.status !== 'RUNNING') {
      renderAllViews(d);
      document.getElementById('liveProgressBar').style.width = d.state.status === 'COMPLETED' ? '100%' : '25%';
      const stageBadge = document.getElementById('liveStageBadge');
      if (d.state.status === 'COMPLETED') {
        stageBadge.className = d.state.hitl_status === 'WARN' ? 'badge badge-warn' : 'badge badge-ok';
        stageBadge.textContent = d.state.hitl_status === 'WARN' ? 'Hoàn thành (Có lưu ý)' : 'Hoàn thành';
        document.getElementById('heroStatusText').textContent = 'HOÀN TẤT';
        document.getElementById('liveProgressText').textContent = `Đã phân tích xong trong ${(d.state.total_duration_ms / 1000).toFixed(1)} giây.`;
        document.getElementById('goToOverviewBtn').disabled = false;
        ['SKL_01_DATA_PREP', 'SKL_02_EDA', 'SKL_03_KPI', 'SKL_04_DIAGNOSIS'].forEach(id => {
          const card = document.getElementById('stage-' + id);
          const badge = document.getElementById('badge-' + id);
          if ((d.state.completed_skills || []).includes(id)) {
            card.classList.add('done'); badge.className = 'badge badge-ok'; badge.textContent = 'Hoàn thành';
          }
        });
      } else {
        stageBadge.className = 'badge badge-err'; stageBadge.textContent = 'Đã tạm dừng';
        document.getElementById('heroStatusText').textContent = 'TẠM DỪNG';
      }
      await loadRunHistory(false);
      return;
    }
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(() => pollRunStatus(currentRunId), 900);
    await pollRunStatus(currentRunId);
  } catch {
    document.getElementById('liveProgressText').textContent = 'Không thể kết nối máy chủ xử lý.';
  }
}

function resetStageCards() {
  ['SKL_01_DATA_PREP', 'SKL_02_EDA', 'SKL_03_KPI', 'SKL_04_DIAGNOSIS'].forEach(id => {
    document.getElementById('stage-' + id).className = 'stage-card';
    const b = document.getElementById('badge-' + id);
    b.className = 'badge badge-neutral'; b.textContent = 'Chờ xử lý';
    document.getElementById('time-' + id).textContent = '';
  });
}

async function pollRunStatus(runId) {
  const resp = await fetch(`${API_BASE}/api/v1/runs/${runId}/status`);
  const st = await resp.json();
  document.getElementById('liveProgressBar').style.width = (st.progress_pct || 0) + '%';
  const stageBadge = document.getElementById('liveStageBadge');
  if (st.status === 'COMPLETED') {
    stageBadge.className = st.hitl_status === 'WARN' ? 'badge badge-warn' : 'badge badge-ok';
    stageBadge.textContent = st.hitl_status === 'WARN' ? 'Hoàn thành (Có lưu ý)' : 'Hoàn thành';
    document.getElementById('heroStatusText').textContent = 'HOÀN TẤT';
    document.getElementById('liveProgressText').textContent = `Đã phân tích xong trong ${(st.total_duration_ms / 1000).toFixed(1)} giây.`;
  } else if (st.status === 'HALTED_CHECKPOINT' || st.status === 'FAILED') {
    stageBadge.className = 'badge badge-err'; stageBadge.textContent = 'Đã tạm dừng';
    document.getElementById('heroStatusText').textContent = 'TẠM DỪNG';
  } else {
    stageBadge.className = 'badge badge-warn'; stageBadge.textContent = 'Đang xử lý';
    document.getElementById('liveProgressText').textContent = `${st.stage_label || 'Đang xử lý'} (${st.progress_pct || 0}%)`;
  }

  resetStageCards();
  const doneSet = new Set(st.completed_skills || []);
  ['SKL_01_DATA_PREP', 'SKL_02_EDA', 'SKL_03_KPI', 'SKL_04_DIAGNOSIS'].forEach(id => {
    const card = document.getElementById('stage-' + id);
    const badge = document.getElementById('badge-' + id);
    const tm = document.getElementById('time-' + id);
    const dur = st.skill_durations_ms && st.skill_durations_ms[id];
    if (doneSet.has(id)) {
      card.classList.add('done'); badge.className = 'badge badge-ok'; badge.textContent = 'Hoàn thành';
      if (dur) tm.textContent = `Thời gian: ${(dur / 1000).toFixed(2)} giây`;
    } else if (st.stage_code === id && st.status === 'RUNNING') {
      card.classList.add('active'); badge.className = 'badge badge-warn'; badge.textContent = 'Đang xử lý...';
    }
  });
  renderCheckpoints(st);
  if (st.status !== 'RUNNING') {
    if (pollTimer) { clearInterval(pollTimer); pollTimer = null; }
    if (st.status === 'COMPLETED') document.getElementById('goToOverviewBtn').disabled = false;
    await loadRunResults(runId);
    await loadRunHistory(false);
  }
}

function renderCheckpoints(st) {
  const alerts = [];
  if (st.errors && st.errors.length) alerts.push(`<div class="notice notice-err"><strong>Hệ thống đã tạm dừng:</strong><br/>${st.errors.map(humanizeError).join('<br/>')}</div>`);
  if (st.warnings && st.warnings.length) alerts.push(`<div class="notice notice-warn"><strong>Lưu ý cần xem xét:</strong><br/>${st.warnings.join('<br/>')}</div>`);
  document.getElementById('hitlAlertsBox').innerHTML = alerts.join('');
  const cpLabels = { CP1_SCHEMA: 'Chốt 1: Kiểm tra tệp & cấu trúc cột', CP2_RECONCILIATION: 'Chốt 2: Đối soát dòng & trùng lặp', CP3_JOIN_VALIDATION: 'Chốt 3: Ghép nối & bảo toàn doanh thu' };
  const decLabels = { CONTINUE: 'Đạt – Tiếp tục', WARN: 'Cần lưu ý', HALT: 'Tạm dừng' };
  const cps = st.checkpoints || [];
  document.getElementById('checkpointsTableWrap').innerHTML = cps.length ? `<table><tr><th>Điểm kiểm soát</th><th>Trạng thái</th><th>Diễn giải</th></tr>${cps.map(c => `<tr><td><strong>${cpLabels[c.checkpoint_id] || c.checkpoint_id}</strong></td><td><span class="badge badge-${c.decision}">${decLabels[c.decision] || c.decision}</span></td><td>${c.message}</td></tr>`).join('')}</table>` : '<p style="color:var(--slate-muted);">Chưa có dữ liệu kiểm soát.</p>';
}

async function loadRunHistory(autoLoadLatest = false) {
  const resp = await fetch(`${API_BASE}/api/v1/runs`);
  const runs = (await resp.json()).runs || [];
  if (!runs.length) {
    document.getElementById('runHistoryWrap').innerHTML = '<p style="color:var(--slate-muted);">Chưa có phiên phân tích nào.</p>';
    return;
  }
  const rows = runs.map(r => `<tr>
    <td><strong>${r.run_id}</strong></td>
    <td>${r.run_mode === 'replay_test' ? 'Kiểm thử nạp lại' : 'Phân tích 2025'}</td>
    <td><span class="badge badge-${r.status}">${r.status === 'COMPLETED' ? 'Hoàn thành' : 'Tạm dừng'}</span></td>
    <td>${r.kpi_preview && r.kpi_preview.clean_rows ? fmt(r.kpi_preview.clean_rows) + ' dòng' : '—'}</td>
    <td>${r.kpi_preview && r.kpi_preview.revenue_vnd ? fmtB(r.kpi_preview.revenue_vnd) : '—'}</td>
    <td>${r.total_duration_ms ? (r.total_duration_ms / 1000).toFixed(1) + 's' : '—'}</td>
    <td><button class="btn btn-outline" style="padding:5px 12px;font-size:12px;" onclick="openRun('${r.run_id}')">Mở kết quả</button></td>
  </tr>`).join('');
  document.getElementById('runHistoryWrap').innerHTML = `<table><tr><th>Mã phiên</th><th>Loại</th><th>Trạng thái</th><th>Dữ liệu sạch</th><th>Doanh thu</th><th>Thời gian</th><th></th></tr>${rows}</table>`;
  if (autoLoadLatest && !currentRunId) {
    const latestOk = runs.find(r => r.status === 'COMPLETED' && r.run_mode === 'historical_2025') || runs.find(r => r.status === 'COMPLETED') || runs[0];
    if (latestOk) await loadRunResults(latestOk.run_id);
  }
}

async function openRun(runId) { await loadRunResults(runId); switchTab('overview'); }

async function loadRunResults(runId) {
  currentRunId = runId;
  const resp = await fetch(`${API_BASE}/api/v1/runs/${runId}/results`);
  const data = await resp.json();
  document.getElementById('activeRunBadge').textContent = `Đang xem: ${runId}`;
  renderAllViews(data);
}

function renderAllViews(data) {
  const st = data.state || {};
  renderCheckpoints(st);
  const dq = data.data_quality && data.data_quality.reconciliation;
  const kpi = data.kpi_overall && data.kpi_overall.full_year_2025;
  const q3 = data.kpi_overall && data.kpi_overall.q3_2025;
  const q4 = data.kpi_overall && data.kpi_overall.q4_2025;

  if (dq && kpi && q3 && q4) {
    const revChg = ((q4.revenue_vnd - q3.revenue_vnd) / q3.revenue_vnd * 100).toFixed(2);
    const gpChg = ((q4.gross_profit_vnd - q3.gross_profit_vnd) / q3.gross_profit_vnd * 100).toFixed(2);
    const gmDiff = (q4.gross_margin_pct - q3.gross_margin_pct).toFixed(2);
    const aovChg = ((q4.aov_vnd - q3.aov_vnd) / q3.aov_vnd * 100).toFixed(2);
    const tgtDiff = (q4.target_attainment_pct - q3.target_attainment_pct).toFixed(2);
    const attDiff = (q4.attendance_pct_mean - q3.attendance_pct_mean).toFixed(2);

    const hBadge = document.getElementById('homeStatusBadge');
    hBadge.className = 'badge badge-ok'; hBadge.textContent = `Đã cập nhật (${data.run_id})`;

    document.getElementById('homeKpiCards').innerHTML = `
      <div class="kpi-card positive"><div class="kpi-label">Tổng doanh thu năm 2025</div><div class="kpi-val">${fmtB(kpi.revenue_vnd)}</div><p class="kpi-explain">Quý IV tăng ${revChg}% so với Quý III</p></div>
      <div class="kpi-card accent"><div class="kpi-label">Tổng lợi nhuận gộp</div><div class="kpi-val">${fmtB(kpi.gross_profit_vnd)}</div><p class="kpi-explain">Quý IV giảm ${Math.abs(gpChg)}% so với Quý III</p></div>
      <div class="kpi-card"><div class="kpi-label">Biên lợi nhuận gộp</div><div class="kpi-val">${fmt(kpi.gross_margin_pct, 2)}%</div><p class="kpi-explain">Quý IV giảm ${Math.abs(gmDiff)} điểm % so với Quý III</p></div>
      <div class="kpi-card positive"><div class="kpi-label">Dữ liệu hợp lệ</div><div class="kpi-val">${fmt(dq.clean_rows)} / ${fmt(dq.raw_rows)}</div><p class="kpi-explain">Đối soát chính xác, không thất lạc dòng nào</p></div>
    `;

    document.getElementById('overviewKpiCards').innerHTML = `
      <div class="kpi-card positive"><div class="kpi-label">Tổng doanh thu ghi nhận</div><div class="kpi-val">${fmtB(kpi.revenue_vnd)}</div><div class="kpi-compare">Q3: ${fmtB(q3.revenue_vnd)} → Q4: ${fmtB(q4.revenue_vnd)} (+${revChg}%)</div><p class="kpi-explain">Tổng học phí thực thu của ${fmt(kpi.completed_tx)} lượt đăng ký hoàn tất.</p></div>
      <div class="kpi-card accent"><div class="kpi-label">Tổng lợi nhuận gộp</div><div class="kpi-val">${fmtB(kpi.gross_profit_vnd)}</div><div class="kpi-compare">Q3: ${fmtB(q3.gross_profit_vnd)} → Q4: ${fmtB(q4.gross_profit_vnd)} (${gpChg}%)</div><p class="kpi-explain">Lợi nhuận sau chi phí trực tiếp giảm ở Quý IV dù doanh thu tăng nhẹ.</p></div>
      <div class="kpi-card accent"><div class="kpi-label">Biên lợi nhuận gộp</div><div class="kpi-val">${fmt(kpi.gross_margin_pct, 2)}%</div><div class="kpi-compare">Q3: ${fmt(q3.gross_margin_pct, 2)}% → Q4: ${fmt(q4.gross_margin_pct, 2)}% (${gmDiff} điểm %)</div><p class="kpi-explain">Hiệu quả sinh lời trên mỗi đồng doanh thu giảm rõ rệt trong Quý IV.</p></div>
      <div class="kpi-card positive"><div class="kpi-label">Giá trị trung bình mỗi lượt đăng ký</div><div class="kpi-val">${fmtM(kpi.aov_vnd)}</div><div class="kpi-compare">Q3: ${fmtM(q3.aov_vnd)} → Q4: ${fmtM(q4.aov_vnd)} (+${aovChg}%)</div><p class="kpi-explain">Giá trị mỗi đơn tăng giúp bù đắp lượng lượt đăng ký giảm ở Quý IV.</p></div>
      <div class="kpi-card positive"><div class="kpi-label">Tỷ lệ hoàn thành mục tiêu</div><div class="kpi-val">${fmt(kpi.target_attainment_pct, 2)}%</div><div class="kpi-compare">Q3: ${fmt(q3.target_attainment_pct, 2)}% → Q4: ${fmt(q4.target_attainment_pct, 2)}% (+${tgtDiff} điểm %)</div><p class="kpi-explain">Cải thiện nhẹ ở Quý IV nhưng vẫn thấp hơn kế hoạch 100%.</p></div>
      <div class="kpi-card"><div class="kpi-label">Tỷ lệ tham gia học trung bình</div><div class="kpi-val">${fmt(kpi.attendance_pct_mean, 2)}%</div><div class="kpi-compare">Q3: ${fmt(q3.attendance_pct_mean, 2)}% → Q4: ${fmt(q4.attendance_pct_mean, 2)}% (+${attDiff} điểm %)</div><p class="kpi-explain">Chỉ phản ánh mức tham gia ghi nhận, không đánh giá chất lượng giảng dạy.</p></div>
    `;
  }

  if (data.filter_options) {
    populateSelect('fltQuarter', data.filter_options.quarters, 'Cả năm 2025');
    populateSelect('fltChannel', data.filter_options.channels, 'Tất cả các kênh');
    populateSelect('fltCategory', data.filter_options.categories, 'Tất cả nhóm khóa');
    populateSelect('fltCampus', data.filter_options.campuses, 'Tất cả 30 cơ sở');
    applyDynamicFilter();
  }

  renderAnalyticsPanels(data);

  if (data.diagnosis) {
    const d = data.diagnosis;
    document.getElementById('insightsWrap').innerHTML = (d.insights || []).map((ins, i) => `<div class="insight-card"><span class="badge badge-warn">Phát hiện ${i + 1}</span><h3 style="margin:8px 0 6px;font-size:15.5px;">${ins.title}</h3><p style="margin:0 0 6px;font-size:13.5px;"><strong>Số liệu:</strong> ${ins.quantitative_evidence}</p><p style="margin:0;font-size:13px;color:var(--slate-muted);"><strong>Ý nghĩa:</strong> ${ins.business_implication}</p></div>`).join('');
    document.getElementById('actionsWrap').innerHTML = (d.management_actions || []).map((a, i) => `<div class="action-card"><span class="badge badge-ok">Đề xuất ${i + 1}</span><h3 style="margin:8px 0 8px;font-size:15.5px;">${a.action_name}</h3><div style="font-size:13.2px;display:grid;gap:6px;"><div><strong>Vấn đề:</strong> ${a.problem_addressed}</div><div><strong>Đối tượng:</strong> ${a.target_audience}</div><div><strong>Triển khai:</strong> ${a.implementation_steps}</div><div><strong>KPI theo dõi:</strong> ${a.tracking_kpis} | <strong>Thời gian:</strong> ${a.evaluation_timeline}</div><div style="color:var(--slate-muted);"><strong>Giới hạn:</strong> ${a.risks_and_limitations}</div></div></div>`).join('');
    document.getElementById('hypothesesWrap').innerHTML = `<table><tr><th>Giả thuyết</th><th>Phương pháp</th><th>Cỡ mẫu</th><th>Kết luận</th><th>Ý nghĩa</th></tr>${(d.hypotheses || []).map(h => `<tr><td><strong>${h.hypothesis_name}</strong></td><td>${h.method}</td><td>${fmt(h.sample_size)}</td><td><strong>${h.conclusion}</strong> (p=${h.p_value})</td><td>${h.business_meaning}</td></tr>`).join('')}</table>`;
  }

  if (dq) {
    const outCnt = data.data_quality.outliers ? data.data_quality.outliers.count : 0;
    document.getElementById('dqCards').innerHTML = `
      <div class="kpi-card"><div class="kpi-label">Tổng số dòng</div><div class="kpi-val">${fmt(dq.raw_rows)}</div></div>
      <div class="kpi-card positive"><div class="kpi-label">Dữ liệu hợp lệ</div><div class="kpi-val">${fmt(dq.clean_rows)}</div></div>
      <div class="kpi-card peach"><div class="kpi-label">Ngoại lai hợp lệ</div><div class="kpi-val">${fmt(outCnt)}</div></div>
      <div class="kpi-card accent"><div class="kpi-label">Bị cách ly</div><div class="kpi-val">${fmt(dq.quarantine_rows)}</div></div>
      <div class="kpi-card"><div class="kpi-label">Trùng lặp</div><div class="kpi-val">${fmt(dq.duplicate_rows)}</div></div>
      <div class="kpi-card positive"><div class="kpi-label">Đối soát</div><div class="kpi-val">${dq.row_balance_ok ? 'Khớp 100%' : 'Lệch'}</div></div>
    `;
    document.getElementById('dqExplainNote').innerHTML = `Hệ thống cách ly <strong>${fmt(dq.quarantine_rows)}</strong> dòng lỗi (thiếu mã cơ sở, khóa UNKNOWN, đơn giá chữ, số lượng = 0, ngày sai, giảm giá > 1) kèm dấu vết dòng gốc tại <code>quarantine.csv</code>.`;
    const qr = data.data_quality.quarantine_top_reasons || {};
    document.getElementById('quarantineReasonsWrap').innerHTML = `<table><tr><th>Nguyên nhân</th><th>Số dòng</th></tr>${Object.entries(qr).map(([k, v]) => `<tr><td><code>${k}</code></td><td><strong>${fmt(v)}</strong></td></tr>`).join('')}</table>`;
    const jv = data.data_quality.join_validations || [];
    document.getElementById('joinValTableWrap').innerHTML = `<table><tr><th>Bước ghép nối</th><th>Dòng sau</th><th>Doanh thu (VNĐ)</th><th>Kết quả</th></tr>${jv.map(j => `<tr><td>${j.join_step}</td><td>${fmt(j.rows_after)}</td><td>${fmt(j.revenue_after_vnd)}</td><td><span class="badge badge-${j.validation_passed ? 'ok' : 'err'}">${j.validation_passed ? 'An toàn' : 'Lệch'}</span></td></tr>`).join('')}</table>`;
  }

  if (data.report_docx_b64) {
    latestReportDocx = { name: data.report_docx_name || `HocMo_Diagnostic_Report_${data.run_id}.docx`, b64: data.report_docx_b64 };
  } else {
    latestReportDocx = null;
  }

  const dls = (data.downloads || []).filter(f => ['docx', 'csv', 'png'].includes(f.ext));
  const docxFile = dls.find(f => f.ext === 'docx');
  const primaryDocxBanner = docxFile
    ? `<div class="notice notice-ok" style="display:flex;align-items:center;justify-content:space-between;gap:12px;flex-wrap:wrap;margin-bottom:14px;">
         <div><strong>Báo cáo tổng hợp Word (.docx) đã sẵn sàng</strong> — Gồm đầy đủ bảng đối soát, EDA, KPI Q3–Q4, phân rã doanh thu, 4 biểu đồ và 2 hành động quản trị (${(docxFile.bytes / 1024).toFixed(1)} KB).</div>
         ${latestReportDocx
           ? `<button class="btn btn-primary" onclick="downloadBase64Docx()">Tải Báo cáo Word (.docx)</button>`
           : `<a class="btn btn-primary" style="text-decoration:none;" href="${API_BASE}/api/v1/runs/${data.run_id}/download/${docxFile.path}" download="${docxFile.name}">Tải Báo cáo Word (.docx)</a>`}
       </div>`
    : '';
  document.getElementById('reportsTableWrap').innerHTML = dls.length
    ? primaryDocxBanner + `<table><tr><th>Tên tệp kết quả</th><th>Loại</th><th>Dung lượng</th><th>Tải xuống</th></tr>${dls.map(f => {
        const dlBtn = (f.ext === 'docx' && latestReportDocx)
          ? `<button class="btn btn-outline" style="padding:5px 12px;font-size:12px;" onclick="downloadBase64Docx()">Tải xuống</button>`
          : `<a class="btn btn-outline" style="padding:5px 12px;font-size:12px;text-decoration:none;" href="${API_BASE}/api/v1/runs/${data.run_id}/download/${f.path}" download="${f.name}">Tải xuống</a>`;
        return `<tr><td><strong>${f.name}</strong></td><td><span class="badge badge-neutral">${f.ext.toUpperCase()}</span></td><td>${(f.bytes / 1024).toFixed(1)} KB</td><td>${dlBtn}</td></tr>`;
      }).join('')}</table>`
    : '<p style="color:var(--slate-muted);">Chưa có tệp báo cáo nào. Hãy bấm <strong>Chạy phân tích</strong> để tạo báo cáo.</p>';
  document.getElementById('adminTechMeta').innerHTML = `Mã phiên: <code>${data.run_id}</code> · Tổng thời gian: ${fmt(st.total_duration_ms)} ms · Skills: ${(st.completed_skills || []).join(' → ')}`;
  document.getElementById('logViewer').textContent = (data.log_lines && data.log_lines.length) ? data.log_lines.join('\n') : 'Phiên chạy hoàn tất.';
}

function renderAnalyticsPanels(data) {
  const findChart = (prefix) => (data.charts || []).find(c => c.name.includes(prefix));
  const chartImg = (c, title, takeaway) => c ? `<div class="chart-box"><h3 style="margin:0 0 6px;font-size:15px;">${title}</h3><img src="${API_BASE}/api/v1/runs/${data.run_id}/download/${c.path}" alt="${title}" /><div class="chart-takeaway">${takeaway}</div></div>` : '';
  document.getElementById('panel-a-monthly').innerHTML = chartImg(findChart('chart_02_monthly_revenue_trend'), 'Xu hướng doanh thu theo tháng năm 2025', 'Tổng doanh thu tăng +1,98% từ Q3 (117,29 tỷ) sang Q4 (119,61 tỷ) dù số lượt đăng ký giảm 329 lượt.');
  document.getElementById('panel-a-q3q4').innerHTML = chartImg(findChart('chart_01_kpi_q3_vs_q4'), 'So sánh 6 chỉ số kinh doanh Q3 & Q4/2025', 'Doanh thu tăng +1,98% nhưng lợi nhuận gộp giảm -8,23% và biên LN gộp giảm -4,52 điểm %.');
  const dec = data.revenue_decomposition;
  document.getElementById('panel-a-channel').innerHTML = chartImg(findChart('chart_02_decomp_channel'), 'Đóng góp biến động doanh thu theo Kênh', 'DIRECT (+5,84 tỷ) và WEBSITE (+5,40 tỷ) bù đắp cho mức giảm -8,93 tỷ của kênh PARTNER.') + (dec ? `<div class="table-wrap"><table><tr><th>Kênh</th><th>Q3 (VNĐ)</th><th>Q4 (VNĐ)</th><th>Thay đổi (VNĐ)</th><th>%</th></tr>${dec.by_channel.map(r => `<tr><td><strong>${r.channel}</strong></td><td>${fmt(r.q3_revenue_vnd)}</td><td>${fmt(r.q4_revenue_vnd)}</td><td><strong>${fmt(r.delta_revenue_vnd)}</strong></td><td>${r.pct_change_pct}%</td></tr>`).join('')}</table></div>` : '');
  document.getElementById('panel-a-category').innerHTML = chartImg(findChart('chart_03_decomp_course_group'), 'Đóng góp biến động doanh thu theo Nhóm khóa học', 'LANGUAGE là nhóm duy nhất tăng (+8,10 tỷ, +27,57%), trong khi OFFICE, DESIGN, BUSINESS đều giảm.') + (dec ? `<div class="table-wrap"><table><tr><th>Nhóm khóa</th><th>Q3 (VNĐ)</th><th>Q4 (VNĐ)</th><th>Thay đổi (VNĐ)</th><th>%</th></tr>${dec.by_category.map(r => `<tr><td><strong>${r.category}</strong></td><td>${fmt(r.q3_revenue_vnd)}</td><td>${fmt(r.q4_revenue_vnd)}</td><td><strong>${fmt(r.delta_revenue_vnd)}</strong></td><td>${r.pct_change_pct}%</td></tr>`).join('')}</table></div>` : '');
  const camps = data.revenue_decomposition_campus || [];
  const tb = [...camps.slice(0, 5), ...camps.slice(-5)];
  document.getElementById('panel-a-campus').innerHTML = `<div class="chart-box"><h3 style="margin:0 0 8px;font-size:15px;">Top 5 cơ sở tăng mạnh nhất &amp; 5 cơ sở giảm sâu nhất</h3><div class="table-wrap"><table><tr><th>Cơ sở</th><th>Vùng</th><th>Q3 (VNĐ)</th><th>Q4 (VNĐ)</th><th>Thay đổi (VNĐ)</th><th>%</th></tr>${tb.map(r => `<tr><td><strong>${r.campus_id} (${r.unit_name})</strong></td><td>${r.region}</td><td>${fmt(r.q3_revenue_vnd)}</td><td>${fmt(r.q4_revenue_vnd)}</td><td><strong>${fmt(r.delta_revenue_vnd)}</strong></td><td>${r.pct_change_pct}%</td></tr>`).join('')}</table></div></div>`;
  document.getElementById('panel-a-attendance').innerHTML = chartImg(findChart('chart_04_channel_participation'), 'Tỷ lệ tham gia học theo Kênh × Nhóm khóa học', 'Tỷ lệ tham gia đồng đều quanh 62,4%–62,8% giữa cả 3 kênh (chênh lệch không có ý nghĩa thống kê).');
  document.getElementById('panel-a-discount').innerHTML = chartImg(findChart('chart_04_discount_vs_attendance'), 'Quan hệ giữa Giảm giá học phí và Tỷ lệ tham gia học', 'Hệ số tương quan Spearman = 0,0068 (p = 0,1731) cho thấy không có tương quan đáng kể ở cấp toàn tập.');
  document.getElementById('panel-a-outliers').innerHTML = chartImg(findChart('chart_01_revenue_distribution'), 'Phân phối doanh thu & Đơn giá trị lớn (Ngoại lai hợp lệ)', '248 đơn giá trị lớn hợp lệ chiếm 6,56% doanh thu, được giữ nguyên để bảo toàn tổng doanh thu chính xác.');
}

function populateSelect(id, options, defaultLabel) {
  const el = document.getElementById(id);
  const cur = el.value;
  el.innerHTML = `<option value="ALL">${defaultLabel}</option>` + options.map(o => `<option value="${o}">${o}</option>`).join('');
  if (options.includes(cur)) el.value = cur;
}

async function applyDynamicFilter() {
  if (!currentRunId) return;
  const q = document.getElementById('fltQuarter').value;
  const ch = document.getElementById('fltChannel').value;
  const cat = document.getElementById('fltCategory').value;
  const camp = document.getElementById('fltCampus').value;
  const resp = await fetch(`${API_BASE}/api/v1/runs/${currentRunId}/filter?quarter=${q}&channel=${ch}&category=${cat}&campus_id=${camp}`);
  const d = await resp.json();
  if (d.error) return;
  const s = d.summary;
  document.getElementById('filteredKpiCards').innerHTML = `
    <div class="kpi-card"><div class="kpi-label">Lượt đăng ký hoàn tất</div><div class="kpi-val">${fmt(s.completed_tx)}</div><p class="kpi-explain">Tổng: ${fmt(s.total_tx)} giao dịch</p></div>
    <div class="kpi-card positive"><div class="kpi-label">Doanh thu ghi nhận</div><div class="kpi-val">${fmtB(s.revenue_vnd)}</div><p class="kpi-explain">AOV: ${s.aov_vnd ? fmtM(s.aov_vnd) : 'Chưa có'}</p></div>
    <div class="kpi-card accent"><div class="kpi-label">Lợi nhuận gộp / Biên LN</div><div class="kpi-val">${fmtB(s.gross_profit_vnd)}</div><p class="kpi-explain">Biên: ${s.gross_margin_pct !== null ? s.gross_margin_pct + '%' : 'Chưa có'}</p></div>
    <div class="kpi-card"><div class="kpi-label">Tỷ lệ tham gia TB</div><div class="kpi-val">${s.attendance_pct_mean !== null ? s.attendance_pct_mean + '%' : 'Chưa có'}</div><p class="kpi-explain">Giảm giá TB: ${s.discount_rate_mean_pct !== null ? s.discount_rate_mean_pct + '%' : 'Chưa có'}</p></div>
  `;
}

function resetFilters() {
  ['fltQuarter', 'fltChannel', 'fltCategory', 'fltCampus'].forEach(id => document.getElementById(id).value = 'ALL');
  applyDynamicFilter();
}
