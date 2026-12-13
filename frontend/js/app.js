/* 智约 · 前端交互逻辑（原生 JS，无依赖） */
let currentUser = null;
let venuesCache = [];
let selectedSlot = null;

const signinPhotoUrls = {};

/* API 基址：本地运行走相对路径（Flask 提供），线上静态托管走云托管域名。
   可用 window.ZHIYUE_API_BASE 覆盖，便于切换环境。 */
const CLOUD_API_BASE = 'https://zhiyue-364687-8-1559176696.sh.run.tcloudbase.com';
const API_BASE = (window.ZHIYUE_API_BASE ||
  (/^(localhost|127\.0\.0\.1)$/i.test(location.hostname) ? '' : CLOUD_API_BASE));

const API = {
  async get(path) {
    const r = await fetch(API_BASE + path);
    const j = await r.json();
    if (j.code !== 0) throw new Error(j.message || '请求失败');
    return j.data;
  },
  async post(path, body) {
    const r = await fetch(API_BASE + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body || {}) });
    const j = await r.json();
    if (j.code !== 0) throw new Error(j.message || '请求失败');
    return j.data;
  },
  async upload(file) {
    const fd = new FormData();
    fd.append('file', file);
    const r = await fetch(API_BASE + '/api/upload', { method: 'POST', body: fd });
    const j = await r.json();
    if (j.code !== 0) throw new Error(j.message || '上传失败');
    return j.data;
  }
};

/* 对象存储：签到照片 / 场地图片（作业三） */
async function uploadPhoto(inputId, resultId, bookingId) {
  const input = document.getElementById(inputId);
  const file = input && input.files && input.files[0];
  if (!file) { toast('请先选择图片', 'error'); return; }
  try {
    const data = await API.upload(file);
    if (bookingId) signinPhotoUrls[bookingId] = data.url;
    const box = document.getElementById(resultId);
    if (box) {
      const img = document.createElement('img');
      img.src = data.url; img.className = 'upload-thumb'; img.alt = '上传预览';
      const link = document.createElement('a');
      link.href = data.url; link.target = '_blank';
      link.textContent = data.url;
      link.className = 'upload-url';
      box.innerHTML = '';
      box.appendChild(img);
      box.appendChild(document.createElement('br'));
      box.appendChild(link);
      box.insertAdjacentHTML('beforeend', `<div class="upload-meta">后端 ${esc(data.backend)} · 二进制未入库，仅存 URL</div>`);
    }
    toast('上传成功，返回可访问 URL', 'success');
  } catch (e) { toast('上传失败：' + e.message, 'error'); }
}

