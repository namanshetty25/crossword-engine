"""Export a stand-alone playable page, without network calls or a server."""

import json
from pathlib import Path

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>The Daily Crossing</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#f9f7ef;color:#152f2c;font:16px/1.42 system-ui,sans-serif}
main{max-width:1060px;margin:auto;padding:24px 36px}header,nav,.actions,.meta,footer{display:flex;align-items:center;justify-content:space-between;gap:10px}
header{border-bottom:4px double;padding-bottom:16px;flex-wrap:wrap}h1,h2{font-family:Georgia,serif;letter-spacing:-.04em;margin:0}
h1{font-size:clamp(34px,4vw,56px);line-height:1.2}h1 i{color:#196552}
.meta,footer,#status{font-weight:600;font-size:13px;color:#316458}.meta{margin:12px 0 22px}
button{font:inherit;color:inherit;cursor:pointer;border:0;background:none;padding:0}
nav{gap:0;border:1px solid;border-radius:6px;overflow:hidden}
nav button,.actions button{font-size:14px;font-weight:650;padding:10px 16px}
nav button+button{border-left:1px solid #1a433e}nav button[aria-pressed=true],.actions button:first-child{background:#134c40;color:white}
section{display:grid;grid-template-columns:minmax(310px,1fr) 1fr;gap:5%;align-items:start}
#board{display:grid;grid-template-columns:repeat(9,1fr);gap:1px;background:#172f30;border:2px solid #172f30}
.cell{aspect-ratio:1;position:relative;background:#fffefa;display:grid;place-items:center;min-width:0}
.cell small{position:absolute;top:0;left:5%;font-size:clamp(9px,1vw,12px);font-weight:650;pointer-events:none}
.cell input{all:unset;width:100%;height:100%;text-align:center;font:bold clamp(18px,2.2vw,30px)/1 Arial;cursor:pointer;box-sizing:border-box;padding-top:10%;caret-color:transparent}
.cell.on{background:#bbe3d7}.cell.here{background:#ffd270}.cell.bad{color:#ad3024;box-shadow:inset 0 -4px #c55b4d}
.actions{justify-content:flex-start;margin-top:14px;flex-wrap:wrap;gap:6px}.actions button{border:1px solid #134c40;border-radius:6px;padding:8px 12px}
#status{margin-top:10px;min-height:22px}
h2{border-bottom:1px solid;padding:0 0 5px;margin-bottom:6px;font-size:24px}
#clues h2:not(:first-child){margin-top:20px}
.clue{width:100%;display:flex;align-items:baseline;text-align:left;gap:8px;padding:9px 8px;border-left:4px solid transparent;border-radius:2px;font:18px/1.34 Georgia,serif}
.clue:hover{background:#efece2}.clue.active,#active{border-left:4px solid #146150;background:#dceee4}
.clue b,#active b{font:700 14px system-ui;min-width:20px;color:#125640}.clue small{font:13px system-ui;color:#516863}
.clue.done b:after{content:' ✓'}.clue.done{color:#4c6f65}
#active{display:none;margin-top:10px;padding:10px;font:17px/1.35 Georgia}
footer{margin-top:28px;border-top:1px solid #9bb0a7;padding-top:12px;flex-wrap:wrap}summary{cursor:pointer}
details{margin-top:18px;font-size:14px}a{color:#146150}li{margin-bottom:8px}
button:focus-visible,summary:focus-visible{outline:3px solid #b67100;outline-offset:-3px}
@media(max-width:780px){main{max-width:540px;padding:16px}section{display:block}#active{display:block}#clues{margin-top:14px}.meta{margin:12px 0}header{justify-content:center}.cell input{font-size:clamp(18px,5vw,26px)}.actions button{padding:8px 10px}.clue{font-size:17px}}

.views{display:flex;gap:18px}.views button{border-bottom:1px dotted;font-weight:700}.views button:hover{color:#000}
@media(max-width:660px){.meta{flex-wrap:wrap}.views{order:3;width:100%}.views button{padding:4px 0}}
dialog{padding:24px;width:min(810px,96vw);max-width:96vw;max-height:94dvh;border:none;border-radius:14px;background:#f9f7ef;color:#152f2c}
dialog::backdrop{background:#0e2d29aa}dialog h2{border:0;margin:0;font-size:30px}
.bar,.row,.legend{display:flex;justify-content:space-between;align-items:center;gap:8px}
.row{border-bottom:1px solid #b4ccc2;padding:8px 0;font-size:14px}
.row b{font:600 17px monospace;letter-spacing:1px}
.filters{margin:14px 0 22px;justify-content:flex-start}
select{font:600 14px system-ui;padding:8px;border:1px solid #466c5c;background:#fffefa;border-radius:6px;color:inherit;max-width:53%}
#columns{display:grid;grid-template-columns:40% 1fr;gap:28px}
#mini{display:grid;grid-template-columns:repeat(9,1fr);gap:1px;background:#172f30;border:2px solid #172f30}
#mini div{aspect-ratio:1;display:grid;place-items:center;font:bold 17px Arial}
#mini .empty{background:#fffefa}#mini .known,.hit{background:#b2e0d5}#mini .focus{background:#ffd270}
.legend,.small{font-size:13px;color:#376457;margin-top:8px}.legend span+span{color:#8c5700}
.small{font-weight:700;margin:0;text-transform:uppercase;letter-spacing:.05em}
h3{font:23px/1.25 Georgia;margin:12px 0}#why{font-size:14px;margin:10px 0}
#track{display:grid;grid-template-columns:repeat(8,1fr);gap:5px;margin:24px 0 14px}
#track button{padding:8px 0;font-weight:bold;border-radius:5px;font-size:14px}
#track button[aria-current=true]{outline:2px solid;outline-offset:1px}
.blank{background:#e8e5dc}.wrong{background:#fac2ae}
#rounds{display:flex;gap:4px;margin:16px 0 20px}
#rounds button{flex:1;font-size:14px;font-weight:650;padding:10px 0;border-radius:5px;background:#e5eae0}
#rounds button[aria-pressed=true]{background:#134c40;color:white}
#training table{width:100%;border-collapse:collapse;font-size:14px}
#training td,#training th{padding:9px 0;border-bottom:1px solid #b4ccc2;text-align:right}
#training th:first-child,#training td:first-child{text-align:left}
#training td span{display:inline-block;border-radius:5px;padding:3px 8px;font-weight:700}
#training p{margin:9px 0;font-size:15px}#training h3{margin:18px 0 6px}
#training .note{font-size:13px;color:#376457}
#distribution{display:flex;gap:4px;margin:12px 0}
#distribution span{flex:1;background:#dadfd6;text-align:center;font:700 13px system-ui;border-radius:3px;padding:8px 0}
#distribution .headline{background:#134c40;color:white}
@media(max-width:500px){#training td,#training th{font-size:12px}#training p{font-size:14px}#rounds button{font-size:12px}#rounds{margin-bottom:12px}}
#impact{font-weight:650;margin:0}button:disabled{opacity:.4;cursor:default}
@media(max-width:700px){dialog{padding:16px}dialog h2{font-size:22px}#columns{display:block}#mini{width:min(55vw,220px);margin:auto}#mini div{font-size:13px}.filters{margin:8px 0 12px}select{font-size:12px;min-width:0;padding:6px}#columns .legend{display:none}.small{margin-top:12px}h3{font-size:18px;margin:6px 0}.row{padding:5px 0}#track{margin-top:14px}#impact{font-size:14px}}
</style></head><body><main>
<header><h1>The Daily <i>Crossing</i></h1><nav aria-label="Choose edition"></nav></header>
<div class="meta"><span id="edition"></span><div class="views"><button id="learn">Creator log ↗</button><button id="review">Reader replay ↗</button></div><span id="progress"></span></div>
<section><div><div id="board" aria-label="Crossword"></div><div id="active"></div>
<div class="actions"><button id="check">Check</button><button id="reveal">Reveal word</button><button id="clear">Clear grid</button></div>
<div role="status" id="status"></div></div><div id="clues"></div></section>
<details><summary>Answers, news sources and player scores</summary><p id="scores"></p><ol id="sources"></ol></details>
<footer><span>Reporting by The Indian Express</span><span>Crossword engine by Naman V Shetty</span></footer>
</main>
<dialog id="training" aria-labelledby="training-title">
 <div class="bar"><h2 id="training-title">What the creator learned</h2><button id="done">Close ×</button></div>
 <div id="rounds" aria-label="Training rounds"></div>
 <div aria-live="polite">
  <div class="bar small"><span id="trained"></span><span id="observed"></span></div>
  <h3 id="picked"></h3>
  <div id="distribution" aria-hidden="true"></div>
  <p class="note">H = headline · S = sports · E = entertainment · C = current affairs</p>
  <table><thead><tr><th>Reader</th><th>Forecast</th><th>Solved</th><th>Revised forecast</th></tr></thead><tbody id="predictions"></tbody></table>
  <p class="note">Forecasts show the expected number of solves for this puzzle before and after the update. The target is five or six.</p>
  <h3>What changed</h3>
  <p id="delta"></p>
  <p id="replan"></p>
  <p id="following"></p>
  <p class="note">The creator reconsidered the same choices to measure the effect of the update. It never played the alternate puzzle.</p>
 </div>
</dialog>
<dialog id="replay" aria-labelledby="replay-title">
 <div class="bar"><h2 id="replay-title">How the reader solved it</h2><button id="close">Close ×</button></div>
 <div class="bar filters">
  <select id="day" aria-label="Edition"></select>
  <select id="persona" aria-label="Reader"><option value="sports_fan">Sports fan</option><option value="entertainment_fan">Entertainment fan</option><option value="current_affairs_fan">Current affairs fan</option></select>
 </div>
 <div id="columns">
  <div><div id="mini" role="img" aria-label="Confirmed answers and current slot"></div>
   <div class="legend"><span>■ Earlier solves</span><span>■ Current clue</span></div>
  </div>
  <div id="details" aria-live="polite">
   <div class="bar small"><span id="turn"></span><span id="outcome"></span></div>
   <h3 id="question"></h3>
   <div class="row"><span>Before crossings</span><b id="before"></b></div>
   <div class="row"><span>Known letters</span><b id="pattern"></b></div>
   <div class="row"><span>Submitted</span><b id="guess"></b></div>
   <p id="why"></p>
   <div class="actions"><button id="next">Next →</button><button id="prev">← Back</button><button id="rescue">Find a rescue</button></div>
  </div>
 </div>
 <div id="track" aria-label="Attempts"></div>
 <p id="impact"></p>
 <p class="legend">The grid shows confirmed letters just before the attempt. The comparison replays the whole puzzle with letter sharing disabled.</p>
</dialog>
<script>
const editions=__DATA__;
const $=id=>document.getElementById(id);
const states=editions.map(()=>Array(81).fill(''));
let puzzle,values,words,active,pos,inputs,buttons;
const point=(w,i)=>(w.row-1)*9+w.col-1+i*(w.direction==='across'?1:9);
const cells=w=>Array.from(w.answer,(_,i)=>point(w,i));
const finished=w=>cells(w).every(c=>values[c]);
function choose(word,index,focus=true){
 active=word; pos=index;
 for(const [n,el] of inputs.entries())if(el){
   el.parentNode.classList.toggle('on',cells(word).includes(n));
   el.parentNode.classList.toggle('here',n===pos);
 }
 for(const w of words)buttons[w.id].classList.toggle('active',w===word);
 $('active').textContent=word.id+'   '+word.clue+' ('+word.answer.length+')';
 if(focus)inputs[pos].focus({preventScroll:innerWidth>780});
}
function update(){
 const count=words.filter(finished).length;
 $('progress').textContent=count+' of 8 filled';
 for(const w of words)buttons[w.id].classList.toggle('done',finished(w));
 $('status').textContent=count===8?(words.every(correct)?'Solved! All eight words are right.':'Grid filled. Check your answers.'):'Select a crossing twice to switch direction.';
}
function correct(w){return cells(w).map(i=>values[i]).join('')===w.answer}
function put(i,v){
 inputs[i].parentNode.classList.remove('bad');values[i]=v;inputs[i].value=v;
}
function advance(){
 const order=cells(active),j=order.indexOf(pos);
 const next=order.slice(j+1).find(i=>!values[i])??order.find(i=>!values[i]);
 if(next!==undefined)return choose(active,next);
 const k=words.indexOf(active);
 const w=words.slice(k+1).concat(words.slice(0,k)).find(w=>!finished(w));
 if(w)choose(w,cells(w).find(i=>!values[i]));
}
function enter(ch){put(pos,ch);update();advance()}
function key(e){
 if(e.ctrlKey||e.metaKey||e.altKey)return;
 const k=e.key;
 if(/^[a-zA-Z]$/.test(k)){e.preventDefault();enter(k.toUpperCase());return}
 if(k==='Backspace'||k==='Delete'){
  e.preventDefault();
  const order=cells(active), j=order.indexOf(pos);
  if(k==='Backspace'&&!values[pos]&&j>0)choose(active,order[j-1]);
  put(pos,'');update();return
 }
 if(k===' '||k==='Enter'){e.preventDefault();selectCell(pos,true);return}
 const step={ArrowUp:-9,ArrowDown:9,ArrowLeft:-1,ArrowRight:1}[k];
 if(step){
  e.preventDefault();const next=pos+step;
  if(!inputs[next]||(Math.abs(step)===1&&Math.floor(pos/9)!==Math.floor(next/9)))return;
  choose(words.find(w=>cells(w).includes(next)&&cells(w).includes(pos)),next)
 }
}
function selectCell(i,toggle){
 const choices=words.filter(w=>cells(w).includes(i));
 const chosen=toggle&&choices.length>1?choices.find(w=>w!==active):choices.find(w=>w===active)||choices[0];
 choose(chosen,i);
}
const traces=__TRACES__, comparisons=__COMPARISON__;
const displayDate=(p,full)=>new Date(p.news_date+'T00:00:00Z').toLocaleDateString('en-GB',{day:'numeric',month:full?'long':'short',year:full?'numeric':undefined,timeZone:'UTC'});
const training=__TRAINING__;
const signals={any_letter:'a confirmed crossing',fraction:'the fraction of letters revealed',elimination:'eliminated spellings',multiple:'multiple crossings',specialist:'reading the full article',readable:'access to the fact',direct:'a direct clue',indirect:'an indirect clue',headline:'a headline answer',other_title:'a mention in another headline',affinity:'overlap with the headline',length:'word length',competition:'competing words',specificity:'clue detail',degree:'number of crossings',prominence:'frequency in the news',streak:'consecutive misses',intercept:'the starting estimate'};
function showRound(i){
 const r=training[i],next=training[i+1],alt=r.same_day_replan;
 Array.from($('rounds').children,(b,k)=>b.setAttribute('aria-pressed',String(k===i)));
 $('trained').textContent=displayDate({news_date:r.date},true);
 $('observed').textContent=r.after.observations+' attempts so far';
 const mixLabel=m=>m[0]+' headline '+(m[0]===1?'clue':'clues')+' and '+(8-m[0])+' article '+(m[0]===7?'detail':'details');
 $('picked').textContent=mixLabel(r.mix);
 $('distribution').replaceChildren();
 r.mix.forEach((n,k)=>{for(let j=0;j<n;j++){
   const tag=document.createElement('span');tag.textContent='HSEC'[k];if(!k)tag.className='headline';$('distribution').append(tag);
 }});
 $('predictions').replaceChildren();
 for(const [p,hits] of Object.entries(r.solved)){
  const row=$('predictions').insertRow();
  row.insertCell().textContent={sports_fan:'Sports',entertainment_fan:'Entertainment',current_affairs_fan:'Current affairs'}[p];
  row.insertCell().textContent=r.forecasts[p].mean.toFixed(2);
  const score=document.createElement('span');score.textContent=hits;score.className=hits>=5&&hits<=6?'hit':'wrong';
  row.insertCell().append(score);
  row.insertCell().textContent=r.forecasts_after[p].mean.toFixed(2);
 }
 const [feature,change]=Object.entries(r.changes)[0];
 const before=training[i-1]?.after.editorial_risk||{};
 const risks=Object.entries(r.after.editorial_risk).map(([style,v])=>({style,old:before[style]?.risk??0.2,now:v.risk}));
 const lead=risks.sort((a,b)=>Math.abs(b.now-b.old)-Math.abs(a.now-a.old))[0];
 const percent=x=>Math.round(100*x)+'%';
 $('delta').textContent='The largest shift was in the weight for '+(signals[feature]||feature)+' ('+(change>0?'+':'')+change.toFixed(2)+').'+(lead?' Estimated risk for the '+lead.style+' style moved from '+percent(lead.old)+' to '+percent(lead.now)+'.':'');
 $('replan').textContent=alt.changed_clues?'With the same news, the updated creator would change '+alt.changed_clues+' of eight clues and choose '+mixLabel(alt.mix)+'.':'The updated creator would keep all eight clues on this date.';
 $('following').textContent=next?'The next day it chose '+mixLabel(next.mix)+'.':'Training ended here. The creator chose all three final puzzles before the first reader played.';
}
training.forEach((r,i)=>{const b=document.createElement('button');b.textContent='Round '+r.round;b.onclick=()=>showRound(i);$('rounds').append(b)});
$('learn').onclick=()=>{showRound(0);$('training').showModal()};
$('done').onclick=()=>$('training').close();
let step=0;
function replayTurn(){
 const n=Number($('day').value),person=$('persona').value,edition=editions[n];
 const attempts=traces[n].attempts[person],current=attempts[step];
 const entry=attempt=>edition.words.find(w=>w.id===attempt.word);
 const known={},slot=cells(entry(current));
 for(const a of attempts.slice(0,step))if(a.outcome==='hit')cells(entry(a)).forEach((i,k)=>known[i]=a.guess[k]);
 $('mini').replaceChildren();
 Array.from(edition.grid.join('')).forEach((letter,i)=>{
  const box=document.createElement('div');
  if(letter!=='#')box.className=slot.includes(i)?'focus':known[i]?'known':'empty';
  box.textContent=known[i]||'';$('mini').append(box);
 });
 $('turn').textContent='Attempt '+(step+1)+' / '+attempts.length+'   ·   '+current.word;
 $('question').textContent=entry(current).clue;
 $('outcome').textContent={hit:'Solved',wrong:'Miss',blank:'Passed'}[current.outcome];
 $('before').textContent=current.unassisted||'No guess';
 $('pattern').textContent=current.mask.replaceAll('.','·');
 $('guess').textContent=current.guess||'No guess';
 const rescued=current.outcome==='hit'&&current.unassisted!==current.guess;
 const helpers=attempts.slice(0,step).filter(a=>a.outcome==='hit'&&cells(entry(a)).some(i=>slot.includes(i))).map(a=>a.word);
 const change=current.unassisted!==current.guess;
 $('why').textContent=rescued?'Letters from '+helpers.join(' and ')+' unlocked this answer.':change?'The confirmed letters changed the guess, but the reader still missed.':current.outcome==='hit'?'The reader already had enough evidence without crossing letters.':current.outcome==='blank'?'No candidate cleared both the evidence and the tie checks.':'The highest-ranked candidate was incorrect.';
 $('prev').disabled=step===0;$('next').disabled=step===attempts.length-1;
 $('track').replaceChildren();
 attempts.forEach((a,i)=>{
   const b=document.createElement('button');b.textContent=a.word;b.className=a.outcome;
   b.setAttribute('aria-current',String(step===i));b.onclick=()=>{step=i;replayTurn()};$('track').append(b);
 });
 const result=comparisons[n];
 $('impact').textContent='Full game   '+result.learned[person]+'/8 with crossings    ·    '+result.no_letters[person]+'/8 without crossings';
}
editions.forEach((e,i)=>$('day').add(new Option(displayDate(e,true),String(i))));
$('review').onclick=()=>{$('day').value=String(editions.indexOf(puzzle));step=0;replayTurn();$('replay').showModal()};
$('persona').onchange=$('day').onchange=()=>{step=0;replayTurn()};
$('next').onclick=()=>{step++;replayTurn()};
$('prev').onclick=()=>{step--;replayTurn()};
$('close').onclick=()=>$('replay').close();
const recoveries=traces.flatMap((t,i)=>Object.entries(t.attempts).flatMap(([p,list])=>list.map((a,k)=>({i,p,k,a})).filter(x=>x.a.outcome==='hit'&&x.a.unassisted!==x.a.guess)));
$('rescue').disabled=!recoveries.length;
$('rescue').onclick=()=>{
 const n=recoveries.findIndex(x=>x.i===Number($('day').value)&&x.p===$('persona').value&&x.k===step);
 const hit=recoveries[(n+1)%recoveries.length];$('day').value=String(hit.i);$('persona').value=hit.p;step=hit.k;replayTurn();
};

function load(n){
 puzzle=editions[n];values=states[n];inputs=[];buttons={};active=null;pos=-1;
 words=['across','down'].flatMap(dir=>puzzle.words.filter(w=>w.direction===dir));
 Array.from(document.querySelectorAll('nav button')).forEach((b,k)=>b.setAttribute('aria-pressed',String(k===n)));
 $('edition').textContent='Edition 0'+(n+1)+'  /  '+displayDate(puzzle,true);
 $('board').replaceChildren();$('clues').replaceChildren();$('sources').replaceChildren();
 document.querySelector('details').open=false;
 for(const dir of ['across','down']){
  const h=document.createElement('h2');h.textContent=dir==='across'?'Across':'Down';$('clues').append(h);
  for(const w of words.filter(w=>w.direction===dir)){
   const b=document.createElement('button');b.className='clue';
   const num=document.createElement('b');num.textContent=w.id.slice(0,-1);
   const line=document.createElement('span');line.textContent=w.clue+' ';
   const size=document.createElement('small');size.textContent='('+w.answer.length+')';line.append(size);
   b.append(num,line);buttons[w.id]=b;$('clues').append(b);
   b.onclick=()=>choose(w,cells(w).find(i=>!values[i])??point(w,0));
   const li=document.createElement('li'),a=document.createElement('a');a.href=w.source.url;a.rel='noopener noreferrer';a.target='_blank';a.textContent=w.source.title;
   li.append(w.id+' · '+w.answer+' — ',a);$('sources').append(li);
  }
 }
 Array.from(puzzle.grid.join('')).forEach((letter,i)=>{
  const cell=document.createElement('div');$('board').append(cell);
  if(letter==='#')return;
  cell.className='cell';
  const start=words.find(w=>point(w,0)===i);
  if(start){const label=document.createElement('small');label.textContent=start.id.slice(0,-1);cell.append(label)}
  const input=document.createElement('input');inputs[i]=input;cell.append(input);
  input.autocomplete='off';input.spellcheck=false;input.value=values[i];
  input.setAttribute('aria-label','Row '+(Math.floor(i/9)+1)+', column '+(i%9+1));
  input.onpointerdown=()=>selectCell(i,pos===i&&document.activeElement===input);
  input.onfocus=()=>{if(pos!==i)selectCell(i,false);input.select()};
  input.onkeydown=key;
  input.oninput=()=>{const v=input.value.toUpperCase().replace(/[^A-Z]/g,'').slice(-1);if(v)enter(v);else{put(i,'');update()}};
 });
 $('scores').textContent=puzzle.plays.map(p=>p.persona.replaceAll('_',' ')+' '+p.words_solved+'/8').join('   ·   ');
 choose(words[0],point(words[0],0),false);update();
}
$('check').onclick=()=>{
 let wrong=0;
 inputs.forEach((el,i)=>{const bad=!!values[i]&&values[i]!==puzzle.grid.join('')[i];el.parentNode.classList.toggle('bad',bad);if(bad)wrong++});
 $('status').textContent=words.filter(correct).length+' of 8 correct. '+(wrong?wrong+' incorrect letters marked in red.':'No incorrect letters so far.');
};
$('reveal').onclick=()=>{cells(active).forEach((j,k)=>put(j,active.answer[k]));update();advance()};
$('clear').onclick=()=>{if(!values.some(Boolean)||confirm('Clear this edition?')){inputs.forEach((el,i)=>put(i,''));choose(words[0],point(words[0],0),false);update()}};
editions.forEach((p,i)=>{const b=document.createElement('button');b.textContent=displayDate(p,false);b.onclick=()=>load(i);document.querySelector('nav').append(b)});
load(0);
</script></body></html>"""


def build(out, target):
    def encode(data):
        return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")

    puzzles = [json.loads((out / f"final-{i}.json").read_bytes()) for i in range(1, 4)]
    traces = [
        json.loads((out / "traces" / f"final-{i}.json").read_bytes())
        for i in range(1, 4)
    ]
    comparisons = json.loads((out / "comparison.json").read_bytes())
    training = json.loads((out / "improvement_log.json").read_bytes())
    page = (
        PAGE.replace("__DATA__", encode(puzzles))
        .replace("__TRACES__", encode(traces))
        .replace("__COMPARISON__", encode(comparisons))
        .replace("__TRAINING__", encode(training))
    )
    target.write_bytes(page.encode())


if __name__ == "__main__":
    build(Path("output"), Path("Play.html"))
