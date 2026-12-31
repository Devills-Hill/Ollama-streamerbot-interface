from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def test_sub_counter_increment_is_available_in_action_palette():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert '<option value="sub_counter.increment">Increment application sub-counter</option>' in html


def test_sub_counter_increment_editor_round_trips_amount_and_rollover():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '"sub_counter.increment"].includes(step.type)' in app
    assert 'step.config.amount??1' in app
    assert 'step.config.rollover_at??0' in app
    assert 'amount:/^\\\\d+$/.test(amount.value.trim())?Number(amount.value):amount.value.trim()' in app
    assert 'rollover_at:/^\\\\d+$/.test(rollover.value.trim())?Number(rollover.value):rollover.value.trim()' in app

def test_twitch_channel_count_actions_start_with_valid_broadcaster_configuration():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'type==="twitch.channel.subscriber_count")config={...(value?{broadcaster_id:value}:{}),variable_name:"twitchSubscribers"}' in app
    assert 'type==="twitch.channel.follower_count")config={...(value?{broadcaster_id:value}:{}),variable_name:"twitchFollowers"}' in app
    assert 'type==="twitch.channel.latest_follower")config={...(value?{broadcaster_id:value}:{}),variable_name:"twitchLatestFollower"}' in app


def test_twitch_follow_age_quick_add_starts_with_valid_target_configuration():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert 'type==="twitch.channel.follow_age")config={...(value?{broadcaster_id:value}:{}),target_source:"invoking_user",target_variable:"targetUser",variable_name:"followAge"}' in app
    assert html.count('value="twitch.channel.latest_follower"') == 1
    assert 'value="twitch.channel.follow_age"' in html


def test_twitch_user_profile_quick_add_uses_nonempty_login_default():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'type==="twitch.user.profile")config={login:value||"username",variable_name:"twitchUser"}' in app


def test_twitch_user_profile_editor_exposes_exclusive_login_or_user_id_lookup():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'if(step.type==="twitch.user.profile")' in app
    assert '[["login","Twitch login"],["user_id","Twitch user ID"]]' in app
    assert 'readStepConfig=()=>({[source.value]:source.value==="login"?login.value.trim():userId.value.trim(),variable_name:output.value.trim()||"twitchUser"})' in app
    assert 'Enter exactly one Twitch login or numeric user ID.' in app


def test_twitch_follow_age_and_ban_editor_branches_are_distinct():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'else if(step.type==="twitch.channel.follow_age")' in app
    assert 'else if(step.type==="moderation.ban")' in app
    assert 'target_source:source.value,target_variable:targetVariable.value.trim()||"targetUser"' in app
    assert 'Permanent and high-impact. The verified actor ID' in app
    assert 'twitch.channel.follow_age"){){' not in app


def test_twitch_channel_lookup_editors_round_trip_broadcaster_and_output_prefix():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    for action in ("twitch.channel.info", "twitch.channel.viewer_count", "twitch.channel.subscriber_count", "twitch.channel.follower_count", "twitch.channel.latest_follower"):
        assert action in app
    assert 'const defaults={"twitch.channel.info":"twitchChannel"' in app
    assert 'broadcaster_id:broadcaster.value.trim()' in app
    assert 'variable_name:output.value.trim()||defaults[step.type]' in app


def test_twitch_channel_editor_guides_numeric_broadcaster_ids():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'broadcaster.pattern="[0-9]*"' in app
    assert 'Enter a numeric Twitch broadcaster ID, or leave blank to use the event channel.' in app


def test_twitch_eventsub_dashboard_exposes_required_retry_blocked_and_exhausted_states():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'const requiredRetry=data.required_chat_retry_state' in app
    assert 'requiredRetryStatus==="blocked"?"Retry after authorization"' in app
    assert 'requiredRetryStatus==="exhausted"?"Automatic retries are exhausted' in app
    assert 'requiredRetryStatus==="running"||requiredRetryStatus==="manual_pending"' in app
    assert '"blocked","stopped"].includes(retryInfo.status)' in app
    assert 'retryStatus==="blocked")detail.title' in app
    assert 'retryStatus==="stopped")detail.title' in app


def test_membership_group_backup_export_uses_valid_escaped_newline():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'JSON.stringify(documentData,null,2)+"\\n"' in app