function toast(msg, type = '') {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = 'toast ' + type;
  setTimeout(() => el.classList.add('hidden'), 2600);
}
function esc(s) { return String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
function today() { return new Date().toISOString().slice(0,10); }
function plusDays(n) { const d = new Date(); d.setDate(d.getDate()+n); return d.toISOString().slice(0,10); }

async function doLogin() {
  try {
    currentUser = await API.post('/api/login', { student_id: document.getElementById('login-sid').value, password: document.getElementById('login-pw').value });
    enterApp();
  } catch (e) { toast(e.message, 'error'); }
}
function doLogout() { currentUser = null; document.getElementById('app').classList.add('hidden'); document.getElementById('login-page').classList.remove('hidden'); }
async function doRegister() {
  try {
    await API.post('/api/register', { student_id: document.getElementById('reg-sid').value, name: document.getElementById('reg-name').value, password: document.getElementById('reg-pw').value });
    toast('注册成功，请登录', 'success');
  } catch (e) { toast(e.message, 'error'); }
}

function enterApp() {
  document.getElementById('login-page').classList.add('hidden');
  document.getElementById('app').classList.remove('hidden');
  document.getElementById('user-info').textContent = `${currentUser.name}（${currentUser.student_id}）· ${roleName(currentUser.role)}`;
  renderNav();
  const first = currentUser.role === 'student' ? 'book' : 'pending';
  navigate(first);
}
function roleName(r) { return {student:'学生', venue_admin:'场地管理员', college_admin:'学院管理员'}[r] || r; }
function statusName(s) { return {pending:'待审批',confirmed:'待签到',checked_in:'已签到',cancelled:'已取消',released:'已释放',no_show:'爽约',completed:'已完成'}[s] || s; }

function renderNav() {
  const student = [
    ['book', '预约下单'], ['slots', '空档查询'], ['mine', '我的预约'], ['ai', 'AI 智能推荐'], ['credit', '信用分']
  ];
  const admin = [
    ['pending', '预约审批'], ['util', '利用率统计'], ['noshow', '爽约名单'], ['venues', '场地管理']
  ];
  const items = currentUser.role === 'student' ? student : admin;
  document.getElementById('sidebar').innerHTML =
    '<div class="nav-group">' + (currentUser.role === 'student' ? '学生端' : '管理端') + '</div>' +
    items.map(([k,n]) => `<a class="nav-item" data-key="${k}" onclick="navigate('${k}')">${n}</a>`).join('');
}

function navigate(key) {
  document.querySelectorAll('.nav-item').forEach(el => el.classList.toggle('active', el.dataset.key === key));
  const pages = {
    book: pageBook, slots: pageSlots, mine: pageMine, ai: pageAI, credit: pageCredit,
    pending: pagePending, util: pageUtil, noshow: pageNoshow, venues: pageVenues
  };
  (pages[key] || pageBook)();
}

function pageHeader(title, desc) { return `<h2 class="page-title">${title}</h2><p class="page-desc">${desc}</p>`; }
function setContent(html) { document.getElementById('content').innerHTML = html; }

async function loadVenues() { if (!venuesCache.length) venuesCache = await API.get('/api/venues'); return venuesCache; }
function venueOptions(selected) { return venuesCache.map(v => `<option value="${v.id}" ${v.id==selected?'selected':''}>${esc(v.name)}（${v.capacity}人）</option>`).join(''); }

/* ---------- 预约下单 ---------- */
async function pageBook() {
  await loadVenues();
  setContent(pageHeader('预约下单', '选择场地与时段提交预约，系统自动校验六项规则卡参数与冲突间隔。') + `
    <div class="card"><div class="row">
      <div class="field"><label>场地</label><select id="bk-venue" onchange="loadSlotsForBooking()">${venueOptions()}</select></div>
      <div class="field"><label>日期</label><input type="date" id="bk-date" value="${today()}" min="${today()}" max="${plusDays(6)}" onchange="loadSlotsForBooking()"></div>
      <div class="field"><label>用途</label><input id="bk-purpose" placeholder="如 小组研讨"></div>
      <div class="field"><label>人数</label><input type="number" id="bk-count" value="6" min="1"></div>
    </div>
    <div id="bk-slots-box"><div class="empty">选择场地和日期后显示可预约时段</div></div>
    <div class="row" style="margin-top:16px"><button class="btn primary" id="bk-submit" disabled onclick="submitBooking()">提交预约</button></div>
    </div>`);
  loadSlotsForBooking();
}

async function loadSlotsForBooking() {
  const vid = document.getElementById('bk-venue').value;
  const d = document.getElementById('bk-date').value;
  if (!vid || !d) return;
  const data = await API.get(`/api/availability?venue_id=${vid}&date=${d}`);
  selectedSlot = null;
  document.getElementById('bk-slots-box').innerHTML =
    '<div style="margin-top:14px;color:var(--muted)">选择时段（30 分钟粒度，相邻预约需间隔 15 分钟）：</div>' +
    '<div class="slot-grid">' + data.slots.map(s =>
      `<div class="slot ${s.available?'free':'busy'}" data-start="${s.start}" data-end="${s.end}" onclick="${s.available?`pickSlot('${s.start}','${s.end}',this)`:''}">${s.start}<br>${s.end}</div>`
    ).join('') + '</div><div class="legend"><span><i style="background:#fff;border:1px solid #e5e7eb"></i>可预约</span><span><i style="background:#f3f4f6"></i>不可预约</span><span><i style="background:#2563eb"></i>已选择</span></div>';
  document.getElementById('bk-submit').disabled = true;
}
function pickSlot(start, end, el) {
  document.querySelectorAll('.slot.selected').forEach(x => x.classList.remove('selected'));
  el.classList.add('selected');
  selectedSlot = { start, end };
  document.getElementById('bk-submit').disabled = false;
}
async function submitBooking() {
  if (!selectedSlot) return;
  try {
    const b = await API.post('/api/bookings', {
      user_id: currentUser.id, venue_id: +document.getElementById('bk-venue').value,
      date: document.getElementById('bk-date').value, start: selectedSlot.start, end: selectedSlot.end,
      purpose: document.getElementById('bk-purpose').value, attendee_count: +document.getElementById('bk-count').value
    });
    toast(`预约成功！单号 ${b.booking_no}，签到码 ${b.checkin_code}`, 'success');
    loadSlotsForBooking();
  } catch (e) { toast('预约失败：' + e.message, 'error'); }
}

/* ---------- 空档查询 ---------- */
async function pageSlots() {
  await loadVenues();
  setContent(pageHeader('空档查询', '按场地与日期查看 30 分钟粒度的空闲时段。') + `
    <div class="card"><div class="row">
      <div class="field"><label>场地</label><select id="sl-venue" onchange="querySlots()">${venueOptions()}</select></div>
      <div class="field"><label>日期</label><input type="date" id="sl-date" value="${today()}" min="${today()}" max="${plusDays(6)}" onchange="querySlots()"></div>
    </div><div id="sl-result"></div></div>`);
  querySlots();
}
async function querySlots() {
  const vid = document.getElementById('sl-venue').value, d = document.getElementById('sl-date').value;
  const data = await API.get(`/api/availability?venue_id=${vid}&date=${d}`);
  const free = data.slots.filter(s => s.available).length;
  document.getElementById('sl-result').innerHTML =
    `<p style="margin:14px 0 6px;color:var(--muted)">共 ${data.slots.length} 个时段，其中 <b style="color:var(--success)">${free} 个空闲</b></p>` +
    '<div class="slot-grid">' + data.slots.map(s =>
      `<div class="slot ${s.available?'free':'busy'}">${s.start}<br>${s.end}</div>`).join('') + '</div>';
}

/* ---------- 我的预约 ---------- */
async function pageMine() {
  const rows = await API.get(`/api/bookings?user_id=${currentUser.id}`);
  setContent(pageHeader('我的预约', '查看预约记录、签到码，并进行签到或取消。') + `
    <div class="card">${rows.length ? `<table><thead><tr><th>单号</th><th>场地</th><th>日期</th><th>时段</th><th>状态</th><th>签到码</th><th>操作</th></tr></thead><tbody>` +
    rows.map(b => `<tr><td>${b.booking_no}</td><td>${esc(b.venue_name)}</td><td>${b.booking_date}</td><td>${b.start_time}-${b.end_time}</td>
      <td><span class="badge ${b.status}">${statusName(b.status)}</span></td><td>${esc(b.checkin_code)}</td>
      <td>${b.status==='confirmed' ? `<button class="btn sm primary" onclick="doCheckin(${b.id})">签到</button> <button class="btn sm" onclick="toggleSigninUpload(${b.id})">签到照</button> <button class="btn sm" onclick="doCancel(${b.id})">取消</button>
        <div id="signin-upload-${b.id}" class="upload-box hidden">
          <label class="upload-label">上传签到照片（存对象存储，返回可访问 URL）</label>
          <input type="file" id="signin-file-${b.id}" accept="image/*" class="upload-file">
          <button class="btn sm" onclick="uploadPhoto('signin-file-${b.id}','signin-result-${b.id}',${b.id})">上传</button>
          <div id="signin-result-${b.id}" class="upload-result"></div>
        </div>` : ''}</td></tr>`).join('') +
    '</tbody></table>' : '<div class="empty">暂无预约记录</div>'}</div>`);
}
function toggleSigninUpload(id) {
  const box = document.getElementById('signin-upload-' + id);
  if (box) box.classList.toggle('hidden');
}
async function doCheckin(id) {
  try {
    await API.post('/api/checkin', {
      booking_id: id, user_id: currentUser.id,
      photo_url: signinPhotoUrls[id] || ''
    });
    toast(signinPhotoUrls[id] ? '签到成功，签到照已存对象存储' : '签到成功', 'success');
    delete signinPhotoUrls[id];
    pageMine();
  } catch (e) { toast('签到失败：' + e.message, 'error'); }
}
async function doCancel(id) {
  if (!confirm('确定取消该预约？')) return;
  try { await API.post(`/api/bookings/${id}/cancel`, { user_id: currentUser.id }); toast('已取消', 'success'); pageMine(); }
  catch (e) { toast('取消失败：' + e.message, 'error'); }
}

/* ---------- AI 推荐 ---------- */
async function pageAI() {
  await loadVenues();
  setContent(pageHeader('AI 智能推荐', '用自然语言描述需求，系统结合容量、用途、设施与时段空闲度给出推荐及理由。') + `
    <div class="card"><div class="field"><label>描述你的需求</label>
      <textarea id="ai-req" rows="3" placeholder="例如：8 人小组研讨，需要白板，下午 14:00-15:00">8 人小组研讨，需要白板</textarea></div>
      <div class="row">
        <div class="field"><label>人数</label><input id="ai-count" type="number" value="8"></div>
        <div class="field"><label>日期</label><input id="ai-date" type="date" value="${plusDays(1)}"></div>
        <div class="field"><label>开始</label><input id="ai-start" value="14:00"></div>
        <div class="field"><label>结束</label><input id="ai-end" value="15:00"></div>
      </div>
      <div style="margin-top:14px"><button class="btn primary" onclick="doRecommend()">获取推荐</button></div>
    </div><div id="ai-result"></div>`);
}
async function doRecommend() {
  try {
    const list = await API.post('/api/recommend', {
      user_id: currentUser.id, requirement: document.getElementById('ai-req').value,
      attendee_count: +document.getElementById('ai-count').value, date: document.getElementById('ai-date').value,
      start: document.getElementById('ai-start').value, end: document.getElementById('ai-end').value
    });
    document.getElementById('ai-result').innerHTML = '<div class="card"><h3>推荐结果</h3>' + (list.length ? list.map((r,i) =>
      `<div class="rec-card"><div><span class="rank">${i+1}</span><b>${esc(r.venue_name)}</b> <span style="color:var(--muted)">· ${esc(r.venue_type)} · ${r.capacity}人 · ${esc(r.location)}</span><span class="score">匹配分 ${r.score}</span></div>
       <ul>${r.reasons.map(x => `<li>${esc(x)}</li>`).join('')}</ul></div>`).join('') : '<div class="empty">没有符合条件的场地</div>') + '</div>';
  } catch (e) { toast('推荐失败：' + e.message, 'error'); }
}

/* ---------- 信用分 ---------- */
async function pageCredit() {
  const u = await API.get(`/api/login`).catch(() => null);
  setContent(pageHeader('信用分', '爽约 3 次停权 7 天，每次爽约扣 10 分。') + `
    <div class="grid-3">
      <div class="stat-card"><div class="num">${currentUser.credit_score}</div><div class="label">当前信用分</div></div>
      <div class="stat-card"><div class="num">${currentUser.no_show_count}</div><div class="label">累计爽约次数（距停权还差 ${Math.max(0,3-currentUser.no_show_count)} 次）</div></div>
      <div class="stat-card"><div class="num">${currentUser.banned_until || '正常'}</div><div class="label">停权状态</div></div>
    </div>
    <div class="card" style="margin-top:18px"><h3>规则说明</h3>
      <p style="color:var(--muted)">· 预约开始后 15 分钟内未签到 → 自动释放时段并记为爽约，扣 10 分<br>
      · 爽约累计 3 次 → 停权 7 天，期间无法提交预约<br>
      · 主动取消不扣分；申诉通过可恢复信用分</p></div>`);
}

/* ---------- 管理端 ---------- */
async function pagePending() {
  const venueId = currentUser.managed_venue_id;
  const rows = await API.get('/api/stats/pending' + (venueId ? `?venue_id=${venueId}` : ''));
  setContent(pageHeader('预约审批', '审批需要人工介入的预约（活动室、实验室等高值场地）。') + `
    <div class="card">${rows.length ? `<table><thead><tr><th>单号</th><th>场地</th><th>申请人</th><th>日期时段</th><th>用途</th><th>操作</th></tr></thead><tbody>` +
    rows.map(b => `<tr><td>${b.booking_no}</td><td>${esc(b.venue_name)}</td><td>${esc(b.user_name)}</td><td>${b.booking_date} ${b.start_time}-${b.end_time}</td><td>${esc(b.purpose)}</td>
      <td><button class="btn sm primary" onclick="doApprove(${b.id},true)">通过</button> <button class="btn sm" onclick="doApprove(${b.id},false)">驳回</button></td></tr>`).join('') + '</tbody></table>' : '<div class="empty">暂无待审批预约</div>'}</div>`);
}
async function doApprove(id, yes) {
  try { await API.post(`/api/bookings/${id}/approve`, { admin_id: currentUser.id, approve: yes }); toast(yes?'已通过':'已驳回','success'); pagePending(); }
  catch (e) { toast('操作失败：'+e.message,'error'); }
}
async function pageUtil() {
  const rows = await API.get('/api/stats/utilization?days=7');
  setContent(pageHeader('利用率统计', '近 7 天各场地时段占用率。') + `
    <div class="card"><table><thead><tr><th>场地</th><th>已用时段</th><th>总时段</th><th>利用率</th></tr></thead><tbody>` +
    rows.map(r => `<tr><td>${esc(r.venue_name)}</td><td>${r.used_slots}</td><td>${r.total_slots}</td><td><b>${r.utilization}%</b></td></tr>`).join('') + '</tbody></table></div>');
}
async function pageNoshow() {
  const rows = await API.get('/api/stats/no-show');
  setContent(pageHeader('爽约名单', '累计爽约与停权情况。') + `
    <div class="card">${rows.length ? `<table><thead><tr><th>学号</th><th>姓名</th><th>爽约次数</th><th>信用分</th><th>停权至</th></tr></thead><tbody>` +
    rows.map(r => `<tr><td>${r.student_id}</td><td>${esc(r.name)}</td><td>${r.no_show_count}</td><td>${r.credit_score}</td><td>${r.banned_until||'—'}</td></tr>`).join('') + '</tbody></table>' : '<div class="empty">暂无爽约记录</div>'}</div>`);
}
async function pageVenues() {
  const rows = await API.get('/api/venues');
  setContent(pageHeader('场地管理', '场地基本信息一览 + 场地图片上传（对象存储）。') + `
    <div class="card"><table><thead><tr><th>编号</th><th>名称</th><th>类型</th><th>容量</th><th>位置</th><th>设施</th><th>需审批</th><th>场地图片</th></tr></thead><tbody>` +
    rows.map(v => `<tr><td>${v.code}</td><td>${esc(v.name)}</td><td>${v.venue_type}</td><td>${v.capacity}</td><td>${esc(v.location)}</td><td>${esc(v.facilities)}</td><td>${v.need_approval?'是':'否'}</td>
      <td><input type="file" id="venue-file-${v.id}" accept="image/*" class="upload-file">
        <button class="btn sm" onclick="uploadPhoto('venue-file-${v.id}','venue-result-${v.id}')">上传</button>
        <div id="venue-result-${v.id}" class="upload-result"></div></td></tr>`).join('') + '</tbody></table></div>');
}
