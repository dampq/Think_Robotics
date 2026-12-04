"use strict";
const data = JSON.parse(document.querySelector("#graph-data").textContent);
const svg = document.querySelector("#network");
const picker = document.querySelector("#node-picker");
const filter = document.querySelector("#entity-filter");
const detail = document.querySelector("#node-detail");
const palette = {"Account":"#194fc5","Raw record":"#5675b0","External record":"#93601d",
  "Contact":"#8b52a3","Location":"#147e6d","Order":"#207451","Product":"#32758e",
  "Category":"#735198","Session":"#ba672e","Signal":"#b04059","Device":"#60718e"};
const ns = "http://www.w3.org/2000/svg";
const element = (name, attributes, parent, content) => {
  const result = document.createElementNS(ns, name);
  for (const [key, value] of Object.entries(attributes)) result.setAttribute(key, value);
  if (content) result.textContent = content;
  parent.append(result);
  return result;
};
const colors = [...new Set(data.nodes.map(node => node.kind))].sort();
for (const kind of colors) {
  filter.add(new Option(kind, kind));
  const span = document.createElement("span");
  const dot = document.createElement("i");
  dot.style.background = palette[kind];
  span.append(dot, kind);
  document.querySelector("#legend").append(span);
}
const byId = new Map(data.nodes.map(node => [node.id,node]));
let viewport = [0,0,1000,580];
let selected = data.nodes.find(node => node.kind === "Account")?.id;
const setView = () => svg.setAttribute("viewBox", viewport.join(" "));
const short = (label, length=20) => label.length > length ? label.slice(0,length-1)+"…" : label;
function inspect(id) {
  const node = byId.get(id);
  selected = id;
  picker.value = id;
  detail.replaceChildren();
  if (!node) return;
  const name = document.createElement("h3");
  name.textContent = node.label;
  const type = document.createElement("p");
  type.textContent = node.kind + " · " + node.id;
  detail.append(name,type);
  if (node.evidence) {
    for (const [key,value] of Object.entries(node.evidence)) {
      if (!value) continue;
      const field = document.createElement("span");
      field.className = "muted";
      field.textContent = key + " " + value + " · ";
      detail.append(field);
    }
  }
  const list = document.createElement("ul");
  for (const edge of data.edges.filter(e => e.from === id || e.to === id)) {
    const row = document.createElement("li");
    const other = byId.get(edge.from === id ? edge.to : edge.from);
    row.textContent = (edge.from === id ? "→ " : "← ") + edge.kind + " · " + other.label +
      (edge.status ? " · " + edge.status + " · " + edge.confidence + "/100" : "");
    list.append(row);
  }
  detail.append(list);
}
function render() {
  svg.replaceChildren();
  picker.replaceChildren();
  const visible = data.nodes.filter(node => !filter.value || node.kind === filter.value || node.kind === "Account");
  const groups = new Map();
  const positions = new Map();
  for (const node of visible) {
    picker.add(new Option(node.label + " · " + node.id,node.id));
    const group = groups.get(node.depth) || [];
    group.push(node);
    groups.set(node.depth,group);
  }
  const levels = [...groups.keys()].sort((a,b)=>a-b);
  const height = Math.max(580, ...[...groups.values()].map(group=>group.length*44+38));
  levels.forEach((depth,index) => {
    const group = groups.get(depth);
    group.forEach((node,row) => positions.set(node.id,[
      levels.length === 1 ? 500 : 95 + index*760/(levels.length-1),
      (row+1)*height/(group.length+1)
    ]));
  });
  viewport = [0,0,1000,height];
  setView();
  for (const edge of data.edges) {
    if (!positions.has(edge.from) || !positions.has(edge.to)) continue;
    const [x1,y1]=positions.get(edge.from);
    const [x2,y2]=positions.get(edge.to);
    const conflict = edge.kind === "CONTRADICTED_BY";
    const uncertain = edge.kind === "POSSIBLE_MATCH";
    const path = element("line",{x1,y1,x2,y2,stroke:conflict?"#be3b5d":uncertain?"#a77523":"#a5b4cd",
      "stroke-dasharray":conflict||uncertain?"5 4":"0","stroke-width":1.4},svg);
    element("title",{},path,edge.kind);
  }
  for (const node of visible) {
    const [x,y]=positions.get(node.id);
    const group=element("g",{class:"entity",tabindex:0,role:"button","aria-label":node.kind+" "+node.label},svg);
    element("circle",{cx:x,cy:y,r:node.kind==="Account"?11:7,fill:palette[node.kind],stroke:"#fff","stroke-width":2},group);
    element("text",{x:x+12,y:y+4,"font-size":12,"font-weight":600},group,short(node.label));
    element("title",{},group,node.kind+" · "+node.label);
    group.addEventListener("click",()=>inspect(node.id));
    group.addEventListener("keydown",event=> {
      if (event.key === "Enter" || event.key === " ") {
        event.preventDefault();
        inspect(node.id);
      }
    });
  }
  inspect(positions.has(selected)?selected:visible[0]?.id);
}
function zoom(factor) {
  if (viewport[2]*factor < 220 || viewport[2]*factor > 3000) return;
  viewport = [viewport[0]+viewport[2]*(1-factor)/2,viewport[1]+viewport[3]*(1-factor)/2,
    viewport[2]*factor,viewport[3]*factor];
  setView();
}
let origin;
svg.addEventListener("pointerdown",event=>{
  if (event.target.closest(".entity")) return;
  origin=[event.clientX,event.clientY,viewport[0],viewport[1]];
  svg.setPointerCapture(event.pointerId);
});
svg.addEventListener("pointermove",event=>{
  if (!origin) return;
  const scale=Math.max(viewport[2]/svg.clientWidth,viewport[3]/svg.clientHeight);
  viewport[0]=origin[2]-(event.clientX-origin[0])*scale;
  viewport[1]=origin[3]-(event.clientY-origin[1])*scale;
  setView();
});
for (const event of ["pointerup","pointercancel"]) svg.addEventListener(event,()=>origin=undefined);
document.querySelector("#zoom-in").onclick=()=>zoom(.8);
document.querySelector("#zoom-out").onclick=()=>zoom(1.25);
document.querySelector("#reset-graph").onclick=render;
picker.onchange=()=>inspect(picker.value);
filter.onchange=render;
render();