def test_twitch_raid_action_is_available_and_has_explicit_target_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="twitch.raid.create">Start Twitch raid</option>' in html
    assert 'else if(step.type==="twitch.raid.create")' in app
    assert 'readStepConfig=()=>({user_id:target.value.trim()})' in app
    assert 'channel:manage:raids' in app
    assert 'A timeout is ambiguous, so check Twitch before retrying.' in app


def test_twitch_pinned_chat_actions_are_available_and_have_editors():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    for action in ("twitch.chat.pin.get", "twitch.chat.pin", "twitch.chat.pin_duration.update", "twitch.chat.unpin"):
        assert f'value="{action}"' in html
        assert action in app
    assert "twitchPinnedMessage" in app


def test_chat_action_editor_exposes_sender_identity_and_safe_fallback():
    app = (Path(__file__).parents[1] / "web" / "assets" / "js" / "app.js").read_text()
    assert '["true","Bot account"],["false","Broadcaster account"]' in app
    assert 'step.config.allow_sender_fallback===true' in app
    assert 'allow_sender_fallback:fallback.checked' in app
    assert 'bot:sender.value==="true"' in app


def test_chat_send_editor_only_advertises_the_native_twitch_transport():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '[[ "twitch","Twitch (native runtime)"]]' in app
    assert 'Platform (currently supported)' in app
    assert '["youtube","YouTube"]' not in app
    assert '["kick","Kick"]' not in app

def test_twitch_reward_redemption_editor_exposes_redeemer_identity_filters_and_preview_data():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'field("Redeemer Twitch user ID (exact)","user_id","text","",32)' in app
    assert 'field("Redeemer login (exact)","user_login","text","",25)' in app
    assert 'field("Redeemer display name (exact)","user_name","text","",25)' in app
    assert '"user_id","user_login","user_name"].forEach(key=>' in app
    assert 'user_id:config.user_id||"sample-viewer-id"' in app
    assert 'user_login:config.user_login||"sample_viewer"' in app
    assert 'user_name:config.user_name||"Sample Viewer"' in app

def test_chat_command_editor_accepts_full_custom_prefix_command_length():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'input.maxLength=key==="command"?128:500;' in app
    assert 'field("Command token (for example !hello or ?hello)","command");' in app


def test_chat_command_editor_validates_command_tokens_and_aliases_before_save():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'const tokenPattern=/^[^A-Za-z0-9_\\s]{1,8}[A-Za-z0-9_-]{1,120}$/' in app
    assert 'draft.commands.length>25' in app
    assert 'new Set(draft.commands.map(token=>token.toLowerCase())).size!==draft.commands.length' in app
    assert 'Enter 1–25 unique command aliases.' in app
    assert 'Enter a command token with a punctuation prefix' in app


def test_chat_command_editor_exposes_argument_matching_and_count_filters():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    for field in (
        'field("Arguments contain (case-insensitive)","arguments_contains")',
        'field("Arguments equal (case-insensitive)","arguments_equals")',
        'field("Arguments start with","arguments_starts_with")',
        'field("Arguments end with","arguments_ends_with")',
        'numericField("Minimum argument count","minimum_arguments")',
        'numericField("Maximum argument count","maximum_arguments")',
        'numericField("Argument index (zero-based)","argument_index")',
        'field("Argument at index equals (case-insensitive)","argument_equals")',
    ):
        assert field in app
    assert 'Number.isInteger(draft[key])' in app
    assert 'Number.isInteger(draft[key])' in app

def test_chat_command_editor_exposes_aliases_and_viewer_role_gates():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'make("label","Command aliases (comma-separated)")' in app
    assert 'draft.commands=aliasesInput.value.split(",").map(value=>value.trim()).filter(Boolean)' in app
    assert 'const roleChoices=["broadcaster","moderator","vip","subscriber","founder"]' in app
    assert 'rolePicker("Required viewer roles","required_roles")' in app
    assert 'rolePicker("Excluded viewer roles","excluded_roles")' in app
    assert 'roleChoices.forEach(role=>{' in app

 
