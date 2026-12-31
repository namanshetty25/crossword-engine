"""Export a stand-alone playable page, without network calls or a server."""

from pathlib import Path
import json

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
</style></head><body><main>
<header><h1>The Daily <i>Crossing</i></h1><nav aria-label="Choose edition"></nav></header>
<div class="meta"><span id="edition"></span><span id="progress"></span></div>
<section><div><div id="board" aria-label="Crossword"></div><div id="active"></div>
<div class="actions"><button id="check">Check</button><button id="reveal">Reveal word</button><button id="clear">Clear grid</button></div>
<div role="status" id="status"></div></div><div id="clues"></div></section>
<details><summary>Answers, news sources and player scores</summary><p id="scores"></p><ol id="sources"></ol></details>
<footer><span>Reporting by The Indian Express</span><span>Crossword engine by Naman V Shetty</span></footer>
</main><script>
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
function load(n){
 puzzle=editions[n];values=states[n];inputs=[];buttons={};active=null;pos=-1;
 words=['across','down'].flatMap(dir=>puzzle.words.filter(w=>w.direction===dir));
 Array.from(document.querySelectorAll('nav button')).forEach((b,k)=>b.setAttribute('aria-pressed',String(k===n)));
 $('edition').textContent='Edition 0'+(n+1)+'  /  '+puzzle.news_date.slice(-2)+' December 2026';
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
editions.forEach((p,i)=>{const b=document.createElement('button');b.textContent=p.news_date.slice(-2)+' Dec';b.onclick=()=>load(i);document.querySelector('nav').append(b)});
load(0);
</script></body></html>"""

if __name__ == "__main__":
    puzzles = [
        json.loads(Path(f"output/final-{i}.json").read_bytes()) for i in range(1, 4)
    ]
    data = json.dumps(puzzles, ensure_ascii=False).replace("<", "\\u003c")
    Path("Play.html").write_bytes(PAGE.replace("__DATA__", data).encode())
