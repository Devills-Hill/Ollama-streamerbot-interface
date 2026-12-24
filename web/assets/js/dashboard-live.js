/* Live host/GPU telemetry rendering, isolated from the main dashboard controller. */
window.LocalCastDashboardLive = (() => {
 const dashboardGpuUtilHistory = new Map();
 const dashboardSystemHistory = {cpu: [], memory: []};
 const animatedCharts = new Map();
 let chartAnimationFrame = null;
 function animateTelemetryCharts(){
  const now=Date.now();
  for(const [key,chart] of animatedCharts){
   if(!chart.polyline.isConnected){animatedCharts.delete(key);continue;}
   const visiblePoints=chart.points.filter(point=>point.time>=now-30000&&point.time<=now);
   const latest=visiblePoints[visiblePoints.length-1];
   // Extend the last measured value to the live edge. This is a visual hold,
   // not a new sample or an interpolated measurement.
   if(latest&&latest.time<now)visiblePoints.push({time:now,value:latest.value});
   const coords=visiblePoints
    .map(point=>(((point.time-(now-30000))/30000)*300).toFixed(1)+","+(66-(point.value/100)*56).toFixed(1));
   chart.polyline.setAttribute("points",coords.join(" "));
  }
  chartAnimationFrame=animatedCharts.size?requestAnimationFrame(animateTelemetryCharts):null;
 }
 function registerAnimatedChart(key,polyline,points){
  animatedCharts.set(key,{polyline,points});
  if(chartAnimationFrame===null)chartAnimationFrame=requestAnimationFrame(animateTelemetryCharts);
 }
 function chartAccessibleSummary(label,points,suffix="%"){
  if(!points.length)return label+" over the last 30 seconds. No live samples are available.";
  const values=points.map(point=>point.value),latest=values[values.length-1],minimum=Math.min(...values),maximum=Math.max(...values);
  return label+" over the last 30 seconds. Latest "+latest.toFixed(0)+suffix+"; range "+minimum.toFixed(0)+" to "+maximum.toFixed(0)+suffix+" across "+points.length+" "+(points.length===1?"sample":"samples")+".";
 }
 function renderGpuTelemetry(telemetry, selectedUuids, getElement, announceStatus) {
  const $ = getElement;
  const gpuRoot=$("dashboard-gpu-list");
  if(!gpuRoot)return;
  const metricKeys=["utilization_gpu_pct","memory_used_mb","memory_total_mb","temperature_c","power_draw_w"];
  const validMetric=value=>value===null||Number.isFinite(value);
  const bounded=(value,min,max)=>value===undefined||value===null||(Number.isFinite(value)&&value>=min&&(max===null||value<=max));
  const system=telemetry&&telemetry.system&&typeof telemetry.system==="object"&&!Array.isArray(telemetry.system)?telemetry.system:{};
  const metricStates=system.metrics&&typeof system.metrics==="object"&&!Array.isArray(system.metrics)?system.metrics:{};
  const validMetricState=state=>state&&typeof state==="object"&&!Array.isArray(state)&&["live","stale","unavailable","warming_up"].includes(state.status)&&
   (state.age_seconds===undefined||state.age_seconds===null||bounded(state.age_seconds,0,null));
  const validSystem=Object.keys(metricStates).length===2&&["cpu","memory"].every(key=>validMetricState(metricStates[key]))&&
   ["cpu","memory"].every(key=>{
    const value=system[key==="cpu"?"cpu_utilization_pct":"memory_utilization_pct"];
    const status=metricStates[key].status;
    return ["live","stale"].includes(status)?Number.isFinite(value)&&value>=0&&value<=100:value===null;
   })&&
   (["live","stale"].includes(metricStates.memory.status)?
    Number.isFinite(system.memory_used_mb)&&Number.isFinite(system.memory_total_mb)&&system.memory_used_mb>=0&&system.memory_total_mb>0&&system.memory_used_mb<=system.memory_total_mb:
    system.memory_used_mb===null&&system.memory_total_mb===null);
  const validGpu=gpu=>gpu&&typeof gpu==="object"&&!Array.isArray(gpu)&&typeof gpu.uuid==="string"&&gpu.uuid&&
   metricKeys.every(key=>validMetric(gpu[key]))&&bounded(gpu.utilization_gpu_pct,0,100)&&
   bounded(gpu.memory_used_mb,0,null)&&bounded(gpu.memory_total_mb,0,null)&&
   !(Number.isFinite(gpu.memory_used_mb)&&Number.isFinite(gpu.memory_total_mb)&&gpu.memory_used_mb>gpu.memory_total_mb)&&
   bounded(gpu.temperature_c,0,150)&&bounded(gpu.power_draw_w,0,null)&&
   (gpu.name===undefined||gpu.name===null||typeof gpu.name==="string")&&
   (gpu.telemetry_status===undefined||["live","stale","unavailable","missing"].includes(gpu.telemetry_status));
  const capturedAt=telemetry&&telemetry.captured_at;
  const captureTimestampMatch=typeof capturedAt==="string"?capturedAt.match(/^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2}):(\d{2})(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$/):null;
  const captureParts=captureTimestampMatch?captureTimestampMatch.slice(1,7).map(Number):[];
  const captureLeapYear=captureParts[0]%4===0&&(captureParts[0]%100!==0||captureParts[0]%400===0);
  const captureDaysInMonth=[31,captureLeapYear?29:28,31,30,31,30,31,31,30,31,30,31][captureParts[1]-1];
  const validCaptureTimestamp=!!captureTimestampMatch&&captureParts[1]>=1&&captureParts[1]<=12&&captureParts[2]>=1&&captureParts[2]<=captureDaysInMonth&&captureParts[3]<=23&&captureParts[4]<=59&&captureParts[5]<=59;
  const parsedSampleTime=validCaptureTimestamp?Date.parse(capturedAt):NaN;
  if(!telemetry||typeof telemetry!=="object"||Array.isArray(telemetry)||!Array.isArray(telemetry.gpus)||
    !validSystem||!telemetry.gpus.every(validGpu)||new Set(telemetry.gpus.map(gpu=>gpu.uuid)).size!==telemetry.gpus.length||
    (telemetry.status!==undefined&&!["live","stale","unavailable","warming_up"].includes(telemetry.status))||
    (telemetry.age_seconds!==undefined&&telemetry.age_seconds!==null&&!bounded(telemetry.age_seconds,0,null))||
    (capturedAt!==undefined&&capturedAt!==null&&(!validCaptureTimestamp||!Number.isFinite(parsedSampleTime)||parsedSampleTime>Date.now()+60000))||
    !Array.isArray(selectedUuids)||selectedUuids.some(id=>typeof id!=="string")){
   announceStatus("dashboard-gpu-status","GPU telemetry unavailable: the server returned an invalid snapshot. The previous telemetry cards remain displayed.");
   return;
  }
  const currentGpuUuids=new Set(telemetry.gpus.map(gpu=>gpu.uuid));
  for(const uuid of dashboardGpuUtilHistory.keys())if(!currentGpuUuids.has(uuid))dashboardGpuUtilHistory.delete(uuid);
  const selectedGpuUuids=new Set(selectedUuids);
  const sampleTime=capturedAt===undefined||capturedAt===null?Date.now():parsedSampleTime;
  const fragment=document.createDocumentFragment();
  const systemCard=document.createElement("article");systemCard.className="live-dashboard-gpu live-dashboard-system-card";
  const systemTitle=document.createElement("strong");systemTitle.textContent="Host system";systemCard.appendChild(systemTitle);
  function addSystemGraph(key,label,value,suffix){
   const history=dashboardSystemHistory[key];
   const windowTime=Date.now();
   const metricCapturedAt=metricStates[key]?.captured_at;
   const parsedMetricTime=typeof metricCapturedAt==="string"?Date.parse(metricCapturedAt):NaN;
   const metricSampleTime=Number.isFinite(parsedMetricTime)&&parsedMetricTime<=windowTime+60000?parsedMetricTime:sampleTime;
   const latestSampleTime=history.length?history[history.length-1].time:-Infinity;
   const chronologicalSample=metricSampleTime>=latestSampleTime;
   // The monitor's per-metric timestamp identifies a real measurement. The
   // envelope timestamp changes independently and must not create duplicates.
   if(metricStates[key]?.status==="live"&&chronologicalSample&&Number.isFinite(value)&&!history.some(point=>point.time===metricSampleTime)){
    history.push({time:metricSampleTime,value:Math.max(0,Math.min(100,value))});
   }
   // Keep recent history through transient stale/unavailable states. Old points
   // naturally age out of the rolling window instead of the graph hard-resetting.
   const recent=history.filter(point=>point.time>=windowTime-30000&&point.time<=windowTime).slice(-31);
   dashboardSystemHistory[key]=recent;
   const wrap=document.createElement("div");wrap.className="live-dashboard-gpu-chart";
   const head=document.createElement("div");head.className="live-dashboard-gpu-chart-title";
   const name=document.createElement("span");name.textContent=label+" · last 30 seconds";
   const current=document.createElement("strong");current.textContent=Number.isFinite(value)?value.toFixed(0)+suffix:(metricStates[key]?.status==="warming_up"?"Sampling…":"N/A");
   head.append(name,current);wrap.appendChild(head);
   const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");svg.setAttribute("viewBox","0 0 300 76");svg.setAttribute("preserveAspectRatio","none");svg.setAttribute("role","img");svg.setAttribute("aria-label",chartAccessibleSummary(label,recent,suffix));
   [10,38,66].forEach(y=>{const grid=document.createElementNS(svg.namespaceURI,"line");grid.setAttribute("x1","0");grid.setAttribute("x2","300");grid.setAttribute("y1",String(y));grid.setAttribute("y2",String(y));grid.setAttribute("class","live-dashboard-gpu-chart-grid");svg.appendChild(grid)});
   const coords=recent.map(point=>(((point.time-(windowTime-30000))/30000)*300).toFixed(1)+","+(66-(point.value/100)*56).toFixed(1));
   const poly=document.createElementNS(svg.namespaceURI,"polyline");poly.setAttribute("points",coords.join(" "));poly.setAttribute("class","live-dashboard-gpu-chart-line");svg.appendChild(poly);registerAnimatedChart("host-"+key,poly,recent);
   wrap.appendChild(svg);const axis=document.createElement("div");axis.className="live-dashboard-gpu-chart-axis";axis.textContent="30s ago · 0%–100%";const now=document.createElement("span");now.textContent="Now";axis.appendChild(now);wrap.appendChild(axis);systemCard.appendChild(wrap);
  }
  const metricLabel=key=>{const state=metricStates[key]&&metricStates[key].status;if(state==="warming_up")return "Sampling";if(state==="stale")return "Stale"+(Number.isFinite(metricStates[key].age_seconds)?" · "+metricStates[key].age_seconds+"s old":"");if(state==="unavailable")return "Unavailable";return state==="live"?"Live":""};
  addSystemGraph("cpu","CPU utilisation",system.cpu_utilization_pct,"%");
  addSystemGraph("memory","DRAM usage",system.memory_utilization_pct,"%");
  const cpuState=document.createElement("p");cpuState.textContent="CPU sample: "+(metricLabel("cpu")||"Status unknown");systemCard.appendChild(cpuState);
  const memoryDetail=document.createElement("p");memoryDetail.textContent="DRAM: "+(Number.isFinite(system.memory_used_mb)?system.memory_used_mb.toFixed(0):"N/A")+" / "+(Number.isFinite(system.memory_total_mb)?system.memory_total_mb.toFixed(0):"N/A")+" MiB";systemCard.appendChild(memoryDetail);
  const memoryState=document.createElement("p");memoryState.textContent="DRAM sample: "+(metricLabel("memory")||"Status unknown");systemCard.appendChild(memoryState);
  fragment.appendChild(systemCard);
  (Array.isArray(telemetry.gpus)?telemetry.gpus:[]).forEach(gpu=>{
   const card=document.createElement("article");card.className="live-dashboard-gpu";
   const title=document.createElement("strong");title.textContent=gpu.name||gpu.uuid||"GPU";card.appendChild(title);
   const line=document.createElement("p");line.textContent="Utilisation: "+(gpu.utilization_gpu_pct===null?"N/A":gpu.utilization_gpu_pct.toFixed(0)+"%")+" · VRAM: "+(gpu.memory_used_mb===null?"N/A":gpu.memory_used_mb.toFixed(0))+" / "+(gpu.memory_total_mb===null?"N/A":gpu.memory_total_mb.toFixed(0))+" MiB";card.appendChild(line);
   const thermal=document.createElement("p");thermal.textContent="Temperature: "+(gpu.temperature_c===null?"N/A":gpu.temperature_c.toFixed(0)+" °C")+" · Power: "+(gpu.power_draw_w===null?"N/A":gpu.power_draw_w.toFixed(1)+" W");card.appendChild(thermal);
   const gpuSampleIsLive=telemetry.status==="live"&&gpu.telemetry_status==="live";
   const gpuUtilizationIsLive=gpuSampleIsLive&&Number.isFinite(gpu.utilization_gpu_pct);
   const history=gpuUtilizationIsLive?(dashboardGpuUtilHistory.get(gpu.uuid)||[]):[];
   const latestSampleTime=history.length?history[history.length-1].time:-Infinity;
   const chronologicalSample=sampleTime>=latestSampleTime;
   if(gpuUtilizationIsLive&&chronologicalSample&&!history.some(point=>point.time===sampleTime)){
    history.push({time:sampleTime,value:Math.max(0,Math.min(100,gpu.utilization_gpu_pct))});
   }
   const cutoff=sampleTime-30000;
   const recent=history.filter(point=>point.time>=cutoff&&point.time<=sampleTime).slice(-31);
   if(gpuUtilizationIsLive&&chronologicalSample)dashboardGpuUtilHistory.set(gpu.uuid,recent);
   else if(!gpuUtilizationIsLive&&chronologicalSample)dashboardGpuUtilHistory.delete(gpu.uuid);
   const graph=document.createElement("div");graph.className="live-dashboard-gpu-chart";
   const graphTitle=document.createElement("div");graphTitle.className="live-dashboard-gpu-chart-title";
   const graphLabel=document.createElement("span");graphLabel.textContent="GPU utilisation · last 30 seconds";
   const graphValue=document.createElement("strong");graphValue.textContent=Number.isFinite(gpu.utilization_gpu_pct)?gpu.utilization_gpu_pct.toFixed(0)+"%":"N/A";
   graphTitle.append(graphLabel,graphValue);graph.appendChild(graphTitle);
   const svg=document.createElementNS("http://www.w3.org/2000/svg","svg");
   svg.setAttribute("viewBox","0 0 300 76");svg.setAttribute("role","img");svg.setAttribute("aria-label",chartAccessibleSummary((gpu.name||gpu.uuid||"GPU")+" utilisation",recent,"%"));
   svg.setAttribute("preserveAspectRatio","none");
   [10,38,66].forEach(y=>{const grid=document.createElementNS(svg.namespaceURI,"line");grid.setAttribute("x1","0");grid.setAttribute("x2","300");grid.setAttribute("y1",String(y));grid.setAttribute("y2",String(y));grid.setAttribute("class","live-dashboard-gpu-chart-grid");svg.appendChild(grid)});
   const coords=recent.map(point=>{const x=recent.length<2?300:((point.time-(sampleTime-30000))/30000)*300;const y=66-(point.value/100)*56;return x.toFixed(1)+","+y.toFixed(1)});
   const polyline=document.createElementNS(svg.namespaceURI,"polyline");polyline.setAttribute("points",coords.join(" "));polyline.setAttribute("class","live-dashboard-gpu-chart-line");svg.appendChild(polyline);registerAnimatedChart("gpu-"+gpu.uuid,polyline,recent);
   graph.appendChild(svg);
   const axis=document.createElement("div");axis.className="live-dashboard-gpu-chart-axis";axis.textContent="30s ago · 0%–100%";const now=document.createElement("span");now.textContent="Now";axis.appendChild(now);graph.appendChild(axis);
   card.appendChild(graph);
   const state=document.createElement("p");state.textContent="Telemetry: "+(gpu.telemetry_status||telemetry.status||"unavailable");card.appendChild(state);
   const allocation=document.createElement("p");allocation.textContent=selectedGpuUuids.has(gpu.uuid)?"Selected for llama.cpp inference":"Monitor only · not assigned to inference";card.appendChild(allocation);
   fragment.appendChild(card);
  });
  if(!Array.isArray(telemetry.gpus)||!telemetry.gpus.length){const empty=document.createElement("p");empty.className="configuration-overview-muted";empty.textContent="No host GPUs found in inventory.";fragment.appendChild(empty)}
  gpuRoot.replaceChildren(fragment);
  announceStatus("dashboard-gpu-status","Telemetry "+(telemetry.status||"unavailable")+(telemetry.age_seconds===null||telemetry.age_seconds===undefined?"":" · "+telemetry.age_seconds+"s old"));
 }
 return Object.freeze({renderGpuTelemetry});
})();