def test_twitch_channel_points_redemption_lookup_is_available_and_round_trips_page_configuration():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert 'value="twitch.channel_points.redemptions.get"' in html
    assert 'step.type==="twitch.channel_points.redemptions.get"' in app
    assert 'step.config.variable_name||"twitchRedemptions"' in app
    assert 'step.config.first??50' in app
    assert 'step.config.after||""' in app
    assert 'readStepConfig=()=>({reward_id:reward.value.trim(),...(redemption.value.trim()?{redemption_id:redemption.value.trim()}:{}),' in app
    assert '...(status.value?{status:status.value}:{}),first:Number(first.value)' in app
    assert '"twitch.channel_points.redemptions.get":{purpose:' in app


def test_twitch_channel_points_reward_delete_is_available_in_dashboard_editor():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    assert 'value="twitch.channel_points.reward.delete"' in html
    assert 'step.type==="twitch.channel_points.reward.delete"' in app
    assert 'type==="twitch.channel_points.reward.delete")config={reward_id:""}' in app
    assert '"twitch.channel_points.reward.delete":{purpose:' in app


def test_twitch_channel_points_reward_and_redemption_management_editors_are_discoverable():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    contracts = {
        "twitch.channel_points.rewards.get": ('step.type==="twitch.channel_points.rewards.get"', 'step.config.manageable_only===true'),
        "twitch.channel_points.reward.create": ('step.type==="twitch.channel_points.reward.create"', 'advanced.setCustomValidity("");return {reward:'),
        "twitch.channel_points.reward.update": ('step.type==="twitch.channel_points.reward.update"', 'updates.setCustomValidity("")'),
        "twitch.channel_points.redemption.update": ('step.type==="twitch.channel_points.redemption.update"', 'status:status.value});'),
    }
    for action, fragments in contracts.items():
        assert f'value="{action}"' in html
        for fragment in fragments:
            assert fragment in app
    assert 'Requires channel:manage:redemptions' in app
    assert 'Use {{rewardId}} and {{redemptionId}} to target the redemption that fired the Twitch trigger.' in app

def test_twitch_redemption_trigger_preview_uses_twitch_provider_for_native_matching():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'event:{provider:trigger.type==="sub_counter.rollover"?"local":(eventType.startsWith("channel.")' in app

def test_reward_redemption_trigger_editor_round_trips_exact_redemption_id():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'field("Redemption ID (exact)","redemption_id")' in app
    assert '"reward_id","redemption_id","reward_title"' in app
    assert 'redemption_id:config.redemption_id||"sample-redemption"' in app

def test_reward_redemption_identity_editor_uses_twitch_field_limits():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'field("Redeemer Twitch user ID (exact)","user_id","text","",32)' in app
    assert 'field("Redeemer login (exact)","user_login","text","",25)' in app
    assert 'field("Redeemer display name (exact)","user_name","text","",25)' in app



def test_core_variable_decrement_is_available_and_round_trips_editor_configuration():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.decrement">Core · Decrement execution variable</option>' in html
    assert 'step.type==="core.variables.decrement"' in app
    assert 'step.type==="core.variables.decrement"?"Decrement amount":step.type==="core.variables.multiply"' in app
    assert 'step.type==="core.variables.decrement"?"Decrement by":step.type==="core.variables.multiply"' in app
    assert '"core.variables.decrement":{purpose:"Decrements a numeric execution variable."' in app
    assert 'type==="core.variables.increment"||type==="core.variables.decrement"||type==="core.variables.multiply"||type==="core.variables.divide"||type==="core.variables.modulo")config={name:value||"counter",amount:1}' in app


def test_core_variable_multiply_is_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.multiply">Core · Multiply execution variable</option>' in html
    assert 'step.type==="core.variables.multiply"' in app
    assert 'step.type==="core.variables.multiply"?"Multiply amount":step.type==="core.variables.divide"' in app
    assert 'step.type==="core.variables.multiply"?"Multiply by":step.type==="core.variables.divide"' in app
    assert '"core.variables.multiply":{purpose:"Multiplies a numeric execution variable."' in app
    assert 'type==="core.variables.increment"||type==="core.variables.decrement"||type==="core.variables.multiply"||type==="core.variables.divide"||type==="core.variables.modulo")config={name:value||"counter",amount:1}' in app


