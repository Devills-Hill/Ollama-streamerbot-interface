"use strict";

const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const test = require("node:test");
const vm = require("node:vm");

const root = path.resolve(__dirname, "..");
const runtime = fs.readFileSync(path.join(root, "action_execution.py"), "utf8");
const dashboard = fs.readFileSync(path.join(root, "web", "assets", "js", "app.js"), "utf8");
const editorStart = dashboard.indexOf("const renderSteps=");
const editorEnd = dashboard.indexOf("renderSteps(a.subactions)", editorStart);
const editor = editorStart >= 0 && editorEnd > editorStart
  ? dashboard.slice(editorStart, editorEnd)
  : "";

test("every registered Core executor is represented in the action editor", () => {
  assert.notEqual(editor, "", "action editor renderSteps block must be discoverable");
  const registered = [...runtime.matchAll(/registry\.register\("(core\.[^"]+)"/g)]
    .map((match) => match[1]);
  assert.ok(registered.length > 0, "Core executor registrations must be discoverable");
  const missing = [...new Set(registered)].filter((type) =>
    !editor.includes(JSON.stringify(type)) && !editor.includes("'" + type + "'"));
  assert.deepEqual(missing, [], "Core operations without editor coverage");
});

test("native JSON object editor groups expose all dedicated operations", () => {
  for (const type of [
    "core.json.object-keys", "core.json.object-values", "core.json.object-size",
    "core.json.object-has-key", "core.json.object-entries", "core.json.object-from-entries",
    "core.json.object-merge", "core.json.object-defaults", "core.json.object-pick",
    "core.json.object-omit", "core.json.object-rename",
    "core.json.get-path", "core.json.set-path", "core.json.delete-path",
  ]) {
    assert.ok(editor.includes(type), `Missing JSON editor operation: ${type}`);
  }
});

test("native text editors expose runtime configuration keys", () => {
  const contracts = {
    "core.text.transform": ["source_name", "target_name", "operation"],
    "core.text.replace": ["source_name", "target_name", "search", "replacement", "replace_all", "case_sensitive"],
    "core.text.split": ["source_name", "target_name", "delimiter", "max_parts"],
    "core.text.join": ["source_name", "target_name", "delimiter", "skip_empty"],
    "core.text.contains": ["source_name", "target_name", "search", "case_sensitive"],
    "core.text.starts-with": ["source_name", "target_name", "prefix", "case_sensitive"],
    "core.text.ends-with": ["source_name", "target_name", "suffix", "case_sensitive"],
    "core.text.length": ["source_name", "target_name", "unit"],
    "core.text.slice": ["source_name", "target_name", "start", "end"],
    "core.text.pad": ["source_name", "target_name", "width", "side", "pad_character"],
  };
  for (const [type, keys] of Object.entries(contracts)) {
    assert.ok(editor.includes(type), `Missing text editor operation: ${type}`);
    for (const key of keys) {
      assert.ok(editor.includes(key), `Missing ${key} configuration key for ${type}`);
    }
  }
});

test("native Twitch charity trigger editor exposes lifecycle, donor and amount filters", () => {
  for (const fragment of [
    'trigger.type==="channel.charity"',
    '["start","Campaign started"]',
    '["progress","Campaign progress"]',
    '["stop","Campaign stopped"]',
    '["donate","Charity donation"]',
    '"currency"',
    '"user_id"',
    '"user_login"',
    '"minimum_amount"',
    '"maximum_amount"',
    "minor currency units",
    "channel.charity_campaign.",
    "campaignId=config.campaign_id",
    "eventType.startsWith(\"channel.\")",
  ]) {
    assert.ok(dashboard.includes(fragment), `Missing charity trigger editor contract: ${fragment}`);
  }
});


test("right-click trigger menu uses catalogue categories instead of trigger names", () => {
  const menuStart = dashboard.indexOf("const openActionContextMenu=");
  const menuEnd = dashboard.indexOf("const selected=()=>", menuStart);
  const menu = menuStart >= 0 && menuEnd > menuStart ? dashboard.slice(menuStart, menuEnd) : "";
  assert.notEqual(menu, "", "action context menu must be discoverable");
  assert.ok(menu.includes("option.dataset?.category"), "menu must prefer declared catalogue category");
  assert.ok(!menu.includes('if(label.includes(" · "))return label.split(" · ",1)[0].trim()'),
    "trigger display labels must not be mistaken for category names");
  assert.ok(dashboard.includes("option.dataset.category=item.category"),
    "trigger options must retain catalogue category metadata");
});


test("right-click sub-action menu builds nested service categories", () => {
  const menuStart = dashboard.indexOf("const openActionContextMenu=");
  const menuEnd = dashboard.indexOf("const selected=()=>", menuStart);
  const menu = menuStart >= 0 && menuEnd > menuStart ? dashboard.slice(menuStart, menuEnd) : "";
  assert.notEqual(menu, "", "action context menu must be discoverable");
  assert.ok(menu.includes("subcategory"), "menu must support nested subcategories");
  assert.ok(menu.includes('twitch:{chat:"Chat",channel:"Channel",channel_points:"Channel Points",moderation:"Moderation"'),
    "Twitch sub-actions must be separated by service area");
  assert.ok(menu.includes('core:{variables:"Variables",json:"JSON",text:"Text",arguments:"Arguments"}'),
    "Core utilities must be grouped by data type");
  assert.ok(menu.includes('make("details")'), "nested groups must be collapsible");
});


test("Channel Points sub-actions are not swallowed by Channel category", () => {
  const menuStart = dashboard.indexOf("const openActionContextMenu=");
  const menuEnd = dashboard.indexOf("const selected=()=>", menuStart);
  const menu = dashboard.slice(menuStart, menuEnd);
  assert.ok(menu.includes('option.value.startsWith("twitch.channel_points.")'),
    "Channel Points needs a specific category match before generic channel");
});


test("right-click action picker supports keyboard navigation and nested expansion", () => {
  const menuStart = dashboard.indexOf("const openActionContextMenu=");
  const menuEnd = dashboard.indexOf("const selected=()=>", menuStart);
  const menu = dashboard.slice(menuStart, menuEnd);
  assert.ok(menu.includes('ev.key==="ArrowDown"'), "ArrowDown must move through menu items");
  assert.ok(menu.includes('ev.key==="ArrowUp"'), "ArrowUp must move through menu items");
  assert.ok(menu.includes('ev.key==="Home"') && menu.includes('ev.key==="End"'),
    "Home and End must jump to menu boundaries");
  assert.ok(menu.includes('ev.key==="ArrowRight"') && menu.includes('ev.key==="ArrowLeft"'),
    "arrow keys must open and close nested categories");
  assert.ok(menu.includes('ev.key==="Escape"'), "Escape must close the picker");
});

test("right-click picker search includes nested subcategory labels", () => {
  const menuStart = dashboard.indexOf("const openActionContextMenu=");
  const menuEnd = dashboard.indexOf("const selected=()=>", menuStart);
  const menu = menuStart >= 0 && menuEnd > menuStart ? dashboard.slice(menuStart, menuEnd) : "";
  assert.notEqual(menu, "", "action context menu must be discoverable");
  assert.ok(menu.includes("flatMap(([subcategory,items])=>items.filter(option=>"),
    "category visibility must account for matching subcategory names");
  assert.ok(menu.includes("+subcategory).toLocaleLowerCase().includes(query)"),
    "nested labels must participate in search matching");
});

test("Escape from the Actions context picker restores focus to its source select", () => {
  const menuStart = dashboard.indexOf("const openActionContextMenu=");
  const menuEnd = dashboard.indexOf("const selected=()=>", menuStart);
  const menu = menuStart >= 0 && menuEnd > menuStart ? dashboard.slice(menuStart, menuEnd) : "";
  assert.notEqual(menu, "", "action context menu must be discoverable");
  assert.ok(menu.includes('if(ev.key==="Escape"){ev.preventDefault();closeActionContextMenu();picker.focus();return}'),
    "Escape must return keyboard focus to the trigger/sub-action select");
});

test("adding a sub-action moves keyboard focus to the newly rendered step", () => {
  const appendStart = dashboard.indexOf("const appendStep=");
  const appendEnd = dashboard.indexOf("const recordRecentType=", appendStart);
  const append = appendStart >= 0 && appendEnd > appendStart ? dashboard.slice(appendStart, appendEnd) : "";
  assert.ok(append.includes("return item;"), "appendStep must return the created step identity");
  const addHandler = dashboard.indexOf('byId("actions-add-step").addEventListener("click"');
  const addEnd = dashboard.indexOf('byId("actions-add-group").addEventListener("click"', addHandler);
  const handler = addHandler >= 0 && addEnd > addHandler ? dashboard.slice(addHandler, addEnd) : "";
  assert.ok(handler.includes("requestAnimationFrame"), "focus should wait until the editor rerender completes");
  assert.ok(handler.includes('node.dataset.stepId===added.id'), "focus must target the newly added step, not an existing row");
  assert.ok(handler.includes("heading?.focus()"), "the new step heading must receive focus");
});

test("duplicating a trigger moves keyboard focus to the new trigger", () => {
  const triggerStart = dashboard.indexOf("a.triggers.forEach((trigger,index)=>");
  const triggerEnd = dashboard.indexOf("const renderSteps=", triggerStart);
  const triggerEditor = triggerStart >= 0 && triggerEnd > triggerStart
    ? dashboard.slice(triggerStart, triggerEnd)
    : "";
  assert.notEqual(triggerEditor, "", "trigger editor block must be discoverable");
  assert.ok(triggerEditor.includes("heading.dataset.triggerId=trigger.id"),
    "trigger headings must expose their stable identity for focus restoration");
  assert.ok(triggerEditor.includes("target?.focus()"),
    "duplicating a trigger must focus the newly inserted trigger heading");
  assert.ok(triggerEditor.includes("copy.id"),
    "focus restoration must target the duplicated trigger, not the original");
});

test("reordering a trigger restores focus to that trigger", () => {
  const triggerStart = dashboard.indexOf("a.triggers.forEach((trigger,index)=>");
  const triggerEnd = dashboard.indexOf("const renderSteps=", triggerStart);
  const triggerEditor = triggerStart >= 0 && triggerEnd > triggerStart
    ? dashboard.slice(triggerStart, triggerEnd)
    : "";
  assert.ok(triggerEditor.includes("node.dataset.triggerId===trigger.id"),
    "trigger move controls must restore focus by stable trigger identity");
  assert.ok(triggerEditor.includes("requestAnimationFrame"),
    "trigger focus restoration must wait until after rerender");
});

test("trigger headings support keyboard reordering with focus retention", () => {
  const triggerStart = dashboard.indexOf("a.triggers.forEach((trigger,index)=>");
  const triggerEnd = dashboard.indexOf("const renderSteps=", triggerStart);
  const triggerEditor = triggerStart >= 0 && triggerEnd > triggerStart
    ? dashboard.slice(triggerStart, triggerEnd)
    : "";
  assert.ok(triggerEditor.includes('heading.setAttribute("aria-keyshortcuts","ArrowUp ArrowDown")'),
    "trigger heading must advertise supported reorder shortcuts");
  assert.ok(triggerEditor.includes('event.key!=="ArrowUp"&&event.key!=="ArrowDown"'),
    "trigger heading must handle ArrowUp and ArrowDown");
  assert.ok(triggerEditor.includes("a.triggers[destination]"),
    "keyboard movement must reorder the trigger list");
  assert.ok(triggerEditor.includes("dataset.triggerId===trigger.id") && triggerEditor.includes("?.focus()"),
    "keyboard movement must restore focus to the moved trigger");
});


test("bulk duplication snapshots selected parents before processing nested descendants", () => {
  const start = dashboard.indexOf("const bulkOperate=");
  const end = dashboard.indexOf("const bindBulkControls=", start);
  const bulk = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(bulk, "", "bulk operation handler must be discoverable");
  const duplicate = bulk.indexOf('if(operation==="duplicate"){');
  const clone = bulk.indexOf('regenerateClipboardIds(JSON.parse(JSON.stringify(item)),kind)', duplicate);
  const nested = bulk.indexOf('if(kind==="subaction")originals.forEach(item=>', duplicate);
  assert.ok(duplicate >= 0 && clone > duplicate && nested > clone,
    "selected parent copies must be cloned before nested selected descendants are duplicated");
  assert.ok(bulk.includes('items.splice(at+1,0,copy)'),
    "each selected item must be duplicated in its own sibling collection");
  assert.ok(bulk.includes('if(kind==="subaction")originals.forEach(item=>{if(Array.isArray(item.children))process(item.children);if(Array.isArray(item.else_children))process(item.else_children)});'),
    "nested descendants must still be duplicated in their original parent after the parent copy is made");
  assert.ok(bulk.includes('    return;\n   }'),
    "the duplicate branch must finish before non-duplicate operations run");
});


test("rendering the selected action prunes stale bulk selections", () => {
  const start = dashboard.indexOf("const renderDetail=");
  const end = dashboard.indexOf("a.triggers.forEach((trigger,index)=>", start);
  const render = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(render, "", "action detail renderer must be discoverable");
  assert.ok(render.includes('new Set(collectIds(a.triggers,"trigger",[]))'),
    "trigger selections must be reconciled against the selected action's live trigger IDs");
  assert.ok(render.includes('state.selectedTriggerIds.forEach(id=>{if(!liveTriggers.has(id))state.selectedTriggerIds.delete(id)})'),
    "removed triggers must not leave stale bulk selection IDs behind");
  assert.ok(render.includes("pruneSubactionSelections(a)"),
    "removed nested sub-actions must be pruned before bulk controls are refreshed");
  assert.ok(render.indexOf("pruneSubactionSelections(a)") < render.indexOf("refreshBulkControls()"),
    "bulk controls must use the reconciled selection state");
});


test("bulk selection controls reflect available and selected rows", () => {
  const start = dashboard.indexOf("const refreshBulkControls=");
  const end = dashboard.indexOf("const toggleBulkSelection=", start);
  const controls = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(controls, "", "bulk selection control refresher must be discoverable");
  assert.ok(controls.includes('const ids=action?collectIds(kind==="trigger"?action.triggers:action.subactions,kind,[]):[]'),
    "bulk selection totals must include nested sub-actions and live triggers");
  assert.ok(controls.includes('selectAll.disabled=!action||total===0||allSelected'),
    "select-all must be disabled when there are no rows or every row is already selected");
  assert.ok(controls.includes('clear.disabled=!action||count===0'),
    "clear-selection must be disabled when no rows are selected");
  assert.ok(controls.includes('"Select all ("+total+")"') && controls.includes('"Clear selection ("+count+")"'),
    "selection controls must expose live row and selection counts");
});


test("bulk select and clear preserve focus on the next available control", () => {
  const start = dashboard.indexOf("const bindBulkControls=");
  const end = dashboard.indexOf("const regenerateClipboardIds=", start);
  const controls = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(controls, "", "bulk control bindings must be discoverable");
  assert.ok(controls.includes('renderDetail();requestAnimationFrame(()=>byId("actions-"+kind+"-clear-selection")?.focus())'),
    "select-all must move focus to the enabled clear-selection control after rerender");
  assert.ok(controls.includes('selectionSet(kind).clear();renderDetail();requestAnimationFrame(()=>byId("actions-"+kind+"-select-all")?.focus())'),
    "clear-selection must return focus to select-all after rerender");
});


test("bulk operations restore keyboard focus after clearing selection", () => {
  const start = dashboard.indexOf("const bulkOperate=");
  const end = dashboard.indexOf("const bindBulkControls=", start);
  const bulk = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(bulk, "", "bulk operation handler must be discoverable");
  assert.ok(bulk.includes('requestAnimationFrame(()=>{const selectAll=byId("actions-"+kind+"-select-all")'),
    "bulk operations must restore focus after rerendering");
  assert.ok(bulk.includes('if(selectAll&&!selectAll.disabled){selectAll.focus();return}'),
    "focus should return to Select all when rows remain");
  assert.ok(bulk.includes('list.tabIndex=-1;list.focus()'),
    "focus should move to the relevant list when no rows remain");
});

test("sub-action move buttons restore focus to the moved step after rerender", () => {
  const start = dashboard.indexOf('const controls=make("div");const up=make("button","↑"');
  const end = dashboard.indexOf('duplicate.addEventListener("click"', start);
  const controls = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(controls, "", "sub-action move controls must be discoverable");
  assert.ok(controls.includes('requestAnimationFrame(()=>Array.from(document.querySelectorAll(".native-subaction-heading")).find(node=>node.dataset.stepId===step.id)?.focus())'),
    "both move buttons must restore focus to the moved step by stable ID");
});

test("dragging a sub-action restores focus to the moved step", () => {
  const start = dashboard.indexOf('row.addEventListener("drop"');
  const end = dashboard.indexOf('row.append(dragHandle)', start);
  const drop = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(drop, "", "sub-action drag/drop handler must be discoverable");
  assert.ok(drop.includes('dataset.stepId===moved.id)?.focus()'),
    "drag/drop must restore focus to the moved step using its stable ID");
});

test("duplicating a sub-action restores focus to the new copy", () => {
  const start = dashboard.indexOf('duplicate.addEventListener("click",()=>{');
  const end = dashboard.indexOf('remove.addEventListener("click"', start);
  const duplicate = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(duplicate, "", "sub-action duplicate handler must be discoverable");
  assert.ok(duplicate.includes('dataset.stepId===clone.id)?.focus()'),
    "the new copy must receive focus by its regenerated stable ID after rerender");
});

test("deleting a sub-action restores focus to a sibling, parent, or list", () => {
  const start = dashboard.indexOf('remove.addEventListener("click",()=>{const nextFocusId=');
  const end = dashboard.indexOf('const enabled=make("input")', start);
  const remove = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(remove, "", "sub-action delete handler must be discoverable");
  assert.ok(remove.includes('items[index+1]?.id||items[index-1]?.id||parentStepId'),
    "deletion should prefer the next sibling, previous sibling, then parent");
  assert.ok(remove.includes('target.focus();return'),
    "focus should return to a surviving sibling or parent");
  assert.ok(remove.includes('byId("actions-subactions")') && remove.includes('list.tabIndex=-1;list.focus()'),
    "deleting the last top-level item should focus the sub-action list");
  assert.ok(dashboard.includes('const renderSteps=(items,depth=0,parentStepId=null)=>'),
    "recursive rendering must retain the parent ID for empty nested branches");
});

test("deleting a trigger restores focus to a surviving trigger or trigger list", () => {
  const start = dashboard.indexOf('remove.addEventListener("click",()=>{const nextFocusId=a.triggers[index+1]?.id');
  const end = dashboard.indexOf('actions.append(testMatch,apply)', start);
  const remove = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(remove, "", "trigger delete handler must be discoverable");
  assert.ok(remove.includes('node.dataset.triggerId===nextFocusId'),
    "deletion should focus the next or previous trigger by stable ID");
  assert.ok(remove.includes('target.focus();return'),
    "a surviving trigger should receive focus after rerender");
  assert.ok(remove.includes('byId("actions-triggers")') && remove.includes('list.tabIndex=-1;list.focus()'),
    "deleting the final trigger should focus the trigger list");
});

test("Native Actions rows support keyboard copy cut and paste", () => {
  const start = dashboard.indexOf('const findEditorItemLocation=(items,id,kind)=>');
  const end = dashboard.indexOf('bindBulkControls("trigger")', start);
  const shortcuts = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(shortcuts, "", "row keyboard shortcut handler must be discoverable");
  assert.ok(shortcuts.includes('event.key.toLowerCase()') && shortcuts.includes('["c","x","v"]'),
    "Ctrl/Cmd+C, X and V should be handled");
  assert.ok(shortcuts.includes('findEditorItemLocation(item.children,id,kind)') &&
    shortcuts.includes('findEditorItemLocation(item.else_children,id,kind)'),
    "nested sub-actions in true and else branches must resolve to their sibling collection");
  assert.ok(shortcuts.includes('copyEditorItem(kind,location.item,location.items,location.index,key==="x")'),
    "copy and cut should use the existing clipboard model");
  assert.ok(shortcuts.includes('pasteEditorItem(kind,location.items,location.index+1)'),
    "paste should insert after the focused row");
  assert.ok(shortcuts.includes('target?.isContentEditable') &&
    shortcuts.includes('/^(INPUT|TEXTAREA|SELECT)$/'),
    "shortcuts must not hijack text fields or editable controls");
  assert.ok(shortcuts.includes('node.dataset[dataKey]===pasted.id'),
    "paste should focus the newly inserted row");
});

test("Native Actions clipboard shortcuts work from row action controls", () => {
  assert.ok(dashboard.includes('row.dataset.editorTriggerId=trigger.id'),
    "trigger controls should inherit a stable row identity");
  assert.ok(dashboard.includes('row.dataset.editorStepId=step.id'),
    "sub-action controls should inherit a stable row identity");
  assert.ok(dashboard.includes('target?.closest?.("[data-editor-trigger-id],[data-editor-step-id],[data-trigger-id],.native-subaction-heading")'),
    "keyboard shortcuts should resolve the row when focus is on a nested action control");
  assert.ok(dashboard.includes('heading.dataset.editorTriggerId') &&
    dashboard.includes('heading.dataset.editorStepId'),
    "row-level identities should resolve through the existing clipboard model");
});

test("Native Actions keyboard shortcuts support undo and redo", () => {
  const start = dashboard.indexOf('const findEditorItemLocation=(items,id,kind)=>');
  const end = dashboard.indexOf('bindBulkControls("trigger")', start);
  const shortcuts = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(shortcuts, "", "row keyboard shortcut handler must be discoverable");
  assert.ok(shortcuts.includes('if(key==="z"||key==="y")'), "Ctrl/Cmd+Z and Ctrl/Cmd+Y should be handled");
  assert.ok(shortcuts.includes('if(key==="y"||event.shiftKey)redoDraft();else undoDraft()'),
    "Ctrl/Cmd+Y and Ctrl/Cmd+Shift+Z should redo while Ctrl/Cmd+Z undoes");
  assert.ok(shortcuts.includes('event.preventDefault()'), "handled history shortcuts should prevent browser defaults");
  assert.ok(shortcuts.includes('target?.isContentEditable') && shortcuts.includes('/^(INPUT|TEXTAREA|SELECT)$/'),
    "history shortcuts must leave native text-field editing untouched");
  assert.ok(shortcuts.includes('if(event.shiftKey&&key!=="z")return'),
    "Shift should be accepted only for the redo shortcut");
});

test("categorized Actions picker cleans up viewport listeners when it closes", () => {
  const start = dashboard.indexOf("let actionContextMenuOutsideHandler=null");
  const end = dashboard.indexOf("const openActionContextMenu=", start);
  const lifecycle = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(lifecycle, "", "context menu lifecycle must be discoverable");
  assert.ok(lifecycle.includes("actionContextMenuViewportHandler=null"),
    "closing the menu must release its viewport handler reference");
  assert.ok(lifecycle.includes('window.removeEventListener("resize",actionContextMenuViewportHandler)') &&
    lifecycle.includes('window.removeEventListener("scroll",actionContextMenuViewportHandler,true)'),
    "closing the menu must remove resize and capture-phase scroll listeners");
  const openStart = dashboard.indexOf("const openActionContextMenu=");
  const openEnd = dashboard.indexOf("const selected=()=>", openStart);
  const open = openStart >= 0 && openEnd > openStart ? dashboard.slice(openStart, openEnd) : "";
  assert.ok(open.includes('window.addEventListener("resize",actionContextMenuViewportHandler)') &&
    open.includes('window.addEventListener("scroll",actionContextMenuViewportHandler,true)'),
    "the picker must close if the viewport moves or resizes");
});


function makeDashboardApiQueueHarness() {
  const start = dashboard.indexOf("const API_MAX_CONCURRENT_REQUESTS=4;");
  const end = dashboard.indexOf("async function api(path,options={})", start);
  assert.ok(start >= 0 && end > start, "dashboard API queue implementation must be discoverable");
  const source = dashboard.slice(start, end) + `
    globalThis.queueHarness = {
      acquireApiRequestSlot, releaseApiRequestSlot,
      get active() { return apiActiveRequests; },
      set active(value) { apiActiveRequests = value; },
      get waiting() { return apiRequestWaiters.length; },
    };
  `;
  const context = { AbortController, DOMException, Promise };
  vm.runInNewContext(source, context);
  return context.queueHarness;
}

test("dashboard API queue removes requests that time out before submission", async () => {
  const queue = makeDashboardApiQueueHarness();
  queue.active = 4;
  const controller = new AbortController();
  const waiting = queue.acquireApiRequestSlot(controller.signal);
  assert.equal(queue.waiting, 1);
  controller.abort();
  await assert.rejects(waiting, (error) => error.name === "AbortError");
  assert.equal(queue.waiting, 0, "aborted requests must not remain in the FIFO queue");
  queue.releaseApiRequestSlot();
  assert.equal(queue.active, 3, "cancelled waiters must not retain a concurrency slot");
});

test("dashboard API queue transfers capacity to the next live waiter", async () => {
  const queue = makeDashboardApiQueueHarness();
  queue.active = 4;
  const controller = new AbortController();
  const waiting = queue.acquireApiRequestSlot(controller.signal);
  queue.releaseApiRequestSlot();
  await waiting;
  assert.equal(queue.active, 4, "capacity ownership transfers without changing the active count");
  assert.equal(queue.waiting, 0);
  queue.releaseApiRequestSlot();
  assert.equal(queue.active, 3);
});

test("dashboard API queue rejects an already-aborted request before admission", async () => {
  const queue = makeDashboardApiQueueHarness();
  const controller = new AbortController();
  controller.abort();
  await assert.rejects(queue.acquireApiRequestSlot(controller.signal), (error) => error.name === "AbortError");
  assert.equal(queue.active, 0);
  assert.equal(queue.waiting, 0);
});

test("subscription trigger editor exposes only native Twitch EventSub subscription variants", () => {
  const start = dashboard.indexOf('const subtypeWrap=make("label","Event types (optional; empty means all)")');
  const end = dashboard.indexOf('readConfig=()=>{const result={};', start);
  const editor = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(editor, "", "subscription event selector must be discoverable");
  for (const eventType of [
    "channel.subscribe",
    "channel.subscription.gift",
    "channel.subscription.message",
    "channel.subscription.end",
  ]) {
    assert.ok(editor.includes(JSON.stringify(eventType)), `Missing native subscription event: ${eventType}`);
  }
  for (const unsupported of [
    "channel.subscription.community_gift",
    "channel.subscription.gift_upgrade",
    "channel.subscription.prime_upgrade",
  ]) {
    assert.ok(!editor.includes(JSON.stringify(unsupported)), `Unsupported synthetic event must not be selectable: ${unsupported}`);
  }
  assert.ok(editor.includes("subtype.size=4"), "selector should show all four provider-normalized variants");
});

test("native Twitch chat notification trigger exposes provider notice filters", () => {
  const start = dashboard.indexOf('}else if(trigger.type==="channel.chat.notification"){');
  const end = dashboard.indexOf('}else if(trigger.type==="custom.event"){', start);
  const branch = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(branch, "", "chat notification trigger editor branch must exist");
  for (const noticeType of [
    "sub", "resub", "sub_gift", "community_sub_gift", "gift_paid_upgrade",
    "prime_paid_upgrade", "pay_it_forward", "community_pay_it_forward",
    "shared_chat_sub", "shared_chat_resub", "shared_chat_sub_gift",
    "shared_chat_community_sub_gift", "shared_chat_gift_paid_upgrade",
    "shared_chat_prime_paid_upgrade", "shared_chat_pay_it_forward",
  ]) {
    assert.ok(branch.includes(JSON.stringify(noticeType)), `Missing Twitch notice filter: ${noticeType}`);
  }
  for (const key of ["notice_types", "anonymous", "tier", "is_gift", "is_upgrade",
    "upgrade_type", "subscriber_user_id", "subscriber_user_login", "gifter_user_id",
    "gifter_user_login"]) {
    assert.ok(branch.includes(JSON.stringify(key)), `Missing persisted notice filter: ${key}`);
  }
  assert.ok(branch.includes("readConfig=()=>"), "notification filters must serialize into trigger config");
});

test("native Twitch Cheer trigger editor exposes identity, message and inclusive bit filters", () => {
  for (const fragment of [
    'trigger.type==="channel.cheer"',
    '"broadcaster_user_id"',
    '"broadcaster_user_login"',
    '"user_id"',
    '"user_login"',
    '"user_name"',
    '"minimum_bits"',
    '"maximum_bits"',
    '"message_contains"',
    "Number.isSafeInteger(draft[key])",
    "Minimum bits cannot exceed maximum bits.",
    "Anonymous cheers have no user identity",
    'trigger.type==="channel.cheer"',
  ]) {
    assert.ok(dashboard.includes(fragment), `Missing Cheer trigger editor contract: ${fragment}`);
  }
});

test("chat notification trigger preview reflects selected notice and participant filters", () => {
  const start = dashboard.indexOf('"channel.chat.notification":{broadcaster_user_id:identity.broadcaster_user_id');
  const end = dashboard.indexOf('\n', start);
  const fixture = start >= 0 ? dashboard.slice(start, end) : "";
  assert.notEqual(fixture, "", "chat notification preview fixture must exist");
  for (const fragment of [
    'config.notice_types[0]',
    'config.anonymous===true',
    'config.tier||"1000"',
    'config.is_gift===true',
    'config.is_upgrade===true',
    'config.upgrade_type||undefined',
    'config.subscriber_user_id',
    'config.subscriber_user_login',
    'config.gifter_user_id',
    'config.gifter_user_login',
  ]) {
    assert.ok(fixture.includes(fragment), `Preview must honor configured filter: ${fragment}`);
  }
});

test("Native Guest Star trigger editor exposes router-supported lifecycle and settings filters", () => {
  const start = dashboard.indexOf('}else if(trigger.type==="channel.guest_star"){');
  const end = dashboard.indexOf('}else if(trigger.type==="custom.event"){', start);
  const branch = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(branch, "", "Guest Star trigger editor branch must exist");
  for (const fragment of [
    '"begin"', '"end"', '"guest.update"', '"settings.update"',
    '"session_id"', '"guest_user_id"', '"guest_user_name"', '"state"', '"slot_id"',
    '"group_layout"', '"slot_count"', '"is_moderator_send_live_enabled"',
    '"is_browser_source_audio_enabled"', "Number.isSafeInteger(draft.slot_count)",
  ]) assert.ok(branch.includes(fragment), `Missing Guest Star editor contract: ${fragment}`);
});

test("Guest Star trigger preview builds provider-shaped lifecycle, guest and settings events", () => {
  for (const fragment of [
    '"channel.guest_star":"channel.guest_star_session.begin"',
    'selected==="guest.update"?"channel.guest_star_guest.update"',
    'selected==="settings.update"',
    'if(trigger.type==="channel.guest_star")',
    'guest_user_id:config.guest_user_id||"sample-guest"',
    'group_layout:config.group_layout||"tiled"',
    'started_at:"2026-12-30T12:00:00Z"',
    'ended_at:"2026-12-30T13:00:00Z"',
  ]) assert.ok(dashboard.includes(fragment), `Missing Guest Star preview contract: ${fragment}`);
});

test("Native Shared Chat trigger editor exposes participant and host filters", () => {
  const start = dashboard.indexOf('}else if(trigger.type==="channel.shared_chat"){');
  const end = dashboard.indexOf('}else if(trigger.type==="channel.guest_star"){', start);
  const branch = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(branch, "", "Shared Chat editor branch must exist");
  for (const fragment of [
    '"begin"', '"update"', '"end"', '"host_broadcaster_user_id"',
    '"host_broadcaster_user_login"', '"host_broadcaster_user_name"',
    '"participant_user_id"', '"participant_user_login"', '"participant_user_name"',
    '"minimum_participants"', "Number.isSafeInteger(draft.minimum_participants)",
  ]) assert.ok(branch.includes(fragment), `Missing Shared Chat filter: ${fragment}`);
});

test("Shared Chat trigger preview emits participant lists only for active sessions", () => {
  for (const fragment of [
    'eventType="channel.shared_chat."+config.event_types[0]',
    'if(trigger.type==="channel.shared_chat")',
    'participants,...(eventType==="channel.shared_chat.begin"',
    'if(eventType==="channel.shared_chat.end")delete data.participants',
    'config.participant_user_id||"sample-participant"',
    'config.host_broadcaster_user_id||"sample-host"',
  ]) assert.ok(dashboard.includes(fragment), `Missing Shared Chat preview behavior: ${fragment}`);
});

test("Native Shoutout trigger editor exposes directional identity and viewer filters", () => {
  const start = dashboard.indexOf('}else if(trigger.type==="channel.shoutout"){');
  const end = dashboard.indexOf('}else if(trigger.type==="channel.shared_chat"){', start);
  const branch = start >= 0 && end > start ? dashboard.slice(start, end) : "";
  assert.notEqual(branch, "", "Shoutout editor branch must exist");
  for (const fragment of [
    '"create"', '"receive"', '"from_broadcaster_user_id"', '"from_broadcaster_user_login"',
    '"from_broadcaster_user_name"', '"to_broadcaster_user_id"', '"to_broadcaster_user_login"',
    '"to_broadcaster_user_name"', '"moderator_user_id"', '"moderator_user_login"',
    '"moderator_user_name"', '"minimum_viewers"', '"maximum_viewers"',
    "Number.isSafeInteger(draft[key])", "Minimum viewers cannot exceed maximum viewers.",
  ]) assert.ok(branch.includes(fragment), `Missing Shoutout editor contract: ${fragment}`);
});

test("Shoutout preview preserves create and receive event direction", () => {
  for (const fragment of [
    'eventType="channel.shoutout."+config.event_types[0]',
    'if(eventType==="channel.shoutout.receive")data=',
    'from_broadcaster_user_id:config.from_broadcaster_user_id',
    'to_broadcaster_user_id:config.to_broadcaster_user_id',
    'moderator_user_id:config.moderator_user_id',
  ]) assert.ok(dashboard.includes(fragment), `Missing directional Shoutout preview: ${fragment}`);
});

test("Dedicated Twitch subscription gift triggers expose their supported configuration", () => {
  const source = dashboard;
  const gift = source.slice(source.indexOf('trigger.type==="channel.subscription.gift_subscription"'), source.indexOf('trigger.type==="channel.subscription.gift_bomb"'));
  const bomb = source.slice(source.indexOf('trigger.type==="channel.subscription.gift_bomb"'), source.indexOf('trigger.type==="channel.subscription.pay_it_forward"'));
  const forward = source.slice(source.indexOf('trigger.type==="channel.subscription.pay_it_forward"'), source.indexOf('trigger.type==="channel.reward_redemption"'));
  for (const key of ["recipient_user_id", "recipient_user_login", "recipient_user_name", "tier"]) assert.ok(gift.includes(key), key);
  for (const key of ["gifter_user_id", "gifter_user_login", "gifter_user_name", "minimum_gifts", "maximum_gifts", "tier"]) assert.ok(bomb.includes(key), key);
  assert.match(gift, /is_gift=true/);
  assert.match(bomb, /channel\.subscription\.gift/);
  assert.match(forward, /Pay It Forward/);
});

test("Native moderation role and suspicious-user triggers expose router-supported filters", () => {
  for (const [type, keys] of [
    ["channel.suspicious_user", ["event_types", "low_trust_status", "user_id", "user_login", "message_contains", "classification", "classifications_any", "classifications_all", "classifications_none", "ban_evasion_evaluation"]],
    ["channel.shield_mode", ["event_types", "moderator_user_id", "moderator_user_login", "moderator_user_name"]],
    ["channel.moderator", ["event_types", "user_id", "user_login", "user_name"]],
    ["channel.vip", ["event_types", "user_id", "user_login", "user_name"]],
  ]) {
    const start = dashboard.indexOf('trigger.type==="'+type+'"');
    assert.notEqual(start, -1, "Missing editor branch for "+type);
    const end = dashboard.indexOf('}else if(', start + 20);
    const branch = dashboard.slice(start, end === -1 ? dashboard.length : end);
    for (const key of keys) assert.ok(branch.includes(key), type+" missing "+key);
  }
  assert.match(dashboard, /active_monitoring/);
  assert.match(dashboard, /classifications_any/);
  assert.match(dashboard, /manually_added.*ban_evader.*banned_in_shared_channel/);
  assert.match(dashboard, /new Set\(values\)\.size!==values\.length/);
  assert.match(dashboard, /ban_evader/);
  assert.match(dashboard, /suspiciousMessageOnlyWrap\.hidden=/);
  assert.match(dashboard, /messageFiltersEnabled/);
  assert.match(dashboard, /ban_evasion_evaluation/);
  assert.match(dashboard, /moderator_user_id:moderatorId/);
  assert.match(dashboard, /actor_id:trigger\.type==="channel\.suspicious_user"/);
  assert.match(dashboard, /config\.channel_id\|\|\(trigger\.type==="channel\.suspicious_user"\?"100"/);
  assert.match(dashboard, /eventType==="channel\.suspicious_user\.update"/);
  assert.match(dashboard, /Shield Mode activated/);
  assert.match(dashboard, /Moderator added/);
  assert.match(dashboard, /VIP removed/);
});

test("Native moderation trigger previews honor configured lifecycle and matching filters", () => {
  const previewStart = dashboard.indexOf("const typeMap=", dashboard.indexOf("const preview"));
  const previewEnd = dashboard.indexOf("if(trigger.type===\"channel.ad_break.begin\")", previewStart);
  assert.ok(previewStart >= 0 && previewEnd > previewStart, "preview builder should be discoverable");
  const preview = dashboard.slice(previewStart, previewEnd);
  assert.match(preview, /\["channel\.moderator","channel\.vip","channel\.shield_mode","channel\.suspicious_user"\]\.includes\(trigger\.type\)/);
  assert.match(preview, /eventType=trigger\.type\+"\."+config\.event_types\[0\]/);
  assert.match(preview, /eventType==="channel\.shield_mode\.end"\?\{ended_at:/);
  assert.match(preview, /low_trust_status:config\.low_trust_status\|\|"active_monitoring"/);
  assert.match(preview, /config\.classifications_any/);
  assert.match(preview, /config\.classifications_all/);
  assert.match(preview, /config\.classifications_none/);
});

test("Unban, warning and chat-clear previews use configured native EventSub variants", () => {
  const previewStart = dashboard.indexOf("const typeMap=", dashboard.indexOf("const preview"));
  const previewEnd = dashboard.indexOf("if(trigger.type===\"channel.ad_break.begin\")", previewStart);
  assert.ok(previewStart >= 0 && previewEnd > previewStart, "preview builder should be discoverable");
  const preview = dashboard.slice(previewStart, previewEnd);
  assert.match(preview, /\["channel\.chat\.clear","channel\.warning","channel\.unban_request"\]\.includes\(trigger\.type\)/);
  assert.match(preview, /eventType=config\.event_types\[0\]/);
  assert.match(preview, /eventType==="channel\.unban_request\.resolve"\?\{status:"approved",resolution_text:/);
  assert.match(preview, /eventType==="channel\.warning\.acknowledge"\?\{\}/);
  assert.match(preview, /eventType==="channel\.chat\.clear_user_messages"\?\{target_user_id:/);
});
 
test("Chat message moderation previews honor held and decision-updated EventSub variants", () => {
  const previewStart = dashboard.indexOf("const typeMap=", dashboard.indexOf("const preview"));
  const previewEnd = dashboard.indexOf("if(trigger.type===\"channel.ad_break.begin\")", previewStart);
  assert.ok(previewStart >= 0 && previewEnd > previewStart, "preview builder should be discoverable");
  const preview = dashboard.slice(previewStart, previewEnd);
  assert.match(preview, /trigger\.type==="channel\.chat\.message_moderation"&&Array\.isArray\(config\.event_types\)/);
  assert.match(preview, /eventType==="channel\.chat\.user_message_update"\?\{status:config\.status\|\|"approved"\}:\{\}/);
});
 
test("Chat settings preview reflects configured boolean and duration filters", () => {
  const previewStart = dashboard.indexOf("const typeMap=", dashboard.indexOf("const preview"));
  const previewEnd = dashboard.indexOf("if(trigger.type===\"channel.ad_break.begin\")", previewStart);
  assert.ok(previewStart >= 0 && previewEnd > previewStart, "preview builder should be discoverable");
  const preview = dashboard.slice(previewStart, previewEnd);
  assert.match(preview, /emote_mode:config\.emote_mode\?\?false/);
  assert.match(preview, /follower_mode_duration_minutes:config\.follower_mode_duration_minutes\?\?null/);
  assert.match(preview, /slow_mode_wait_time_seconds:config\.slow_mode_wait_time_seconds\?\?null/);
  assert.match(preview, /non_moderator_chat_delay_duration_seconds:config\.non_moderator_chat_delay_duration_seconds\?\?null/);
});

test("Native AutoMod hold and update triggers expose supported filters and valid previews", () => {
  const editorStart = dashboard.indexOf('else if(["twitch.automod.message.hold","twitch.automod.message.update"].includes(trigger.type))');
  const editorEnd = dashboard.indexOf('else if(trigger.type==="channel.chat_settings")', editorStart);
  assert.ok(editorStart >= 0 && editorEnd > editorStart, "AutoMod trigger editor should be present");
  const editor = dashboard.slice(editorStart, editorEnd);
  for (const key of ["broadcaster_user_id","broadcaster_user_login","user_id","user_login","user_name","message_contains","message_equals","message_starts_with","message_ends_with","message_not_contains"]) assert.ok(editor.includes(key), key+" filter should be exposed");
  assert.match(editor, /trigger\.type==="twitch\.automod\.message\.hold"/);
  assert.match(editor, /result\.category=draft\.category\.trim\(\)/);
  assert.match(editor, /result\.level=draft\.level/);
  assert.match(editor, /result\.status=draft\.status/);
  const previewStart = dashboard.indexOf("const typeMap=", dashboard.indexOf("const preview"));
  const previewEnd = dashboard.indexOf("if(trigger.type===\"channel.ad_break.begin\")", previewStart);
  const preview = dashboard.slice(previewStart, previewEnd);
  assert.match(preview, /held_at:"2026-12-27T12:00:00Z",message_id:"sample-automod-message",message:\{text:config\.message_contains\|\|"Sample held message",fragments:\[\]\},level:config\.level\?\?50,category:config\.category\|\|"sexuality"/);
  assert.match(preview, /"twitch\.automod\.message\.update":\{\.\.\.identity,message_id:"sample-automod-message",message:\{text:config\.message_contains\|\|"Sample reviewed message",fragments:\[\]\},status:config\.status\|\|"approved"\}/);
});

test("Sub-counter rollover trigger editor and preview preserve local event contract", () => {
  const editorStart = dashboard.indexOf('else if(trigger.type==="sub_counter.rollover")');
  const editorEnd = dashboard.indexOf('else if(trigger.type==="custom.event")', editorStart);
  assert.ok(editorStart >= 0 && editorEnd > editorStart, "Sub-counter rollover editor should be present");
  const editor = dashboard.slice(editorStart, editorEnd);
  for (const key of ["channel_id","account_id","minimum_crossings","maximum_crossings","minimum_rollover_count"]) assert.ok(editor.includes(key), key+" should be configurable");
  assert.match(editor, /Number\.isSafeInteger\(draft\[key\]\)/);
  assert.match(editor, /result\.minimum_crossings>result\.maximum_crossings/);
  const previewStart = dashboard.indexOf('const actions=make("div");const copyTrigger');
  const previewEnd = dashboard.indexOf('const invokeManual=', previewStart);
  const preview = dashboard.slice(previewStart, previewEnd);
  assert.match(preview, /"sub_counter\.rollover":"sub_counter\.rollover"/);
  assert.match(preview, /if\(trigger\.type==="sub_counter\.rollover"\)data=\{channel_id:config\.channel_id\|\|"sample-channel",count:/);
  assert.match(preview, /provider:trigger\.type==="sub_counter\.rollover"\?"local"/);
});

test("Native Twitch charity campaign lookup exposes broadcaster and output configuration", () => {
  const start = dashboard.indexOf('else if(step.type==="twitch.charity.campaign.get")');
  const end = dashboard.indexOf('else if(step.type==="twitch.channel.goals")', start);
  assert.ok(start >= 0 && end > start, "Charity campaign lookup editor should be present");
  const editor = dashboard.slice(start, end);
  assert.match(editor, /broadcaster\.maxLength=32/);
  assert.match(editor, /variable_name:variable/);
  assert.match(editor, /twitchCharityCampaign/);
  assert.match(editor, /campaign read permission/i);
  assert.match(editor, /\[0-9\]\{1,32\}/);
});


test("native action editor IDs work on non-secure LAN HTTP origins", () => {
  const helperLine = dashboard.split("\\n").find(line => line.startsWith("const createDashboardId="));
  assert.ok(helperLine, "dashboard ID helper should be defined before the action editor");
  const insecureContextId = vm.runInNewContext(`${helperLine}; createDashboardId()`, {
    window: { crypto: undefined }, Uint8Array, Math,
  });
  assert.match(insecureContextId, /^[0-9a-f]{32}$/);
  const secureContextId = vm.runInNewContext(`${helperLine}; createDashboardId()`, {
    window: { crypto: { getRandomValues: bytes => bytes.fill(0xab) } }, Uint8Array, Math,
  });
  assert.equal(secureContextId, "ab".repeat(16));
  assert.doesNotMatch(dashboard, /crypto\\.randomUUID/);
});
