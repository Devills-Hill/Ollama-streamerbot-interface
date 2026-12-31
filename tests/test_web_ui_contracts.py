"""Static UI contract checks for the V1.1 dashboard controls and accessibility hooks."""
from pathlib import Path
import re
import unittest


class WebUIContractTests(unittest.TestCase):
    def test_twitch_event_catalog_has_individual_listen_and_react_controls(self):
        source = self.event_subscriptions_js
        index = (Path(__file__).resolve().parents[1] / "web/index.html").read_text(encoding="utf-8")
        events = ["ChatMessage","Cheer","CoinCheer","Follow","GiftBomb","GiftPaidUpgrade","GiftSub","GoalEnd","HypeChat","HypeChatLevel","HypeTrainEnd","HypeTrainLevelUp","HypeTrainStart","HypeTrainUpdate","ModeratorAdded","ModeratorRemoved","Modiversary","Raid","RaidStart","ReSub","StreamOffline","StreamOnline","Sub","UpcomingAd","UserBanned","UserTimedOut","UserUnbanned","UserUntimedOut","VipAdded","WatchStreak"]
        for event in events:
            self.assertIn('"' + event + '"', source)
        self.assertIn("const BUILTIN_TWITCH_EVENTS", source)
        self.assertIn('data-control="subscription"', source)
        self.assertIn('data-control="response"', source)
        self.assertIn("const legacySaved=", source)
        self.assertIn('event-subscriptions.js?v=20261230-twitch-event-inventory-1', index)
        self.assertIn('"Twitch":' + "[\"ChatMessage\",\"Cheer\",\"CoinCheer\",\"Follow\",\"GiftBomb\",\"GiftPaidUpgrade\",\"GiftSub\",\"GoalEnd\",\"HypeChat\",\"HypeChatLevel\",\"HypeTrainEnd\",\"HypeTrainLevelUp\",\"HypeTrainStart\",\"HypeTrainUpdate\",\"ModeratorAdded\",\"ModeratorRemoved\",\"Modiversary\",\"Raid\",\"RaidStart\",\"ReSub\",\"StreamOffline\",\"StreamOnline\",\"Sub\",\"UpcomingAd\",\"UserBanned\",\"UserTimedOut\",\"UserUnbanned\",\"UserUntimedOut\",\"VipAdded\",\"WatchStreak\"]", index)

    def test_native_action_editor_uses_complete_executable_capability_inventory(self):
        self.assertIn("nativeActionCapabilitiesUnavailable", self.app_js)
        self.assertIn("result.runtime_available!==true", self.app_js)
        self.assertIn("Array.isArray(result.executable_types)", self.app_js)
        self.assertIn("new Set(result.executable_types)", self.app_js)
        self.assertNotIn("new Set(result.registered_types)", self.app_js)
        webapp = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('"engine_native_types": [], "executable_types": []', webapp)
        self.assertIn('"runtime_available": False', webapp)
        index_html = (Path(__file__).resolve().parents[1] / "web/index.html").read_text(encoding="utf-8")
        self.assertIn("app.js?v=v2.0-native-action-capabilities-20261229-1", index_html)

    def test_native_twitch_recovery_worker_health_is_cache_busted_and_rendered(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web/assets/js/native-twitch-health.js").read_text(encoding="utf-8")
        self.assertIn("health.subscription_recovery_worker", source)
        self.assertIn("Optional recovery worker errors", source)
        self.assertIn("Last optional recovery worker error", source)
        self.assertIn("recoveryWorker.errors", source)
        self.assertIn("recoveryWorker.last_error", source)
        self.assertIn("subscription_recovery_worker: recoveryWorker", source)
        raw_index = (root / "web/index.html").read_text(encoding="utf-8")
        self.assertIn("native-twitch-health.js?v=20261231-admission-outcome-2", raw_index)

    def test_native_twitch_dashboard_labels_terminal_admission_rejection(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web/assets/js/native-twitch-health.js").read_text(encoding="utf-8")
        adapter = (root / "twitch_provider_adapter.py").read_text(encoding="utf-8")
        self.assertIn('terminal_rejection: "Terminal rejection"', source)
        self.assertIn('["EventSub last admission outcome", retryOutcome]', source)
        self.assertIn('"terminal_rejection"', adapter)
        index_html = (root / "web/index.html").read_text(encoding="utf-8")
        self.assertIn("native-twitch-health.js?v=20261231-admission-outcome-2", index_html)

    def test_native_twitch_revocation_validation_matches_adapter_projection(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web/assets/js/native-twitch-health.js").read_text(encoding="utf-8")
        adapter = (root / "twitch_provider_adapter.py").read_text(encoding="utf-8")
        self.assertIn('typeof item.family === "string"', source)
        self.assertIn('typeof item.type === "string"', source)
        self.assertIn('typeof item.status === "string"', source)
        self.assertIn('"type": item.get("type", "")[:160]', adapter)
        self.assertIn('"status": item.get("status", "")[:40]', adapter)
        self.assertIn('"family": item.get("family", "")[:80]', adapter)
        self.assertIn('"recovery_action":', adapter)
        self.assertIn('"resolved": item.get("resolved") is True', adapter)
        self.assertIn('"retry": {', adapter)
        raw_index = (root / "web/index.html").read_text(encoding="utf-8")
        self.assertIn("native-twitch-health.js?v=20261231-admission-outcome-2", raw_index)

    def test_native_twitch_reconciliation_active_states_are_accepted(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web/assets/js/native-twitch-health.js").read_text(encoding="utf-8")
        self.assertIn('"healthy", "degraded", "waiting", "syncing", "stopping", "stopped", "unavailable"', source)
        adapter = (root / "twitch_provider_adapter.py").read_text(encoding="utf-8")
        self.assertIn('state="waiting"', adapter)
        self.assertIn('state="syncing"', adapter)
        raw_index = (root / "web/index.html").read_text(encoding="utf-8")
        self.assertIn("native-twitch-health.js?v=20261231-admission-outcome-2", raw_index)

    def test_twitch_reconciliation_dashboard_ignores_malformed_nested_records(self):
        source = (Path(__file__).resolve().parents[1] / "web/assets/js/commands-redeems.js").read_text(encoding="utf-8")
        self.assertIn('const isRecord=value=>value!==null&&typeof value==="object"&&!Array.isArray(value)', source)
        self.assertIn('const result=isRecord(snapshot.last_result)?snapshot.last_result:{}', source)
        self.assertIn('if(!isRecord(item))return;', source)
        self.assertIn('typeof code==="string"&&Object.prototype.hasOwnProperty.call(partialLabels,code)', source)

    def test_twitch_reconciliation_dashboard_marks_missing_health_as_degraded(self):
        source = (Path(__file__).resolve().parents[1] / "web/assets/js/commands-redeems.js").read_text(encoding="utf-8")
        self.assertIn('Array.isArray(snapshot)){node.textContent="Twitch redemption reconciliation health unavailable."', source)
        self.assertIn('node.dataset.health="degraded"', source)
        self.assertIn('node.setAttribute("aria-label",node.textContent)', source)
        self.assertIn('state==="unknown"?"degraded"', source)

    def test_twitch_reconciliation_dashboard_formats_run_timestamps_safely(self):
        source = (Path(__file__).resolve().parents[1] / "web/assets/js/commands-redeems.js").read_text(encoding="utf-8")
        self.assertIn('new Intl.DateTimeFormat(undefined,{dateStyle:"medium",timeStyle:"short"})', source)
        self.assertIn('Number.isNaN(date.getTime())?"unknown"', source)
        self.assertIn('" · last run: "+lastRun', source)
        self.assertIn('state==="stopping"?"degraded":"pending"', source)

    def test_twitch_reconciliation_dashboard_exposes_recovery_issues(self):
        source = (Path(__file__).resolve().parents[1] / "web/assets/js/commands-redeems.js").read_text(encoding="utf-8")
        self.assertIn("issueLabels={overflow_recovery:", source)
        self.assertIn('item.reason)?reasons[item.reason]:"unknown"', source)
        self.assertIn('shutdown_requested:"stopped for shutdown"', source)
        self.assertIn('backpressured:"consumer backpressured"', source)
        self.assertIn('callback_error:"consumer callback failed"', source)
        self.assertIn('retry_in_progress:"retry already in progress"', source)
        self.assertIn('batch_limit:"batch limit reached"', source)
        self.assertIn('const warning=issues.length?', source)
        self.assertIn('const recoveryDetail=recovery.length?', source)
        self.assertIn('count(item.recovered)+" recovered / "+count(item.checked)', source)
        self.assertIn('count(item.retried)+" retried / "+count(item.pending)', source)
        self.assertIn('item.partial===true?" · partial": ""', source)
        self.assertIn('partialLabels={history_window_limited:', source)
        self.assertIn('const partialDetail=partialReasons.length?', source)

    def test_core_text_transform_is_available_in_native_action_palette(self):
        self.assertIn('value="core.text.transform"', self.html)
        self.assertIn("Core · Transform text variable", self.html)

    def test_core_text_replace_is_available_in_native_action_palette(self):
        self.assertIn('value="core.text.replace"', self.index_html)
        self.assertIn('value="core.text.split"', self.index_html)
        self.assertIn('value="core.text.join"', self.index_html)
        self.assertIn('value="core.text.contains"', self.index_html)
        self.assertIn('value="core.text.length"', self.index_html)
        self.assertIn('value="core.text.slice"', self.index_html)
        self.assertIn('value="core.text.starts-with"', self.index_html)
        self.assertIn('value="core.text.ends-with"', self.index_html)
        self.assertIn('value="core.text.pad"', self.index_html)
        self.assertIn("Core · Replace text in variable", self.index_html)

    def test_core_text_actions_have_structured_dashboard_editors(self):
        for label in (
            "Text transformation", "Source text variable", "Destination text variable",
            "Find literal text", "Replacement text", "Replace all matches",
            "Case-sensitive matching", "Maximum parts (1–256)", "Destination array variable", "Source array variable",
            "Join delimiter", "Skip empty items", "Destination boolean variable",
            "Text to find", "Destination number variable", "Length unit", "End character index (exclusive)", "Prefix to check", "Case-sensitive prefix matching", "Suffix to check", "Case-sensitive suffix matching", "Target text width (0–4096)", "Padding side", "Single padding character",
        ):
            self.assertIn(label, self.app_js)

    def test_native_twitch_channel_mutations_and_media_actions_are_selectable(self):
        for action_type in (
            "twitch.channel.set_title", "twitch.channel.set_branded_content",
            "twitch.channel.set_content_classification_labels",
            "twitch.channel.set_category", "twitch.clip.create",
            "twitch.stream_marker.create",
        ):
            self.assertIn('value="' + action_type + '"', self.index_html)
            self.assertIn('"' + action_type + '":{purpose:', self.app_js)

    def test_twitch_channel_title_update_is_selectable_and_documented(self):
        self.assertIn('value="twitch.channel.set_title"', self.index_html)
        self.assertIn('"twitch.channel.set_title":{purpose:', self.app_js)
        self.assertIn("channel:manage:broadcast", self.app_js)
        self.assertIn("twitchChannelTitleOutcomeUnknown", self.app_js)

    def test_membership_group_management_actions_have_editor_forms_and_help(self):
        for action_type in (
            "membership.group.list", "membership.group.create",
            "membership.group.rename", "membership.group.delete",
            "membership.group.add_member", "membership.group.remove_member",
        ):
            self.assertIn(action_type, self.app_js)
        for action_type in (
            "membership.group.list", "membership.group.create",
            "membership.group.rename", "membership.group.add_member",
            "membership.group.remove_member", "membership.group.delete",
            "membership.group.clear",
        ):
            self.assertIn('value="' + action_type + '"', self.index_html)
        self.assertIn("Membership group ID (from membership.group.list)", self.app_js)
        self.assertIn("member counts only", self.app_js)
        self.assertIn("Member identity is taken from the authenticated event", self.app_js)
    @classmethod
    def setUpClass(cls):
        root = Path(__file__).resolve().parents[1] / "web"
        cls.index_html = re.sub(
            r"\?v=[^\"']+",
            "",
            (root / "index.html").read_text(encoding="utf-8"),
        )
        cls.css = (root / "assets" / "css" / "app.css").read_text(encoding="utf-8")
        cls.search_css = (root / "assets" / "css" / "settings-search.css").read_text(encoding="utf-8")
        cls.tokens = (root / "assets" / "css" / "tokens.css").read_text(encoding="utf-8")
        cls.ui_core = (root / "assets" / "js" / "ui-core.js").read_text(encoding="utf-8")
        cls.event_guidance = (root / "assets" / "js" / "event-guidance.js").read_text(encoding="utf-8")
        cls.app_js = (root / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        cls.settings_search_js = (root / "assets" / "js" / "settings-search.js").read_text(encoding="utf-8")
        cls.dashboard_live_js = (root / "assets" / "js" / "dashboard-live.js").read_text(encoding="utf-8")
        cls.model_manager_js = (root / "assets" / "js" / "model-manager.js").read_text(encoding="utf-8")
        cls.event_subscriptions_js = (root / "assets" / "js" / "event-subscriptions.js").read_text(encoding="utf-8")
        cls.commands_redeems_js = (root / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        # Reconstruct the complete modular production asset graph for cross-asset contract checks.
        nl = chr(10)
        cls.js_assets = nl.join((cls.ui_core, cls.event_guidance, cls.settings_search_js, cls.dashboard_live_js, cls.model_manager_js, cls.event_subscriptions_js, cls.app_js))
        cls.html = cls.index_html + nl + "<style>" + nl + cls.tokens + cls.css + cls.search_css + nl + "</style>" + nl + "<script>" + nl + cls.js_assets + nl + "</script>"

    def test_implemented_file_queue_and_action_control_steps_are_selectable(self):
        for action_type in (
            "file.read_lines", "file.read_random_line", "file.read_line", "file.write",
            "queue.set_blocking_state", "group", "comment", "action.get_state",
            "action.set_state", "action.get_group_state", "action.set_group_state",
            "action.set_subaction_state", "action.set_subaction_weight",
            "action.set_trigger_state", "action.set_timer_state",
            "action.set_file_tail_state",
        ):
            self.assertIn('value="' + action_type + '"', self.index_html)

    def test_twitch_redemption_page_csv_export_is_bounded_and_formula_safe(self):
        source = self.commands_redeems_js
        self.assertIn('Export this page (CSV)', source)
        self.assertIn('const columns=["reward_id","redemption_id","status","user_name","user_login","user_input","redeemed_at"]', source)
        self.assertIn('const first=text.trimStart()[0]', source)
        self.assertIn('URL.createObjectURL(new Blob([csv]', source)
        self.assertIn('twitch-redemptions-', source)
        self.assertIn('Export this page (CSV)', source)

    def test_commands_redeems_history_csv_export_pages_consistent_snapshot(self):
        source = self.commands_redeems_js
        start = source.index('export.onclick=async()=>')
        end = source.index('};controls.append(exportCsv)', start)
        exporter = source[start:end]
        self.assertIn('limit:"200",offset:String(exportOffset)', exporter)
        self.assertIn('exportRevision===null', exporter)
        self.assertIn('exported.revision!==exportRevision', exporter)
        self.assertIn('History changed during export.', exporter)
        self.assertIn('records.length<exportMatching', exporter)
        self.assertIn('Export stopped before all matching retained records', exporter)

    def test_commands_redeems_history_csv_export_is_formula_safe(self):
        source = self.commands_redeems_js
        start = source.index('const columns=["occurred_at","outcome","event_fingerprint"]')
        end = source.index('const csv=', start)
        exporter = source[start:end]
        self.assertIn('text.trimStart()[0]', exporter)
        self.assertIn('["=","+","@","-"]', exporter)
        self.assertIn('text.replace(/"/g,\'""\')', exporter)
        self.assertIn("return '\"'+text.replace", exporter)

    def test_reward_mutations_force_fresh_catalog_and_recover_ambiguous_results(self):
        source = self.commands_redeems_js
        self.assertIn('await load(true);', source)
        self.assertIn('Reward change acknowledgement was not confirmed.', source)
        self.assertIn('Twitch confirms the reward update despite the missing acknowledgement.', source)
        self.assertIn("knownRewardIds=new Set(redeems.map(item=>item.id))", source)
        self.assertIn("matches.length===1", source)
        self.assertIn('Twitch still lists this reward. It was not confirmed deleted', source)
        self.assertIn('Twitch no longer lists reward ', source)
        self.assertIn('if(nativeBroadcasterId===broadcasterId)', source)

    def test_twitch_reward_refresh_bypasses_server_catalog_cache(self):
        source = self.commands_redeems_js
        self.assertIn("async function load(forceRewardRefresh=false)", source)
        self.assertIn('forceRewardRefresh?"?refresh_rewards=1":""', source)
        self.assertIn('$("commands-redeems-refresh").onclick=()=>load(true)', source)

    def test_redemption_single_update_recovers_ambiguous_acknowledgement(self):
        source = self.commands_redeems_js
        self.assertIn('status:"recover",reward_id:rewardId,redemption_id:item.id', source)
        self.assertIn('recovered.confirmed&&recovered.status===value', source)
        self.assertIn('Do not retry until it can be verified.', source)

    def test_redemption_bulk_update_recovers_each_unconfirmed_item(self):
        source = self.commands_redeems_js
        bulk = source[source.index("const runBulk"):source.index("fulfilSelected.onclick")]
        self.assertIn('action:"recover"', bulk)
        self.assertIn('recovered++', bulk)
        self.assertIn('unknown.length', bulk)
        self.assertIn('do not blindly retry', bulk)

    def test_twitch_eventsub_dashboard_renders_notification_persistence_health(self):
        renderer = self.app_js[
            self.app_js.index("function renderNativeTwitchEventSub"):
            self.app_js.index("async function scheduleNativeEventSubRetry")
        ]
        self.assertIn('"Persisted delivery fingerprints: "+notificationCount("persisted_fingerprints")', renderer)
        self.assertIn('"Notification persistence: "+(typeof notificationMetrics.storage_status==="string"', renderer)
        self.assertIn('"Persistence write failures: "+notificationCount("storage_failures")', renderer)
        self.assertIn('notificationMetrics.storage_error', renderer)

    def test_twitch_eventsub_dashboard_renders_connection_recovery_history(self):
        renderer = self.app_js[
            self.app_js.index("function renderNativeTwitchEventSub"):
            self.app_js.index("async function scheduleNativeEventSubRetry")
        ]
        self.assertIn('"Connection transitions: "+(Number.isSafeInteger(data.connection_transition_count)', renderer)
        self.assertIn('"Recent connection history: "+(Array.isArray(data.connection_history)', renderer)
        self.assertIn('item.category||"state_change"', renderer)
        self.assertIn('item.to||"unknown"', renderer)

    def test_twitch_eventsub_dashboard_renders_connection_health_guidance(self):
        renderer = self.app_js[
            self.app_js.index("function renderNativeTwitchEventSub"):
            self.app_js.index("async function scheduleNativeEventSubRetry")
        ]
        self.assertIn('data.connection_health&&typeof data.connection_health==="object"', renderer)
        self.assertIn('"Connection health: "+healthStatus+" · "+healthIssue', renderer)
        self.assertIn('"Recommended action: "+healthAction+healthRetry', renderer)
        self.assertIn('· "+healthStatus+" · "', renderer)
        self.assertIn('"authorization_required"', self.twitch_eventsub_source)

    def test_twitch_eventsub_dashboard_renders_notification_delivery_metrics(self):
        renderer = self.app_js[
            self.app_js.index("function renderNativeTwitchEventSub"):
            self.app_js.index("async function scheduleNativeEventSubRetry")
        ]
        self.assertIn('data.notifications&&typeof data.notifications==="object"', renderer)
        self.assertIn('notificationMetrics["duplicates_suppressed"]', renderer)
        self.assertIn('"Notifications admitted: "+notificationAdmitted', renderer)
        self.assertIn('"Notifications rejected: "+notificationCount("rejected")', renderer)
        self.assertIn('"Notification callback errors: "+notificationCount("callback_errors")', renderer)
        self.assertIn('"Duplicate notifications suppressed: "+notificationDuplicates', renderer)
        self.assertIn('"Deduplication cache: "+notificationCount("deduplication_cache_size")', renderer)
        self.assertIn('· duplicates "+notificationDuplicates', renderer)
        self.assertIn("Number.isSafeInteger", renderer)

    def test_provider_lifecycle_dashboard_renders_structured_failure_diagnostics(self):
        renderer = self.app_js[
            self.app_js.index("function renderProviderRegistryHealth"):
            self.app_js.index("function renderProviderCapabilities")
        ]
        self.assertIn("last_error_detail", renderer)
        self.assertIn("detail.category", renderer)
        self.assertIn("detail.code", renderer)
        self.assertIn("detail.message", renderer)
        self.assertIn("detail.retryable", renderer)
        self.assertIn("Failure detail:", renderer)
        self.assertNotIn("detail.request_id", renderer)

    def test_dashboard_assets_are_external_and_loaded_in_dependency_order(self):
        for asset in (
            'href="/assets/css/tokens.css"',
            'href="/assets/css/app.css"',
            'href="/assets/css/settings-search.css"',
            'src="/assets/js/ui-core.js"',
            'src="/assets/js/event-guidance.js"',
            'src="/assets/js/settings-search.js"',
            'src="/assets/js/dashboard-live.js"',
            'src="/assets/js/model-manager.js"',
            'src="/assets/js/event-subscriptions.js"',
            'src="/assets/js/app.js"',
        ):
            self.assertIn(asset, self.index_html)
        self.assertNotRegex(self.index_html, r"<style\b")
        inline_scripts = re.findall(r"<script\b([^>]*)>(.*?)</script>", self.index_html, re.DOTALL)
        inline_scripts = [(attributes, body) for attributes, body in inline_scripts if "src=" not in attributes]
        # A tiny inline bootstrap reports external asset load/runtime errors before
        # app.js exists; application behavior remains in versioned external modules.
        self.assertEqual(len(inline_scripts), 1)
        bootstrap = inline_scripts[0][1]
        self.assertIn('window.addEventListener("error"', bootstrap)
        self.assertIn('target.tagName==="SCRIPT"', bootstrap)
        self.assertNotIn("function unlockDashboard", bootstrap)
        self.assertNotIn("function refreshLiveDashboard", bootstrap)

    def test_redemption_recovery_ui_does_not_claim_stale_confirmation_is_current(self):
        source = self.commands_redeems_js
        self.assertIn("function redemptionRecoveryIsCurrent(result)", source)
        self.assertIn("result.state_current!==false", source)
        self.assertIn("result.stale!==true", source)
        self.assertIn("result.unordered!==true", source)
        self.assertIn("newer or unordered local event remains authoritative", source)
        self.assertIn("confirmed remotely but superseded locally", source)

    def test_redemption_sync_poll_also_refreshes_reconciliation_health(self):
        webapp = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        source = self.commands_redeems_js
        self.assertIn('sync_snapshot["redemption_reconciliation"]', webapp)
        self.assertIn('reconciliation_health = getattr(adapter, "redemption_reconciliation_health", None)', webapp)
        self.assertIn('renderRedemptionReconciliationHealth(state.redemption_reconciliation)', source)
        self.assertIn('action:"sync_status"', source)

    def test_commands_redeems_preview_result_is_bound_to_profile_selection(self):
        source = self.js_assets
        selection = source[source.index("async function selectItem(item,existing)"):
                           source.index("function startRedemptionReconciliation")]
        preview = source[source.index("async function preview(){"):
                         source.index("function init(){")]
        self.assertIn("previewLoadToken++;", selection)
        self.assertIn("const currentPreview=++previewLoadToken;", preview)
        self.assertIn("if(currentPreview!==previewLoadToken||currentSelection!==selectionToken)return;", preview)
        self.assertIn("if(currentPreview===previewLoadToken&&currentSelection===selectionToken)", preview)

    def test_commands_redeems_selection_invalidates_stale_history_before_detail_fetch(self):
        source = self.js_assets
        selection = source[source.index("async function selectItem(item,existing)"):
                           source.index("function startRedemptionReconciliation")]
        self.assertIn("historyLoadToken++;", selection)
        self.assertLess(selection.index("historyLoadToken++;"), selection.index("await api(\"/api/v1/commands-redeems/profile?"))
        self.assertIn('previousHistoryPanel.textContent="Loading selected profile history…";', selection)

    def test_native_reward_mutation_response_respects_current_editor_selection(self):
        source = self.commands_redeems_js
        editor = source[source.index("function initNativeRewardEditor"):
                        source.index("async function selectItem")]
        self.assertIn("let rewardEditorToken=0;", editor)
        self.assertIn("rewardEditorToken++;", editor)
        self.assertIn("const editorToken=rewardEditorToken,broadcasterId=nativeBroadcasterId,rewardId=nativeRewardId;", editor)
        self.assertIn('if(action==="update")body.reward_id=rewardId;', editor)
        self.assertIn("if(editorToken===rewardEditorToken&&broadcasterId===nativeBroadcasterId)", editor)
        self.assertIn("await load();", editor)

    def test_commands_redeems_migration_apply_and_rollback_freeze_reviewed_state(self):
        source = self.commands_redeems_js
        apply = source[source.index("async function applyMigration()"):
                       source.index("async function rollbackMigration()")]
        rollback = source[source.index("async function rollbackMigration()"):
                          source.index("function renderRandomSources")]
        self.assertIn("const plan={mappings:migrationPreview.mappings.map(item=>({...item})),revision:migrationPreview.revision};", apply)
        self.assertIn("planFingerprint!==JSON.stringify(selectedMigrationMappings())", apply)
        self.assertIn("expected_revision:plan.revision", apply)
        self.assertNotIn("migrationPreview.mappings,expected_revision:migrationPreview.revision", apply)
        self.assertIn("const expectedRevision=migrationRevision;", rollback)
        self.assertIn("expected_revision:expectedRevision", rollback)
        for operation in (apply, rollback):
            self.assertIn('$("commands-redeems-migration-refresh")', operation)
            self.assertIn('$("commands-redeems-migration-preview")', operation)
            self.assertIn("await loadMigrationInventory();", operation)

    def test_event_catalog_search_filter_and_source_bulk_controls_preserve_reaction_choices(self):
        for token in ("event-catalog-search", "event-catalog-source", "event-catalog-enabled-only", "Listen to all", "Stop all"):
            self.assertIn(token, self.event_subscriptions_js)
        self.assertIn("Existing React choices and reaction guidance will not be changed.", self.event_subscriptions_js)
        self.assertIn('responseCheckbox.setAttribute("aria-label"', self.event_subscriptions_js)
        self.assertIn('input.dispatchEvent(new Event("change",{bubbles:true}))', self.event_subscriptions_js)
        self.assertIn("Search and filters affect only this view", self.event_subscriptions_js)
        self.assertIn('changes.forEach(function(input){input.checked=enabled;input.dispatchEvent(new Event("change",{bubbles:true}))})', self.event_subscriptions_js)
        self.assertIn("React preferences were left unchanged.", self.event_subscriptions_js)
        self.assertIn('$("stream-events-json").value=JSON.stringify(next);notifyEventSettingsChanged();applyFilters();', self.event_subscriptions_js)
        self.assertIn("applyFilters();", self.event_subscriptions_js)

    def test_personality_preset_choices_match_the_current_settings_schema(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('"personality_preset": {"Balanced companion", "Quiet observer"}', source)
        self.assertNotIn('"personality_preset": {"Balanced companion", "Balanced companion"', source)

    def test_dashboard_assets_have_safe_static_serving_route(self):
        source = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('self.path.startswith("/assets/")', source)
        self.assertIn('asset_root = (Path(__file__).parent / "web" / "assets").resolve()', source)
        self.assertIn("asset_root not in asset_path.parents", source)
        self.assertIn('"X-Content-Type-Options", "nosniff"', source)

    def test_shared_ui_helpers_and_event_guidance_are_separate_assets(self):
        self.assertIn("window.LocalCastUI.setStatus", self.app_js)
        self.assertIn("window.LocalCastEventGuidance", self.event_guidance)
        self.assertIn("role", self.ui_core)
        self.assertIn("--ui-color-page", self.tokens)
    def test_event_guidance_handles_missing_or_non_string_event_names(self):
        self.assertIn('const eventName=String(name||"Unknown event");', self.event_guidance)
        self.assertIn('eventName.replace(/([a-z0-9])([A-Z])/g', self.event_guidance)
        self.assertNotIn('const readable=name.replace(', self.event_guidance)

    def test_localcast_ai_product_brand_is_visible(self):
        self.assertIn("<title>LocalCast AI</title>", self.html)
        self.assertIn("<strong>LocalCast AI</strong>", self.html)
        self.assertIn("SELF-HOSTED STREAMING COMPANION", self.html)
        self.assertIn("Your stream. Your companion. Your rules.", self.html)
        self.assertNotIn("Saint Prototype NR5", self.html)
        self.assertNotIn("Saint Prototypr NR5", self.html)
        self.assertNotIn("saint_prototype_nr5", self.html)
        self.assertNotIn("Number 5", self.html)
        self.assertNotIn("Johnny 5-inspired", self.html)
        self.assertNotIn("Number 5", self.app_js)
        self.assertNotIn("Johnny 5-inspired", self.app_js)
        self.assertNotIn("Number 5", self.event_guidance)

    def test_system_workspace_intro_tracks_selected_destination_and_lan_warning_is_in_header(self):
        self.assertIn('heading.textContent=title;', self.html)
        self.assertIn('eyebrow.textContent="SYSTEM / "+(category?category.textContent.trim():"WORKSPACE");', self.html)
        self.assertIn('data-workspace-panel-link="system-complete-supported-settings-inventory"', self.html)
        self.assertIn("Configuration overview", self.html)
        header_start = self.html.index('<header class="app-topbar">')
        header_end = self.html.index("</header>", header_start)
        header = self.html[header_start:header_end]
        self.assertLess(header.index('<div class="topbar-brand">'), header.index('id="lan-access-warning"'))
        self.assertLess(header.index('id="lan-access-warning"'), header.index('class="header-search"'))
        self.assertIn("Private-network control is enabled.", header)
        self.assertIn("never a detached banner", self.html)

    def test_dashboard_header_fills_lan_warning_space_and_hides_search_results_until_needed(self):
        self.assertIn(".lan-access-warning{position:relative;z-index:2;display:flex", self.css)
        self.assertIn("flex:0 1 285px;max-width:285px", self.css)
        self.assertIn(".header-search{flex:1 1 360px;min-width:220px;max-width:470px", self.css)
        self.assertIn(".topbar-tools{flex:1 1 100%;justify-content:stretch;flex-wrap:wrap;gap:8px}", self.css)
        self.assertIn("body:has(#dashboard:not(.hidden)) .header-search{flex:1 1 100%;width:100%;max-width:none}", self.css)
        self.assertIn("top:calc(100% + 6px);left:0;right:0;z-index:200;width:100%", self.search_css)
        self.assertIn("#settings-search-results[hidden]{display:none!important}", self.search_css)
    def test_global_settings_search_indexes_accessible_controls_and_supports_keyboard_navigation(self):
        self.assertIn('control.closest("label")', self.settings_search_js)
        self.assertIn('getAttribute("aria-label")', self.settings_search_js)
        self.assertIn('getAttribute("aria-describedby")', self.settings_search_js)
        self.assertIn('control.textContent', self.settings_search_js)
        self.assertIn('event.key==="Escape"', self.settings_search_js)
        self.assertIn('event.key==="ArrowDown"', self.settings_search_js)
        self.assertIn('input.setAttribute("aria-expanded"', self.settings_search_js)
        self.assertIn('grid-template-columns:minmax(0,1fr)', self.css)
        self.assertIn('z-index:200', self.search_css)
    def test_global_search_indexes_workspace_context_and_supports_result_keyboard_navigation(self):
        self.assertIn('querySelectorAll("[data-workspace-panel]")', self.settings_search_js)
        self.assertIn('querySelectorAll("input,select,textarea,button,[role=button]")', self.settings_search_js)
        self.assertIn('const terms=normalise(query).split(/\\s+/).filter(Boolean)', self.settings_search_js)
        self.assertIn('const score=value=>{', self.settings_search_js)
        self.assertIn('control.labels||[]', self.settings_search_js)
        self.assertIn('getAttribute("aria-labelledby")', self.settings_search_js)
        self.assertIn('while(ancestor){', self.settings_search_js)
        self.assertIn('ancestor.hidden&&!advancedHidden', self.settings_search_js)
        self.assertIn('ancestor.getAttribute("aria-hidden")==="true"', self.settings_search_js)
        self.assertIn('labels.push(...labelledBy', self.settings_search_js)
        self.assertIn('never index live field values', self.settings_search_js)
        self.assertIn('role="option"', self.settings_search_js)
        self.assertIn('event.key==="ArrowUp"', self.settings_search_js)
        self.assertIn('item.control.focus({preventScroll:true})', self.settings_search_js)
        self.assertIn('aria-controls="settings-search-results"', self.html)
        self.assertIn('role="listbox"', self.html)
        self.assertIn('z-index:200', self.search_css)

    def test_global_search_uses_workspace_navigation_and_ranked_labelled_results(self):
        self.assertIn('normalize("NFKC")', self.settings_search_js)
        self.assertIn('querySelectorAll("[data-workspace-panel]")', self.settings_search_js)
        self.assertIn('label[for]', self.settings_search_js)
        self.assertIn('data-workspace-panel-link', self.settings_search_js)
        self.assertIn('activateTab(item.tab)', self.settings_search_js)
        self.assertIn('activateWorkspacePanel(item.panel.id)', self.settings_search_js)
        self.assertIn('settings-search-result', self.settings_search_js)
        self.assertIn('aria-live="polite"', self.html)
        self.assertIn('.settings-search-result', self.search_css)
        self.assertIn('#settings-search-results[hidden]{display:none!important}', self.search_css)
    def test_quiet_sidebar_first_application_shell(self):
        self.assertIn('<header class="app-topbar">', self.html)
        self.assertIn('<div class="sidebar-brand">', self.html)
        self.assertIn('id="settings-search"', self.html)
        self.assertIn('id="lan-access-warning"', self.html)
        self.assertIn("Open WebUI v0.11-inspired application shell", self.html)
        self.assertIn("width:256px", self.html)
        self.assertIn("background:#141414", self.html)
        self.assertIn('<div class="topbar-tools">', self.html)
        self.assertLess(self.html.index('<header class="app-topbar">'), self.html.index('<nav class="tabs"'))

    def test_login_and_responsive_navigation_shell_refinements(self):
        self.assertIn("body:has(#login:not(.hidden)) header.app-topbar", self.html)
        self.assertIn("body:has(#login:not(.hidden)) #login{width:min(100%,480px)", self.html)
        self.assertIn("grid-template-columns:repeat(2,minmax(0,1fr))", self.html)
        self.assertIn("max-height:46vh", self.html)
        self.assertIn('button[aria-current="page"]', self.html)
        self.assertIn("max-width:1560px", self.html)

    def test_primary_v11_controls_are_present(self):
        required_ids = (
            "configuration-overview-refresh", "configuration-overview",
            "advanced-settings-search", "advanced-settings-save",
            "settings-compatibility", "hardware-save", "profile-apply",
            "permissions-save", "emergency-stop-toggle", "update-refresh",
            "analytics-refresh", "capabilities-refresh", "backup-create",
            "setup-event-preview", "setup-event-preview-result",
            "security-access-status", "dashboard-token-rotate",
        )
        for element_id in required_ids:
            with self.subTest(element_id=element_id):
                self.assertIn(f'id="{element_id}"', self.html)

    def test_settings_overview_and_apply_timing_have_live_feedback(self):
        self.assertIn("Apply timing:", self.html)
        self.assertIn("function pendingAdvancedSettingChanges()", self.html)
        self.assertIn("function renderConfigurationOverview()", self.html)
        self.assertIn("configuration-overview-grid", self.html)
        self.assertIn("configuration-overview-workspace-links", self.html)
        self.assertIn("Applied state not reported", self.html)
        self.assertNotIn("JSON.stringify(hardware.desired", self.html)
        self.assertNotIn("Hardware apply pending:", self.html)
        self.assertIn('id="configuration-overview-status"', self.html)
        self.assertIn('aria-live="polite"', self.html)

    def test_complete_settings_inventory_categories_are_always_visible(self):
        self.assertIn('section.className="settings-category-section"', self.html)
        self.assertIn('heading.className="settings-category-heading"', self.html)
        self.assertIn('grid.className="settings-category-grid"', self.html)
        self.assertNotIn('document.createElement("details");details.open=!!query||groups.size<=2', self.html)
        self.assertNotIn("#advanced-settings-list>details>summary", self.html)
        self.assertIn("#advanced-settings-list>.settings-category-section", self.html)

    def test_character_editor_has_persistent_named_character_library(self):
        for element_id in ("character-library-select", "character-library-load", "character-library-create", "character-library-save", "character-library-delete"):
            self.assertIn(f'id="{element_id}"', self.html)
        self.assertIn('api("/api/v1/character/profiles"', self.html)
        for action in ('action:"create"', 'action:"load"', 'action:"save"', 'action:"delete"'):
            self.assertIn(action, self.html)

    def test_character_library_supports_portable_json_import_and_export(self):
        for element_id in ("character-library-export", "character-library-import", "character-library-import-file"):
            self.assertIn(f'id="{element_id}"', self.html)
        self.assertRegex(
            self.html,
            r'<button\b(?=[^>]*\bid="character-library-import")(?=[^>]*\bclass="secondary")[^>]*>Import character JSON</button>',
        )
        self.assertIn('$("character-library-import").onclick=()=> $("character-library-import-file").click()', self.html)
        self.assertIn('action:"export"', self.html)
        self.assertIn('action:"import"', self.html)
        self.assertIn('accept=".json,application/json"', self.html)
        self.assertIn('file.size>262144', self.html)

    def test_offline_setup_preview_uses_local_only_endpoint(self):
        self.assertIn('JSON.stringify({action:"offline_event_preview"})', self.html)
        self.assertIn("No public output, Streamer.bot action, viewer-history write or live stream-state change occurred.", self.html)
        self.assertIn('id="setup-event-preview"', self.html)

    def test_access_mode_capability_evidence_and_update_notes_are_visible(self):
        self.assertIn('id="security-access-status"', self.html)
        self.assertIn("Current access mode: LAN", self.html)
        self.assertIn("item.implementation_evidence", self.html)
        self.assertIn("result.recovery_method", self.html)
        self.assertIn("result.release_notes", self.html)

    def test_events_and_reactions_workspace_has_conditional_per_event_guidance(self):
        self.assertRegex(self.html, r'<button\b(?=[^>]*data-workspace-panel-link="streamerbot-event-settings")[^>]*>Events &amp; reactions</button>')
        self.assertIn("<h2>Events &amp; reactions</h2>", self.html)
        self.assertIn('id="event-reaction-guidance-json"', self.html)
        self.assertIn('className="event-reaction-config";reactionConfig.hidden=!(checkbox.checked&&responseCheckbox.checked);responseCheckbox.disabled=!checkbox.checked', self.html)
        self.assertIn('dependencyHelp.textContent="Turn on Listen to enable React for this event."', self.html)
        self.assertIn('dependencyHelp.hidden=checkbox.checked', self.html)
        self.assertIn('responseCheckbox.addEventListener("change",function(){reactionConfig.hidden=!(checkbox.checked&&responseCheckbox.checked)})', self.html)
        self.assertIn('responseCheckbox.disabled=!checkbox.checked', self.html)
        self.assertIn("existing React choices and guidance are preserved.", self.html)
        self.assertIn('responseHeading.title="Allow an AI response after this event is received. Requires On."', self.html)
        self.assertIn('How should the bot react to this event?', self.html)
        self.assertIn("const suggestedGuidance=window.LocalCastEventGuidance.describeEventReaction(source,name)", self.html)
        self.assertIn('return eventKey&&typeof events[eventKey]==="string"?events[eventKey]:null', self.html)
        self.assertIn('guidance.value=typeof savedGuidance==="string"?savedGuidance:suggestedGuidance', self.html)
        self.assertIn("setOwnValue(events,eventKey,value)", self.html)
        self.assertNotIn("if(!savedGuidance)setReactionGuidance", self.html)
        self.assertNotIn("guidance.placeholder=suggestedGuidance", self.html)
        self.assertIn("filled into this text box, not shown as placeholder text", self.html)
        self.assertIn("the local model still generates a fresh, unique message each time", self.html)
        self.assertIn('event_reaction_guidance_json:snapshot[\"event-reaction-guidance-json\"]', self.app_js)

    def test_dashboard_what_happened_panel_is_the_bot_activity_timeline(self):
        self.assertIn("Bot activity · events and chat", self.html)
        self.assertIn('id="dashboard-bot-activity"', self.html)
        self.assertIn('id="dashboard-bot-activity" class="live-dashboard-audit live-dashboard-log"', self.html)
        self.assertIn("runtime.recent_activity", self.html)
        self.assertIn("No bot activity yet. Incoming events and chatter interactions will appear here.", self.html)
        self.assertNotIn("Recent recorded actions", self.html)

    def test_dashboard_contains_responsive_and_keyboard_accessibility_hooks(self):
        self.assertIn("@media", self.html)
        self.assertIn("max-width", self.html)
        self.assertIn('role="status"', self.html)
        self.assertIn('aria-live="polite"', self.html)

    def test_dashboard_stylesheet_has_no_dangling_selector_before_shell_rules(self):
        self.assertNotIn(".header-search \\nbody:has(", self.css)
        self.assertIn("body:has(#dashboard:not(.hidden)) main{", self.css)
        self.assertIn("/* Authoritative shell geometry:", self.css)

    def test_sidebar_workspace_links_resolve_to_unique_panels(self):
        nav_start = self.html.index('<nav class="tabs"')
        nav_end = self.html.index("</nav>", nav_start)
        nav = self.html[nav_start:nav_end]
        links = re.findall(r'data-workspace-panel-link="([^"]+)"', nav)
        panels = re.findall(r'<section\b(?=[^>]*\bdata-workspace-panel)([^>]*)>', self.html)
        panel_ids = [
            match.group(1)
            for attributes in panels
            if (match := re.search(r'\bid="([^"]+)"', attributes))
        ]
        self.assertGreater(len(links), 0)
        self.assertEqual(len(links), len(set(links)))
        self.assertGreater(len(panel_ids), 0)
        self.assertEqual(len(panel_ids), len(set(panel_ids)))
        self.assertEqual(set(links), set(panel_ids))

    def test_sidebar_shows_every_category_and_workspace_link_at_once(self):
        nav_start = self.html.index('<nav class="tabs"')
        nav_end = self.html.index("</nav>", nav_start)
        nav = self.html[nav_start:nav_end]
        self.assertNotIn('role="tablist"', nav)
        self.assertEqual(nav.count('role="group"'), 9)
        for category in ("dashboard", "companion", "stream", "models", "safety", "system"):
            with self.subTest(category=category):
                self.assertIn(f'data-workspace-subnav="{category}"', nav)
        self.assertNotRegex(nav, r'data-workspace-subnav="[^"]+"[^>]*hidden')
        self.assertIn('data-workspace-panel-link="setup-wizard"', nav)

    def test_stale_saved_workspace_falls_back_to_tab_default(self):
        self.assertIn('const savedIds=[sessionStorage.getItem("nr5-active-workspace-panel-"+storedTab),sessionStorage.getItem("nr5-active-workspace-panel-"+activeTab)]', self.app_js)
        self.assertIn('savedPanel?.hasAttribute("data-workspace-panel")&&savedPanel.dataset.tabSection===activeTab', self.app_js)
        self.assertIn('return document.querySelector(\'[data-tab-section="\'+activeTab+\'"][data-workspace-panel]:not([hidden])\')', self.app_js)
        self.assertIn("activateWorkspacePanel(id)", self.app_js)
    def test_sidebar_category_headings_are_prominent_and_top_clearance_is_reserved(self):
        self.assertIn("Sidebar hierarchy and top clearance refinement", self.html)
        self.assertIn("font-size:.78rem", self.html)
        self.assertIn("font-weight:900", self.html)
        self.assertIn("#dashboard>.tabs{padding-top:126px}", self.html)

    def test_sidebar_category_items_are_indented_under_larger_headings(self):
        self.assertIn("Sidebar category hierarchy: stronger titles and indented destinations", self.html)
        self.assertIn("font-size:.88rem;font-weight:950", self.html)
        self.assertIn("width:calc(100% - 12px);margin-left:12px;padding-left:15px", self.html)
        self.assertIn(".workspace-subnav .system-nav-group{padding-left:8px}", self.html)

    def test_notice_feedback_never_renders_as_a_floating_bar(self):
        self.assertIn("Status feedback is inline; never reserve a floating/sticky notice bar.", self.html)
        notice_rules = re.search(
            r"/\* Status feedback is inline;[^*]+\*/\s*(#notice\{[^}]+\})\s*(#notice:not\(:empty\)\{[^}]+\})",
            self.html,
        )
        self.assertIsNotNone(notice_rules)
        notice_styles = " ".join(notice_rules.groups())
        self.assertIn("#notice{position:static", notice_styles)
        self.assertIn("display:none;min-height:0", notice_styles)
        self.assertIn("#notice:not(:empty){display:block", notice_styles)
        self.assertNotIn("position:sticky", notice_styles)
        self.assertNotIn("backdrop-filter:blur", notice_styles)

    def test_dashboard_topbar_stays_in_flow_and_reserves_content_space(self):
        shell = self.html[self.html.index("/* Authoritative shell geometry:"):self.html.index("</style>")]
        self.assertIn("position:sticky;top:0", shell)
        self.assertIn("width:calc(100% - 256px)", shell)
        self.assertIn("main{box-sizing:border-box;width:calc(100% - 256px);max-width:none;margin:0 0 0 256px;padding:26px", shell)
        self.assertIn("@media(max-width:860px)", shell)
        self.assertIn("position:relative;inset:auto;width:auto;height:auto", shell)
        self.assertIn("main{box-sizing:border-box;width:auto;max-width:none;margin:0;padding:18px", shell)

    def test_sidebar_workspace_navigation_is_always_visible_and_responsive(self):
        self.assertIn("#dashboard>.tabs>.primary-tab-list{display:flex;flex-direction:column", self.css)
        self.assertIn("@media(max-width:860px)", self.css)
        self.assertIn("#dashboard>.tabs .workspace-subnav{flex:1 0 100%;width:100%", self.css)
        self.assertIn('#dashboard>.tabs .workspace-subnav[hidden]{display:none!important}', self.css)
        self.assertIn('sessionStorage.setItem("nr5-active-workspace-panel-"+tab,target.id)', self.app_js)
    def test_overview_runtime_logs_focus_on_the_current_connection(self):
        self.assertIn('id="runtime-log-label"', self.html)
        self.assertIn("recentLogs.slice(latestConnection)", self.html)
        self.assertIn("recentLogs.slice(-12)", self.html)
        self.assertIn("Current connection activity", self.html)
        self.assertIn("Recent runtime activity (last 12 entries)", self.html)


    def test_hardware_dashboard_reads_nested_detection_snapshot(self):
        start = self.app_js.index('async function refreshHardware({allowPending=false}={}){')
        end = self.app_js.index('$("hardware-gpu-list").addEventListener("change",()=>{', start)
        script = self.app_js[start:end]
        self.assertIn('const h=result&&result.hardware,desired=result&&result.desired;', script)
        self.assertIn('h.cpu.model', script)
        self.assertIn('h.memory.total_bytes', script)
        self.assertIn('Array.isArray(h?.gpus)', script)
        self.assertIn('typeof gpu.name!==\"string\"', script)
        self.assertIn('h.recommendations.backend_mode', script)
        self.assertIn('result.desired.tuning_mode', script)
        self.assertIn('typeof h.cpu.model!=="string"', script)
        self.assertIn('Number.isFinite(h.cpu.logical_cores)', script)
        self.assertIn('validGpuInventory', script)
        self.assertIn('validGpuSelection', script)
        self.assertIn('typeof result.restart_required!=="boolean"', script)
        self.assertNotIn('const h=result;', script)

    def test_streamerbot_workspace_sections_are_always_visible_cards(self):
        self.assertRegex(self.html, r'<section\b(?=[^>]*\bid="streamerbot-discovery")(?=[^>]*\bdata-workspace-panel)[^>]*>\s*<h2>Streamer\.bot capabilities</h2>')
        self.assertRegex(self.html, r'<section\b(?=[^>]*\bid="streamerbot-guarded-actions")(?=[^>]*\bdata-workspace-panel)[^>]*>\s*<h2>Guarded Streamer\.bot actions</h2>')
        self.assertNotIn("streamerbot-collapsible", self.html)
        self.assertNotIn("collapsible-content", self.html)
        self.assertNotIn("event-source-details", self.html)
        self.assertNotIn("event-source-summary", self.html)
        self.assertIn('const card=document.createElement("article");card.className="card event-source-card"', self.html)
        self.assertNotIn("<details><summary><span><strong>Streamer.bot capabilities", self.html)

    def test_streamerbot_capability_refresh_polls_until_discovery_finishes(self):
        self.assertIn('while(result&&result.status==="refreshing"&&polls<40)', self.html)
        self.assertIn('window.setTimeout(resolve,1500)', self.html)
        self.assertIn('Discovery is taking longer than expected.', self.html)


    def test_streamerbot_capability_refresh_uses_its_own_function_name(self):
        self.assertIn("async function refreshStreamerBotCapabilities({afterRequest=false}={})", self.html)
        self.assertIn("refreshStreamerBotCapabilities", self.app_js)
        self.assertIn("refreshStreamerBotCapabilities", self.app_js)
        self.assertNotIn("void refreshCapabilities();", self.html)
        self.assertIn('"0 "+label.toLowerCase()+" discovered."', self.html)
        # The separate product-capabilities panel retains its own refresh handler.
        self.assertIn('$("capabilities-refresh").onclick=refreshCapabilities;', self.html)


    def test_settings_search_exposes_combobox_and_listbox_relationship(self):
        start = self.index_html.index('id="settings-search"')
        end = self.index_html.index(">", start)
        search_input = self.index_html[start:end]
        self.assertIn('role="combobox"', search_input)
        self.assertIn('aria-haspopup="listbox"', search_input)
        self.assertIn('aria-controls="settings-search-results"', search_input)
        self.assertIn('role="listbox"', self.index_html)
        self.assertIn('aria-label="Settings search results"', self.index_html)

    def test_settings_search_keeps_focus_on_the_selected_destination(self):
        start = self.settings_search_js.index("const openResult=item=>{")
        end = self.settings_search_js.index("items.forEach((item,index)=>{", start)
        open_result = self.settings_search_js[start:end]
        self.assertIn('target.scrollIntoView({behavior:window.matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth",block:"center"})', open_result)
        self.assertIn('item.control.focus({preventScroll:true})', open_result)
        self.assertIn('item.panel.querySelector(":scope > h2")||item.panel', open_result)
        self.assertIn('heading.focus({preventScroll:true})', open_result)
        self.assertNotIn("input.focus()", open_result)

    def test_dashboard_refresh_starts_before_optional_configuration_overview(self):
        start = self.app_js.index("async function unlockDashboard(){")
        end = self.app_js.index('$(\"unlock\").onclick=unlockDashboard;', start)
        unlock = self.app_js[start:end]
        self.assertLess(unlock.index("void refreshLiveDashboard();"), unlock.index("await refreshConfigurationOverview()"))
        self.assertIn('window.setInterval(()=>{if(hasDashboardSession()){void refresh();void refreshLiveDashboard()}},5000)', unlock)
        self.assertIn('try{await refreshConfigurationOverview()}catch(error){console.warn("Configuration overview could not be refreshed:",error)}', unlock)
    def test_dashboard_controls_have_accessible_names_and_shared_confirmation(self):
        for control_id in (
            "character-profile-versions", "action-select", "hf-direct-url", "model-search",
            "model-results", "model-library", "advanced-settings-search",
            "config-transfer-json", "dashboard-token-new",
        ):
            self.assertIn('id="' + control_id + '"', self.index_html)
        for accessible_name in (
            "Select a previous character profile version", "Select a Streamer.bot action",
            "Direct Hugging Face GGUF download URL", "Search model repositories",
            "Search results for model repositories", "Downloaded GGUF model library",
            "Filter all supported settings", "Configuration export or import JSON",
            "New dashboard access token",
        ):
            self.assertIn('aria-label="' + accessible_name + '"', self.index_html)
        self.assertIn('id="action-confirmation-dialog"', self.index_html)
        self.assertIn('aria-describedby="action-confirmation-message"', self.index_html)
        self.assertIn("function confirmAction(message,options={})", self.ui_core)
        self.assertIn("await window.LocalCastUI.confirmAction(", self.app_js)
        # Native confirmation is retained only for leaving Advanced mode with unsaved drafts;
        # consequential mutations use the shared, accessible confirmation dialog.
        self.assertIn("window.confirm(", self.app_js)
        self.assertIn("Switching to Basic mode will ", self.app_js)
        self.assertIn("await window.LocalCastUI.confirmAction(", self.app_js)
        self.assertIn("Permanently delete the owner-managed viewer profile and its associated viewer-memory record", self.app_js)

    def test_manual_workspace_statuses_use_polite_atomic_announcements(self):
        for element_id in (
            "event-subscription-status", "model-selection-status", "digest-status",
            "facts-status", "continuity-status", "hardware-apply-status",
            "offline-mode-status", "event-category-visibility-status",
        ):
            start = self.html.index('id="' + element_id + '"')
            opening = self.html.rfind("<", 0, start)
            closing = self.html.index(">", start)
            tag = self.html[opening:closing]
            self.assertIn('role="status"', tag)
            self.assertIn('aria-live="polite"', tag)
            self.assertIn('aria-atomic="true"', tag)


    def test_disabled_model_and_setup_actions_reference_status_explanations(self):
        self.assertIn('aria-describedby="model-download-help"', self.index_html)
        self.assertIn('id="model-download-help"', self.index_html)
        self.assertIn('aria-describedby="setup-complete-help"', self.index_html)
        self.assertIn('aria-describedby="setup-reopen-help"', self.index_html)
        self.assertIn('id="setup-complete-help"', self.index_html)
        self.assertIn('id="setup-reopen-help"', self.index_html)
        self.assertIn('This repository is not public. The dashboard downloader only downloads public GGUF repositories.', self.model_manager_js)
        self.assertIn('A download is already in progress. Wait for it to finish or cancel it before starting another.', self.model_manager_js)

    def test_advanced_settings_explain_read_only_and_pending_reset_controls(self):
        self.assertIn('const updateControlHelp=()=>{const resetPending=pendingSettingResets.has(item.key)', self.app_js)
        self.assertIn('"Read-only here. Manage this setting in "+(item.dedicated_label||"its dedicated workspace")', self.app_js)
        self.assertIn('This setting will use its runtime default when the pending changes are saved.', self.app_js)
        self.assertIn('if(!controlHelp.hidden)describedBy.push(controlHelp.id);control.setAttribute("aria-describedby",describedBy.join(" "))', self.app_js)
        self.assertIn("updateControlHelp();renderConfigurationOverview()", self.app_js)

    def test_model_download_help_tracks_the_current_download_state(self):
        self.assertIn("const downloadHelp=active?", self.model_manager_js)
        self.assertIn('!selectedModelDetails?"Inspect a public repository and select a GGUF file to enable downloading."', self.model_manager_js)
        self.assertIn('selectedModelDetails.access!=="public"?"This repository is not public.', self.model_manager_js)
        self.assertIn('!modelFiles.length?"Choose a GGUF file from this public repository before downloading."', self.model_manager_js)
        self.assertIn('$("model-download-help").textContent=downloadHelp', self.model_manager_js)

    def test_disabled_hardware_and_streamerbot_choices_explain_why(self):
        self.assertIn('id="hardware-mode-help"', self.index_html)
        self.assertIn('<option value="cuda" disabled>CUDA GPU offload (check hardware first)</option>', self.index_html)
        self.assertIn('id="hardware-gpu-telemetry-status" class="muted" role="status" aria-live="off" aria-atomic="true"', self.index_html)
        self.assertIn('aria-describedby="hardware-mode-help"', self.index_html)
        self.assertIn('CUDA GPU offload (no supported GPU detected)', self.app_js)
        self.assertIn('Choose Manual only when you want to manage those values yourself.', self.index_html)
        self.assertIn('(disabled in Streamer.bot)', self.app_js)
        self.assertIn('This action is disabled in Streamer.bot. Enable it there before using it.', self.app_js)

    def test_dashboard_status_renderers_use_shared_announcement_helper(self):
        self.assertIn("function announceStatus(id,message)", self.app_js)
        self.assertIn("window.LocalCastUI.announce(node,message)", self.app_js)
        direct_status_writes = re.findall(
            r'\$\("([a-z0-9-]*status)"\)\.textContent\s*=',
            self.app_js,
        )
        # These two editor-local fields also carry inline validation and dirty-draft
        # guidance; dashboard/runtime announcements use the shared helper instead.
        self.assertTrue(set(direct_status_writes).issubset({
            "character-guidance-status",
            "viewer-retention-status",
        }))
        for excluded in ("model-download-status", "hardware-gpu-telemetry-status", "dashboard-gpu-status", "llama-status"):
            self.assertIn('"' + excluded + '"', self.app_js)
        self.assertIn('node.setAttribute("aria-atomic","true")', self.ui_core)
        self.assertIn("if(node.textContent===nextMessage&&node.className===nextClass)return", self.ui_core)
        self.assertIn("function announceStatusNode(node,message)", self.app_js)
        self.assertIn("announceStatus(id,label)", self.app_js)
        self.assertIn("function renderEventSubscriptions(){return window.LocalCastEventSubscriptions.renderSubscriptions()}", self.app_js)
        self.assertIn("function renderSubscriptions(){", self.event_subscriptions_js)
        self.assertNotIn("status.textContent=", self.event_subscriptions_js)


    def test_every_catalog_event_gets_source_and_event_specific_suggested_guidance(self):
        self.assertIn('For this "+category+" event ("+readable+")', self.html)
        self.assertIn('For this "+category+" event ("+readable+"): infer the event\'s purpose only from its name and payload', self.event_guidance)
        self.assertIn('const suggestedGuidance=window.LocalCastEventGuidance.describeEventReaction(source,name)', self.html)


    def test_commands_redeems_save_and_delete_responses_respect_current_selection(self):
        save_start = self.commands_redeems_js.index("async function save(){")
        delete_start = self.commands_redeems_js.index("async function removeProfile(){", save_start)
        preview_start = self.commands_redeems_js.index("async function preview(){", delete_start)
        handlers = self.commands_redeems_js[save_start:preview_start]
        self.assertIn("const currentSelection=selectionToken;", handlers)
        self.assertIn("currentSelection===selectionToken&&selected?.id===profileIdAtSave", handlers)
        self.assertIn("currentSelection===selectionToken&&selected?.kind===target.kind&&selected?.id===target.id", handlers)
        self.assertIn("if(currentSelection===selectionToken)status(", handlers)
        self.assertIn("revision=data.revision;profiles=data.profiles||[];renderList();", handlers)



    def test_commands_redeems_migration_preview_is_invalidated_by_mapping_changes(self):
        source = self.commands_redeems_js
        start = source.index("function invalidateMigrationPreview(){")
        end = source.index("async function applyMigration(){", start)
        preview = source[start:end]
        self.assertIn("migrationPreviewToken++", preview)
        self.assertIn('mappingRows.addEventListener("change"', source)
        self.assertIn("currentPreview!==migrationPreviewToken", preview)
        self.assertIn("fingerprint!==JSON.stringify(selectedMigrationMappings())", preview)
        self.assertIn("expectedRevision!==migrationRevision", preview)
        self.assertIn("migrationPreview=null", preview)


    def test_redemption_sync_and_mutation_responses_are_bound_to_selected_reward(self):
        source = self.commands_redeems_js
        start = source.index("function startRedemptionReconciliation")
        end = source.index("async function loadHistory", start)
        lifecycle = source[start:end]
        self.assertIn("const syncRewardId=rewardId,syncLoadToken=redemptionLoadToken", lifecycle)
        self.assertIn("redemptionRewardId!==syncRewardId||redemptionLoadToken!==syncLoadToken", lifecycle)
        self.assertIn("if(redemptionRewardId===rewardId){status(", lifecycle)
        self.assertIn("await loadRedemptions(rewardId)", lifecycle)


    def test_redemption_list_is_invalidated_immediately_when_reward_selection_changes(self):
        source = (WEB_ASSETS / "commands-redeems.js").read_text(encoding="utf-8")
        selection = source.split("async function selectItem(item,existing){", 1)[1].split("selected={kind:item.kind", 1)[0]
        self.assertIn("nextRedemptionRewardId=item.kind===\"redeem\"", selection)
        self.assertIn("redemptionLoadToken++", selection)
        self.assertIn("redemptionCursors=[null];redemptionPageIndex=0", selection)
        self.assertIn("if(redemptionSyncTimer){clearInterval(redemptionSyncTimer);redemptionSyncTimer=null;}", selection)

    def test_redemption_connection_status_polling_ignores_stale_responses(self):
        source = self.commands_redeems_js
        start = source.index("async function refreshRedemptionStatus(){")
        end = source.index("function startRedemptionStatusPolling()", start)
        polling = source[start:end]
        self.assertIn("const statusToken=++redemptionStatusLoadToken", polling)
        self.assertIn("if(statusToken!==redemptionStatusLoadToken)return", polling)
        self.assertIn("if(statusToken===redemptionStatusLoadToken)", polling)
        self.assertIn("redemptionStatusLoadToken=0", source)


    def test_commands_redeems_dashboard_surfaces_twitch_reconciliation_health(self):
        backend = (Path(__file__).resolve().parents[1] / "webapp.py").read_text(encoding="utf-8")
        self.assertIn('"redemption_reconciliation": redemption_reconciliation', backend)
        self.assertIn('redemption_reconciliation_health', backend)
        self.assertIn('id="commands-redeems-reconciliation-health"', self.index_html)
        self.assertIn("function renderRedemptionReconciliationHealth(snapshot)", self.commands_redeems_js)
        self.assertIn("data.redemption_reconciliation", self.commands_redeems_js)
        self.assertIn('snapshot.consecutive_failures', self.commands_redeems_js)
        self.assertIn('snapshot.next_run_at', self.commands_redeems_js)
        self.assertIn('result.not_in_status_filter', self.commands_redeems_js)

    def test_dashboard_surfaces_required_chat_recovery_outcome(self):
        self.assertIn('runtime.native_twitch_eventsub?.required_chat_recovery_history', self.app_js)
        self.assertIn('["recovered","failed"].includes(item.result)', self.app_js)
        self.assertIn('"Required chat "+latestChatRecovery.result', self.app_js)
        self.assertIn('latestChatRecovery.reason', self.app_js)
        self.assertIn('"Required chat recovery history:"', self.app_js)
        self.assertIn('data.required_chat_recovery_history', self.app_js)
        self.assertIn('new Date(Number(item.at)*1000).toLocaleString()', self.app_js)
        self.assertIn('.slice(-1)[0]', self.app_js)



    def test_native_twitch_actions_are_all_selectable_and_have_editor_guidance(self):
        help_start = self.app_js.index("const subactionHelp={")
        help_end = self.app_js.index("\\n };", help_start)
        help_block = self.app_js[help_start:help_end]
        twitch_types = re.findall(r'^\\s*"(twitch\\.[^"]+)":\\{purpose:', help_block, re.MULTILINE)
        self.assertTrue(twitch_types, "Native Twitch action help catalogue must not be empty")

        picker_start = self.index_html.index('id="actions-step-type"')
        picker_end = self.index_html.index("</select>", picker_start)
        picker = self.index_html[picker_start:picker_end]
        for action_type in twitch_types:
            with self.subTest(action_type=action_type):
                self.assertIn(f'<option value="{action_type}">', picker)
                self.assertIn(f'"{action_type}"', self.app_js)
                self.assertIn(f'"{action_type}":{{purpose:', help_block)

    def test_twitch_content_classification_action_is_discoverable_and_configurable(self):
        action_type = "twitch.channel.set_content_classification_labels"
        self.assertIn(f'"{action_type}":{{purpose:', self.app_js)
        self.assertIn(f'step.type==="{action_type}"', self.app_js)
        self.assertIn('"DrugsIntoxication"', self.app_js)
        self.assertIn('"SexualThemes"', self.app_js)
        self.assertIn('"ViolentGraphic"', self.app_js)
        self.assertIn('"Gambling"', self.app_js)
        self.assertIn('"MatureGame"', self.app_js)
        self.assertIn('"Profanity"', self.app_js)


    def test_eventsub_dashboard_exposes_pending_retry_queue_and_overflow(self):
        self.assertIn('"Pending delivery retries: "+notificationCount("pending_admissions")', self.app_js)
        self.assertIn('"Pending delivery overflow (not retained): "+notificationCount("pending_admission_overflow")', self.app_js)
        self.assertIn('"Retry callbacks per socket turn: "+notificationCount("pending_admission_batch_size")', self.app_js)

    def test_chat_command_trigger_has_a_simple_default_and_collapsed_advanced_options(self):
        self.assertIn('type==="chat.command"?{command:"!command",case_sensitive:false}:{}', self.app_js)
        self.assertIn('field("Command token","command","e.g. !pp")', self.app_js)
        self.assertIn('make("summary","Advanced options")', self.app_js)
        self.assertIn('fieldTarget=advanced', self.app_js)


if __name__ == "__main__":
    unittest.main()

    def test_core_scope_actions_are_discoverable_and_configurable_in_native_editor(self):
        for action_type in (
            "core.variables.get", "core.arguments.get-argument",
            "core.arguments.clear-arguments",
            "core.arguments.copy-argument",
            "core.variables.clear",
            "core.variables.copy",
            "core.json.object-keys", "core.json.object-values", "core.json.object-size", "core.json.object-has-key", "core.json.object-merge", "core.json.object-pick", "core.json.object-entries", "core.json.get-path",
            "core.json.array-append", "core.json.array-insert", "core.json.array-replace", "core.json.array-remove", "core.json.array-concat", "core.json.array-slice", "core.json.array-reverse", "core.json.array-sort", "core.json.array-filter", "core.json.array-unique", "core.json.array-contains", "core.json.array-count", "core.json.array-index-of", "core.json.set-path", "core.json.delete-path",
            "core.variables.toggle",
            "core.variables.set", "core.variables.increment", "core.variables.delete",
            "core.arguments.set-argument", "core.arguments.delete-argument",
        ):
            with self.subTest(action_type=action_type):
                self.assertIn(f'<option value="{action_type}">', self.index_html)
                self.assertIn(f'"{action_type}":{{purpose:', self.app_js)
        self.assertIn('step.type==="core.json.object-values"', self.app_js)
        self.assertIn('step.type==="core.json.object-size"', self.app_js)
        self.assertIn('step.type==="core.json.object-has-key"', self.app_js)
        self.assertIn('step.type==="core.json.object-merge"', self.app_js)
        self.assertIn('step.type==="core.json.object-pick"', self.app_js)
        self.assertIn('step.type==="core.json.object-entries"', self.app_js)
        self.assertIn('step.type==="core.variables.get"', self.app_js)
        self.assertIn('step.type==="core.arguments.get-argument"', self.app_js)
        self.assertIn('step.type==="core.variables.set"', self.app_js)
        self.assertIn('step.type==="core.arguments.set-argument"', self.app_js)
        self.assertIn('step.type==="core.variables.delete"', self.app_js)
        self.assertIn('step.type==="core.arguments.delete-argument"', self.app_js)


    def test_eventsub_overflow_redemption_recovery_is_selectable(self):
        self.assertIn('id="twitch-eventsub-recover-overflow"', self.index_html)
        self.assertIn('async function recoverNativeEventSubOverflow', self.app_js)
        self.assertIn('/api/v1/twitch/eventsub/recover-overflowed-redemptions', self.app_js)
        self.assertIn('pending_admission_overflow_first_seen_by_type', self.app_js)
        self.assertIn('Partial recovery:', self.app_js)
        self.assertIn('recovery.partial_reasons', self.app_js)
        self.assertIn('recovery.pages_scanned', self.app_js)


    def test_action_template_editors_offer_nested_event_field_insertion(self):
        for path in (
            "event.data.guest_user_name",
            "event.data.participants.0.broadcaster_user_name",
            "event.meta.event_type",
            "event_meta.delivery_id",
        ):
            self.assertIn(path, self.app_js)
        self.assertIn("Insert event fields (nested paths supported)", self.app_js)
        self.assertIn('target.setRangeText(token,start,end,"end")', self.app_js)
        self.assertIn("Available fields depend on the trigger.", self.app_js)


    def test_event_template_picker_filters_fields_by_enabled_action_triggers(self):
        self.assertIn('const triggerTypes=[...new Set((selected()?.triggers||[]).filter(item=>item.enabled!==false).map(item=>item.type))]', self.app_js)
        self.assertIn('{match:/guest_star/,label:"Guest Star"', self.app_js)
        self.assertIn('{match:/shared_chat/,label:"Shared Chat"', self.app_js)
        self.assertIn('{match:/poll/,label:"Poll"', self.app_js)
        self.assertIn('{match:/prediction/,label:"Prediction"', self.app_js)
        self.assertIn('if(!groups.length)details.append', self.app_js)
        self.assertIn('event_meta.channel_id', self.app_js)


    def test_trigger_catalogue_supplies_template_field_metadata(self):
        for trigger_type in (
            "chat.message", "channel.guest_star", "channel.shared_chat",
            "channel.poll", "channel.prediction", "channel.hype_train",
            "channel.goal", "channel.charity", "channel.update",
            "channel.shoutout", "channel.follow", "channel.subscription",
        ):
            marker = '"type":"' + trigger_type + '"'
            entry = self.trigger_catalogue[self.trigger_catalogue.index(marker):]
            self.assertIn('"template_fields"', entry[:entry.index("},") + 2])
        self.assertIn("state.triggerCatalogue.find(item=>item.type===type)", self.app_js)
        self.assertIn("entry.template_fields", self.app_js)
        self.assertNotIn('{match:/guest_star/', self.app_js)


    def test_event_template_picker_renders_searchable_field_preview(self):
        self.assertIn('search.placeholder="Filter available event fields"', self.app_js)
        self.assertIn('fieldList.className="event-template-field-list"', self.app_js)
        self.assertIn('field.element.hidden=!match', self.app_js)
        self.assertIn('field.path.includes(query)', self.app_js)
        self.assertIn('field.label.includes(query)', self.app_js)
        self.assertIn('make("code",path)', self.app_js)
        self.assertIn('button.setAttribute("aria-label","Insert ${"+path+"}")', self.app_js)


    def test_event_template_preview_shows_illustrative_nested_field_values(self):
        self.assertIn("const sampleValues={", self.app_js)
        self.assertIn('sampleForPath(path)', self.app_js)
        self.assertIn('make("span","Example: "+sampleForPath(path))', self.app_js)
        self.assertIn("Illustrative value only; actual event values depend on the trigger.", self.app_js)
        self.assertIn('user_name:"SampleViewer"', self.app_js)
        self.assertIn('guest_user_name:"GuestCreator"', self.app_js)
        self.assertIn('message:"Hello, chat!"', self.app_js)


    def test_event_template_picker_builds_trigger_specific_sample_payload_json(self):
        self.assertIn('Preview sample event payload', self.app_js)
        self.assertIn('const buildSamplePayload=entry=>', self.app_js)
        self.assertIn('entry.template_fields', self.app_js)
        self.assertIn('JSON.stringify(buildSamplePayload(entry),null,2)', self.app_js)
        self.assertIn('Illustrative and are not captured from a live Twitch event.', self.app_js)
        self.assertIn('["__proto__","prototype","constructor"]', self.app_js)
        self.assertIn('payloadSelect.addEventListener("change",renderPayload)', self.app_js)


    def test_event_template_tester_resolves_sample_paths_and_reports_unknowns(self):
        self.assertIn('Test a template with sample event data', self.app_js)
        self.assertIn('const resolveSamplePath=(root,path)=>', self.app_js)
        self.assertIn('path.startsWith("event.")', self.app_js)
        self.assertIn('path.startsWith("event_meta.")', self.app_js)
        self.assertIn('Unknown sample field(s): ', self.app_js)
        self.assertIn('non-sample or non-scalar value', self.app_js)
        self.assertIn('testOutput.dataset.status="success"', self.app_js)
        self.assertIn('testOutput.dataset.status="warning"', self.app_js)


    def test_action_save_validates_event_template_paths_against_enabled_triggers(self):
        self.assertIn("const validateActionTemplateReferences=action=>", self.app_js)
        self.assertIn('filter(trigger=>trigger&&trigger.enabled!==false)', self.app_js)
        self.assertIn('knownEventPaths.add(field[0])', self.app_js)
        self.assertIn('knownMetadataPaths.add(field[0])', self.app_js)
        self.assertIn('validateActionTemplateReferences(a)', self.app_js)
        self.assertIn('Action not saved. Unknown event template field(s)', self.app_js)

    def test_save_all_blocks_invalid_event_template_references_before_writing(self):
        self.assertIn('const invalidDrafts=drafts.map(action=>({action,paths:validateActionTemplateReferences(action)}))', self.app_js)
        self.assertIn('Save All blocked by unknown event template fields', self.app_js)
        validation = self.app_js.index('const invalidDrafts=drafts.map(action=>({action,paths:validateActionTemplateReferences(action)}))')
        first_write = self.app_js.index('await api("/api/v1/actions/definitions/save"', validation)
        self.assertLess(validation, first_write)