def test_core_variable_divide_is_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.divide">Core · Divide execution variable</option>' in html
    assert 'step.type==="core.variables.divide"' in app
    assert 'step.type==="core.variables.divide"?"Division amount":step.type==="core.variables.modulo"' in app
    assert 'step.type==="core.variables.divide"?"Divide by":step.type==="core.variables.modulo"' in app
    assert '"core.variables.divide":{purpose:"Divides a numeric execution variable."' in app
    assert 'type==="core.variables.increment"||type==="core.variables.decrement"||type==="core.variables.multiply"||type==="core.variables.divide"||type==="core.variables.modulo")config={name:value||"counter",amount:1}' in app


def test_core_variable_modulo_is_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.modulo">Core · Modulo execution variable</option>' in html
    assert 'step.type==="core.variables.modulo"' in app
    assert 'step.type==="core.variables.modulo"?"Modulo divisor":"Increment amount"' in app
    assert 'step.type==="core.variables.modulo"?"Modulo by":"Increment by"' in app
    assert '"core.variables.modulo":{purpose:"Stores the remainder after dividing a numeric execution variable."' in app
    assert 'type==="core.variables.modulo")config={name:value||"counter",amount:1}' in app


def test_core_variable_absolute_is_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.absolute">Core · Absolute execution variable</option>' in html
    assert 'type==="core.variables.absolute")config={name:value||"counter"}' in app
    assert '"core.variables.absolute":{purpose:"Replaces a numeric execution variable with its absolute value."' in app


def test_core_variable_power_is_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.power">Core · Power execution variable</option>' in html
    assert 'type==="core.variables.power")config={name:value||"counter",exponent:2}' in app
    assert '"core.variables.power":{purpose:"Raises a numeric execution variable to a power."' in app


def test_core_variable_round_is_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.round">Core · Round execution variable</option>' in html
    assert 'type==="core.variables.round")config={name:value||"counter",digits:0}' in app
    assert 'step.type==="core.variables.round"' in app
    assert 'Decimal places (negative rounds to tens/hundreds)' in app
    assert '"core.variables.round":{purpose:"Rounds a numeric execution variable to a chosen decimal precision."' in app


def test_core_variable_clamp_is_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.clamp">Core · Clamp execution variable</option>' in html
    assert 'type==="core.variables.clamp")config={name:value||"counter",minimum:0,maximum:100}' in app
    assert 'step.type==="core.variables.clamp"' in app
    assert 'Minimum cannot exceed maximum.' in app
    assert '"core.variables.clamp":{purpose:"Constrains a numeric execution variable within inclusive minimum and maximum bounds."' in app


def test_core_variable_minimum_and_maximum_are_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.minimum">Core · Minimum execution variable</option>' in html
    assert '<option value="core.variables.maximum">Core · Maximum execution variable</option>' in html
    assert 'type==="core.variables.minimum"||type==="core.variables.maximum")config={name:value||"counter",amount:0}' in app
    assert 'step.type==="core.variables.minimum"||step.type==="core.variables.maximum"' in app
    assert '"core.variables.minimum":{purpose:"Stores the smaller of an execution variable and a comparison value."' in app
    assert '"core.variables.maximum":{purpose:"Stores the larger of an execution variable and a comparison value."' in app


def test_core_variable_random_is_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.random">Core · Random execution variable</option>' in html
    assert 'type==="core.variables.random")config={name:value||"roll",minimum:1,maximum:100,integer:true}' in app
    assert 'step.type==="core.variables.random"' in app
    assert 'Whole-number result' in app
    assert '"core.variables.random":{purpose:"Generates a random number and stores it in an execution variable."' in app


def test_core_variable_percentage_actions_are_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.increase-percentage">Core · Increase variable by percentage</option>' in html
    assert '<option value="core.variables.decrease-percentage">Core · Decrease variable by percentage</option>' in html
    assert 'type==="core.variables.increase-percentage"||type==="core.variables.decrease-percentage")config={name:value||"counter",amount:10}' in app
    assert 'step.type==="core.variables.increase-percentage"||step.type==="core.variables.decrease-percentage"' in app
    assert '"core.variables.increase-percentage":{purpose:"Increases an execution variable by a percentage of its current value."' in app
    assert '"core.variables.decrease-percentage":{purpose:"Decreases an execution variable by a percentage of its current value."' in app


