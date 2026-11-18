'use strict';
const $ = id => document.getElementById(id);
const state = {catalog: [], module: 'yolo', drafts: {}, fields: [], json: false, jobs: [], submissions: [], detail: null, busy: false};
const labels = {running:'运行中',starting:'启动中',succeeded:'已完成',failed:'失败',interrupted:'已中断'};
const icons = {data_transference:'▧',yolo:'◎',swift:'✳'};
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
function currentConfig() {
  if(state.json) return JSON.parse($('json-input').value);
  const config = clone(state.drafts[state.module]);
  for(const field of state.fields) {
    const raw=$(field.id).value;
    let value;
    if(raw !== '') {
      if(field.json) { try { value=JSON.parse(raw); } catch { throw new Error(`${field.path.join('.')}: 请输入有效 JSON`); } }
      else if(['integer','number'].includes(field.type)) { value=Number(raw); if(!Number.isFinite(value)) throw new Error('请输入有效数字'); }
      else if(field.type==='boolean') value=raw==='true';
      else value=raw;
    }
    setPath(config,field.path,value);
  }
  return config;
}
function renderFields(config, definition, path=[]) {
  let html='';
  for(const [key,prop] of Object.entries(definition.properties || {})) {
    if(!path.length && ['schema_version','module'].includes(key)) continue;
    const keys=[...path,key], value=getPath(config,keys);
    if(prop.type==='object' && prop.properties) {
      const name={parameters:'任务参数',runtime:'运行设置',overrides:'模板参数覆盖 · 留空沿用模板'}[key] || prop.title || key;
      html+=`<fieldset class="field-group"><legend>${escape(name)}</legend>${renderFields(config,prop,keys)}</fieldset>`;
      continue;
    }
    const id=`field-${state.fields.length}`, type=prop.type;
    const asJson=Array.isArray(type)||['array','object'].includes(type);
    state.fields.push({id,path:keys,type,json:asJson});
    let control;
    const preset=state.module==='swift' && key==='preset';
    const choices=preset ? moduleInfo('swift').presets : prop.enum;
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
  $('config-form').innerHTML=renderFields(state.drafts[state.module],item.schema);
  $('module-label').textContent=state.module;
  $('summary-module').textContent=item.title;
  $('summary-service').textContent=item.service;
  $('config-hint').textContent=state.module==='swift'?'模板来自 SWIFT 仓库，覆盖项由其 Schema 定义':'参数读取自当前平台配置与模块 Schema';
  $('json-input').value=stringify(state.drafts[state.module]);
  markDirty();
}
function markDirty() {
  state.validated=null;
  $('validation').textContent='尚未校验本次配置'; $('validation').className='validation';
  try { const c=currentConfig(); $('summary-tracking').textContent=c.runtime?.tracking===true?'MLflow 已启用':c.runtime?.tracking===false?'MLflow 已关闭':'模块默认设置'; } catch {}
}
function switchModule(id) {
  if(state.busy) return;
  try { if(moduleInfo(state.module)) state.drafts[state.module]=currentConfig(); } catch(error) { notify(error.message); return; }
  state.module=id;
  renderModules();renderForm();setView('studio');
}
function renderModules() {
  $('module-grid').innerHTML=state.catalog.map(m=>`<button class="module-card ${m.id===state.module?'selected':''}" data-module="${escape(m.id)}"><span class="module-check">✓</span><div class="module-icon">${icons[m.id]||'◈'}</div><h3>${escape(m.title)}</h3><p>${escape(m.description)}</p><div class="module-meta"><span>${escape(m.service)}</span><span>独立环境 ↗</span></div></button>`).join('');
  $('side-modules').innerHTML=state.catalog.map(m=>`<button class="side-module ${m.id===state.module?'active':''}" data-module="${escape(m.id)}">${escape(m.title)}</button>`).join('');
  document.querySelectorAll('[data-module]').forEach(el=>el.onclick=()=>switchModule(el.dataset.module));
}
function setView(view) {
  const history=view==='history';
  $('studio').classList.toggle('hidden',history);
  $('breadcrumb').textContent=history?'运行记录':'流水线工作台';
  $('page-title').textContent=history?'每一次运行，都有据可查。':'让每一次训练，都有迹可循。';
  $('page-subtitle').textContent=history?'查看真实任务状态、执行日志与冻结的运行配置。':'从数据准备到模型训练，在一个工作台中配置、运行与追踪。';
  document.querySelectorAll('[data-view]').forEach(el=>el.classList.toggle('active',el.dataset.view===view));
}
function date(value) { return value?new Date(typeof value==='number'?value*1000:value).toLocaleString(window.MLOpsI18n?.locale || 'zh-CN',{hour12:false}):'—'; }
function badge(value) { return `<span class="badge ${escape(value)}">● ${escape(labels[value]||value||'未知')}</span>`; }
function renderJobs() {
  const mapped=new Set(state.jobs.map(j=>j.run_id));
  const submissions=state.submissions.filter(s=>!mapped.has(s.run_id)).map(s=>({...s,kind:'submissions',id:s.submission_id,started_at:s.created_at}));
  const rows=[...submissions,...state.jobs.map(j=>({...j,kind:'jobs',id:j.run_id}))];
  rows.sort((a,b)=>new Date(typeof b.started_at==='number'?b.started_at*1000:b.started_at)-new Date(typeof a.started_at==='number'?a.started_at*1000:a.started_at));
  const filter=$('filter').value;
  const filtered=rows.filter(j=>filter==='all'||(filter==='running'?['running','starting'].includes(j.state):filter==='failed'?['failed','interrupted'].includes(j.state):j.state===filter));
  $('jobs-body').innerHTML=filtered.map(j=>`<tr><td>${escape(j.id)}</td><td>${escape(moduleInfo(j.module)?.title||j.module)}<small>${escape(j.service||moduleInfo(j.module)?.service||'')}</small></td><td>${badge(j.state)}</td><td>${escape(date(j.started_at))}</td><td><button class="text-button" data-job="${escape(j.id)}" data-kind="${j.kind}">查看日志 →</button></td></tr>`).join('');
  $('empty').classList.toggle('hidden',filtered.length>0);
  $('jobs-count').textContent=rows.length;$('nav-count').textContent=rows.length;
  $('stat-running').textContent=rows.filter(j=>['running','starting'].includes(j.state)).length;
  $('stat-success').textContent=state.jobs.filter(j=>j.state==='succeeded').length;
  $('stat-last').textContent=rows.length?(labels[rows[0].state]||rows[0].state):'暂无运行';
  $('stat-last-date').textContent=rows.length?date(rows[0].started_at):'启动第一个模块任务';
  document.querySelectorAll('[data-job]').forEach(el=>el.onclick=()=>openJob(el.dataset.kind,el.dataset.job));
}
async function refresh() {
  try {
    const result=await api('/api/jobs');state.jobs=result.jobs;state.submissions=result.submissions;renderJobs();
    $('connection').textContent='已连接内网平台';$('connection-dot').style.background='';
    $('global-error').classList.add('hidden');
    if(state.detail && $('job-dialog').open) await loadDetail();
  } catch(error) {
    $('connection').textContent='连接中断';$('connection-dot').style.background='#c9826d';
    $('global-error').textContent=`状态刷新失败：${error.message}。请检查 SSH 隧道；当前页面保留上次数据。`;$('global-error').classList.remove('hidden');
  }
}
async function openJob(kind,id) { state.detail={kind,id};$('job-title').textContent=id;$('job-log').textContent='正在读取日志…';$('job-dialog').showModal();await loadDetail(); }
async function loadDetail() {
  const selected=state.detail;
  try {
    const detail=await api(`/api/${selected.kind}/${selected.id}`);
    if(state.detail!==selected) return;
    if(selected.kind==='submissions'&&detail.status?.run_id) { state.detail={kind:'jobs',id:detail.status.run_id};$('job-title').textContent=detail.status.run_id;return loadDetail(); }
    $('job-status').innerHTML=badge(detail.status?.state);
    $('job-log').textContent=detail.log||detail.status?.error||'任务已提交，等待执行日志…';
    $('job-config').textContent=stringify(detail.config);
  } catch(error) { $('job-log').textContent=error.message; }
}
async function validate(show=true) {
  const config=currentConfig();
  if(config.module!==state.module) throw new Error('JSON 中的 module 必须与所选模块一致');
  const result=await api('/api/validate',{config});
  state.validated={request:clone(config),resolved:result.config};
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
$('reset').onclick=()=>{const item=moduleInfo(state.module);state.drafts[state.module]=defaultValues(item.config,item.schema);renderForm();notify('已恢复服务器当前配置');};
$('validate').onclick=()=>guarded(()=>validate());
$('launch').onclick=()=>guarded(async()=>{const v=await validate(false);state.requestId=crypto.randomUUID();$('confirm-config').textContent=stringify(v.resolved);$('confirm-dialog').showModal();});
$('confirm-launch').onclick=()=>guarded(async()=>{if(!state.validated)throw new Error('配置已修改，请重新校验');const result=await api('/api/jobs',{request_id:state.requestId,config:state.validated.request});$('confirm-dialog').close();notify('任务已提交到服务器');await refresh();await openJob('submissions',result.submission_id);});
$('download').onclick=()=>{try{const blob=new Blob([stringify(currentConfig())],{type:'application/json'});const url=URL.createObjectURL(blob);const link=document.createElement('a');link.href=url;link.download=`${state.module}.json`;link.click();URL.revokeObjectURL(url);}catch(e){showError(e);}};
$('filter').onchange=renderJobs;$('refresh').onclick=refresh;
async function init() {
  try { const result=await api('/api/catalog');state.catalog=result.modules;for(const m of state.catalog)state.drafts[m.id]=defaultValues(m.config,m.schema);if(!moduleInfo(state.module))state.module=state.catalog[0].id;$('stat-modules').textContent=state.catalog.length;renderModules();renderForm();await refresh();setInterval(refresh,5000); }
  catch(error){$('global-error').textContent=`平台初始化失败：${error.message}。恢复连接后请刷新页面。`;$('global-error').classList.remove('hidden');$('launch').disabled=true;$('validate').disabled=true;$('connection').textContent='连接失败';}
}
init();

window.addEventListener('mlops:language',()=>{ if(state.catalog.length) renderJobs(); });
