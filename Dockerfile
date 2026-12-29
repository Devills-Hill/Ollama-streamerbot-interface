FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_DATA_DIR=/data \
    WEB_HOST=0.0.0.0 \
    WEB_PORT=8000

WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY action_reference_catalog.py action_local_signals.py action_quotes.py action_points.py action_file_tail_scheduler.py action_file_watcher_scheduler.py action_file_watcher_registry.py sub_counter.py membership_groups.py chat_message_utils.py command_redeem_catalog.py command_redeem_dispatch.py command_redeem_dedupe.py command_redeem_history.py command_redeem_migration.py command_redeem_queue.py command_redeem_runtime.py command_redeem_observer.py command_redeem_service.py command_redeem_profiles.py command_redeem_subscriptions.py twitch_oauth_browser.py action_definitions.py reusable_subaction_sets.py action_execution.py action_history.py action_invocation_journal.py action_recovery_audit.py coordinated_recovery.py recovery_checkpoint_webhook.py recovery_checkpoint_outbox.py moderation_audit.py action_queue.py queue_policy_store.py action_timer_scheduler.py action_input_prompts.py action_global_variables.py action_service.py action_trigger_router.py trigger_catalogue.py provider_contracts.py execution_variables.py backup_manager.py backup_scheduler.py capability_contracts.py capability_manager.py character_profile.py config_profiles.py config_transfer.py diagnostics.py hardware_detection.py prompt_lab.py safety_controls.py setup_wizard.py update_manager.py usage_analytics.py webapp.py runtime_settings.py llama_runtime.py personality.py character_guide.py character_continuity.py streamerbot_protocol.py streamerbot_connection.py viewer_memory.py viewer_conversation_memory.py channel_conversation_memory.py headless_runtime.py provider_registry.py streamerbot_provider_adapter.py twitch_provider_adapter.py native_event_subscriptions.py twitch_http.py twitch_eventsub.py twitch_chat_sender.py twitch_moderation.py twitch_redemption_status.py twitch_user_oauth.py twitch_credentials.py twitch_app_token.py twitch_helix.py headless_runtime_policy.py proactive_policy.py headless_chat_history.py headless_stream_context.py headless_stream_lifecycle.py obs_stream_status.py obs_event_client.py obs_event_normalizer.py headless_connection_policy.py headless_event_policy.py headless_chat_payload.py headless_chat_identity.py obs_connection_config.py chat_routing.py chat_trigger_policy.py migration_manager.py model_manager.py model_parameters.py network_access.py /app/
COPY VERSION CHANGELOG.md /app/
COPY data/reference /app/data/reference
COPY web /app/web
COPY tests /app/tests
RUN useradd --system --uid 10001 --create-home appuser \
    && mkdir -p /data /models \
    && chown -R appuser:appuser /app /data /models
USER appuser
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/healthz', timeout=2).read()" || exit 1
CMD ["python", "/app/webapp.py"]