def test_core_variable_percentage_of_is_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.percentage-of">Core · Calculate percentage of value</option>' in html
    assert 'type==="core.variables.percentage-of")config={name:value||"result",percent:10,reference:100}' in app
    assert 'step.type==="core.variables.percentage-of"' in app
    assert 'Reference source' in app
    assert 'reference_variable:referenceVariable.value' in app


def test_core_variable_absolute_and_negate_are_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.absolute">Core · Absolute variable value</option>' in html
    assert '<option value="core.variables.negate">Core · Negate variable value</option>' in html
    assert 'type==="core.variables.absolute"||type==="core.variables.negate")config={name:value||"counter"}' in app
    assert 'step.type==="core.variables.absolute"||step.type==="core.variables.negate"' in app
    assert '"core.variables.absolute":{purpose:"Replaces a numeric execution variable with its absolute value."' in app
    assert 'step.type==="core.variables.absolute"||step.type==="core.variables.negate"' in app
    assert 'readStepConfig=()=>({name:variableName.value})' in app


def test_core_variable_power_and_square_root_are_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.power">Core · Power variable value</option>' in html
    assert '<option value="core.variables.square-root">Core · Square root variable value</option>' in html
    assert 'type==="core.variables.power")config={name:value||"counter",exponent:2}' in app
    assert 'type==="core.variables.square-root")config={name:value||"counter"}' in app
    assert 'step.type==="core.variables.power"||step.type==="core.variables.square-root"' in app
    assert '"core.variables.power":{purpose:"Raises a numeric execution variable to a power."' in app
    assert 'step.type==="core.variables.power"||step.type==="core.variables.square-root"' in app


def test_core_variable_floor_and_ceiling_are_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.floor">Core · Floor variable value</option>' in html
    assert '<option value="core.variables.ceiling">Core · Ceiling variable value</option>' in html
    assert 'type==="core.variables.floor"||type==="core.variables.ceiling")config={name:value||"counter"}' in app
    assert 'step.type==="core.variables.floor"||step.type==="core.variables.ceiling"' in app
    assert '"core.variables.floor":{purpose:"Rounds an execution variable down to the nearest integer."' in app
    assert '"core.variables.ceiling":{purpose:"Rounds an execution variable up to the nearest integer."' in app


def test_core_variable_truncate_is_available_in_dashboard_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="core.variables.truncate">Core · Truncate variable value</option>' in html
    assert 'type==="core.variables.truncate")config={name:value||"counter"}' in app
    assert 'step.type==="core.variables.truncate"' in app
    assert '"core.variables.truncate":{purpose:"Removes the fractional part of an execution variable, moving toward zero."' in app


def test_membership_group_contains_is_available_in_action_palette_and_editor():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert '<option value="membership.group.contains">Check invoking viewer membership</option>' in html
    assert 'step.type==="membership.group.contains"' in app
    assert 'membershipGroupContains' in app


def test_action_palette_covers_every_supported_leaf_subaction_type():
    import re
    from action_definitions import _ALLOWED_SUBACTION_TYPES

    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    palette_types = set(re.findall(r'<option\s+value="([^"]+)"', html))
    # These are structural branch nodes, not independently selectable actions.
    structural = {"logic.case", "logic.default"}
    assert _ALLOWED_SUBACTION_TYPES - structural <= palette_types


def test_core_reference_browser_is_separate_and_explicitly_non_executable():
    html = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'id="actions-core-reference"' in html
    assert 'id="actions-core-reference-search"' in html
    assert 'id="actions-core-reference-category"' in html
    assert 'reference only, not executable' in html
    assert '"/api/v1/actions/catalogue/core?"' in app
    assert 'params.set("category",category)' in app
    assert 'coreReferenceCategory?.addEventListener("change",scheduleCoreReferenceSearch)' in app
    assert 'loadCoreReferenceCategories' in app
    assert 'item.execution_status!=="reference_only"' in app
    assert 'renderCoreReferenceResults(result.records)' in app


def test_core_reference_browser_allows_retry_after_initial_catalogue_failure():
    app = (ROOT / "web" / "assets" / "js" / "app.js").read_text(encoding="utf-8")
    assert 'delete coreReferenceRoot.dataset.loaded' in app
    assert 'if(!event.target.open||coreReferenceRoot?.dataset.loaded)return;' in app
