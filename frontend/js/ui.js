import {CONFIG} from './config.js';
export const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
export const $=(s,r=document)=>r.querySelector(s);
export const pad=n=>String(n).padStart(2,'0');
export const iso=d=>`${d.getFullYear()}-${pad(d.getMonth()+1)}-${pad(d.getDate())}`;
export const today=()=>CONFIG.MOCK_TODAY?new Date(CONFIG.MOCK_TODAY+'T00:00:00'):new Date(new Date().toDateString());
export const addDays=k=>{const d=today();d.setDate(d.getDate()+k);return d};
export const daysUntil=s=>Math.round((new Date(s+'T00:00:00')-today())/864e5);
export const fmtDate=s=>new Date(s+'T00:00:00').toLocaleDateString('en-US',{month:'short',day:'numeric'});
export const dueText=s=>{const d=daysUntil(s);return d<0?'Overdue':d===0?'Due today':d===1?'Due tomorrow':`Due in ${d} days`};
export const isDone=t=>t.progress>=100;
export const sortByDue=ts=>[...ts].sort((a,b)=>a.deadline.localeCompare(b.deadline));
export const topPick=ts=>{const a=ts.filter(t=>!isDone(t));return a.filter(t=>t.priority==='High').sort((x,y)=>x.progress-y.progress)[0]||a[0]};
export const pill=p=>`<span class="pill ${p.toLowerCase()}">${esc(p)}</span>`;
export const empty=m=>`<div class="state">${esc(m)}</div>`;
export const bars=(v,l)=>{const m=Math.max(...v,1);return `<div class="bars">${v.map((x,i)=>`<div><i style="height:${Math.max(x/m*100,6)}%"></i><small>${l[i]}</small></div>`).join('')}</div>`};
export function toast(msg,type=''){const t=document.createElement('div');t.className='toast '+type;t.textContent=msg;document.body.append(t);setTimeout(()=>t.remove(),2800)}
// ---- Icons: one small inline-SVG set (24px grid, stroke follows the text colour). Decorative by default (aria-hidden). ----
const IC={
 dashboard:'<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
 tasks:'<path d="m3 17 2 2 4-4"/><path d="m3 7 2 2 4-4"/><path d="M13 6h8M13 12h8M13 18h8"/>',
 book:'<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>',
 spark:'<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 16v4M17 18h4"/>',
 calendar:'<rect x="3" y="4" width="18" height="18" rx="2.5"/><path d="M16 2v4M8 2v4M3 10h18"/>',
 bell:'<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
 timer:'<path d="M10 2h4"/><path d="m12 14 3-3"/><circle cx="12" cy="14" r="8"/>',
 chart:'<path d="M3 3v18h18"/><path d="M8 17v-5M13 17V8M18 17v-3"/>',
 chat:'<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22z"/>',
 sliders:'<path d="M21 4h-7M10 4H3M21 12h-9M8 12H3M21 20h-5M12 20H3M14 2v4M8 10v4M16 18v4"/>',
 users:'<path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.9M16 3.1a4 4 0 0 1 0 7.8"/>',
 pulse:'<path d="M22 12h-4l-3 9L9 3l-3 9H2"/>',
 logout:'<path d="M9 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h4"/><path d="m16 17 5-5-5-5M21 12H9"/>',
 x:'<path d="M18 6 6 18M6 6l12 12"/>',
 menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',
 sun:'<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M2 12h2M20 12h2M6.3 17.7l-1.4 1.4M19.1 4.9l-1.4 1.4"/>',
 moon:'<path d="M12 3a6 6 0 0 0 9 9 9 9 0 1 1-9-9z"/>',
 monitor:'<rect x="2" y="3" width="20" height="14" rx="2"/><path d="M8 21h8M12 17v4"/>'
};
export const icon=(n,s=20)=>`<svg class="ic" width="${s}" height="${s}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true" focusable="false">${IC[n]||''}</svg>`;
// ---- Skeleton loaders: grey shapes that match the page that is about to appear (no layout jump). Shimmer is CSS-only. ----
const sk=(w='100%',h=14,x='')=>`<i class="sk ${x}" style="width:${w};height:${typeof h==='number'?h+'px':h}"></i>`;
const skRows=(n,h=14)=>Array.from({length:n},(_,i)=>`<div class="sk-row">${sk('60%',h)}${sk('22%',h)}</div>`).join('');
const SKELETONS={
 dashboard:()=>`<div class="sk-hero">${sk('46%',26)}${sk('64%',14)}</div><div class="stats">${[1,2,3,4].map(()=>`<div class="card stat">${sk('50%',12)}${sk('34%',30)}${sk('60%',12)}</div>`).join('')}</div><div class="grid2"><div class="col"><div class="card">${sk('30%',16)}${skRows(4)}</div><div class="card">${sk('30%',16)}${skRows(3)}</div></div><div class="col"><div class="card">${sk('40%',16)}${sk('100%',150,'blk')}</div><div class="card">${sk('30%',16)}${skRows(3)}</div></div></div>`,
 table:()=>skRows(7,16),
 tablepage:()=>`<div class="card">${sk('34%',18)}${skRows(7,16)}</div>`,
 cards:()=>`<div class="grid2 even"><div class="card">${sk('40%',18)}${skRows(4)}</div><div class="card">${sk('40%',18)}${skRows(4)}</div></div>`,
 list:()=>`<div class="card">${sk('34%',18)}${skRows(5)}</div>`,
 shell:()=>`<div class="shell"><aside class="sidebar sk-side">${sk('60%',34,'mb')}${Array.from({length:7},()=>sk('100%',38)).join('')}</aside><div class="main"><div class="top">${sk('200px',30)}</div>${SKELETONS.dashboard()}</div></div>`
};
export const skeleton=(kind='list',label='Loading')=>`<div class="skeleton" role="status" aria-live="polite"><span class="sr">${esc(label)}…</span><div aria-hidden="true">${(SKELETONS[kind]||SKELETONS.list)()}</div></div>`;
// Loading / error(+retry) wrapper: render(data) is called on success. `kind` picks the skeleton shape.
// The skeleton appears only if the request takes longer than 120ms, so fast responses never flash.
export async function load(el,fn,render,kind){
 kind=kind||el.dataset?.sk||'list';
 const t=setTimeout(()=>{el.innerHTML=skeleton(kind);el.setAttribute?.('aria-busy','true')},120);
 try{const d=await fn();clearTimeout(t);el.removeAttribute?.('aria-busy');render(d)}
 catch(e){clearTimeout(t);el.removeAttribute?.('aria-busy');el.innerHTML=`<div class="state err" role="alert">${esc(e.message)}<br><br><button class="btn" data-r>Retry</button></div>`;$('[data-r]',el).onclick=()=>load(el,fn,render,kind)}}
