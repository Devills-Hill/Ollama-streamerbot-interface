"""Regression checks for native Twitch dashboard action editors."""

from pathlib import Path
import unittest


class TwitchDashboardEditorRegressionTests(unittest.TestCase):
    def test_poll_and_prediction_choices_split_on_real_newlines(self):
        source = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn(r"outcomes.value.split(/\r?\n/)", source)
        self.assertIn(r'outcomes.join("\n")', source)
        self.assertIn(r"choices.value.split(/\r?\n/)", source)
        self.assertNotIn(r"outcomes.value.split(/\\r?\\n/)", source)
        self.assertNotIn(r"choices.value.split(/\\r?\\n/)", source)

    def test_stream_marker_and_raid_have_independent_editor_branches(self):
        source = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('}else if(step.type==="twitch.stream_marker.create"){', source)
        self.assertIn('}else if(step.type==="twitch.raid.create"){', source)

    def test_twitch_chat_color_editor_exposes_named_colors_and_serializes_color(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('}else if(step.type==="twitch.chat.color.set"){', source)
        self.assertIn('color.value=step.config.color||"blue";', source)
        self.assertIn('readStepConfig=()=>({color:color.value});', source)
        self.assertIn('user:manage:chat_color', source)
        self.assertIn('<option value="twitch.chat.color.set">Set Twitch chat username color</option>', palette)

    def test_channel_metadata_editors_preserve_round_trip_contracts(self):
        source = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('}else if(step.type==="twitch.channel.set_language"){', source)
        self.assertIn('language:language.value.trim()', source)
        self.assertIn('}else if(step.type==="twitch.channel.set_tags"){', source)
        self.assertIn('tags.value=Array.isArray(step.config.tags)?step.config.tags.join("\\n"):"";', source)
        self.assertIn(r'tags:tags.value.split(/\r?\n/).map(x=>x.trim()).filter(Boolean)', source)
        self.assertIn('}else if(step.type==="twitch.channel.set_content_classification_labels"){', source)
        self.assertIn('if(Object.prototype.hasOwnProperty.call(labels,id)||value==="true")selected[id]=value==="true";', source)

    def test_core_variable_type_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('"core.variables.get-type"', source)
        self.assertIn('Core · Get execution variable type', palette)

    def test_core_variable_exists_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('"core.variables.exists"', source)
        self.assertIn('Core · Check execution variable exists', palette)

    def test_core_variable_get_or_default_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('step.type==="core.variables.get-or-default"', source)
        self.assertIn('Core · Get variable or JSON default', palette)

    def test_core_argument_copy_or_default_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('step.type==="core.arguments.copy-or-default"', source)
        self.assertIn('Core · Copy argument or JSON default', palette)

    def test_core_argument_get_or_empty_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('step.type==="core.arguments.get-or-empty"', source)
        self.assertIn('Core · Get invocation argument or empty', palette)

    def test_core_argument_to_variable_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('step.type==="core.arguments.to-variable"', source)
        self.assertIn('Core · Copy invocation argument to variable', palette)

    def test_core_variable_to_argument_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('step.type==="core.variables.to-argument"', source)
        self.assertIn('Core · Copy variable to invocation argument', palette)

    def test_core_argument_get_or_default_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('step.type==="core.arguments.get-or-default"', source)
        self.assertIn('Core · Get invocation argument or default', palette)
        self.assertIn('default_value:JSON.parse(fallback.value)', source)

    def test_core_argument_to_variable_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('step.type==="core.arguments.to-variable"', source)
        self.assertIn('Core · Copy invocation argument to variable', palette)

    def test_core_argument_get_type_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('"core.arguments.get-type"', source)
        self.assertIn('Core · Get invocation argument type', palette)

    def test_core_argument_exists_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('"core.arguments.exists"', source)
        self.assertIn('Core · Check invocation argument exists', palette)
        self.assertIn('"core.arguments.exists"].includes(step.type)', source)

    def test_core_argument_clear_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('step.type==="core.arguments.clear-arguments"', source)
        self.assertIn('readStepConfig=()=>({});', source)
        self.assertIn('"core.arguments.clear-arguments":{purpose:', source)
        self.assertIn('Core · Clear invocation arguments', palette)

    def test_core_variable_clear_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('step.type==="core.variables.clear"', source)
        self.assertIn('readStepConfig=()=>({});', source)
        self.assertIn('"core.variables.clear":{purpose:', source)
        self.assertIn('Core · Clear execution variables', palette)

    def test_core_variable_delete_editor_and_palette_are_available(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('step.type==="core.variables.delete"', source)
        self.assertIn('readStepConfig=()=>({name:variableName.value});', source)
        self.assertIn('"core.variables.delete":{purpose:', source)
        self.assertIn('Core · Delete execution variable', palette)

    def test_core_json_set_path_editor_documents_array_index_segments(self):
        source = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
        self.assertIn('make("label","Object path (dot-separated keys/array indexes)"),path', source)

    def test_commands_redeems_load_ignores_stale_refresh_responses(self):
        source = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        load = source[source.index("async function load(forceRewardRefresh=false)"):source.index("async function loadMigrationInventory")]
        self.assertIn("const currentLoad=++pageLoadToken;", load)
        self.assertIn("if(currentLoad!==pageLoadToken)return;", load)
        self.assertIn("if(currentLoad===pageLoadToken)status(", load)
        self.assertIn('if(currentLoad===pageLoadToken)status("Could not load profiles:', load)

    def test_commands_redeems_history_exports_filtered_csv(self):
        source = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        self.assertIn('textContent="Export matching history (CSV)"', source)
        self.assertIn('exportQuery.set("outcome",historyOutcome)', source)
        self.assertIn('limit:"200"', source)
        self.assertIn('new Blob([csv],{type:"text/csv;charset=utf-8"})', source)
        self.assertIn('text.replace(/"/g,\'""\')', source)
        self.assertIn('if(exportToken!==historyLoadToken||!historyIsCurrent())return;', source)

    def test_twitch_redemption_export_walks_all_cursor_pages_safely(self):
        source = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        self.assertIn('textContent="Export all results (CSV)"', source)
        self.assertIn('do{', source[source.index('const exportAll=document.createElement("button")'):source.index('const selected=new Set()', source.index('const exportAll=document.createElement("button")'))])
        self.assertIn('cursors.has(next)', source)
        self.assertIn('pages<100', source)
        self.assertIn('let next=null,pages=0', source)
        self.assertIn('seen.has(item.id)', source)
        self.assertIn('if(loadToken!==redemptionLoadToken||redemptionRewardId!==rewardId)return;', source)
        self.assertIn('100-page safety limit was reached', source)

    def test_commands_redeems_profile_backup_imports_only_disabled_drafts(self):
        root = Path(__file__).resolve().parents[1]
        source = (root / "web" / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        palette = (root / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn('format:"localcast-ai.commands-redeems"', source)
        self.assertIn('profile=>({...profile,enabled:false})', source)
        self.assertIn('payload.profiles.length>500', source)
        self.assertIn('file.size>2*1024*1024', source)
        self.assertIn('expected_revision:revision', source[source.index("async function importProfileBackup"):source.index("function init()")])
        self.assertIn('enabled:false', source[source.index("async function importProfileBackup"):source.index("function init()")])
        self.assertIn('commands-redeems-export-profiles', palette)
        self.assertIn('commands-redeems-import-file', palette)


class CommandsRedeemsStatusFilterMarkupTests(unittest.TestCase):
    def test_profile_status_filter_controls_are_present(self):
        from pathlib import Path
        html = (Path(__file__).resolve().parents[1] / "web" / "index.html").read_text(encoding="utf-8")
        script = (Path(__file__).resolve().parents[1] / "web" / "assets" / "js" / "commands-redeems.js").read_text(encoding="utf-8")
        for control in ("commands-redeems-state-all", "commands-redeems-state-enabled", "commands-redeems-state-disabled"):
            self.assertIn(control, html)
            self.assertIn(control, script)
        self.assertIn('activeState==="enabled"?!!x.profile?.enabled:!x.profile?.enabled', script)
