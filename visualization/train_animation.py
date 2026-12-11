"""Smooth animated railway corridor.

A self-contained HTML/SVG component: it needs no internet connection. Python
supplies the exact movements of the timetable; the browser only draws them.
"""
import json

from railway.stations import STATIONS
from railway.timetable import Timetable
from simulation.train_movement import build_tracks, event_log

from . import theme

HEIGHT = 1010


def animation_html(timetable: Timetable, label: str, autoplay: bool = True) -> str:
    tracks = build_tracks(timetable)
    data = {
        "stations": [{"name": s.name, "state": s.state, "km": s.km} for s in STATIONS],
        "tracks": tracks, "events": event_log(tracks), "label": label, "autoplay": autoplay,
        "start": min(t["departure"] for t in tracks) - 3, "end": max(t["arrival"] for t in tracks) + 2,
        "colour": {"moving": theme.MOVING, "stopped": theme.MOVING, "waiting": theme.WAIT,
                   "completed": theme.DONE, "good": theme.GOOD, "bad": theme.BAD},
        "legend": theme.LEGEND,
    }
    # "<" is escaped so that a train name typed by the user can never become HTML.
    return _PAGE.replace("__DATA__", json.dumps(data).replace("<", "\\u003c"))


_PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><style>
*{box-sizing:border-box;scrollbar-color:#35517f #12213a} html{color-scheme:dark} body{margin:0;background:#0a1526;color:#eaf1fb;font:15px/1.4 "Source Sans Pro","Segoe UI",system-ui,sans-serif}
.panel{background:#12213a;border:1px solid #24395c;border-radius:14px}
.bar{display:flex;flex-wrap:wrap;align-items:center;gap:12px;padding:10px 14px;margin-bottom:10px}
#clock{font-size:30px;font-weight:800;font-variant-numeric:tabular-nums;min-width:86px}
button,select{background:#1b3154;color:#eaf1fb;border:1px solid #35517f;border-radius:9px;padding:7px 14px;font:inherit;cursor:pointer}
button.main{background:#2370cd;border-color:#338ced;font-weight:700;min-width:96px}
button:focus-visible,select:focus-visible,input:focus-visible{outline:2px solid #fff;outline-offset:2px}
#slider{flex:1;min-width:180px;accent-color:#338ced}
.count{color:#9db0cc}.count b{color:#eaf1fb;font-size:17px}
#label{font-weight:700}
.legend{display:flex;flex-wrap:wrap;gap:6px 18px;padding:8px 14px;color:#c9d8ee;font-size:14px}
.dot{display:inline-block;width:11px;height:11px;border-radius:50%;margin-right:6px}
#scene{display:block;width:100%;height:auto;border-radius:14px;border:1px solid #24395c}
.below{display:grid;grid-template-columns:minmax(0,2.3fr) minmax(240px,1fr);gap:10px;margin-top:10px}
#cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(205px,1fr));gap:8px;align-content:start;max-height:412px;overflow:auto}
.card{padding:9px 11px;border-left:5px solid #7c8ba3}
.card .top{display:flex;justify-content:space-between;font-weight:700}
.card .route,.card .times{color:#9db0cc;font-size:13.5px}
.card .where{font-size:14px;min-height:20px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.track{height:6px;background:#24395c;border-radius:4px;margin:6px 0}.track i{display:block;height:100%;border-radius:4px;background:#338ced}
#log{padding:10px 14px;max-height:412px;overflow:auto}#log h3{margin:0 0 6px;font-size:16px}
#log div{padding:5px 0;border-bottom:1px solid #1d3050;font-size:14px}#log b{font-variant-numeric:tabular-nums;color:#9db0cc;margin-right:6px}
@media(max-width:760px){.below{grid-template-columns:1fr}}
</style></head><body>
<div class="panel bar">
  <div id="clock" aria-label="Simulation time"></div>
  <button id="play" class="main"></button><button id="again">⟲ Restart</button>
  <label>Speed <select id="speed"><option value="2">Slow</option><option value="5" selected>Normal</option><option value="12">Fast</option></select></label>
  <input id="slider" type="range" step="0.1" aria-label="Simulation time slider">
  <div class="count"><b id="nMove">0</b> moving</div><div class="count"><b id="nWait">0</b> waiting</div><div class="count"><b id="nDone">0</b> finished</div>
</div>
<svg id="scene" viewBox="0 0 1200 420" role="img" aria-label="Animated railway corridor from Karwar to Madgaon"></svg>
<div class="legend" id="legend"></div>
<div class="below"><div id="cards"></div><div id="log" class="panel"><h3>What is happening</h3><section id="lines"></section></div></div>
<script>
const D=__DATA__, NS="http://www.w3.org/2000/svg", $=id=>document.getElementById(id);
const svg=$("scene"), total=D.stations[D.stations.length-1].km;
const X=km=>95+km/total*1010, Y=x=>196+13*Math.sin(x/165);
const el=(tag,attrs,parent,text)=>{const n=document.createElementNS(NS,tag);for(const k in attrs)n.setAttribute(k,attrs[k]);if(text!=null)n.textContent=text;(parent||svg).appendChild(n);return n};
const clock=t=>{t=Math.floor(t+1e-6);return String(Math.floor(t/60)%24).padStart(2,"0")+":"+String(t%60).padStart(2,"0")};
const curve=(a,b,dy=0)=>{let p="";for(let i=0;i<=40;i++){const x=a+(b-a)*i/40;p+=(i?"L":"M")+x.toFixed(1)+" "+(Y(x)+dy).toFixed(1)}return p};

// ---- Scenery: west (sea) is at the top because north is to the right ----
const defs=el("defs",{});
const g1=el("linearGradient",{id:"land",x1:0,y1:0,x2:0,y2:1},defs);[["0","#0d2c4d"],["0.17","#0e3557"],["0.21","#123a41"],["1","#0e2430"]].forEach(([o,c])=>el("stop",{offset:o,"stop-color":c},g1));
el("rect",{width:1200,height:420,fill:"url(#land)"});
for(let r=0;r<3;r++){let p="M0 "+(16+r*17);for(let x=0;x<1200;x+=40)p+=` q10 -6 20 0 t20 0`;el("path",{d:p,fill:"none",stroke:"#3f79ad","stroke-opacity":.35-r*.07,"stroke-width":1.5})}
let hill="M0 420 L0 385";[[90,352],[190,384],[300,345],[420,388],[540,350],[660,386],[790,342],[900,384],[1030,348],[1130,382],[1200,360]].forEach(([x,y],i,a)=>{const px=i?a[i-1][0]:0,py=i?a[i-1][1]:385;hill+=` C${px+45} ${py} ${x-45} ${y} ${x} ${y}`});
el("path",{d:hill+" L1200 420 Z",fill:"#16433c","fill-opacity":.75});
el("text",{x:14,y:70,fill:"#8fc0ea","font-size":14,"font-style":"italic"},svg,"Arabian Sea (west)");
el("text",{x:14,y:411,fill:"#9ccfb9","font-size":14,"font-style":"italic"},svg,"Western Ghats (east)");
const border=(X(D.stations[1].km)+X(D.stations[2].km))/2;
el("line",{x1:border,y1:58,x2:border,y2:385,stroke:"#c9d8ee","stroke-opacity":.45,"stroke-dasharray":"5 6"});
el("text",{x:border-10,y:74,fill:"#c9d8ee","font-size":14,"text-anchor":"end","font-weight":700},svg,"KARNATAKA");
el("text",{x:border+10,y:74,fill:"#c9d8ee","font-size":14,"font-weight":700},svg,"GOA");
el("text",{x:1186,y:411,fill:"#c9d8ee","font-size":14,"text-anchor":"end"},svg,"North →");

// ---- Track ----
const x0=X(0),x1=X(total);
for(let x=x0-34;x<=x1+34;x+=11)el("line",{x1:x,y1:Y(x)-8,x2:x,y2:Y(x)+8,stroke:"#5d6f88","stroke-width":3.2,"stroke-opacity":.75});
const sections=[];
for(let i=0;i<D.stations.length-1;i++){const a=X(D.stations[i].km),b=X(D.stations[i+1].km);
  const glow=el("path",{d:curve(a,b),fill:"none",stroke:"#338ced","stroke-width":17,"stroke-opacity":0,"stroke-linecap":"round"});
  el("path",{d:curve(a,b,-4),fill:"none",stroke:"#c5d0e0","stroke-width":2});el("path",{d:curve(a,b,4),fill:"none",stroke:"#c5d0e0","stroke-width":2});
  sections.push(glow)}
D.stations.forEach((s,i)=>{const x=X(s.km),y=Y(x),g=el("g",{});
  el("line",{x1:x,y1:y+8,x2:x,y2:y+26,stroke:"#8fa3c0","stroke-width":2},g);
  el("rect",{x:x-31,y:y-31,width:62,height:13,rx:3,fill:"#b9c7da"},g);
  el("path",{d:`M${x-21} ${y-31} v-18 h42 v18 z`,fill:"#e6edf7"},g);el("path",{d:`M${x-27} ${y-48} L${x} ${y-64} L${x+27} ${y-48} z`,fill:"#d0663f"},g);
  el("rect",{x:x-6,y:y-42,width:12,height:11,fill:"#33507a"},g);
  el("circle",{cx:x,cy:y,r:8,fill:"#fff",stroke:"#12213a","stroke-width":3},g);
  el("text",{x,y:y-72,fill:"#fff","font-size":18,"font-weight":800,"text-anchor":"middle"},g,s.name);});

// ---- Trains ----
const layer=el("g",{});
const trains=D.tracks.map(t=>{const g=el("g",{visibility:"hidden"},layer),east=t.to>t.from;
  const body=el("path",{d:east?"M-29 -11 H15 Q29 -9 29 11 H-29 Z":"M29 -11 H-15 Q-29 -9 -29 11 H29 Z",stroke:"#fff","stroke-width":1.6},g);
  const label=el("text",{x:east?-4:4,y:6,"font-size":16,"font-weight":800,"text-anchor":"middle"},g,t.number);
  const lamp=el("circle",{cx:east?-27:27,cy:-13,r:6.5,stroke:"#0a1526","stroke-width":2},g);
  const card=document.createElement("div");card.className="panel card";
  card.innerHTML='<div class="top"><span></span><span class="st"></span></div><div class="route"></div><div class="where"></div><div class="track"><i></i></div><div class="times"></div>';
  card.querySelector(".top span").textContent=(east?"▶ ":"◀ ")+"Train "+t.number;
  card.querySelector(".route").textContent=t.kind+" · "+D.stations[t.from].name+" → "+D.stations[t.to].name;
  $("cards").appendChild(card);
  return{t,g,body,label,lamp,card,q:c=>card.querySelector(c)}});

function stateAt(t,time){const S=t.segments,A=D.stations;
  if(time<S[0].t0)return{state:"scheduled",km:A[t.from].km,at:t.from,late:0};
  if(time>=t.arrival)return{state:"completed",km:A[t.to].km,at:t.to,late:t.delay};
  const s=S.find(s=>time>=s.t0&&time<s.t1),a=A[s.a].km,b=A[s.b].km,u=(time-s.t0)/(s.t1-s.t0);
  return{state:s.state,km:a+(b-a)*u,at:s.a,next:s.b,by:s.by,until:s.t1,late:Math.max(0,s.late+(s.state=="waiting"?Math.floor(time-s.t0):0)),section:s.state=="moving"?Math.min(s.a,s.b):null}}

let now=D.start,playing=D.autoplay,last=null,shown=-1;
$("slider").min=D.start;$("slider").max=D.end;
D.legend.forEach(([n,c])=>{const s=document.createElement("span"),d=document.createElement("i");d.className="dot";d.style.background=c;s.append(d,n);$("legend").append(s)});
{const s=document.createElement("span");s.id="label";s.style.marginLeft="auto";s.textContent=D.label;$("legend").append(s)}

function draw(){
  const slots=D.stations.map(()=>0),busy=new Set();let m=0,w=0,d=0;
  trains.forEach(o=>{const t=o.t,s=stateAt(t,now),name=D.stations[s.at].name;
    const gone=s.state=="scheduled"||(s.state=="completed"&&now>t.arrival+8);
    if(s.state=="moving")m++;if(s.state=="stopped")m++;if(s.state=="waiting")w++;if(s.state=="completed")d++;
    o.g.setAttribute("visibility",gone?"hidden":"visible");
    const colour=D.colour[s.state]||"#7c8ba3",late=s.late>0;
    if(!gone){let x=X(s.km),y=Y(x),rot=0;
      if(s.state=="moving"){busy.add(s.section);rot=Math.atan(13/165*Math.cos(x/165))*57.3}
      else{y+=40+29*slots[s.at]++;}
      o.g.setAttribute("transform",`translate(${x.toFixed(2)} ${y.toFixed(2)}) rotate(${rot.toFixed(1)})`);
      o.body.setAttribute("fill",colour);o.label.setAttribute("fill",s.state=="waiting"?"#1b1400":"#fff");
      o.lamp.setAttribute("fill",late?D.colour.bad:D.colour.good)}
    o.card.style.borderLeftColor=colour;o.card.style.opacity=s.state=="scheduled"?.6:1;
    const st=o.q(".st");st.style.color=s.state=="scheduled"?"#9db0cc":late?D.colour.bad:D.colour.good;
    st.textContent=s.state=="scheduled"?"Not started":late?Math.round(s.late)+" min late":"On time";
    const A=D.stations;
    o.q(".where").textContent={scheduled:"Leaves "+name+" at "+clock(t.departure),moving:s.state=="moving"?name+" → "+A[s.next].name:"",
      stopped:"Stopped at "+name,waiting:"⏸ Waits at "+name+" for "+s.by,completed:"✔ Arrived at "+A[t.to].name}[s.state];
    o.q(".track i").style.width=Math.abs(s.km-A[t.from].km)/Math.abs(A[t.to].km-A[t.from].km)*100+"%";
    o.q(".track i").style.background=colour;
    o.q(".times").textContent="Due "+clock(t.planned)+" · Expected "+clock(t.arrival)});
  sections.forEach((g,i)=>g.setAttribute("stroke-opacity",busy.has(i)?.55:0));
  $("clock").textContent=clock(now);$("slider").value=now;$("nMove").textContent=m;$("nWait").textContent=w;$("nDone").textContent=d;
  $("play").textContent=playing?"⏸ Pause":"▶ Play";
  let k=0;while(k<D.events.length&&D.events[k].t<=now)k++;
  if(k!=shown){shown=k;const box=$("lines");box.textContent="";
    D.events.slice(Math.max(0,k-40),k).reverse().forEach(e=>{const n=document.createElement("div"),b=document.createElement("b");b.textContent=e.clock;
      n.append(b,({start:"▶ ",arrive:"● ",wait:"⏸ ",go:"➜ ",done:"✔ "})[e.type]+"Train "+e.train+" "+e.text);if(e.type=="wait")n.style.color="#f2b705";box.append(n)});
    if(!k)box.textContent="The first train is about to leave."}}
function tick(ts){if(last!=null&&playing){now+=Math.min(.1,(ts-last)/1000)*Number($("speed").value);if(now>=D.end){now=D.end;playing=false}draw()}last=ts;requestAnimationFrame(tick)}
$("play").onclick=()=>{if(!playing&&now>=D.end)now=D.start;playing=!playing;draw()};
$("again").onclick=()=>{now=D.start;playing=true;draw()};
$("slider").oninput=e=>{playing=false;now=Number(e.target.value);draw()};
draw();requestAnimationFrame(tick);
</script></body></html>"""