// Request lock: the wrapped function runs only when the previous call has finished (success or error). While it is
// pending, `area` (optional element) is dimmed and made inert so it cannot be clicked again. `run.busy` tells callers.
export function guard(fn,area){let busy=false;const run=async(...a)=>{if(busy)return;busy=true;if(area){area.classList?.add('locked');area.inert=true}
 try{return await fn(...a)}finally{busy=false;if(area){area.classList?.remove('locked');area.inert=false}}};
 Object.defineProperty(run,'busy',{get:()=>busy});return run}
export function modal(title,body,onSubmit){
 const o=document.createElement('div');o.className='overlay';
 o.innerHTML=`<form class="modal card"><h3>${esc(title)}</h3>${body}<p class="err" hidden></p><div class="row end"><button type="button" class="btn" data-x>Cancel</button><button class="btn primary">Save</button></div></form>`;
 document.body.append(o);const f=$('form',o),err=$('.err',o),close=()=>o.remove();
 $('[data-x]',o).onclick=close;o.onclick=e=>{if(e.target===o)close()};
 f.onsubmit=async e=>{e.preventDefault();const b=$('.primary',f);b.disabled=true;try{await onSubmit(new FormData(f));close()}catch(x){err.textContent=x.message;err.hidden=false;b.disabled=false}};
}
// ---- Phase 1 API contract helpers (used by the pages from Batch 3.2). Every helper above is unchanged. ----
// Values are the backend's lowercase enums; these maps only add the text shown to the student.
export const CATEGORY_LABELS={assignment:'Assignment',project:'Project',exam:'Exam',quiz:'Quiz',research:'Research',other:'Other'};
export const IMPORTANCE_LABELS={high:'High',medium:'Medium',low:'Low'};
export const categoryLabel=c=>Object.hasOwn(CATEGORY_LABELS,c)?CATEGORY_LABELS[c]:String(c??'');
export const importanceLabel=i=>Object.hasOwn(IMPORTANCE_LABELS,i)?IMPORTANCE_LABELS[i]:String(i??'');
// "Done" is the task's status. Never infer it from progress: a reopened task is in_progress at 100%.
export const isCompleted=t=>t?.status==='completed';
export const importancePill=i=>{const k=Object.hasOwn(IMPORTANCE_LABELS,i)?i:'medium';return `<span class="pill ${k}">${IMPORTANCE_LABELS[k]}</span>`};
// Same display rule the server's fallback uses: high-importance open task with the least progress, else the soonest.
export const topOpenTask=ts=>{const o=ts.filter(t=>!isCompleted(t)),hi=o.filter(t=>t.importance==='high').sort((a,b)=>a.progress_pct-b.progress_pct||a.deadline.localeCompare(b.deadline))[0];return hi||[...o].sort((a,b)=>a.deadline.localeCompare(b.deadline))[0]};
// ---- Phase 3.2 Stage 1 helpers (additive) ----
export const STATUS_LABELS={not_started:'Not started',in_progress:'In progress',completed:'Completed'};
export const statusLabel=s=>Object.hasOwn(STATUS_LABELS,s)?STATUS_LABELS[s]:String(s??'');
export const statusPill=s=>{const k=Object.hasOwn(STATUS_LABELS,s)?s:'not_started';return `<span class="pill st-${k}">${STATUS_LABELS[k]}</span>`};
// Name of the subject with this id, or a visible placeholder (never blank, never throws).
export const subjectName=(subjects,id)=>(subjects||[]).find(s=>s.subject_id===id)?.subject_name??'Unknown subject';
// Trim and collapse runs of spaces, the same clean-text rule the API uses for names.
export const cleanName=s=>String(s??'').split(/\s+/).filter(Boolean).join(' ');
// ---- Phase 3.2 Stage 2 helpers (additive) ----
export const catClass=c=>'cat-'+(Object.hasOwn(CATEGORY_LABELS,c)?c:'other');
// "Parent — step", cut so the result never exceeds the API's 120-character title limit.
export const joinTitle=(a,b,max=120)=>{a=cleanName(a);b=cleanName(b);const s=` — ${b}`;return a.length+s.length<=max?a+s:a.slice(0,Math.max(max-s.length-1,1)).trimEnd()+'…'+s};
// Runs create(item,index) one at a time and stops at the first failure, so a retry never duplicates what was already saved.
export async function addSequentially(items,create,onAdded){let ok=0;for(let i=0;i<items.length;i++){try{await create(items[i],i);ok++;onAdded?.(i)}catch(error){return{ok,failedAt:i,error}}}return{ok,failedAt:-1,error:null}}
