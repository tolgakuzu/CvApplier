'use strict';
const $ = id => document.getElementById(id);
const data = JSON.parse($('data').textContent);
const make = (tag, text, cls='') => {
  const node = document.createElement(tag);
  node.className=cls;
  node.textContent=text;
  return node;
};
let active, step=0;
function route(){
  const page = ['review','delivery','engineering'].includes(location.hash.slice(1)) ? location.hash.slice(1) : 'review';
  for(const section of document.querySelectorAll('main>section')) section.hidden=section.id!==page;
  for(const item of document.querySelectorAll('nav a')){
    if(item.hash==='#'+page) item.setAttribute('aria-current','page');
    else item.removeAttribute('aria-current');
  }
  window.scrollTo(0,0);
}
function select(key){
  active=data.cases[key];
  for (const button of document.querySelectorAll('[data-case]')) button.setAttribute('aria-pressed',String(button.dataset.case===key));
  $('company').textContent=active.job.company+'  /  '+active.job.location;
  $('role').textContent=active.job.title;
  $('number').textContent=active.response.match_score;
  document.querySelector('.meter').style.setProperty('--score', active.response.match_score*10+'%');
  $('quotes').replaceChildren();
  for(const pair of active.evidence){
    const row=make('div','','pair');
    const left=make('div',pair.requirement);
    const right=make('div',pair.fact);
    if (!pair.cv){
      right.className='missing';
      right.append(make('small','Model quote missing from CV'));
    }
    const mark=make('i',pair.cv && pair.posting?'✓':'×',pair.cv && pair.posting?'ok':'absent');
    mark.setAttribute('aria-label',pair.cv && pair.posting?'Found in both texts':'Unverified');
    row.append(left,mark,right);
    $('quotes').append(row);
  }
  const ready=!!active.draft;
  $('result').textContent=ready?'Ready for review':active.reason.startsWith('Fewer')?'Draft blocked · Missing evidence':'Draft blocked · Below 8/10';
  $('reason').textContent=ready?'Both pairs appear in the sources. Try removing the SQL evidence.':
    active.reason.startsWith('Fewer')?'Only one pair is traceable. The model response stayed the same.':
    'Both pairs check out, but the model found no evidence of dbt experience.';
  $('result').parentNode.parentNode.classList.toggle('blocked',!ready);
  $('draft').hidden=!ready;
}
function modal(title,...nodes){
  $('modalTitle').textContent=title;
  $('modalBody').replaceChildren(...nodes);
  document.querySelector('dialog').showModal();
}
function highlighted(text,terms){
  const p=make('p','');
  const found=terms.filter(term=>text.includes(term)).sort((a,b)=>text.indexOf(a)-text.indexOf(b));
  let start=0;
  for(const term of found){
    const at=text.indexOf(term,start);
    if(at<0) continue;
    p.append(text.slice(start,at),make('mark',term));
    start=at+term.length;
  }
  p.append(text.slice(start));
  return p;
}
$('documents').onclick=()=>modal('Check the source text',
  make('h3',active.job.title),highlighted(active.job.description,active.evidence.map(e=>e.requirement)),
  make('h3','Alex Sample · CV excerpts'),...active.lines.map(line=>highlighted(line,active.evidence.map(e=>e.fact))),
  make('p','Highlighted text appears in the proposed evidence. Compare the meaning yourself.','hint'));
$('response').onclick=()=>modal('Simulated model response',make('pre',JSON.stringify(active.response,null,2)));
$('draft').onclick=()=>{
  const draft=active.draft;
  if(!draft)return;
  modal('Tailored CV excerpt',make('p',draft.role+' · '+draft.company),
    make('h3',draft.candidate+' · '+draft.degree),make('p','Selected project experience'),
    ...draft.highlights.map(h=>make('p','• '+h)),
    make('p','Reviewer note · '+active.response.gaps.join(' '),'hint'));
};
const dialog=document.querySelector('dialog');
$('close').onclick=()=>dialog.close();
dialog.onclick=e=>{if(e.target===dialog) {
  const r=dialog.getBoundingClientRect();
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom) dialog.close();
}};
function delivery(){
  const d=data.delivery;
  const labels=['Ready to simulate','Outcome unknown',d.retry];
  const messages=[
    'Start with a new application. The app will record the role before the simulated handoff.',
    'The connection timed out. The database still holds the attempt. What happens if the same role comes in again?',
    'The original record is still there. Check the sent mailbox or employer confirmation before deciding what to do next.'
  ];
  $('dheading').textContent=labels[step];
  $('dmessage').textContent=messages[step];
  $('advance').textContent=step?'Try the same role again →':'Simulate timeout →';
  $('advance').hidden=step===2;
  $('restart').disabled=step===0;
  $('records').textContent=step?d.records+' row':'0 rows';
  const events=['Waiting for an attempt'];
  if(step) events.splice(0,1,'Reserve role · pending','Simulated timeout',d.first);
  if(step===2) events.push('Same role detected',d.retry,'State · '+d.stored);
  $('events').replaceChildren(...events.map(text=>make('li',text)));
}
$('advance').onclick=()=>{step=Math.min(2,step+1);delivery();if(step===2)$('restart').focus();};
$('restart').onclick=()=>{step=0;delivery();$('advance').focus();};
for(const button of document.querySelectorAll('[data-case]')) button.onclick=()=>select(button.dataset.case);
for(const [k,label] of Object.entries({fetched:'Sample postings',distinct:'Distinct roles',assessed:'Model assessments',ready:'Draft for review'})){
  const item=make('div','');
  item.append(make('strong',data.flow[k]),make('span',label));
  $('flow').append(item);
}
$('source').textContent=data.source;
window.addEventListener('hashchange',route);
select('Linden Archive');
delivery();
route();
