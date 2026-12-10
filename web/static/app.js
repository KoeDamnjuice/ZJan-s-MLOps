// Display-only snapshot renderer. Never writes to the training log or process.
function renderTrainingLog(raw) {
  const progress = new Map();
  const rows = [[]];
  let row = 0, col = 0;
  const line = () => rows[row] || (rows[row] = []);
  function write(text) {
    // A deliberately small terminal subset: CR, LF, BS, TAB and CSI erase line.
    // Cursor-up is ignored: merged workers must not erase earlier diagnostics.
    const tokens = text.match(/\x1b\[[0-?]*[ -/]*[@-~]|[\s\S]/gu) || [];
    for (const token of tokens) {
      if (token.startsWith('\x1b[')) {
        if (/^\x1b\[(?:0)?K$/.test(token)) line().length = col;
        else if (token === '\x1b[2K') rows[row] = [];
        else if (token === '\x1b[1K') { for(let i=0;i<=col;i++) line()[i]=' '; }
      } else if (token === '\r') col = 0;
      else if (token === '\n') { row++; col = 0; line(); }
      else if (token === '\b') col = Math.max(0, col-1);
      else if (token === '\t') { const end = col + 8-col%8; while(col<end) line()[col++]=' '; }
      else if (token >= ' ' && token !== '\x7f') line()[col++] = token;
    }
  }
  // Strip ANSI styling/OSC commands before recognition. Keep erase-line CSI.
  const clean = String(raw).replace(/\x1b\][^\x07\x1b]*(?:\x07|\x1b\\|$)/g, '')
    .replace(/\x1b\[[0-?]*[ -/]*[A-JL-~]/g, '');
  // CRLF is a newline; bare CR is a refresh. Complete snapshots are replayed
  // on each poll, so a moving 64 KiB tail cannot duplicate old progress.
  let previousProgress = false;
  for (const part of clean.match(/[^\r\n]*(?:\r\n|\r|\n|$)/g) || []) {
    if (!part) continue;
    const ending = part.match(/(?:\r\n|\r|\n)$/)?.[0] || '';
    const body = ending ? part.slice(0, -ending.length) : part;
    const match = body.match(/^(\[(?:rank\s*\d+|\d+)\]:?\s*)?([^\r\n|]*?)\s*\d{1,3}%\|[^|\r\n]*\|\s*\d+\s*\/\s*\d+\s*\[[^\]\r\n]*\]/i);
    if (match) {
      const key = (match[1] || '') + match[2].trim();
      progress.set(key, match[0].trim());
      // Preserve diagnostics appended by another worker to the same line.
      const suffix = body.slice(match[0].length).trimStart();
      if (suffix) { if(line().length) write('\n'); write(suffix + '\n'); }
      previousProgress = true;
    } else if (previousProgress && !body.replace(/\x1b\[[0-?]*[ -/]*[@-~]/g, '').trim()) {
      // tqdm's spaces + CR clear its progress row, not the diagnostic row.
    } else {
      if (previousProgress && line().length) write('\n');
      write(body + ending);
      previousProgress = false;
    }
  }
  return {text: rows.map(r => Array.from({length:r.length}, (_,i)=>r[i] || ' ').join('').trimEnd()).join('\n'),
    progress: Array.from(progress.values()).join('\n')};
}

let trainingLogSnapshot = '';
function showTrainingLog(raw) {
  trainingLogSnapshot = raw;
  const terminal = document.getElementById('job-log');
  if (!document.getElementById('job-log-raw')) {
    const controls = document.createElement('div');
    const label = document.createElement('label');
    const checkbox = document.createElement('input');
    checkbox.type = 'checkbox'; checkbox.id = 'job-log-raw';
    checkbox.addEventListener('change', () => showTrainingLog(trainingLogSnapshot));
    label.append(checkbox, document.createTextNode(' 原始日志 / Raw log (\\r 可见)'));
    const note = document.createElement('p');
    note.textContent = '进度条按名称 / rank 刷新；无 rank 的多进程输出无法完整拆分。原始视图保留交错顺序。';
    const progress = document.createElement('pre');
    progress.id = 'job-log-progress'; progress.className = 'terminal';
    progress.style.maxHeight = '160px';
    progress.setAttribute('aria-label', 'Latest progress in log snapshot');
    controls.append(label, note, progress); terminal.before(controls);
  }
  const follow = terminal.scrollHeight-terminal.clientHeight-terminal.scrollTop < 32;
  const rawMode = document.getElementById('job-log-raw').checked;
  const rendered = renderTrainingLog(raw);
  const progress = document.getElementById('job-log-progress');
  progress.hidden = rawMode || !rendered.progress;
  progress.textContent = rendered.progress;
  const text = rawMode ? raw.replace(/\r/g, '\\r').replace(/\x1b/g, '\\x1b') : rendered.text;
  if (terminal.textContent !== text) terminal.textContent = text;
  if (follow) terminal.scrollTop = terminal.scrollHeight;
}

'use strict';
const $ = id => document.getElementById(id);
const state = {catalog: [], module: null, drafts: {}, fields: [], json: false, jobs: [], submissions: [], detail: null, busy: false};
const labels = {running:'运行中',starting:'启动中',succeeded:'已完成',failed:'失败',interrupted:'已中断'};
const icons = {};
const clone = v => JSON.parse(JSON.stringify(v));
const stringify = v => JSON.stringify(v, null, 2);
const escape = v => String(v ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const moduleInfo = id => state.catalog.find(m => m.id === id);
function notify(text) { $('toast').textContent=text; $('toast').classList.remove('hidden'); clearTimeout(state.toast); state.toast=setTimeout(()=>$('toast').classList.add('hidden'),4000); }
async function api(path, body) {
  const response = await fetch(path, body === undefined ? {cache:'no-store'} : {method:'POST',headers:{'Content-Type':'application/json','X-MLOps-Client':'web'},body:JSON.stringify(body)});
  const data = await response.json();
  if(!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}
function defaultValues(value, definition) {
  const result = clone(value ?? {});
  for(const [key, prop] of Object.entries(definition.properties || {})) {
    if(result[key] === undefined && prop.default !== undefined) result[key]=clone(prop.default);
    if(prop.type === 'object' && result[key] !== undefined) result[key]=defaultValues(result[key],prop);
  }
  return result;
}
function getPath(obj,path) { return path.reduce((value,key)=>value?.[key],obj); }
function setPath(obj,path,value) { let target=obj; for(const key of path.slice(0,-1)) target=target[key]??={}; if(value===undefined) delete target[path.at(-1)]; else target[path.at(-1)]=value; }
function readFields(baseConfig, fields) {
  const config = clone(baseConfig);
  for(const field of fields) {
    const raw=$(field.id).value;
    let value;
    if(raw !== '' || (field.type==='string' && !field.omitEmpty)) {
      if(field.json) { try { value=JSON.parse(raw); } catch { throw new Error(`${field.path.join('.')}: 请输入有效 JSON`); } }
      else if(['integer','number'].includes(field.type)) { value=Number(raw); if(!Number.isFinite(value)) throw new Error('请输入有效数字'); }
      else if(field.type==='boolean') value=raw==='true';
      else value=raw;
    }
    setPath(config,field.path,value);
  }
  return config;
}
function currentConfig() {
  if(state.json) return JSON.parse($('json-input').value);
  return readFields(state.drafts[state.module], state.fields);
}
function renderFields(config, definition, path=[], fields=state.fields, prefix='field') {
  let html='';
  for(const [key,prop] of Object.entries(definition.properties || {})) {

    const keys=[...path,key], value=getPath(config,keys);
    if(prop.type==='object' && prop.properties) {
      const name={parameters:'任务参数',runtime:'运行设置',overrides:'模板参数覆盖 · 留空沿用模板'}[key] || prop.title || key;
      html+=`<fieldset class="field-group"><legend>${escape(name)}</legend>${renderFields(config,prop,keys,fields,prefix)}</fieldset>`;
      continue;
    }
    const id=`${prefix}-${fields.length}`, type=prop.type;
    const asJson=Array.isArray(type)||['array','object'].includes(type);
    // Optional strings that reject empty values must be absent when left blank.
    // Keep required fields and valid empty strings for normal schema validation.
    const omitEmpty=!definition.required?.includes(key) && prop.const===undefined &&
      (prop.minLength>0 || (prop.enum && !prop.enum.includes('')));
    fields.push({id,path:keys,type,json:asJson,omitEmpty});
    let control;
    const choices=prop.enum;
    if(choices || type==='boolean') {
      const options=choices || [true,false];
      control=`<select id="${id}" ${prop.const!==undefined?'disabled':''}><option value="">沿用默认值</option>${options.map(option=>`<option value="${escape(option)}" ${value===option?'selected':''}>${escape(typeof option==='boolean'?(option?'启用':'关闭'):option)}</option>`).join('')}</select>`;
    } else if(asJson) control=`<textarea id="${id}" spellcheck="false" placeholder="沿用默认值">${value===undefined?'':escape(stringify(value))}</textarea>`;
    else control=`<input id="${id}" type="${['integer','number'].includes(type)?'number':'text'}" ${type==='integer'?'step="1"':type==='number'?'step="any"':''} ${prop.minimum!==undefined?`min="${prop.minimum}"`:''} ${prop.maximum!==undefined?`max="${prop.maximum}"`:''} ${prop.const!==undefined?'readonly':''} value="${escape(value??'')}" placeholder="${escape(prop.default??'沿用默认值')}" autocomplete="off">`;
    const wide=type==='string'&&!choices || asJson;
    html+=`<div class="field ${wide?'wide-field':''}"><label for="${id}">${escape(prop.title||key)}${prop.title?` <small>${escape(key)}</small>`:''}${definition.required?.includes(key)?' <small>必填</small>':''}</label>${control}${prop.description?`<div class="help">${escape(prop.description)}</div>`:''}</div>`;
  }
  return html;
}
function renderForm() {
  state.fields=[];
  const item=moduleInfo(state.module);
  const available=!!item && !item.error;
  document.querySelector('.studio-grid').classList.toggle('hidden',!available);
  $('module-edit').disabled=!item;
  if(!available) return;
  $('config-form').innerHTML=renderFields(state.drafts[state.module],item.schema);
  $('module-label').textContent=item.title;
  $('summary-module').textContent=item.title;
  $('summary-service').textContent=item.resolved_runtime.image+' · '+item.resolved_runtime.gpu.mode;
  $('config-hint').textContent='参数文件：'+item.definition.config;
  $('json-input').value=stringify(state.drafts[state.module]);
  markDirty();
}
function markDirty() {
  state.validated=null;
  $('validation').textContent='尚未校验本次配置'; $('validation').className='validation';
  try { $('summary-tracking').textContent='由项目参数和启动脚本管理'; } catch {}
}
function switchModule(id) {
  if(state.busy) return;
  try { if(moduleInfo(state.module) && !moduleInfo(state.module).error) { state.drafts[state.module]=currentConfig(); } } catch(error) { notify(error.message); return; }
  state.module=id;
  renderModules();renderForm();setView('studio');
}
function renderModules() {
  $('module-grid').innerHTML=state.catalog.map(m=>`<button class="module-card ${m.id===state.module?'selected':''}" data-module="${escape(m.id)}"><span class="module-check">✓</span><div class="module-icon">${icons[m.id]||'◈'}</div><h3 translate="no">${escape(m.title)}</h3><p>${escape(m.error||m.description)}</p><div class="module-meta"><span>${escape(m.resolved_runtime?.image||m.image||'请选择镜像')}</span><span>独立环境 ↗</span></div></button>`).join('') || '<p class=empty>尚未保存模块。点击“创建模块”，连接你自己的代码仓。</p>';
  $('side-modules').innerHTML=state.catalog.map(m=>`<button class="side-module ${m.id===state.module?'active':''}" data-module="${escape(m.id)}" translate="no">${escape(m.title)}</button>`).join('');
  document.querySelectorAll('[data-module]').forEach(el=>el.onclick=()=>switchModule(el.dataset.module));
}
const VIEWS={
  studio:{id:'studio',title:'流水线工作台',subtitle:'从数据准备到模型训练，在一个工作台中配置、运行与追踪。'},
  history:{id:'history-section',title:'运行记录',subtitle:'查看真实任务状态、执行日志与冻结的运行配置。'},
  gpu:{id:'gpu-section',title:'GPU 状态监控',subtitle:'实时可视化服务器 GPU 数量、显存占用与 nvidia-smi 遥测参数。'}
};
state.view='studio';
function setView(view) {
  const next=VIEWS[view]?view:'studio';
  const prev=state.view||'studio';
  state.view=next;
  document.querySelectorAll('[data-view]').forEach(el=>el.classList.toggle('active',el.dataset.view===next));
  const applySwap=animateIn=>{
    const meta=VIEWS[next];
    for(const [k,v] of Object.entries(VIEWS)) {
      const el=$(v.id);
      if(k!==next) { el.classList.remove('view-enter','view-leave'); el.classList.add('hidden'); }
    }
    const statsEl=document.querySelector('.stats');
    if(statsEl) statsEl.classList.toggle('hidden',next==='gpu');
    const incoming=$(meta.id);
    incoming.classList.remove('hidden','view-leave','view-enter');
    $('breadcrumb').textContent=meta.title;
    $('page-title').textContent=meta.title;
    $('page-subtitle').textContent=meta.subtitle;
    if(animateIn) {
      void incoming.offsetWidth;
      incoming.classList.add('view-enter');
      const title=$('page-title'), crumb=$('breadcrumb');
      title.classList.remove('title-fade');crumb.classList.remove('title-fade');
      void title.offsetWidth;
      title.classList.add('title-fade');crumb.classList.add('title-fade');
    }
    if(next==='gpu') refreshGpus();
  };
  if(prev===next) { if(!state.viewTimer) applySwap(false); return; }
  clearTimeout(state.viewTimer);state.viewTimer=null;
  if(window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) { applySwap(false); return; }
  const currentEl=$(VIEWS[prev].id);
  if(currentEl.classList.contains('hidden')) { applySwap(true); return; }
  currentEl.classList.remove('view-enter');
  currentEl.classList.add('view-leave');
  state.viewTimer=setTimeout(()=>{ state.viewTimer=null; applySwap(true); },115);
}
function date(value) { return value?new Date(typeof value==='number'?value*1000:value).toLocaleString(window.MLOpsI18n?.locale || 'zh-CN',{hour12:false}):'—'; }
function badge(value) { return `<span class="badge ${escape(value)}">● ${escape(labels[value]||value||'未知')}</span>`; }
function mlflowUrl() {
  const url=new URL(window.location.href);
  url.port='15052';url.pathname='/';url.search='';url.hash='';
  return url.href;
}
labels.stopped='已停止';
const pendingRunActions = new Set();
function renderJobs() {
  const mapped=new Set(state.jobs.map(j=>j.run_id));
  const submissions=state.submissions.filter(s=>!mapped.has(s.run_id)).map(s=>({...s,kind:'submissions',id:s.submission_id,started_at:s.created_at}));
  const rows=[...submissions,...state.jobs.map(j=>({...j,kind:'jobs',id:j.run_id}))];
  rows.sort((a,b)=>new Date(typeof b.started_at==='number'?b.started_at*1000:b.started_at)-new Date(typeof a.started_at==='number'?a.started_at*1000:a.started_at));
  const filter=$('filter').value;
  const filtered=rows.filter(j=>filter==='all'||(filter==='running'?['running','starting'].includes(j.state):filter==='failed'?['failed','interrupted','stopped'].includes(j.state):j.state===filter));
  $('jobs-body').innerHTML=filtered.map(j=>`<tr><td>${escape(j.id)}</td><td>${escape(j.title||moduleInfo(j.module)?.title||j.module)}<small>${escape(j.service||moduleInfo(j.module)?.service||'')}</small></td><td>${badge(j.state)}</td><td>${escape(date(j.started_at))}</td><td><button class="text-button" data-job="${escape(j.id)}" data-kind="${j.kind}">查看日志 →</button><button class="text-button" data-run-config="${escape(j.id)}" data-kind="${j.kind}">运行参数</button>${j.state==='succeeded'?`<a class="text-button mlflow-link" href="${escape(mlflowUrl())}" target="_blank" rel="noopener noreferrer">MLflow ↗</a>`:''}</td><td class="run-controls">${['restart','stop','delete'].map(action=>`<button class="run-action ${action}" data-run-action="${action}" data-id="${escape(j.id)}" data-kind="${j.kind}" ${pendingRunActions.has(j.kind+'/'+j.id)||(action==='stop'?!['starting','running','interrupted'].includes(j.state):['starting','running'].includes(j.state))?'disabled':''}>${{restart:'重启',stop:'停止',delete:'删除'}[action]}</button>`).join('')}</td></tr>`).join('');
  $('empty').classList.toggle('hidden',filtered.length>0);
  $('jobs-count').textContent=rows.length;$('nav-count').textContent=rows.length;
  $('stat-running').textContent=rows.filter(j=>['running','starting'].includes(j.state)).length;
  $('stat-success').textContent=state.jobs.filter(j=>j.state==='succeeded').length;
  $('stat-last').textContent=rows.length?(labels[rows[0].state]||rows[0].state):'暂无运行';
  $('stat-last-date').textContent=rows.length?date(rows[0].started_at):'启动第一个模块任务';
  document.querySelectorAll('[data-job]').forEach(el=>el.onclick=()=>openJob(el.dataset.kind,el.dataset.job));
  document.querySelectorAll('[data-run-config]').forEach(el=>el.onclick=()=>openRunConfig(el.dataset.kind,el.dataset.runConfig));
  document.querySelectorAll('[data-run-action]').forEach(el=>el.onclick=()=>runAction(el.dataset.kind,el.dataset.id,el.dataset.runAction));
}
async function runAction(kind,id,action) {
  if(action==='restart') return openRestart(kind,id);
  const key=kind+'/'+id;
  if(pendingRunActions.has(key)) return;
  const messages={stop:'停止此任务？未保存的训练进度可能丢失。',delete:'删除此运行记录？日志和训练输出文件会保留。'};
  if(!window.confirm((window.MLOpsI18n?.translate(messages[action])||messages[action])+'\n'+id)) return;
  pendingRunActions.add(key);renderJobs();
  try {
    await api(`/api/${kind}/${encodeURIComponent(id)}/${action}`,{});
    notify({stop:'任务已停止',delete:'运行记录已删除'}[action]);
    if(action==='delete' && state.detail?.id===id) { $('job-dialog').close();state.detail=null; }
  } catch(error) { notify(error.message); }
  finally { pendingRunActions.delete(key);await refresh(); }
}
function parseRestartJson() {
  let parsed;
  try { parsed=JSON.parse($('restart-json-input').value); } catch { throw new Error('运行参数：请输入有效 JSON'); }
  if(!parsed || typeof parsed!=='object' || Array.isArray(parsed)) throw new Error('运行参数必须是 JSON 对象');
  return parsed;
}
function currentRestartParams() {
  const r=state.restart;
  if(!r) throw new Error('未选择重启记录');
  if(r.tab==='form') return readFields(r.draftParams,r.fields);
  if(r.tab==='json') return parseRestartJson();
  return clone(r.draftParams);
}
function currentRestartRuntime() {
  const raw=$('restart-runtime-input').value.trim();
  if(!raw) return undefined;
  let parsed;
  try { parsed=JSON.parse(raw); } catch { throw new Error('容器运行设置：请输入有效 JSON'); }
  if(!parsed || typeof parsed!=='object' || Array.isArray(parsed)) throw new Error('容器运行设置必须是 JSON 对象');
  return parsed;
}
function renderRestartForm() {
  const r=state.restart;
  r.fields=[];
  $('restart-form').innerHTML=renderFields(r.draftParams,r.schema,[],r.fields,'restart-field');
  $('restart-json-input').value=stringify(r.draftParams);
}
function markRestartDirty() {
  $('restart-validation').className='validation';
  $('restart-validation').textContent='配置已修改，可直接提交或先校验配置';
}
function setRestartTab(nextTab, syncCurrent=true) {
  const r=state.restart;
  if(syncCurrent && r && r.draftParams) {
    if(r.tab==='form') r.draftParams=readFields(r.draftParams,r.fields);
    else if(r.tab==='json') r.draftParams=parseRestartJson();
    if(nextTab==='form') renderRestartForm();
    else if(nextTab==='json') $('restart-json-input').value=stringify(r.draftParams);
  }
  if(r) r.tab=nextTab;
  $('restart-form').classList.toggle('hidden',nextTab!=='form');
  $('restart-json-wrap').classList.toggle('hidden',nextTab!=='json');
  $('restart-runtime-wrap').classList.toggle('hidden',nextTab!=='runtime');
  $('restart-form-tab').classList.toggle('selected',nextTab==='form');
  $('restart-json-tab').classList.toggle('selected',nextTab==='json');
  $('restart-runtime-tab').classList.toggle('selected',nextTab==='runtime');
}
async function openRestart(kind,id) {
  const token={kind,id};
  state.restartToken=token;
  state.restart=null;
  $('restart-source-id').textContent=id;
  $('restart-module-tag').textContent='…';
  $('restart-form').innerHTML='';
  $('restart-json-input').value='';
  $('restart-runtime-input').value='';
  $('restart-validation').className='validation';
  $('restart-validation').textContent='正在读取运行参数…';
  ['restart-submit','restart-validate','restart-reset','restart-to-studio'].forEach(k=>$(k).disabled=true);
  setRestartTab('form',false);
  $('restart-dialog').showModal();
  try {
    const detail=await api(`/api/${kind}/${encodeURIComponent(id)}`);
    if(state.restartToken!==token || !$('restart-dialog').open) return;
    const params=detail.parameters ?? (kind==='submissions'?detail.config?.parameters:detail.config);
    const moduleId=detail.module || detail.status?.module || detail.config?.module;
    const runtime=detail.resolved_runtime || (kind==='submissions'?detail.config?.runtime:null) || null;
    if(!params || typeof params!=='object' || Array.isArray(params)) {
      $('restart-validation').className='validation invalid';
      $('restart-validation').textContent='该记录没有可用的参数快照，无法重启';
      return;
    }
    const mod=moduleInfo(moduleId);
    const schema=(mod && !mod.error && Object.keys(mod.schema||{}).length)?mod.schema:inferSchema(params);
    state.restart={kind,id,moduleId,schema,fields:[],tab:'form',originalParams:clone(params),draftParams:clone(params),originalRuntime:clone(runtime)};
    $('restart-module-tag').textContent=mod?.title || moduleId || '—';
    renderRestartForm();
    $('restart-runtime-input').value=runtime?stringify(runtime):'';
    $('restart-validation').className='validation';
    $('restart-validation').textContent='可直接提交，或修改参数后校验并重启';
    ['restart-submit','restart-validate','restart-reset'].forEach(k=>$(k).disabled=false);
    $('restart-to-studio').disabled=!(mod && !mod.error);
  } catch(error) {
    if(state.restartToken!==token || !$('restart-dialog').open) return;
    $('restart-validation').className='validation invalid';
    $('restart-validation').textContent='读取运行参数失败：'+error.message;
  }
}
async function openRunConfig(kind,id) {
  const selected={kind,id};
  state.configDetail=selected;
  $('run-config-id').textContent=id;
  $('run-config-json').textContent='';
  $('run-config-message').textContent='正在读取运行参数…';
  $('run-config-dialog').showModal();
  try {
    const detail=await api(`/api/${kind}/${encodeURIComponent(id)}`);
    if(state.configDetail!==selected || !$('run-config-dialog').open) return;
    const config=kind==='submissions'?detail.config?.parameters:detail.config;
    $('run-config-message').textContent=config==null?'该记录未保存运行参数。':'';
    $('run-config-json').textContent=config==null?'':stringify(config);
  } catch(error) {
    if(state.configDetail!==selected || !$('run-config-dialog').open) return;
    $('run-config-message').textContent='读取运行参数失败：'+error.message;
  }
}
async function refresh() {
  if(document.hidden) return;
  try {
    const result=await api('/api/jobs');state.jobs=result.jobs;state.submissions=result.submissions;renderJobs();
    if(state.view!=='gpu') refreshGpus();
    $('connection').textContent='已连接内网平台';$('connection-dot').style.background='';
    $('global-error').classList.add('hidden');
    if(state.detail && $('job-dialog').open) await loadDetail();
  } catch(error) {
    $('connection').textContent='连接中断';$('connection-dot').style.background='#c9826d';
    $('global-error').textContent=`状态刷新失败：${error.message}。请检查 SSH 隧道；当前页面保留上次数据。`;$('global-error').classList.remove('hidden');
  }
}
function barLevel(pct) { return pct>=80?'high':pct>=50?'mid':'low'; }
function fmtNum(v,unit='') { return v===null||v===undefined||v===''?'—':`${v}${unit}`; }
function renderGpus(data) {
  state.gpus=data;
  const count=data?.available?Number(data.count||0):0;
  $('nav-gpu-count').textContent=data?.available?String(count):'—';
  $('gpu-count-tag').textContent=`${count} GPU`;
  $('gpu-driver-tag').textContent=data?.available?`Driver ${data.driver_version||'—'} · CUDA ${data.cuda_version||'—'}`:'nvidia-smi 不可用';
  if(data?.sampled_at) {
    const ts=new Date(data.sampled_at*1000).toLocaleTimeString(window.MLOpsI18n?.locale||'zh-CN',{hour12:false});
    $('gpu-updated').textContent=ts;
  }
  if(!data?.available || count===0) {
    state.gpuSig=null;
    $('gpu-vram-summary').textContent='—';
    $('gpu-bars').innerHTML=`<div class="empty">${escape(data?.error||'未检测到可用 NVIDIA GPU')}</div>`;
    $('gpu-cards').innerHTML='';
    $('gpu-procs-body').innerHTML='';
    $('gpu-procs-count').textContent='0';
    $('gpu-procs-empty').classList.remove('hidden');
    $('gpu-raw').textContent=data?.raw||'';
    return;
  }
  const gpus=data.gpus||[];
  const totalUsed=gpus.reduce((s,g)=>s+(g.memory_used_mib||0),0);
  const totalCap=gpus.reduce((s,g)=>s+(g.memory_total_mib||0),0);
  const totalPct=totalCap>0?((totalUsed/totalCap)*100).toFixed(1):'0.0';
  $('gpu-vram-summary').textContent=`Total ${totalUsed.toLocaleString()} / ${totalCap.toLocaleString()} MiB (${totalPct}%)`;

  const sig=gpus.map(g=>`${g.index}:${g.uuid}`).join('|');
  if(state.gpuSig!==sig) {
    state.gpuSig=sig;
    $('gpu-bars').innerHTML=gpus.map((g,i)=>`<div class="gpu-vram-row" data-gpu-bar="${i}"><div class="gpu-vram-head"><div class="gpu-vram-title" translate="no"><strong>GPU ${escape(g.index)}</strong><span>${escape(g.name)}</span><span class="gpu-quick-pill" data-role="quick"></span></div><div class="gpu-vram-nums" translate="no"><strong data-role="used-total"></strong><span data-role="sub-mem"></span></div></div><div class="gpu-bar-track"><div class="gpu-bar-fill" data-role="fill"></div><div class="gpu-bar-reserved" data-role="reserved"></div></div></div>`).join('');
    $('gpu-cards').innerHTML=gpus.map((g,i)=>`<article class="panel gpu-card" data-gpu-card="${i}"><div class="panel-header"><div translate="no"><strong>GPU ${escape(g.index)}</strong><span class="tag">${escape(g.name)}${g.architecture?' · '+escape(g.architecture):''}</span></div><span class="tag" data-role="pstate" translate="no"></span></div><div class="gpu-card-body"><div class="gpu-mini-meters"><div class="gpu-mini-row"><div class="gpu-mini-head"><span>核心利用率</span><strong data-role="gpu-util" translate="no"></strong></div><div class="gpu-mini-track"><div class="gpu-mini-fill" data-role="gpu-util-bar"></div></div></div><div class="gpu-mini-row"><div class="gpu-mini-head"><span>功耗 / 上限</span><strong data-role="power" translate="no"></strong></div><div class="gpu-mini-track"><div class="gpu-mini-fill" data-role="power-bar"></div></div></div></div><dl class="gpu-kv"><dt>显存已用 / 总量</dt><dd data-role="kv-mem" translate="no"></dd><dt>显存带宽利用率</dt><dd data-role="kv-mem-util" translate="no"></dd><dt>温度（核心 / 显存）</dt><dd data-role="kv-temp" translate="no"></dd><dt>核心 / SM / 显存频率</dt><dd data-role="kv-clock" translate="no"></dd><dt>计算 / 持久 / MIG</dt><dd data-role="kv-modes" translate="no"></dd><dt>PCIe 总线 / 链路</dt><dd data-role="kv-pcie" translate="no"></dd><dt>PCIe 吞吐（TX / RX）</dt><dd data-role="kv-pcie-io" translate="no"></dd><dt>风扇 / ECC 未纠错</dt><dd data-role="kv-ecc" translate="no"></dd><dt>活跃进程</dt><dd data-role="kv-procs" translate="no"></dd><dt>UUID</dt><dd class="gpu-uuid" data-role="kv-uuid" translate="no"></dd></dl></div></article>`).join('');
  }

  gpus.forEach((g,i)=>{
    const pct=Math.min(100,Math.max(0,Number(g.memory_percent||0)));
    const resPct=g.memory_total_mib>0?Math.min(100-pct,Math.max(0,((g.memory_reserved_mib||0)/g.memory_total_mib)*100)):0;
    const barRow=document.querySelector(`[data-gpu-bar="${i}"]`);
    if(barRow) {
      barRow.querySelector('[data-role="quick"]').textContent=`${fmtNum(g.temp_c,'°C')} · Util ${fmtNum(g.gpu_util,'%')}`;
      barRow.querySelector('[data-role="used-total"]').textContent=`${(g.memory_used_mib||0).toLocaleString()} / ${(g.memory_total_mib||0).toLocaleString()} MiB (${pct.toFixed(1)}%)`;
      barRow.querySelector('[data-role="sub-mem"]').textContent=`Free ${(g.memory_free_mib??0).toLocaleString()} MiB`+(g.memory_reserved_mib?` · Rsv ${g.memory_reserved_mib} MiB`:'');
      const fill=barRow.querySelector('[data-role="fill"]');
      fill.style.width=`${pct}%`;
      fill.dataset.level=barLevel(pct);
      const rsv=barRow.querySelector('[data-role="reserved"]');
      rsv.style.width=`${resPct}%`;
      rsv.style.left=`${pct}%`;
    }
    const card=document.querySelector(`[data-gpu-card="${i}"]`);
    if(card) {
      const util=Number(g.gpu_util??0);
      const pwrPct=(g.power_draw_w!=null&&g.power_limit_w>0)?Math.min(100,Math.max(0,(g.power_draw_w/g.power_limit_w)*100)):0;
      card.querySelector('[data-role="pstate"]').textContent=`${g.pstate||'—'} · ${fmtNum(g.temp_c,'°C')}`;
      card.querySelector('[data-role="gpu-util"]').textContent=fmtNum(g.gpu_util,'%');
      const uBar=card.querySelector('[data-role="gpu-util-bar"]');
      uBar.style.width=`${Math.min(100,Math.max(0,util))}%`;
      uBar.dataset.level=barLevel(util);
      card.querySelector('[data-role="power"]').textContent=g.power_draw_w!=null?`${g.power_draw_w} W / ${g.power_limit_w??'—'} W`:'—';
      const pBar=card.querySelector('[data-role="power-bar"]');
      pBar.style.width=`${pwrPct}%`;
      pBar.dataset.level=barLevel(pwrPct);
      card.querySelector('[data-role="kv-mem"]').textContent=`${(g.memory_used_mib||0).toLocaleString()} / ${(g.memory_total_mib||0).toLocaleString()} MiB (${pct.toFixed(1)}%)`;
      card.querySelector('[data-role="kv-mem-util"]').textContent=fmtNum(g.memory_util,'%');
      card.querySelector('[data-role="kv-temp"]').textContent=`${fmtNum(g.temp_c,'°C')} / ${fmtNum(g.memory_temp_c,'°C')}`;
      const maxClk=g.clock_max_graphics_mhz?` (Max ${g.clock_max_graphics_mhz}/${g.clock_max_mem_mhz||'—'})`:'';
      card.querySelector('[data-role="kv-clock"]').textContent=`${g.clock_graphics_mhz??'—'} / ${g.clock_sm_mhz??'—'} / ${g.clock_mem_mhz??'—'} MHz${maxClk}`;
      card.querySelector('[data-role="kv-modes"]').textContent=`${g.compute_mode||'—'} · Persist ${g.persistence_mode||'—'} · MIG ${g.mig_mode||'Disabled'}`;
      const link=g.pcie_gen?` · Gen${g.pcie_gen} ${g.pcie_width||''}`.trimEnd():'';
      card.querySelector('[data-role="kv-pcie"]').textContent=`${g.bus_id||'—'}${link}`;
      card.querySelector('[data-role="kv-pcie-io"]').textContent=(g.pcie_tx||g.pcie_rx)?`${g.pcie_tx||'—'} / ${g.pcie_rx||'—'}`:'—';
      const eccText=g.ecc_mode&&g.ecc_mode!=='N/A'?`ECC ${g.ecc_mode}${g.ecc_uncorr!=null?` (${g.ecc_uncorr})`:''}`:'ECC N/A';
      card.querySelector('[data-role="kv-ecc"]').textContent=`Fan ${g.fan_speed||'N/A'} · ${eccText}`;
      card.querySelector('[data-role="kv-procs"]').textContent=String(g.process_count??0);
      card.querySelector('[data-role="kv-uuid"]').textContent=g.uuid||'—';
    }
  });

  const procs=data.processes||[];
  $('gpu-procs-count').textContent=String(procs.length);
  $('gpu-procs-empty').classList.toggle('hidden',procs.length>0);
  $('gpu-procs-body').innerHTML=procs.map(p=>`<tr translate="no"><td>GPU ${escape(p.gpu_index)}</td><td>${escape(p.pid??'—')}</td><td>${escape(p.type||'C')}</td><td>${escape(p.process_name||'—')}</td><td>${p.used_memory_mib!=null?escape(p.used_memory_mib+' MiB'):'—'}</td></tr>`).join('');
  if(data.raw && $('gpu-raw').textContent!==data.raw) $('gpu-raw').textContent=data.raw;
}
async function refreshGpus() {
  if(state.gpuBusy) return;
  state.gpuBusy=true;
  try {
    const data=await api('/api/gpus');
    renderGpus(data);
  } catch {}
  finally { state.gpuBusy=false; }
}
async function openJob(kind,id) { state.detail={kind,id};$('job-title').textContent=id;showTrainingLog('正在读取日志…');$('job-dialog').showModal();await loadDetail(); }
async function loadDetail() {
  const selected=state.detail;
  try {
    const detail=await api(`/api/${selected.kind}/${selected.id}`);
    if(state.detail!==selected) return;
    if(selected.kind==='submissions'&&detail.status?.run_id) { state.detail={kind:'jobs',id:detail.status.run_id};$('job-title').textContent=detail.status.run_id;return loadDetail(); }
    $('job-status').innerHTML=badge(detail.status?.state);
    $('job-result').textContent=stringify(detail.status?.result||{exit_code:detail.status?.exit_code,message:detail.status?.error||detail.status?.result_warning||''});
    showTrainingLog(detail.log||detail.status?.error||'任务已提交，等待执行日志…');
    $('job-config').textContent=stringify({config:detail.config,resolved_runtime:detail.resolved_runtime,docker_command:detail.docker_command});
  } catch(error) { $('job-log').textContent=error.message; }
}
async function validate(show=true) {
  const config={module:state.module,parameters:currentConfig()};
  if(!moduleInfo(state.module)||moduleInfo(state.module).error)throw new Error('请选择有效模块');
  const result=await api('/api/validate',{config});
  state.validated={request:clone(config),resolved:{parameters:result.config,resolved_runtime:result.resolved_runtime,docker_argv:result.docker_argv,preview_note:'PREVIEW_RUN_ID 将在执行时替换为实际任务 ID'}};
  $('validation').className='validation valid';$('validation').textContent='✓ 服务端校验通过，配置可以提交';
  if(show) notify('配置校验通过');
  return state.validated;
}
function showError(error) { $('validation').className='validation invalid';$('validation').textContent=error.message; }
async function guarded(action) { if(state.busy)return;state.busy=true;['launch','validate','confirm-launch'].forEach(id=>$(id).disabled=true);try{await action();}catch(error){showError(error);notify(error.message);}finally{state.busy=false;['launch','validate','confirm-launch'].forEach(id=>$(id).disabled=false);} }
document.querySelectorAll('[data-view]').forEach(el=>el.onclick=()=>setView(el.dataset.view));
document.querySelectorAll('.close-dialog').forEach(el=>el.onclick=()=>el.closest('dialog').close());
$('config-form').addEventListener('submit',event=>event.preventDefault());
$('config-form').addEventListener('input',markDirty);$('json-input').addEventListener('input',markDirty);
$('json-tab').onclick=()=>{try{state.drafts[state.module]=currentConfig();$('json-input').value=stringify(state.drafts[state.module]);state.json=true;$('config-form').classList.add('hidden');$('json-wrap').classList.remove('hidden');$('json-tab').classList.add('selected');$('form-tab').classList.remove('selected');}catch(e){showError(e);}};
$('form-tab').onclick=()=>{try{state.drafts[state.module]=currentConfig();state.json=false;renderForm();$('config-form').classList.remove('hidden');$('json-wrap').classList.add('hidden');$('form-tab').classList.add('selected');$('json-tab').classList.remove('selected');}catch(e){showError(e);}};
$('reset').onclick=()=>{const item=moduleInfo(state.module);state.drafts[state.module]=clone(item.config);renderForm();notify('已恢复服务器当前配置');};
$('validate').onclick=()=>guarded(()=>validate());
$('launch').onclick=()=>guarded(async()=>{const v=await validate(false);state.requestId=crypto.randomUUID();$('confirm-config').textContent=stringify(v.resolved);$('confirm-dialog').showModal();});
$('confirm-launch').onclick=()=>guarded(async()=>{if(!state.validated)throw new Error('配置已修改，请重新校验');const result=await api('/api/jobs',{request_id:state.requestId,config:state.validated.request});$('confirm-dialog').close();notify('任务已提交到服务器');await refresh();await openJob('submissions',result.submission_id);});
$('download').onclick=()=>{try{const blob=new Blob([stringify(currentConfig())],{type:'application/json'});const url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download=`${state.module}.json`;link.click();URL.revokeObjectURL(url);}catch(e){showError(e);}};
$('filter').onchange=renderJobs;$('refresh').onclick=init;
$('restart-form').addEventListener('submit',event=>event.preventDefault());
$('restart-form').addEventListener('input',markRestartDirty);
$('restart-json-input').addEventListener('input',markRestartDirty);
$('restart-runtime-input').addEventListener('input',markRestartDirty);
$('restart-form-tab').onclick=()=>{try{setRestartTab('form');}catch(e){$('restart-validation').className='validation invalid';$('restart-validation').textContent=e.message;}};
$('restart-json-tab').onclick=()=>{try{setRestartTab('json');}catch(e){$('restart-validation').className='validation invalid';$('restart-validation').textContent=e.message;}};
$('restart-runtime-tab').onclick=()=>{try{setRestartTab('runtime');}catch(e){$('restart-validation').className='validation invalid';$('restart-validation').textContent=e.message;}};
$('restart-reset').onclick=()=>{
  const r=state.restart;if(!r)return;
  r.draftParams=clone(r.originalParams);
  renderRestartForm();
  $('restart-runtime-input').value=r.originalRuntime?stringify(r.originalRuntime):'';
  setRestartTab('form',false);
  $('restart-validation').className='validation';
  $('restart-validation').textContent='已恢复该次运行原快照参数';
};
$('restart-to-studio').onclick=()=>{
  const r=state.restart;if(!r)return;
  try {
    const params=currentRestartParams();
    if(!moduleInfo(r.moduleId)||moduleInfo(r.moduleId).error) throw new Error('该模块当前不可在工作台编辑');
    state.module=r.moduleId;
    state.drafts[r.moduleId]=clone(params);
    renderModules();renderForm();setView('studio');
    $('restart-dialog').close();
    notify('已载入历史参数到工作台');
  } catch(e) {
    $('restart-validation').className='validation invalid';
    $('restart-validation').textContent=e.message;
  }
};
$('restart-validate').onclick=async()=>{
  const r=state.restart;if(!r||r.busy)return;
  r.busy=true;$('restart-validate').disabled=true;$('restart-submit').disabled=true;
  try {
    const parameters=currentRestartParams(), runtime=currentRestartRuntime();
    const config={module:r.moduleId,parameters,...(runtime!==undefined?{runtime}:{})};
    await api('/api/validate',{config});
    $('restart-validation').className='validation valid';
    $('restart-validation').textContent='✓ 服务端校验通过，可以重启';
  } catch(e) {
    $('restart-validation').className='validation invalid';
    $('restart-validation').textContent=e.message;
  } finally {
    r.busy=false;$('restart-validate').disabled=false;$('restart-submit').disabled=false;
  }
};
$('restart-submit').onclick=async()=>{
  const r=state.restart;if(!r||r.busy)return;
  const key=r.kind+'/'+r.id;
  if(pendingRunActions.has(key))return;
  r.busy=true;pendingRunActions.add(key);
  $('restart-validate').disabled=true;$('restart-submit').disabled=true;renderJobs();
  try {
    const parameters=currentRestartParams(), runtime=currentRestartRuntime();
    const body={request_id:crypto.randomUUID(),parameters,...(runtime!==undefined?{runtime}:{})};
    await api(`/api/${r.kind}/${encodeURIComponent(r.id)}/restart`,body);
    $('restart-dialog').close();
    notify('已提交重启任务');
  } catch(e) {
    $('restart-validation').className='validation invalid';
    $('restart-validation').textContent=e.message;
  } finally {
    r.busy=false;pendingRunActions.delete(key);
    $('restart-validate').disabled=false;$('restart-submit').disabled=false;
    await refresh();
  }
};
async function init() {
  try { await api('/api/runtime/schema');$('module-create').disabled=false;const result=await api('/api/catalog');state.catalog=result.modules;for(const m of state.catalog)if(!m.error){m.schema=Object.keys(m.schema||{}).length?m.schema:inferSchema(m.config);state.drafts[m.id]=clone(m.config);}if(!moduleInfo(state.module))state.module=state.catalog[0]?.id;$('stat-modules').textContent=state.catalog.length;renderModules();renderForm();await refreshRuntime();await Promise.all([refresh(),refreshGpus()]);if(!state.timer)state.timer=setInterval(refresh,5000);if(!state.gpuTimer)state.gpuTimer=setInterval(()=>{if(!document.hidden&&state.view==='gpu')refreshGpus();},2000); }
  catch(error){$('global-error').textContent=`平台初始化失败：${error.message}。若刚更新代码，需要管理员重启 Web 服务以加载 Container Runtime 支持，再刷新页面。`;$('global-error').classList.remove('hidden');$('launch').disabled=true;$('validate').disabled=true;$('module-create').disabled=true;$('module-edit').disabled=true;$('connection').textContent='连接失败';}
}
init();

window.addEventListener('mlops:language',()=>{ if(state.catalog.length) renderJobs(); });

function inferSchema(value) {
  if(value===null) return {type:['null','string','number','boolean','object','array']};
  if(Array.isArray(value)) return {type:'array'};
  if(typeof value==='object') return {type:'object',properties:Object.fromEntries(Object.entries(value).map(([k,v])=>[k,inferSchema(v)]))};
  return {type:typeof value};
}
async function editModule(existing) {
  state.editing=existing?.definition||null;
  const original=state.editing||{};
  const d={...original,...(original.runtime||{})};
  const gpu=d.gpu||('gpus' in d?{mode:d.gpus==='all'?'all':d.gpus?'device':'none',devices:d.gpus.split(',')}:{});
  $('module-gpu-mode').value=gpu.mode||'';
  $('module-gpus').value=gpu.mode==='device'?(gpu.devices||[]).join(','):'';
  for(const key of ['cpus','memory','workdir']) $('module-'+key).value=d[key]??'';
  $('module-env').value=stringify(d.env||{});
  for(const key of ['title','description','repository','entrypoint','config','schema','image','network','shm_size']) $('module-'+key).value=d[key]||'';
  $('module-editor-error').textContent='';
  $('module-remove').hidden=!existing;
  $('module-mounts').value=d.mounts===undefined?'':stringify(d.mounts);
  $('module-editor').showModal();
  await refreshRuntime(d.image,d.network);
}
$('module-create').onclick=()=>editModule(null);
$('module-edit').onclick=()=>editModule(moduleInfo(state.module));
$('module-discover').onclick=async()=>{
  const button=$('module-discover');button.disabled=true;
  try {
    const result=await api('/api/discover',{repository:$('module-repository').value});
    $('config-candidates').replaceChildren(...result.configs.map(value=>new Option(value,value)));
    $('script-candidates').replaceChildren(...result.scripts.map(value=>new Option(value,value)));
    for(const key of ['entrypoint','config','schema']) $('module-'+key).value=result.selected[key]||'';
    $('module-editor-error').textContent=result.declared?'已读取仓库 mlops.json 声明。':('发现 '+result.configs.length+' 个 JSON 文件；请选择启动脚本和参数文件。'+(result.truncated?' 扫描已达上限，也可直接填写相对路径。':''));
  }catch(error){$('module-editor-error').textContent=error.message;}finally{button.disabled=false;}
};
$('module-save').onclick=async()=>{
  const button=$('module-save');button.disabled=true;
  try {
    const module={id:state.editing?.id||crypto.randomUUID()};
    for(const key of ['title','description','repository','entrypoint','config','schema'])module[key]=$('module-'+key).value;
    module.runtime={};
    for(const key of ['image','network','shm_size','workdir','memory'])if($('module-'+key).value) module.runtime[key]=$('module-'+key).value;
    if($('module-cpus').value) module.runtime.cpus=Number($('module-cpus').value);
    if($('module-gpu-mode').value) {
      module.runtime.gpu={mode:$('module-gpu-mode').value};
      if(module.runtime.gpu.mode==='device')module.runtime.gpu.devices=$('module-gpus').value.split(',').map(v=>v.trim());
    }
    if($('module-mounts').value.trim())module.runtime.mounts=JSON.parse($('module-mounts').value);
    module.runtime.env=JSON.parse($('module-env').value);
    await api('/api/modules',{module,expected:state.editing});
    state.module=module.id;$('module-editor').close();await init();notify('模块已保存');
  }catch(error){$('module-editor-error').textContent=error.message;}finally{button.disabled=false;}
};
$('module-remove').onclick=async()=>{
  if(!state.editing||!confirm('仅移除保存的模块定义，保留代码仓和运行历史。继续吗？'))return;
  try{await api('/api/modules/remove',{id:state.editing.id,expected:state.editing});$('module-editor').close();state.module=null;await init();}
  catch(error){$('module-editor-error').textContent=error.message;}
};

async function refreshRuntime(selectedImage,selectedNetwork) {
  try {
    const runtime=await api('/api/runtime');
    const oldImage=selectedImage||$('module-image').value;
    const oldNetwork=selectedNetwork??$('module-network').value;
    $('module-image').replaceChildren(new Option('请选择服务器已加载的镜像',''),...runtime.images.map(x=>new Option(x.reference+' · '+x.size,x.reference)));
    if(oldImage&&!runtime.images.some(x=>x.reference===oldImage)) $('module-image').add(new Option(oldImage+'（当前不可用）',oldImage));
    $('module-image').value=oldImage||'';
    $('module-network').replaceChildren(new Option('沿用平台默认',''),...runtime.networks.map(x=>new Option(x,x)));
    $('module-network').value=runtime.networks.includes(oldNetwork)?oldNetwork:'';
    $('image-library').textContent='镜像归档库：'+runtime.library+' · '+runtime.archives.length+' 个归档。加载镜像后点击刷新。';
  } catch(error){$('module-editor-error').textContent=error.message;}
}
$('images-refresh').onclick=()=>refreshRuntime();

// Serene Japanese snowfall layer (雪景色): subtle, low-CPU, toggleable.
(() => {
  const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
  const key = 'zjan.mlops.snow';
  let enabled = !reduced;
  try {
    const saved = localStorage.getItem(key);
    if (saved === 'off') enabled = false;
    else if (saved === 'on') enabled = true;
  } catch {}

  const canvas = document.createElement('canvas');
  canvas.id = 'snow-canvas';
  canvas.setAttribute('aria-hidden', 'true');
  document.body.appendChild(canvas);
  const ctx = canvas.getContext('2d');

  const prefs = document.querySelector('.preferences');
  let toggleBtn = null;
  if (prefs) {
    toggleBtn = document.createElement('button');
    toggleBtn.type = 'button';
    toggleBtn.className = 'snow-toggle';
    toggleBtn.setAttribute('aria-label', '雪景开关');
    toggleBtn.title = '雪景开关';
    toggleBtn.textContent = '❄';
    prefs.prepend(toggleBtn);
  }

  let w = 0, h = 0, raf = 0, flakes = [];
  function resize() {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    w = window.innerWidth;
    h = window.innerHeight;
    canvas.width = Math.floor(w * dpr);
    canvas.height = Math.floor(h * dpr);
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  }

  function makeFlake(randomY) {
    const depth = Math.random();
    return {
      x: Math.random() * w,
      y: randomY ? Math.random() * h : -12 - Math.random() * 24,
      size: depth > 0.72 ? 4 : depth > 0.32 ? 3 : 2,
      cross: depth > 0.78,
      vy: 0.26 + depth * 0.62,
      vx: -0.16 + Math.random() * 0.24,
      phase: Math.random() * Math.PI * 2,
      sway: 0.22 + depth * 0.42,
      alpha: 0.45 + depth * 0.5,
    };
  }

  function seed() {
    const count = Math.max(28, Math.min(58, Math.floor((w * h) / 28000)));
    flakes = Array.from({ length: count }, () => makeFlake(true));
  }

  function draw(ts) {
    if (!enabled || document.hidden) { raf = 0; return; }
    const dark = document.documentElement.dataset.theme === 'dark';
    ctx.imageSmoothingEnabled = false;
    ctx.clearRect(0, 0, w, h);
    const t = ts * 0.00055;
    for (const f of flakes) {
      f.y += f.vy;
      f.x += f.vx + Math.sin(t + f.phase) * f.sway * 0.35;
      if (f.y > h + 10) { Object.assign(f, makeFlake(false)); continue; }
      if (f.x < -10) f.x = w + 8;
      else if (f.x > w + 10) f.x = -8;

      // Snap to 2px integer grid for authentic 8-bit pixel snowfall.
      const px = Math.round(f.x / 2) * 2;
      const py = Math.round(f.y / 2) * 2;
      if (!dark) {
        ctx.fillStyle = `rgba(148, 174, 202, ${f.alpha * 0.45})`;
        ctx.fillRect(px + 1, py + 1, f.size, f.size);
      }
      ctx.fillStyle = dark
        ? `rgba(232, 243, 255, ${f.alpha})`
        : `rgba(255, 255, 255, ${Math.min(1, f.alpha + 0.2)})`;
      if (f.cross) {
        ctx.fillRect(px, py - 2, 2, 6);
        ctx.fillRect(px - 2, py, 6, 2);
      } else {
        ctx.fillRect(px, py, f.size, f.size);
      }
    }
    raf = requestAnimationFrame(draw);
  }

  function sync() {
    canvas.style.display = enabled ? '' : 'none';
    if (toggleBtn) toggleBtn.classList.toggle('off', !enabled);
    if (enabled && !document.hidden) {
      if (!flakes.length) seed();
      if (!raf) raf = requestAnimationFrame(draw);
    } else if (raf) {
      cancelAnimationFrame(raf);
      raf = 0;
    }
  }

  if (toggleBtn) {
    toggleBtn.addEventListener('click', () => {
      enabled = !enabled;
      try { localStorage.setItem(key, enabled ? 'on' : 'off'); } catch {}
      sync();
    });
  }
  window.addEventListener('resize', () => { resize(); seed(); });
  document.addEventListener('visibilitychange', sync);
  resize();
  sync();
})();
