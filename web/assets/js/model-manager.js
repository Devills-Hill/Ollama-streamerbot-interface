/* Model discovery, GGUF downloads, active selection and per-model inference overrides. */
window.LocalCastModelManager = (() => {
 let api = null;
 let $ = id => document.getElementById(id);
 let announceStatus = null;
 let modelResults = [];
 let modelFiles = [];
 let selectedModelDetails = null;
 let lastCompletedDownload = "";
 let downloadInProgress = false;
 let downloadStartInFlight = false;
 let downloadCancelInFlight = false;
 let searchRequestId = 0;
 let inspectRequestId = 0;
 let modelFilesRequestId = 0;
 let modelFilesRefreshing = false;
 let modelSelectionSaving = false;
 let modelSelectionBaseline = null;
 let modelSelectionPriorDisabled = null;
 let modelFilesRefreshPending = false;
 let partialDownloadsRequestId = 0;
 let partialDownloadsBusy = false;
 let partialDownloadsCleanupInFlight = false;
 function configure(dependencies) {
  api = dependencies.api;
  $ = dependencies.getElement;
  announceStatus = dependencies.announceStatus;
 }
 function renderModelDownload(download){if(!download||typeof download!=="object"||!["idle","downloading","cancelling","completed","failed","cancelled","interrupted","recovery_error"].includes(download.status)||!Number.isFinite(download.downloaded)||download.downloaded<0||(download.total!==null&&download.total!==undefined&&(!Number.isFinite(download.total)||download.total<0))||["path","error","result"].some(key=>download[key]!==undefined&&typeof download[key]!=="string")||(["downloading","cancelling","cancelled"].includes(download.status)&&!download.path)||(download.status==="completed"&&(!download.result||!download.path))||(download.status==="failed"&&(!download.error||!download.path))||(download.status==="interrupted"&&(!download.error||!download.path))){announceStatus("model-download-status","Download status unavailable: the server returned an invalid status snapshot. The previous download state remains displayed.");return false}const total=download.total||0;const done=download.downloaded||0;downloadInProgress=download.status==="downloading"||download.status==="cancelling";const active=downloadInProgress;const progress=$("model-progress");if(total>0)progress.value=Math.min(100,done/total*100);else progress.removeAttribute("value");announceStatus("model-download-status",download.status==="downloading"?`Downloading ${download.path} · ${(done/1048576).toFixed(1)} MiB / ${total?(total/1048576).toFixed(1)+" MiB":"unknown"}`:download.status==="cancelling"?`Cancelling ${download.path}… Waiting for the partial file to close safely.`:download.status==="completed"?`Completed: ${download.result}\nThe GGUF is ready below. Select it under Downloaded models and click Set as active model.`:download.status==="failed"?download.error:download.status==="recovery_error"?download.error:download.status==="interrupted"?download.error+" A new download request for the same repository and file will resume the retained partial.":download.status==="cancelled"?"Download cancelled; a valid partial file is retained for resume.":download.status);$("model-cancel").disabled=download.status!=="downloading";$("model-cancel-help").textContent=download.status==="downloading"?"Cancel stops the active download safely; a valid partial file is retained for resume.":download.status==="cancelling"?"Cancellation is already in progress. Wait for the partial file to close safely.":"No active download to cancel. This control becomes available while a download is running.";$("hf-direct-download").disabled=active;$("hf-direct-download-help").textContent=active?"A model download is already active. Wait for it to finish or cancel it before starting another direct download.":"Enter a direct public GGUF URL to start a download. This does not change the currently loaded model.";$("model-download").disabled=active||!selectedModelDetails||selectedModelDetails.access!=="public"||!modelFiles.length;const downloadHelp=active?"A download is already in progress. Wait for it to finish or cancel it before starting another.":!selectedModelDetails?"Inspect a public repository and select a GGUF file to enable downloading.":selectedModelDetails.access!=="public"?"This repository is not public. The dashboard downloader only downloads public GGUF repositories.":!modelFiles.length?"Choose a GGUF file from this public repository before downloading.":"A GGUF file is selected from a public repository. You can start the download.";$("model-download-help").textContent=downloadHelp;if(download.status==="completed"&&download.result&&download.result!==lastCompletedDownload){lastCompletedDownload=download.result;refreshModelFiles()}return true}
 async function searchModels(){
 const requestId=++searchRequestId;inspectRequestId++;
 const status=$("model-search-status"),root=$("model-repository-browser");
 if(root)root.setAttribute("aria-busy","true");
 if(status)announceStatus("model-search-status","Searching public GGUF repositories… The current inspection remains available until valid results arrive.");
 try{
  const query=$("model-search").value.trim();
  if(!query)throw new Error("Enter a model name or Hugging Face repository URL.");
  const result=await api("/api/v1/models/search?q="+encodeURIComponent(query));
  if(requestId!==searchRequestId)return;
  if($("model-search").value.trim()!==query){announceStatus("model-search-status","The search text changed while repository results were loading. The previous results remain displayed; search again to use the current text.");return}
  if(!result||!Array.isArray(result.models))throw new Error("The model search returned an invalid result list. Your current inspection has been kept.");
  const seenRepositoryIds=new Set();
  const nextResults=result.models.map((item,index)=>{
   if(!item||typeof item!=="object"||Array.isArray(item)||typeof item.id!=="string"||!item.id.trim()||item.id!==item.id.trim())throw new Error("The model search returned a malformed repository entry at position "+(index+1)+". The previous results and inspection have been kept.");
   if(seenRepositoryIds.has(item.id))throw new Error("The model search returned duplicate repository identity "+item.id+". The previous results and inspection have been kept.");
   seenRepositoryIds.add(item.id);return item;
  });
  const options=document.createDocumentFragment();
  nextResults.forEach((item,index)=>{const option=document.createElement("option");option.value=String(index);option.textContent=item.id;options.appendChild(option)});
  const prompt=document.createElement("option");prompt.value="";prompt.textContent="Inspect a repository first";
  const resultSelect=$("model-results");const fileSelect=$("gguf-files");
  resultSelect.replaceChildren(options);fileSelect.replaceChildren(prompt);
  modelResults=nextResults;selectedModelDetails=null;modelFiles=[];
  $("model-download").disabled=true;
  $("model-download-help").textContent="Choose and inspect a public repository, then select a GGUF file to enable downloading.";
  $("model-suitability").textContent="";
  $("model-details").textContent=nextResults.length?"Choose a repository and inspect it.":"No GGUF repositories found.";
  if(status)announceStatus("model-search-status",nextResults.length+" public GGUF repository result(s) found. Select one and inspect it.");
 }catch(e){
  if(requestId!==searchRequestId)return;
  if(status)announceStatus("model-search-status","Model search failed: "+e.message+(selectedModelDetails||modelFiles.length?" The previous inspected repository and selected files have been kept.":""));
  if(!selectedModelDetails&&!modelFiles.length)$("model-details").textContent="Search unavailable. Review the status above and try again.";
 }finally{if(requestId===searchRequestId&&root)root.setAttribute("aria-busy","false")}
}
async function startDirectUrlDownload(url){
 const reference=(url||$("hf-direct-url").value).trim();
 if(downloadInProgress||downloadStartInFlight||downloadCancelInFlight){announceStatus("model-search-status","A model download is already active or starting. Wait for it to finish or cancel it before starting another.");return}
 if(!reference){announceStatus("model-search-status","Paste a direct Hugging Face .gguf URL first.");return}
 downloadStartInFlight=true;showSelectedModel();
 announceStatus("model-search-status","Starting direct GGUF download…");
 let requestSubmitted=false,startAccepted=false;
 try{
  const request=api("/api/v1/models/download-url",{method:"POST",body:JSON.stringify({url:reference})});
  requestSubmitted=true;
  const result=await request;
  startAccepted=true;
  if(!renderModelDownload(result&&result.download)){
   try{
    const current=await api("/api/v1/models/download");
    const valid=renderModelDownload(current.download);
    announceStatus("model-search-status","The server accepted the direct-download request, but its response contained an invalid download snapshot. "+(valid?"Current download state: "+current.download.status+".":"The follow-up status snapshot was also invalid.")+" Refresh download status before starting another download.");
   }catch(readError){announceStatus("model-search-status","The server accepted the direct-download request, but neither its response snapshot nor a follow-up status read could confirm the current state. Refresh download status before starting another download. Status error: "+readError.message)}
  }
 }catch(e){
  if(startAccepted){announceStatus("model-search-status","The server accepted the direct-download request, but a follow-up update failed: "+e.message+" Refresh download status before starting another download.");return}
  if(!requestSubmitted&&e.requestSubmitted!==true){announceStatus("model-search-status","Direct GGUF download was not submitted: "+e.message);return}
  try{
   const current=await api("/api/v1/models/download");
   const valid=renderModelDownload(current.download);
   announceStatus("model-search-status","The direct-download acknowledgement was not confirmed. "+(valid?"Current server state: "+current.download.status+".":"The follow-up status snapshot was invalid.")+" Review download status before retrying. Original error: "+e.message);
  }catch(readError){announceStatus("model-search-status","The direct-download request was submitted, but its outcome and current status could not be confirmed. Refresh download status before retrying. Start error: "+e.message+" Status error: "+readError.message)}
 }finally{downloadStartInFlight=false;showSelectedModel()}
}
async function inspectModel(){
 const requestId=++inspectRequestId;
 const reference=$("model-search").value.trim();
 const selectedResult=$("model-results").value;
 if(/^https:\/\/huggingface\.co\//i.test(reference)){
  try{
   const parts=new URL(reference).pathname.split("/").filter(Boolean);
   if(parts.length>=5&&parts[2]==="resolve"&&parts.slice(4).join("/").toLowerCase().endsWith(".gguf")){
    await startDirectUrlDownload(reference);return;
   }
  }catch(error){/* Let the main inspection path report a clean URL validation error. */}
 }
 const root=$("model-repository-browser");if(root)root.setAttribute("aria-busy","true");
 announceStatus("model-search-status","Inspecting repository and checking available GGUF files. Your previous inspection remains available until this one succeeds…");
 try{
  let repoReference="",fileHint="";
  if(/^https:\/\/huggingface\.co\//i.test(reference)){
   const parsed=new URL(reference);
   if(parsed.hostname.toLowerCase()!=="huggingface.co"||parsed.search||parsed.hash)throw new Error("Use a clean Hugging Face model or GGUF file URL without query parameters.");
   const parts=parsed.pathname.split("/").filter(Boolean).map(decodeURIComponent);
   if(parts.length===2)repoReference=parts.join("/");
   else if(parts.length>=5&&(parts[2]==="resolve"||parts[2]==="blob")&&parts.slice(4).join("/").toLowerCase().endsWith(".gguf")){
    repoReference=parts.slice(0,2).join("/");fileHint=parts.slice(4).join("/");
   }else throw new Error("Paste a model page URL or direct GGUF file URL (…/resolve/revision/file.gguf).");
  }else if(/^[A-Za-z0-9][A-Za-z0-9_.-]{0,95}\/[A-Za-z0-9][A-Za-z0-9_.-]{0,95}$/.test(reference))repoReference=reference;
  else {const selected=modelResults[Number($("model-results").value)];repoReference=selected&&selected.id||""}
  if(!repoReference)throw new Error("Paste a Hugging Face model URL or choose a search result.");
  const result=await api("/api/v1/models/details",{feedback:false,method:"POST",body:JSON.stringify({repo_id:repoReference})});
  if(requestId!==inspectRequestId)return;
  if($("model-search").value.trim()!==reference||$("model-results").value!==selectedResult){announceStatus("model-search-status","The repository text or selected search result changed while inspection was loading. The previous inspection remains displayed; inspect again to use the current selection.");return}
  const nextDetails=result&&result.details,nextFiles=result&&result.files;if(!nextDetails||typeof nextDetails!=="object"||typeof nextDetails.id!=="string"||!nextDetails.id||typeof nextDetails.access!=="string"||!Array.isArray(nextFiles)||nextFiles.some(file=>!file||typeof file.path!=="string"||!file.path||typeof file.revision!=="string"||(file.size!==null&&file.size!==undefined&&(!Number.isFinite(file.size)||file.size<0))||!file.suitability||typeof file.suitability!=="object"))throw new Error("The repository inspection returned malformed metadata or GGUF files. The previous inspection has been kept.");const seenFilePaths=new Set();nextFiles.forEach((file,index)=>{if(seenFilePaths.has(file.path))throw new Error("The repository inspection returned duplicate GGUF path "+file.path+" at position "+(index+1)+". The previous inspection has been kept.");seenFilePaths.add(file.path)});
  let selectedIndex=0;
  if(fileHint){selectedIndex=nextFiles.findIndex(file=>file.path===fileHint);if(selectedIndex<0)throw new Error("That GGUF path was not found in the repository's current file listing. The previous inspection has been kept; choose a listed file or inspect the repository page instead.");}
  const fileOptions=document.createDocumentFragment();
  nextFiles.forEach((file,index)=>{const option=document.createElement("option");option.value=String(index);const size=file.size?(file.size/1073741824).toFixed(2)+" GiB":"size unknown";option.textContent=file.path+" · "+size+" · "+(file.suitability&&file.suitability.level||"suitability unknown");fileOptions.appendChild(option)});
  selectedModelDetails=nextDetails;modelFiles=nextFiles;
  $("model-details").textContent=JSON.stringify(nextDetails,null,2);
  $("gguf-files").replaceChildren(fileOptions);
  if(fileHint)$("gguf-files").value=String(selectedIndex);
  showSelectedModel();
  if(fileHint)$("model-details").textContent+="\n\nDirect GGUF link recognized. Matching file selected: "+fileHint;
  announceStatus("model-search-status",modelFiles.length?("Repository "+(nextDetails.id||repoReference)+" inspected · "+modelFiles.length+" GGUF file(s) available."):("Repository "+(nextDetails.id||repoReference)+" inspected, but no GGUF files were found."));
  try{const download=await api("/api/v1/models/download");if(requestId===inspectRequestId)renderModelDownload(download.download)}catch(downloadError){if(requestId===inspectRequestId)announceStatus("model-download-status","Repository is ready, but the current download status could not be loaded: "+downloadError.message)}
 }catch(e){
  if(requestId!==inspectRequestId)return;
  const retained=Boolean(selectedModelDetails||modelFiles.length);
  announceStatus("model-search-status","Repository inspection failed: "+e.message+(retained?" The previous successful inspection and GGUF selection remain available.":""));
 }finally{if(requestId===inspectRequestId&&root)root.setAttribute("aria-busy","false")}
}
function showSelectedModel(){const file=modelFiles[Number($("gguf-files").value)];if(!file){$("model-suitability").textContent="No GGUF files available.";$("model-download").disabled=true;$("model-download-help").textContent="Choose a repository and a GGUF file before downloading.";return}const fit=file.suitability;$("model-suitability").textContent=JSON.stringify(fit,null,2);const publicRepository=selectedModelDetails&&selectedModelDetails.access==="public";$("model-download").disabled=downloadInProgress||!publicRepository;$("model-download-help").textContent=downloadInProgress?"A model download is already active. Wait for it to finish or cancel it before starting another.":!publicRepository?"This repository is not public. The dashboard downloader only downloads public GGUF repositories.":"A GGUF file is selected from a public repository. You can start the download."}
async function beginModelDownload(){
 if(downloadInProgress||downloadStartInFlight||downloadCancelInFlight){announceStatus("model-download-status","A model download is already active or starting. Wait for it to finish or cancel it before starting another.");return}
 downloadStartInFlight=true;showSelectedModel();
 let requestSubmitted=false,startAccepted=false;
 try{
  const file=modelFiles[Number($("gguf-files").value)];
  if(!file||!selectedModelDetails)throw new Error("Inspect a repository and choose a GGUF file.");
  const request=api("/api/v1/models/download",{method:"POST",body:JSON.stringify({repo_id:selectedModelDetails.id,path:file.path,revision:file.revision,size:file.size,sha256:file.sha256})});
  requestSubmitted=true;
  const result=await request;
  startAccepted=true;
  if(!renderModelDownload(result&&result.download)){
   try{
    const current=await api("/api/v1/models/download");
    const valid=renderModelDownload(current.download);
    announceStatus("model-download-status","The server accepted the download request, but its response contained an invalid download snapshot. "+(valid?"Current download state: "+current.download.status+".":"The follow-up status snapshot was also invalid.")+" Refresh download status before starting another download.");
   }catch(readError){announceStatus("model-download-status","The server accepted the download request, but neither its response snapshot nor a follow-up status read could confirm the current state. Refresh download status before starting another download. Status error: "+readError.message)}
  }
 }catch(e){
  if(startAccepted){announceStatus("model-download-status","The server accepted the download request, but a follow-up update failed: "+e.message+" Refresh download status before starting another download.");return}
  if(!requestSubmitted&&e.requestSubmitted!==true){announceStatus("model-download-status","Download start was not submitted: "+e.message);return}
  try{
   const current=await api("/api/v1/models/download");
   const valid=renderModelDownload(current.download);
   announceStatus("model-download-status","The download-start acknowledgement was not confirmed. "+(valid?"Current server state: "+current.download.status+".":"The follow-up status snapshot was invalid.")+" Review download status before retrying. Original error: "+e.message);
  }catch(readError){announceStatus("model-download-status","The download-start request was submitted, but its outcome and current status could not be confirmed. Do not start another download until you refresh its status. Start error: "+e.message+" Status error: "+readError.message)}
 }finally{downloadStartInFlight=false;showSelectedModel()}
}
async function cancelModelDownload(){
 if(downloadCancelInFlight||!downloadInProgress)return;
 downloadCancelInFlight=true;
 let requestSubmitted=false,cancellationAccepted=false;
 try{
  const request=api("/api/v1/models/cancel",{method:"POST",body:"{}"});
  requestSubmitted=true;
  await request;
  cancellationAccepted=true;
  try{
   const current=await api("/api/v1/models/download");
   renderModelDownload(current.download);
   announceStatus("model-download-status","Cancellation was accepted. Current download state: "+(current.download&&current.download.status||"unknown")+".");
  }catch(readError){
   announceStatus("model-download-status","The server accepted download cancellation, but the follow-up status read failed: "+readError.message+" Refresh download status before taking further action.");
  }
 }catch(e){
  if(cancellationAccepted){announceStatus("model-download-status","Download cancellation was accepted, but a follow-up update failed: "+e.message+" Refresh download status before taking further action.");return}
  if(!requestSubmitted&&e.requestSubmitted!==true){announceStatus("model-download-status","Download cancellation was not submitted: "+e.message);return}
  try{
   const current=await api("/api/v1/models/download");
   renderModelDownload(current.download);
   announceStatus("model-download-status","Cancellation was submitted but its acknowledgement was not confirmed. Current server state: "+(current.download&&current.download.status||"unknown")+". Review the status before taking further action. Original error: "+e.message);
  }catch(readError){
   announceStatus("model-download-status","Cancellation may have been submitted, but its outcome and current download state are unconfirmed. Refresh download status before taking further action. Cancel error: "+e.message+" Status error: "+readError.message);
  }
 }finally{downloadCancelInFlight=false}
}
const MODEL_PARAMETER_FIELDS={temperature:"model-param-temperature",top_p:"model-param-top-p",top_k:"model-param-top-k",repeat_penalty:"model-param-repeat-penalty",num_ctx:"model-param-num-ctx",num_predict:"model-param-num-predict",inference_timeout:"model-param-timeout"};
let modelParametersBaseline=null,modelParametersModel=null,modelParametersSaving=false,modelParametersLoading=false,modelParametersRequestId=0,modelParametersConfirmationRequest=0,modelParametersConfirmingRefresh=false,modelParametersConfirmingReset=false;
function modelParametersConfirmationSnapshot(){return {editor:JSON.stringify(readModelParameterEditor()),baseline:JSON.stringify(modelParametersBaseline),model:modelParametersModel}}
function modelParametersConfirmationStillCurrent(requestId,snapshot){return requestId===modelParametersConfirmationRequest&&snapshot.editor===JSON.stringify(readModelParameterEditor())&&snapshot.baseline===JSON.stringify(modelParametersBaseline)&&snapshot.model===modelParametersModel}
function readModelParameterEditor(){const values={};Object.entries(MODEL_PARAMETER_FIELDS).forEach(([key,id])=>{const value=$(id).value;if(value!=="")values[key]=Number(value)});return values}
function normalizeModelParameters(value){if(!value||typeof value!=="object"||Array.isArray(value)||Object.keys(value).some(key=>!Object.hasOwn(MODEL_PARAMETER_FIELDS,key))||Object.values(value).some(item=>item!==null&&!Number.isFinite(item)))throw new Error("The model-parameter response has an invalid shape.");const parameters={};Object.keys(MODEL_PARAMETER_FIELDS).forEach(key=>{if(Object.hasOwn(value,key)&&value[key]!==null)parameters[key]=value[key]});return parameters}
function validateModelParameterMutationAcknowledgement(result,expectedModel,expectedParameters){const parameters=validateModelParameterSnapshot(result,expectedModel);if(JSON.stringify(parameters)!==JSON.stringify(expectedParameters))throw new Error("The model-parameter mutation response does not match the submitted override values.");const applyInfo=result?.apply_info,entry=applyInfo&&typeof applyInfo==="object"&&!Array.isArray(applyInfo)&&Object.keys(applyInfo).length===1?applyInfo.model_parameters:null;if(!entry||typeof entry!=="object"||Array.isArray(entry)||Object.keys(entry).sort().join(",")!=="description,mode"||entry.mode!=="next_inference"||entry.description!=="These model-specific overrides are used by the next inference request for the selected GGUF. Saving them does not restart or reload the currently running llama.cpp service."||!Array.isArray(result.restart_required)||result.restart_required.length!==0||!result.restart_dependency_services||typeof result.restart_dependency_services!=="object"||Array.isArray(result.restart_dependency_services)||Object.keys(result.restart_dependency_services).length!==0)throw new Error("The model-parameter mutation response has invalid or incomplete apply metadata.");return parameters}
function validateModelParameterSnapshot(result,expectedModel){if(!result||typeof result!=="object"||(result.model!==null&&result.model!==undefined&&typeof result.model!=="string"))throw new Error("The model-parameter response is incomplete.");if((result.model||null)!==(expectedModel||null))throw new Error("The active model changed while saving. The response belongs to a different model; reload overrides before making further changes.");return normalizeModelParameters(result.parameters)}
async function readBackModelParameters(expectedModel){const result=await api("/api/v1/models/parameters");const parameters=validateModelParameterSnapshot(result,expectedModel);return {model:result.model||null,parameters}}
async function reconcileModelParameterConflict(expectedModel,operation){try{const canonical=await readBackModelParameters(expectedModel);modelParametersBaseline=canonical.parameters;modelParametersModel=canonical.model;renderModelParameterEditState("The "+operation+" was rejected because another editor changed these model overrides. The latest saved baseline was loaded; your current editor values were preserved. Review before retrying.");}catch(error){modelParametersBaseline=null;renderModelParameterEditState("The "+operation+" was rejected as stale, but the latest saved overrides could not be loaded: "+error.message+". Your editor values were preserved; refresh before saving or resetting.")}}
function modelParametersDirty(){if(!modelParametersBaseline)return false;return JSON.stringify(readModelParameterEditor())!==JSON.stringify(modelParametersBaseline)}
function renderModelParameterEditState(message){
 const dirty=modelParametersDirty(),save=$("model-parameters-save");
 if(save)save.disabled=modelParametersSaving||modelParametersLoading||modelParametersConfirmingRefresh||modelParametersConfirmingReset||!modelParametersBaseline||!modelParametersModel||!dirty;
 $("model-parameters-refresh").disabled=modelParametersSaving||modelParametersLoading||modelParametersConfirmingRefresh||modelParametersConfirmingReset;
 $("model-parameters-reset").disabled=modelParametersSaving||modelParametersLoading||modelParametersConfirmingRefresh||modelParametersConfirmingReset||!modelParametersBaseline||!modelParametersModel;
 Object.values(MODEL_PARAMETER_FIELDS).forEach(id=>{$(id).disabled=modelParametersSaving||modelParametersLoading||modelParametersConfirmingRefresh||modelParametersConfirmingReset});
 const state=message||(modelParametersSaving?"Saving model overrides…":!modelParametersBaseline?"Saved override state is unknown. Refresh before saving or resetting.":dirty?"Unsaved model override changes.":"Model overrides are saved.");
 announceStatus("model-parameters-status",state);
}
async function refreshModelParameters({discard=false}={}){
 if(modelParametersSaving||modelParametersLoading||modelParametersConfirmingRefresh||modelParametersConfirmingReset)return false;
 const confirmationRequest=++modelParametersConfirmationRequest,snapshot=modelParametersConfirmationSnapshot();
 if(modelParametersDirty()&&!discard){
  modelParametersConfirmingRefresh=true;renderModelParameterEditState("Waiting for confirmation to discard unsaved model-specific inference changes…");
  let confirmed=false;
  try{confirmed=await window.LocalCastUI.confirmAction("Discard unsaved model-specific inference changes and reload the saved overrides?")}
  catch(error){renderModelParameterEditState("Refresh confirmation failed: "+error.message+" Your current values were preserved.");return false}
  finally{modelParametersConfirmingRefresh=false;renderModelParameterEditState()}
  if(confirmationRequest!==modelParametersConfirmationRequest)return false;
  if(!confirmed)return false;
  if(!modelParametersConfirmationStillCurrent(confirmationRequest,snapshot)){renderModelParameterEditState("Refresh cancelled because the model-override editor or saved baseline changed while confirmation was open. Your current values were preserved.");return false}
 }
 const requestId=++modelParametersRequestId;
 const before=JSON.stringify(readModelParameterEditor());
 modelParametersLoading=true;renderModelParameterEditState("Loading saved model overrides…");
 try{
  const result=await api("/api/v1/models/parameters");
  if(requestId!==modelParametersRequestId)return false;
  const parameters=validateModelParameterSnapshot(result,result?.model||null);
  modelParametersBaseline=parameters;modelParametersModel=result.model||null;
  if(before!==JSON.stringify(readModelParameterEditor())){renderModelParameterEditState("Saved overrides loaded; edits made while loading were preserved and remain unsaved.");return true}
  Object.entries(MODEL_PARAMETER_FIELDS).forEach(([key,id])=>{const input=$(id);input.value=parameters[key]??""});
  const globals={temperature:"temperature",top_p:"top-p",top_k:"top-k",repeat_penalty:"repeat-penalty",num_ctx:"num-ctx",num_predict:"num-predict",inference_timeout:"inference-timeout"};
  Object.entries(MODEL_PARAMETER_FIELDS).forEach(([key,id])=>{$(id).placeholder="Global: "+($(globals[key]).value||"default")});
  $("model-parameters-model").textContent=result.model?"Active model: "+result.model+" · declared context: "+(result.context_limit||"unknown"):"No active model selected.";
  renderModelParameterEditState("Loaded "+Object.keys(parameters).length+" saved model-specific override(s). Blank fields inherit global settings.");
  return true;
 }catch(error){if(requestId!==modelParametersRequestId)return false;modelParametersBaseline=null;renderModelParameterEditState("Model parameters unavailable: "+error.message+" The current editor contents were retained; refresh successfully before saving or resetting.");return false}
 finally{if(requestId===modelParametersRequestId){modelParametersLoading=false;const current=$("model-parameters-status").textContent;renderModelParameterEditState(current)}}
}
$("model-parameters-save").disabled=true;
$("model-parameters-refresh").onclick=refreshModelParameters;
Object.values(MODEL_PARAMETER_FIELDS).forEach(id=>$(id).addEventListener("input",()=>renderModelParameterEditState()));
$("model-parameters-save").onclick=async()=>{
 if(modelParametersSaving||modelParametersLoading)return;
 const params=readModelParameterEditor(),submitted=JSON.stringify(params),submittedModel=modelParametersModel;
 if(!modelParametersBaseline){renderModelParameterEditState("Saved override state is unknown. Refresh before saving.");return}
 modelParametersSaving=true;renderModelParameterEditState();
 let requestSubmitted=false;
 try{
  const request=api("/api/v1/models/parameters",{method:"POST",body:JSON.stringify({model:submittedModel,parameters:params,expected_parameters:modelParametersBaseline})});
  requestSubmitted=true;
  const result=await request;
  const saved=validateModelParameterMutationAcknowledgement(result,submittedModel,params);
  modelParametersBaseline=saved;modelParametersModel=result.model||null;
  if(submitted!==JSON.stringify(readModelParameterEditor())){renderModelParameterEditState("Save completed for the submitted values. Newer edits made during the save remain unsaved.");return}
  renderModelParameterEditState("Saved "+Object.keys(saved).length+" model override(s) for "+result.model+". Blank fields inherit global settings.");
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(error.status===409){await reconcileModelParameterConflict(submittedModel,"save");return}
  if(!requestSubmitted){renderModelParameterEditState("Model override save was not submitted: "+error.message);return}
  try{
   const canonical=await readBackModelParameters(submittedModel);
   modelParametersBaseline=canonical.parameters;modelParametersModel=canonical.model;
   const matches=JSON.stringify(canonical.parameters)===submitted;
   renderModelParameterEditState(matches
    ?"The save acknowledgement was not confirmed, but canonical read-back matches all submitted overrides for "+(canonical.model||"the default model selection")+". Current editor values were preserved."
    :"The save was submitted, but canonical read-back differs from the submitted overrides. The saved baseline was refreshed and your editor draft was preserved; review before retrying.");
  }catch(readError){
   modelParametersBaseline=null;
   renderModelParameterEditState("The model override save was submitted but its outcome remains unknown; canonical read-back failed: "+readError.message+". Do not retry until a successful refresh establishes the saved state.");
  }
 }
 finally{modelParametersSaving=false;const current=$("model-parameters-status").textContent;renderModelParameterEditState(current)}
};
$("model-parameters-reset").onclick=async()=>{
 if(modelParametersSaving||modelParametersLoading||modelParametersConfirmingRefresh||modelParametersConfirmingReset||!modelParametersBaseline)return;
 const confirmationRequest=++modelParametersConfirmationRequest,snapshot=modelParametersConfirmationSnapshot(),submittedModel=modelParametersModel;
 modelParametersConfirmingReset=true;renderModelParameterEditState("Waiting for confirmation to clear saved model-specific overrides…");
 let confirmed=false;
 try{confirmed=await window.LocalCastUI.confirmAction("Clear all saved overrides for the active model? This immediately restores global inference defaults for the next inference.");}
 catch(error){renderModelParameterEditState("Override reset confirmation failed: "+error.message+" Your current values were preserved.");return}
 finally{modelParametersConfirmingReset=false;renderModelParameterEditState()}
 if(confirmationRequest!==modelParametersConfirmationRequest)return;
 if(!confirmed)return;
 if(!modelParametersConfirmationStillCurrent(confirmationRequest,snapshot)){renderModelParameterEditState("Override reset cancelled because the model-override editor or saved baseline changed while confirmation was open. Your current values were preserved.");return}
 modelParametersSaving=true;renderModelParameterEditState();
 let requestSubmitted=false;
 try{
  const request=api("/api/v1/models/parameters",{method:"POST",body:JSON.stringify({model:submittedModel,parameters:{},expected_parameters:modelParametersBaseline})});
  requestSubmitted=true;
  const result=await request;
  const saved=validateModelParameterMutationAcknowledgement(result,submittedModel,{});
  if(Object.keys(saved).length)throw new Error("The server response still contains model-specific overrides.");
  modelParametersBaseline={};modelParametersModel=result.model||null;
  Object.values(MODEL_PARAMETER_FIELDS).forEach(id=>{$(id).value=""});
  renderModelParameterEditState("Model-specific overrides cleared. The active model now inherits global inference defaults.");
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(error.status===409){await reconcileModelParameterConflict(submittedModel,"reset");return}
  if(!requestSubmitted){renderModelParameterEditState("Override reset was not submitted: "+error.message);return}
  try{
   const canonical=await readBackModelParameters(submittedModel);
   modelParametersBaseline=canonical.parameters;modelParametersModel=canonical.model;
   if(!Object.keys(canonical.parameters).length){
    renderModelParameterEditState("The reset acknowledgement was not confirmed, but canonical read-back confirms that all overrides are cleared. The current editor draft was preserved.");
   }else{
    renderModelParameterEditState("The reset was submitted, but canonical read-back shows "+Object.keys(canonical.parameters).length+" override(s) remain. The saved baseline was refreshed; review before retrying.");
   }
  }catch(readError){
   modelParametersBaseline=null;
   renderModelParameterEditState("The override reset was submitted but its outcome remains unknown; canonical read-back failed: "+readError.message+". Do not retry until a successful refresh establishes the saved state.");
  }
 }
 finally{modelParametersSaving=false;const current=$("model-parameters-status").textContent;renderModelParameterEditState(current)}
};
function formatModelBytes(value){
 if(!Number.isFinite(value)||value<0)return "unknown";
 const units=["B","KiB","MiB","GiB","TiB"];let size=value,index=0;
 while(size>=1024&&index<units.length-1){size/=1024;index++}
 return size.toFixed(index===0?0:1)+" "+units[index];
}
let partialDownloadsRefreshInFlight=false;
async function refreshPartialDownloads({duringCleanup=false}={}){
 if(partialDownloadsRefreshInFlight||(partialDownloadsCleanupInFlight&&!duringCleanup))return false;
 partialDownloadsRefreshInFlight=true;
 const requestId=++partialDownloadsRequestId;
 const status=$("model-partials-status"),disk=$("model-partials-disk"),root=$("model-partials-list"),button=$("model-partials-refresh");
 partialDownloadsBusy=true;if(button)button.disabled=true;
 if(status)status.textContent="Loading resumable partial downloads…";
 try{
  const result=await api("/api/v1/models/partials");
  if(requestId!==partialDownloadsRequestId)return false;
  if(!result||!Array.isArray(result.partials)||!result.disk||!Number.isFinite(result.disk.total_bytes)||!Number.isFinite(result.disk.free_bytes)||result.partials.some(item=>!item||typeof item.path!=="string"||!item.path||!Number.isFinite(item.size_bytes)||!Number.isFinite(item.age_seconds)))throw new Error("The recovery inventory returned an invalid response.");
  if(disk)disk.textContent="Model volume: "+formatModelBytes(result.disk.free_bytes)+" free of "+formatModelBytes(result.disk.total_bytes);
  root.replaceChildren();
  if(!result.partials.length){
   status.textContent="No eligible partial downloads older than "+(Number(result.retention_days)||7)+" days were found.";
   const empty=document.createElement("p");empty.className="muted";empty.textContent="There is nothing to clean up. Recent and active partial downloads are intentionally excluded.";root.appendChild(empty);
  }else{
   status.textContent=result.partials.length+" stale partial download(s) found. Review each path before deciding whether to delete it.";
   result.partials.forEach(item=>{
    const row=document.createElement("div");row.className="row";
    const detail=document.createElement("span");detail.className="muted";detail.style.flex="1";detail.textContent=item.path+" · "+formatModelBytes(item.size_bytes)+" · "+Math.floor(item.age_seconds/86400)+" day(s) old";
    const remove=document.createElement("button");remove.type="button";remove.className="secondary";remove.textContent="Delete partial…";remove.setAttribute("aria-label","Delete stale partial download: "+item.path);remove.title="Permanently delete only this stale partial file. This cannot be undone.";remove.dataset.configAdvanced="true";remove.hidden=document.documentElement.dataset.configurationMode!=="advanced";
    remove.addEventListener("click",()=>{void cleanupPartialDownload(item.path)});
    row.append(detail,remove);root.appendChild(row);
   });
  }
  return result.partials.map(item=>item.path);
 }catch(error){
  if(requestId===partialDownloadsRequestId){
   if(status)status.textContent="Could not load recovery inventory: "+error.message+" The previous inventory has been retained.";
  }
  return false;
 }finally{
  partialDownloadsRefreshInFlight=false;
  if(requestId===partialDownloadsRequestId){partialDownloadsBusy=partialDownloadsCleanupInFlight;if(button)button.disabled=partialDownloadsBusy}
 }
}
async function cleanupPartialDownload(path){
 if(partialDownloadsBusy||partialDownloadsCleanupInFlight||modelSelectionSaving||modelFilesRefreshing)return;
 if(typeof path!=="string"||!path)return;
 const confirmation=window.prompt("This permanently deletes the resumable bytes for this model. The model will need to be downloaded again.\n\nType DELETE PARTIAL "+path+" to continue.");
 if(confirmation!=="DELETE PARTIAL "+path)return;
 partialDownloadsBusy=true;partialDownloadsCleanupInFlight=true;
 const status=$("model-partials-status"),button=$("model-partials-refresh");
 if(button)button.disabled=true;
 status.textContent="Removing the confirmed stale partial…";
  let requestSubmitted=false,removalConfirmed=false;
 try{
  const request=api("/api/v1/models/partials/cleanup",{method:"POST",body:JSON.stringify({path,confirmation})});
  requestSubmitted=true;
  const result=await request;
  if(!result||result.removed!==true||result.path!==path)throw new Error("The server did not confirm removal of the exact partial path.");
  removalConfirmed=true;
  status.textContent="Removed "+path+" ("+formatModelBytes(result.size_bytes)+"). Refreshing inventory…";
  const paths=await refreshPartialDownloads({duringCleanup:true});
  if(!Array.isArray(paths))status.textContent="Removal of "+path+" was confirmed, but the recovery inventory could not be refreshed. Refresh before further cleanup.";
 }catch(error){
  if(removalConfirmed){status.textContent="Removal of "+path+" was confirmed by the server, but a follow-up inventory refresh failed: "+error.message+" Refresh the recovery inventory before further cleanup.";return}
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(!requestSubmitted){status.textContent="Partial cleanup was not submitted: "+error.message+" No partial file was changed by this request.";return}
  status.textContent="Partial cleanup was submitted but its acknowledgement was not confirmed. Refreshing the recovery inventory before advising a retry…";
  const paths=await refreshPartialDownloads({duringCleanup:true});
  if(!Array.isArray(paths)){status.textContent="The cleanup outcome for "+path+" remains unknown: "+error.message+" The recovery inventory could not be verified. Do not retry until a successful refresh."}
  else if(paths.includes(path)){status.textContent="Cleanup was submitted but the refreshed inventory still contains "+path+". Inspect the entry before retrying."}
  else{status.textContent="Cleanup acknowledgement was not confirmed, but the refreshed inventory no longer contains "+path+". The partial is absent from the current eligible cleanup inventory."}
 }
 finally{partialDownloadsBusy=false;partialDownloadsCleanupInFlight=false;if(button)button.disabled=false}
}
function renderModelSelectionBusy(){
 const busy=modelFilesRefreshing||modelSelectionSaving;
 const controls=["model-library","model-library-refresh","model-set-active","model-remove"];
 if(busy){
  if(!modelSelectionPriorDisabled)modelSelectionPriorDisabled=Object.fromEntries(controls.map(id=>[id,$(id).disabled]));
  controls.forEach(id=>{$(id).disabled=true});
 }else if(modelSelectionPriorDisabled){
  controls.forEach(id=>{$(id).disabled=modelSelectionPriorDisabled[id]});
  modelSelectionPriorDisabled=null;
 }
 const selectionUnavailable=modelSelectionBaseline===null;
 ["model-library","model-set-active","model-remove"].forEach(id=>{$(id).disabled=busy||selectionUnavailable});
}
async function refreshModelFiles({duringMutation=false}={}){
 if(modelSelectionSaving&&!duringMutation){modelFilesRefreshPending=true;return false;}
 if(modelFilesRefreshing)return false;
 const requestId=++modelFilesRequestId;
 modelFilesRefreshing=true;renderModelSelectionBusy();
 try{
  const result=await api("/api/v1/models/files");
  if(requestId!==modelFilesRequestId)return false;
  if(!result||!Array.isArray(result.models)||(result.selection!==null&&result.selection!==undefined&&(typeof result.selection!=="string"||(result.selection!==""&&result.selection!==result.selection.trim()))))throw new Error("The downloaded-model inventory response has an invalid shape.");
  const seenModelPaths=new Set();
  result.models.forEach((model,index)=>{
   if(!model||typeof model.path!=="string"||!model.path.trim()||model.path!==model.path.trim()||!Number.isFinite(model.size)||model.size<0)throw new Error("The downloaded-model inventory contains an invalid entry at position "+(index+1)+"; the previous inventory and selection have been kept.");
   if(seenModelPaths.has(model.path))throw new Error("The downloaded-model inventory contains duplicate file path "+model.path+"; the previous inventory and selection have been kept.");
   seenModelPaths.add(model.path);
  });
  const select=$("model-library"),previous=select.value,fragment=document.createDocumentFragment(),fallback=document.createElement("option");fallback.value="";fallback.textContent="Use MODEL_FILE from .env";fragment.appendChild(fallback);
  result.models.forEach(model=>{const option=document.createElement("option");option.value=model.path;option.textContent=model.path+" · "+(model.size/1073741824).toFixed(2)+" GiB";fragment.appendChild(option)});
  select.replaceChildren(fragment);modelSelectionBaseline=result.selection||"";select.value=result.selection||((result.models.some(model=>model.path===previous))?previous:"");
  announceStatus("model-selection-status",select.value?(result.selection===select.value?"Selected for next startup: "+select.value:"Unsaved selection in the model picker: "+select.value+". Click Set as active model to save it."):result.models.length?"No dashboard selection. docker-up.sh will use MODEL_FILE from .env.":"No downloaded GGUF model files found. Search a public repository or enter a direct GGUF URL above; downloads are stored in the models volume.");
  if(result.selection&&!Array.from(select.options).some(option=>option.value===result.selection))$("model-selection-status").textContent+="\nThe saved selection is not currently present in the models volume; choose another file or clear the selection.";
  return true;
 }catch(e){if(requestId===modelFilesRequestId){modelSelectionBaseline=null;announceStatus("model-selection-status","Could not refresh downloaded models: "+e.message+" The previous model inventory and selection remain displayed, but the saved selection is no longer verified. Refresh before saving or removing a model.");}return false}
 finally{if(requestId===modelFilesRequestId){modelFilesRefreshing=false;renderModelSelectionBusy()}}
}
async function removeModel(path,confirmation){
 if(modelSelectionSaving||modelFilesRefreshing)return false;
 if(typeof path!=="string"||!path||typeof confirmation!=="string"||confirmation!=="DELETE MODEL "+path)throw new Error("The model removal confirmation does not match the selected file.");
 if(!Array.from($("model-library").options).some(option=>option.value===path))throw new Error("The selected model is no longer in the refreshed inventory. Refresh the list before removing anything.");
 modelSelectionSaving=true;renderModelSelectionBusy();
 try{
  let requestSubmitted=false,removeConfirmed=false;
  try{
   const request=api("/api/v1/models/remove",{method:"POST",body:JSON.stringify({path,confirmation})});
   requestSubmitted=true;
   const result=await request;
   if(!result||result.removed!==true||result.path!==path)throw new Error("The server did not confirm removal of the exact selected model path.");
   removeConfirmed=true;
   announceStatus("model-selection-status","Removed "+path+". Refreshing the downloaded model inventory…");
   const refreshed=await refreshModelFiles({duringMutation:true});
   if(!refreshed)announceStatus("model-selection-status","Removal of "+path+" was confirmed, but the model inventory refresh failed. Refresh before further model changes.");
   return true;
  }catch(error){
   requestSubmitted=requestSubmitted||error.requestSubmitted===true;
   if(removeConfirmed)throw error;
   if(!requestSubmitted)throw error;
   announceStatus("model-selection-status","Model removal acknowledgement is uncertain. Reading back the downloaded-model inventory before advising a retry…");
   const refreshed=await refreshModelFiles({duringMutation:true});
   if(!refreshed){modelSelectionBaseline=null;announceStatus("model-selection-status","Removal outcome remains unknown: "+error.message+" The inventory could not be verified. Do not retry until a successful refresh confirms whether "+path+" remains.");return false}
   const stillPresent=Array.from($("model-library").options).some(option=>option.value===path);
   announceStatus("model-selection-status",stillPresent
    ?"Removal was submitted but canonical inventory still contains "+path+". The saved selection was refreshed; inspect the inventory before retrying."
    :"Removal acknowledgement was not confirmed, but canonical inventory no longer contains "+path+". The file is absent from the current inventory.");
   return !stillPresent;
  }
 }finally{
  modelSelectionSaving=false;renderModelSelectionBusy();
  if(modelFilesRefreshPending){modelFilesRefreshPending=false;void refreshModelFiles()}
 }
}
async function setActiveModel(){
 if(modelSelectionSaving||modelFilesRefreshing)return;
 if(modelSelectionBaseline===null){announceStatus("model-selection-status","The saved model selection is not verified. Refresh the downloaded-model inventory before saving a selection.");return}
 const submittedPath=$("model-library").value;
 if(submittedPath&& !Array.from($("model-library").options).some(option=>option.value===submittedPath)){announceStatus("model-selection-status","The selected GGUF is no longer in the verified inventory. Refresh before saving.");return}
 modelSelectionSaving=true;renderModelSelectionBusy();
 let requestSubmitted=false,selectionConfirmed=false;
 try{
  const request=api("/api/v1/models/select",{method:"POST",body:JSON.stringify({path:submittedPath,expected_selection:modelSelectionBaseline})});
  requestSubmitted=true;
  const result=await request;
  if(!result||typeof result!=="object"||Array.isArray(result)||!Object.prototype.hasOwnProperty.call(result,"selection")||typeof result.selection!=="string"||result.selection!==submittedPath)throw new Error("The server response did not confirm the exact requested model selection.");
  selectionConfirmed=true;modelSelectionBaseline=submittedPath;
  announceStatus("model-selection-status",result.selection?"Selected for next startup: "+result.selection+"\nRun bash docker-up.sh to load it. The current model is not interrupted.":"Selection cleared. The next startup will use MODEL_FILE from .env.");
  const parametersRefreshed=await refreshModelParameters();
  if(parametersRefreshed===false)announceStatus("model-selection-status","The model selection was saved for next startup, but model-specific overrides could not be refreshed. The currently running model was not restarted.");
 }catch(error){
  requestSubmitted=requestSubmitted||error.requestSubmitted===true;
  if(selectionConfirmed){announceStatus("model-selection-status","The model selection was saved for next startup, but a follow-up refresh failed: "+error.message+". The currently running model was not restarted.");return}
  if(!requestSubmitted){announceStatus("model-selection-status","Model selection was not submitted: "+error.message);return}
  announceStatus("model-selection-status","Model selection acknowledgement is uncertain. Reading back the canonical selection before advising a retry…");
  modelSelectionBaseline=null;
  const refreshed=await refreshModelFiles({duringMutation:true});
  if(!refreshed||modelSelectionBaseline===null){modelSelectionBaseline=null;announceStatus("model-selection-status","Model selection outcome remains unknown: "+error.message+" Canonical read-back failed. Do not retry until a successful inventory refresh verifies the saved selection.");return}
  const matches=modelSelectionBaseline===submittedPath;
  if(error.status===409){
   const picker=$("model-library");
   if(Array.from(picker.options).some(option=>option.value===submittedPath))picker.value=submittedPath;
   announceStatus("model-selection-status","Another dashboard changed the saved next-startup model selection. Your selection draft was preserved and the canonical saved selection is now "+(modelSelectionBaseline||"MODEL_FILE from .env")+". Review the latest state before saving again.");
  }else announceStatus("model-selection-status",matches
   ?"The selection acknowledgement was not confirmed, but canonical read-back matches the requested next-startup model: "+(submittedPath||"MODEL_FILE from .env")+". The running model was not restarted."
   :"The selection was submitted, but canonical read-back differs from the requested value. The saved selection is now verified as "+(modelSelectionBaseline||"MODEL_FILE from .env")+". Review before retrying; the running model was not restarted.");
 }
 finally{
  modelSelectionSaving=false;renderModelSelectionBusy();
  if(modelFilesRefreshPending){modelFilesRefreshPending=false;void refreshModelFiles()}
 }
}
 return Object.freeze({
  configure, renderDownload: renderModelDownload, searchModels, startDirectUrlDownload,
  inspectModel, showSelectedModel, beginModelDownload, cancelModelDownload,
  refreshModelParameters, refreshPartialDownloads, removeModel, updateEditorState:()=>renderModelParameterEditState($("model-parameters-status").textContent), hasPendingEdits:()=>modelParametersDirty(), hasPendingSelectionEdits:()=>modelSelectionBaseline!==null&&$("model-library").value!==modelSelectionBaseline, hasPendingOperation:()=>modelParametersSaving||modelParametersLoading||modelParametersConfirmingRefresh||modelParametersConfirmingReset||modelSelectionSaving||modelFilesRefreshing||partialDownloadsBusy||partialDownloadsCleanupInFlight||downloadStartInFlight||downloadCancelInFlight||downloadInProgress, refreshModelFiles, setActiveModel
 });
})();
