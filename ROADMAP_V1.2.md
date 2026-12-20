December 20, 2026 Streamer.bot WebSocket message decoding audit: the transport passed unbounded recv() results directly to json.loads at handshake, Hello, and steady-state packet paths. Python's JSON decoder also accepts non-standard NaN/Infinity constants by default. Added one shared decoder that caps UTF-8 message size at 1 MiB, rejects invalid UTF-8 and non-standard numeric constants, and routed every inbound decode through it. Added regression coverage for text/bytes limits, invalid UTF-8, and NaN/infinities. The cap is applied immediately after the WebSocket library returns a message; it does not prevent that library's initial frame allocation. Static source review only; tests not run.

December 20, 2026 Streamer.bot discovery payload structure audit: discovery validators bounded known fields and list counts but did not constrain extra fields or nested objects. A peer could therefore return an oversized account object, deeply nested extension data, huge strings, non-finite numbers, or unsupported Python values that passed the known-shape checks and were then cached. Added a shared iterative JSON-shape validator with depth, node, container, key, scalar, integer, and finite-number limits, applied before request-specific validation. Added regression coverage for oversized nested objects, deep nesting, oversized strings, non-JSON values, and non-finite extension values. Static source review only; tests not run.

December 20, 2026 event identity input audit: `increment_event_type_count()` coerced arbitrary source/event objects with `str()`, allowing custom conversion code to execute and potentially raise unexpectedly on the event-processing path. `stable_event_key()` likewise stringified arbitrary nested IDs before applying its length cap. Source/event identifiers now require text, and stable IDs accept only bounded strings or bounded integers; malformed normalized envelopes safely produce no key. Added regression coverage for hostile objects, nested/oversized IDs, and integer compatibility. Static source review only; tests not run.

December 20, 2026 Streamer.bot protocol regression-suite repair: the protocol test module contained a literal escaped newline in its imports, placing the unittest import on the same physical line, and its module runner appeared before a later indented block of test methods. This made the test module syntactically invalid and left the appended regression cases outside the test class. Restored the import line, moved the module runner to the true end of the file, and kept all regression methods inside the test class. Static source inspection only; tests not run.

December 20, 2026 chat event payload shape audit: `parse_chat_event_payload()` used truthiness defaults before validating message/user types, so present invalid values such as `0`, `False`, or an empty string could be silently treated as missing fields and bypass the documented TypeError contract. Missing/null values still receive defaults, while present invalid message/user shapes are now rejected. Added regressions for falsey invalid values and missing/null compatibility. Static source review only; tests not run.

December 20, 2026 Streamer.bot protocol input-boundary audit: subscription JSON had no byte/category/event-count or name-length ceiling, allowing large configuration values to consume excessive parsing and normalization work. Discovery validation limited GetEvents per-category counts but not aggregate entries, while catalog helpers could traverse similarly oversized structures; event metadata and timestamp text were also unbounded. Added payload and aggregate limits, bounded identifiers/timestamps, and regression coverage. Static source review only; tests not run.\n\nDecember 20, 2026 capability/discovery boundary follow-up: tightened the bounded settings JSON walker to reject non-finite floats and changed discovery-key sampling to stop after the first 100 keys without materializing the full provider mapping. Stable event-key hashing now caps identifier and namespace text before hashing. Static source review only; tests not run.\n\nDecember 20, 2026 capability manifest input-boundary audit: settings JSON parsing previously accepted unbounded structures and action allowlists without validating element shape; discovery names sorted the entire provider-supplied key set before truncating it. Added bounded JSON byte/depth/node/container/scalar validation, strict bounded action IDs, capped event counts, and limited discovery enumeration before sorting. Added regressions for oversized and malformed inputs. Static source review only; tests not run.\n\nDecember 20, 2026 event aggregation state audit: existing event-count dictionaries were copied and incremented without validating their shape or values, so booleans, negative/fractional values, huge integers, or oversized keys could contaminate counters or raise unexpected errors. Added strict bounded state validation, saturating increments, bounded source/event preprocessing, and category payload/count limits with regression coverage. Static source review only; tests not run.\n\nDecember 20, 2026 chat-rhythm timestamp audit: append/prune assumed timestamps always arrived in chronological order, so a delayed event could move the cutoff backwards and retain stale entries; NaN/infinite/boolean values could also enter aggregation and produce unreliable state. Added finite timestamp validation, rejected invalid/negative windows, pruned against the greatest observed timestamp, and centralized snapshot filtering so each value is converted and validated once. Added focused regression tests. Static source review only; tests not run.

December 20, 2026 capability configuration-schema audit: `config_schema` was only checked for a top-level dictionary and key count. Nested values were unrestricted, allowing excessive depth/size, non-JSON objects, non-finite numbers and oversized scalar data into manifests. Added iterative structural validation for JSON-only values, bounded depth/node/container/string/key/integer sizes, finite floats and a 16 KiB serialized limit, with focused regression coverage. Static source review only; tests not run.

December 20, 2026 capability compatibility audit: manifest validation accepted reversed application-version ranges (minimum greater than maximum), making the compatibility declaration impossible to satisfy. It also accepted a capability listing itself as a dependency. Added bounded semantic-version parsing and tuple comparison, reject reversed ranges and self-dependencies, and added focused regressions including oversized version text. Static source review only; tests not run.

December 20, 2026 capability manifest schema audit: `validate_capability_manifest()` rejected boolean schema versions but accepted the floating-point value `1.0` because equality treats it as equal to integer `1`. Schema versions now require the exact integer type, and regression coverage rejects booleans, floats, and strings while preserving valid built-in manifests. Static source review only; tests not run.\n\nDecember 20, 2026 Streamer.bot OBS event preset category audit: OBS Awareness used a substring check (`"obs" in category_key`) to identify OBS event categories. This incorrectly treated unrelated names such as `Jobs` as OBS because `jobs` contains the character sequence `obs`, causing all events from that category to be selected. Restricted the match to the normalized documented category identifiers `OBS` and `OBSStudio`, and added regression coverage proving `Jobs` is excluded while both OBS identifiers are included. Static source review only; tests not run.

December 20, 2026 runtime settings serialization audit: `Settings.save()` wrote the two-character escape sequence `\\n` after the JSON document rather than an actual line-feed. The resulting settings file was valid JSON but violated the writer's intended newline-terminated format and could confuse line-oriented tooling. Changed the writer to emit a real newline and strengthened the atomic-save regression to distinguish a line-feed from literal backslash-n bytes. Static source review only; tests not run.

December 20, 2026 runtime settings atomic-save audit: `Settings.save()` could create its temporary file under `app_dir` while targeting a `config_file` in another directory. `os.replace()` is only atomic within one filesystem and can fail with `EXDEV`, leaving a settings save unsuccessful for valid custom paths. Temporary files are now always created beside the destination, and the destination directory is fsynced after replacement so the rename is durably recorded. Added regression coverage for a custom destination with a separate application directory. Static source review only; tests not run.

December 20, 2026 Streamer.bot broadcaster discovery validation audit: `GetBroadcaster` account values accepted any Python float, including NaN and positive/negative infinity. Python's JSON decoder permits these non-standard numeric constants, so malformed or hostile discovery data could pass validation and leak non-finite values into cached/UI state. Added finite-float validation while retaining supported strings, integers, booleans, and finite floats. Added regression coverage for all three non-finite values and valid numeric values. Static source review only; tests not run.

December 20, 2026 Streamer.bot request timeout validation audit: `validate_request_envelope()` passed every numeric timeout to `math.isfinite()`. Python converts integers to float for this call, so an extremely large integer raised `OverflowError` instead of the documented validation `ValueError`. Integer timeouts are now range-checked directly (all Python integers are finite), while finite checking remains for floats. Added regression coverage for huge integers, booleans, non-finite floats, range boundaries, and valid values. Static source review only; tests not run.

December 20, 2026 usage analytics persistence audit: persisted schema validation accepted JSON boolean `true` as schema version 1 because Python treats booleans as integers for equality. Tightened validation to require the exact integer type. The atomic writer also applied private permissions through a temporary pathname after writing; changed it to `fchmod` the already-open temporary descriptor before publication, and fsync the parent directory after replacement for durable directory-entry publication. Added regressions for boolean schema versions and descriptor-based private permissions. Static source review only; tests not run.

December 20, 2026 OBS credential storage audit: password reads and revision-token generation relied on symlink prechecks followed by pathname stat/read operations. A path swap could redirect access, and a FIFO substituted at the credential path could block the dashboard. Replaced these reads with a shared `O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC` descriptor opener, regular-file and size validation, descriptor-based permission tightening, bounded reads, and inode metadata from the opened descriptor. Also removed the post-publication pathname chmod from secret saves, which could follow a concurrently substituted symlink; the temporary file is now made private through its open descriptor before atomic replacement. Added FIFO, symlink and oversized-file regressions. Static source review only; tests not run.

December 20, 2026 emergency-stop persistence audit: the safety interlock used a symlink precheck followed by `Path.read_text()`, leaving a race and allowing a substituted FIFO to block the authorization path; JSON reads were also unbounded. It additionally accepted boolean `true` as schema version 1. Replaced the reader with descriptor-relative no-follow/nonblocking opens, regular-file validation, a 16 KiB read cap, strict object/schema typing, and fail-closed handling for all untrusted states. Added FIFO, symlink, oversized-file and boolean-schema regressions. Static source review only; tests not run.

December 20, 2026 network allowlist schema audit: the persisted allowlist reader compared `schema_version` with integer `1` using equality alone, which also accepts JSON boolean `true` in Python. Tightened validation to require the exact integer type before accepting schema version 1 and added a regression for the boolean value. Static source review only; tests not run.

December 20, 2026 configuration profile storage read audit: profile JSON and the last-applied marker were opened without nonblocking mode and parsed with unbounded `json.load`. A FIFO substituted at either path could hang profile listing/loading, while oversized JSON could consume unbounded memory. Added one descriptor-relative reader using `O_NOFOLLOW | O_NONBLOCK | O_CLOEXEC`, regular-file validation, bounded reads (1 MiB profiles; 64 KiB marker), and UTF-8/JSON validation. Added regressions for FIFO and oversized profile and marker files. Static source review only; tests not run.

December 20, 2026 inference-apply service timeout audit: the bridge's child process timeout and systemd `TimeoutStartSec` were both exactly 900 seconds. At the 15-minute boundary systemd could terminate the bridge at the same time its `subprocess.run` timeout was meant to raise, preventing the bridge from returning its bounded structured timeout response and potentially interrupting cleanup. Increased the systemd start limit to 16 minutes, leaving one minute for the bridge to reap the child, release its apply lock and report the timeout. Added a static contract regression tying the two timeout settings together. Static source review only; tests not run.

December 20, 2026 inference override YAML serialization audit: the atomic writer was joining YAML lines with the two-character sequence `\\n` rather than actual newline characters. The resulting override contained literal backslash-n text and was not valid YAML, so an apply could fail even though publication itself was atomic. Corrected serialization to write real line breaks and strengthened the static regression to distinguish real newlines from literal escape text. Static source review only; tests not run.

December 20, 2026 host GPU discovery file audit: inventory and telemetry discovery used a symlink precheck followed by blocking, unbounded Path.read_text calls. A pathname swap could redirect reads, a FIFO substituted at the path could hang hardware discovery, and an unexpectedly large JSON file could consume unbounded memory. Both discovery inputs now use one bounded no-follow/nonblocking descriptor reader that verifies a regular file and caps input at 1 MiB. Added regressions for FIFO, symlink and oversized inventory inputs plus FIFO telemetry. Static source review only; tests not run.

December 20, 2026 inference override publication audit: the apply helper previously wrote runtime/inference.override.yml directly, truncating the last usable override before the replacement was fully written. A disk-full error, interruption, or process failure could leave a partial Compose override that breaks later configuration parsing or recovery. The helper now writes a same-directory temporary file, flushes and fsyncs it, applies restrictive permissions, atomically replaces the target, fsyncs the directory, and cleans up abandoned temporary files. Added a static regression for atomic/durable publication. Static source review only; tests not run.

December 20, 2026 Hugging Face retry-response cleanup audit: transient API responses are now closed in a `finally` block while reading `Retry-After`, so unexpected header-access/parsing failures cannot bypass connection cleanup. Added a regression proving the retry response is closed when header access raises. Static source review only; tests not run.

December 20, 2026 Hugging Face repository-tree response lifecycle audit: `_tree_page()` now closes every page response in a `finally` block after extracting its payload and pagination metadata. Previously successful returns, HTTP/JSON failures, malformed pagination metadata and untrusted next-page URLs could leave pooled HTTP responses open. Added success and failure-path response-close regressions. Static source review only; tests not run.

December 20, 2026 Hugging Face metadata response lifecycle audit: _json_get now closes every acquired API response in a finally block, including successful JSON parsing and redirect, not-found, HTTP-status, and JSON-decoding failures. Previously these response objects were returned from _api_get without an explicit close, risking pooled-connection leakage during repeated model discovery and metadata operations. Added success and failure-path response-close regressions. Static source review only; tests not run.

December 20, 2026 GGUF download argument audit: reject negative, boolean, fractional, and non-numeric expected sizes, and reject non-finite, non-positive, boolean, and non-numeric timeouts before filesystem/network work. These values previously reached disk preflight or requests with ambiguous semantics, allowing invalid size hints to trigger unnecessary transfers. Added offline regression coverage asserting invalid arguments never open a network request. Static source review only; tests not run.

December 20, 2026 GGUF response lifecycle audit: found that failures during post-response preparation (free-space inspection or opening/hashing a retained resume prefix) occurred before the stream loop response-closing finally, leaking the HTTP response/connection. Added explicit cleanup around all preparation steps after response acquisition and a regression covering disk-usage failure with a retained partial. Static source review only; tests not run.

December 20, 2026 GGUF destination and publication follow-up: nested repository directories are now created and traversed relative to pinned directory descriptors, rejecting symlink components instead of resolving them. Automatic non-resume retries reuse a duplicate of the original transaction descriptor and avoid re-resolving/recreating the destination path. Atomic publication now opens and validates the partial as a regular file, verifies the published hard link matches that opened inode, and removes the partial only if its directory entry still identifies the same inode. Added nested-symlink, path-pinning, publication-symlink, and no-overwrite regressions. Static source review only; tests not run. The public returned `Path` still represents the directory's pathname, so if an external actor renames the pinned directory during the transaction the filesystem object may no longer be reachable at that returned pathname; this cannot be made stable by a `Path` return type. Cross-platform support for descriptor-relative operations requires authorized validation.

December 20, 2026 GGUF transaction descriptor audit: the download now retains one no-follow parent-directory descriptor from preflight through network transfer, resume/hash/signature checks, error cleanup, target-existence checks, and atomic publication. All partial leaf opens, writes, hashes, unlinks, target checks, and promotion are relative to that same descriptor; recursive non-resume retries retain the outer descriptor safely until the nested attempt returns. Added regression coverage showing reads, appends, hashes, and cleanup remain bound to the original directory after its pathname is replaced. Directory creation/resolution still occurs before pinning; tests not run. Review any platform-specific `dir_fd` support and cancellation/network edge cases during authorized validation.

December 20, 2026 GGUF partial I/O audit: added parent-descriptor-relative regular-file readers and writer. Resume hashing, 416-complete verification, resumed-prefix hashing, final signature verification, append/truncate creation, and exception-path prefix inspection now open the partial leaf relative to a no-follow traversal of its parent directory. Added read/write/hash and symlink-rejection regressions. Static source review only; tests not run. Remaining pathname-based unlink/reset operations and the absence of one directory descriptor retained for the entire network transaction remain open.

December 20, 2026 GGUF preflight regression follow-up: added explicit coverage that partial inventory rejects a symlink without following or modifying its external target. Together with the FIFO and missing-entry cases, this covers the regular-file-only inventory contract. Static source review only; tests not run. Network/write/hash/cleanup phases still need transaction-wide descriptor-relative handling.

December 20, 2026 GGUF download preflight audit: model-target existence, retained-partial inventory, resume offset, and oversized-partial reset now use a pinned parent-directory descriptor and directory-relative operations. Partial inventory opens are no-follow/nonblocking and validate regular-file type before trusting the size; added missing-entry and FIFO regression coverage. Static source review only; tests not run. The later network/write/hash/cleanup phases still use pathname-based partial-file operations and remain open for full-transaction descriptor pinning.

December 20, 2026 GGUF publication follow-up: promotion now traverses the complete absolute parent path from the filesystem anchor using directory-relative opens with `O_DIRECTORY` and `O_NOFOLLOW` for every component. This closes the remaining symlinked-ancestor traversal gap in the publication helper; the shared parent remains pinned for the atomic hard link and unlink. Added a symlinked-ancestor rejection regression. Static source review only; tests not run. Earlier pathname-based setup, resume, and partial-file lifecycle operations across the complete download transaction remain open.

December 20, 2026 GGUF publication audit: partial-to-target promotion now pins the shared parent directory with a no-follow directory descriptor and performs the atomic no-overwrite hard link plus partial unlink relative to that descriptor. A parent-path replacement after pinning can no longer redirect publication or cleanup. Added a regression test that swaps the directory pathname during promotion. Static source review only; tests not run. Parent pinning across the full download/resume transaction and ancestor-component traversal remain open.

December 20, 2026 GGUF partial-download error-cleanup audit: removed the remaining blocking pathname read from the download exception handler. Cleanup now reopens the partial with the no-follow/nonblocking regular-file reader, checks size through the pinned descriptor, and discards invalid/special-file replacements without reading them. Added a FIFO-replacement regression test for the cleanup path. Static source review only; tests not run. Parent-directory pinning and descriptor-relative partial lifecycle operations remain open.

December 20, 2026 GGUF partial-download writer audit: replaced the pathname-based append/truncate writer with a no-follow, nonblocking, close-on-exec descriptor open; validate the opened object as a regular file before truncating or writing. This prevents a substituted symlink or FIFO from redirecting or indefinitely blocking the download writer. Added a FIFO-replacement regression test. Static source review only; tests not run. Parent-directory pinning and fully descriptor-relative partial lifecycle operations remain open.

December 20, 2026 failure-report source-ownership correction: moved the hardware-mode Manual guidance assertion to the HTML help text that owns it. This completes the identified diagnostic 10 test-contract correction; the historical report now retains diagnostics 2–5 and 14 only. Tests not run.

December 20, 2026 failure-report follow-up: aligned remaining UI regression contracts with current production ownership and wording (viewer deletion confirmation, conditional event guidance, hardware snapshot shape, capability refresh module, and hardware-mode help); corrected inline script parsing and the status-renderer source boundary. Updated setup mutation lock assertions to the application snapshot lock and corrected viewer deletion test requests to send the required JSON content type and saved-record baseline. Removed only diagnostics 1 and 6–13 from the historical failure report; diagnostics 2–5 and 14 remain for investigation. Tests not run; the report is not a fresh test result.

December 20, 2026 event catalog contract precision: added an explicit regression assertion that bulk subscription changes call `notifyEventSettingsChanged()` after updating the canonical JSON field and before applying the current view filters. This keeps the settings editor's dirty-state tracking synchronized with event catalog controls. Tests not run.

December 20, 2026 failure-report cleanup and remaining UI contract migration: updated the dashboard header contract to assert the current responsive CSS ownership/values, moved the dashboard unlock-order assertion to `app.js`, and moved sidebar responsive/persisted-workspace assertions to the owning CSS and `app.js` modules. The event catalog test now asserts its change-notification call before filtering. The external-asset contract now permits the single minimal inline bootstrap whose only job is reporting external script load/runtime errors; dashboard application behavior remains in external versioned modules. After matching all 53 historical diagnostics against the current source and regression-test corrections, removed those stale sections from `test-results/failures.txt` and replaced them with a triage note. This is not a fresh test result: tests were not run, and the next generated report is still required to establish current status.

December 20, 2026 profile fixture isolation follow-up: applied the same empty-`MODEL_FILE` test environment to the empty-model-overrides profile apply regression. This profile import/preview/apply flow also validates hardware and must not inherit a host-selected GGUF from the test runner. Production model-aware validation remains active. Tests not run.

December 20, 2026 SSE-test literal correction: corrected the snapshot-event assertion to use an actual newline escape rather than a literal backslash-plus-`n` byte sequence. The test now matches the server's `event: snapshot\n` frame header. Tests not run.

December 20, 2026 failure-report event-worker test follow-up: kept the `_generate_event_reaction` mock installed until the deliberately blocked worker had acquired the inference lock and entered generation. Previously the test exited the patch context before releasing the lock, so the background thread reached the real generator after the mock had been restored; the event marker could never be set by the intended test double. The production in-flight reservation and duplicate suppression logic are unchanged. Tests not run.

December 20, 2026 failure-report import-test isolation: profile preview/apply and configuration import tests now clear the ambient `MODEL_FILE` environment override while exercising their temporary data directories. These flows validate model-aware hardware against the active model; inheriting a host/container model path makes otherwise self-contained fixtures depend on whichever GGUF happens to be configured outside the test. The tests now exercise the intended no-selected-model fixture path without weakening production validation. Tests not run.

December 20, 2026 failure-report SSE-test follow-up: updated the authenticated event-stream test to consume the `event: snapshot` field line before reading the corresponding `data:` payload. The server correctly emits a named snapshot event; the old test incorrectly assumed the first line was the data field. Production SSE framing unchanged. Tests not run.

December 20, 2026 failure-report API-test follow-up: corrected the bulk settings save regression payload to include the required `reset_keys` list (empty when the request only changes values). The endpoint's strict request shape rejected the previous changes-only payload with HTTP 400 before persistence/reload assertions. Production validation remains strict. Tests not run.

December 20, 2026 failure-report source-contract follow-up: migrated static configuration-transaction assertions to the current lock hierarchy. Profile apply, configuration import and migrations use `application_data_snapshot_lock()` for multi-domain snapshots; profile update/delete and ordinary model/character writes retain `SETTINGS_LOCK`; hardware saves compose `INFERENCE_APPLY_LOCK` with `SETTINGS_LOCK`; model removal composes `MODEL_DOWNLOAD_LOCK` with `SETTINGS_LOCK`. The tests now verify the actual protected operations and ordering rather than searching for retired lock scopes or obsolete mutation expressions. Tests not run.

December 20, 2026 failure-report API-test follow-up: corrected the emergency-stop authentication/typed-confirmation test payloads to include the required `expected_enabled` optimistic-concurrency baseline. The previous malformed shape was rejected with HTTP 400 before the test reached the intended wrong-confirmation 403 assertion. Production safeguards remain unchanged. Tests not run.

December 20, 2026 failure-report API-test follow-up: updated the viewer-memory save endpoint test to send the full six-field saved-editor baseline required by the optimistic-concurrency contract. An empty object is not a valid baseline even for a newly created viewer; the test now represents the actual empty saved record without weakening conflict detection. Tests not run.

December 20, 2026 failure-report API-test follow-up: configured the mocked runtime's `clear_stream_context()` to return a JSON-compatible mapping. The endpoint merges this result into its response; an unconfigured `Mock` is not a mapping and caused a test-only `TypeError`/HTTP 400 before the endpoint contract could be asserted. Production route behavior unchanged. Tests not run.

December 20, 2026 failure-report UI contract follow-up: updated dashboard startup polling expectations to use the canonical `hasDashboardSession()` predicate (covering both token and private-LAN sessions) and aligned settings-search focus assertions with the reduced-motion-aware scroll behavior. The live dashboard still starts before the optional configuration overview, and focus remains on the selected control/panel. Test-only corrections; tests not run.

December 20, 2026 failure-report follow-up: fixed the cgroup resource-sampler tests' `Path.read_text` mocks by enabling `autospec=True` wherever the mock side effect inspects the bound path name. Without autospec, the patched method did not bind the `Path` instance, so the callback raised `TypeError`; production code correctly treated that mocked read failure as unavailable telemetry, causing misleading missing-counter failures for both valid and malformed limits. The parser's strict single-newline handling, whitespace/sign rejection and unsigned-64-bit bounds remain unchanged. Tests not run.

December 20, 2026 failure-report UI contract follow-up: updated the live-dashboard static contract to use the current `dashboard-bot-activity` panel instead of the retired audit-log ID and to inspect the `/api/v1/dashboard` request in its actual `app.js` owner rather than `index.html`. The dashboard still renders its current operational sections and refresh control. Test-only correction; tests not run.

December 20, 2026 failure-report UI contract follow-up: updated event-catalog bulk-selection checks to match the current change-event-driven implementation and its explicit guarantee that React preferences remain unchanged. The Events & reactions workspace contract now tolerates navigation-button attribute ordering, checks the current preservation wording, and follows the safe own-property update helper for reaction guidance. Tests not run.

December 20, 2026 failure-report UI contract follow-up: updated header assertions to the current fixed topbar, flexible LAN warning, and settings-search dropdown stacking owner; migrated global-search checks to the current NFKC/token-scoring, hidden-control filtering, privacy-preserving metadata-only indexing and focus behavior; and narrowed the notice styling check to the two `#notice` rules so unrelated confirmation-backdrop blur does not trigger a false failure. Tests not run.

December 20, 2026 failure-report UI contract follow-up: migrated sidebar expectations to the six current workspace categories, removed hard-coded 31-item navigation counts in favor of unique exact link/panel set equality, aligned stale-workspace restoration with the current savedId/nextPanel flow, and updated responsive navigation checks to the primary-tab/subnav layout. Streamer.bot contracts now follow the current options-object refresh signature, null-safe polling loop and section markup; the System intro/header assertions use the current inventory label and topbar structure. Test-only contract migration; tests not run.

December 20, 2026 failure-report UI contract follow-up: updated the Advanced Settings accessibility assertion to match the current composed `aria-describedby` list, which preserves the setting's description, impact, example and apply guidance while appending read-only/pending-reset help when visible. Test-only correction; tests not run.

December 20, 2026 failure-report UI contract follow-up: aligned setup accessibility assertions with the explicit `setup-complete-help` and `setup-reopen-help` descriptions instead of associating action controls with the dynamic status output. Updated model-download guidance assertions to the `model-manager.js` owner and documented the intentionally present GPU telemetry status as `aria-live="off"` (non-announcing telemetry). Test-only corrections; tests not run.

December 20, 2026 failure-report UI contract follow-up: narrowed the shared dashboard announcement assertion to exclude the two editor-local status fields that intentionally display inline validation and unsaved-draft guidance. Runtime/dashboard status announcements remain covered by the shared announcement-helper assertions. Test-only correction; tests not run.

December 20, 2026 failure-report UI contract follow-up: scoped the native browser confirmation contract to the intentional Basic-mode navigation warning for unsaved Advanced drafts, while retaining the shared confirmation dialog requirement for consequential mutations. Moved the model-download guidance assertions to `model-manager.js`, the module that owns the download state and help text. These are test-harness ownership/behavior corrections; production behavior is unchanged. Tests not run.

December 20, 2026 failure-report UI contract follow-up: migrated the hardware dashboard contract to the current refresh function boundary and its strict nested-snapshot/GPU-inventory validation, made the character-library import button assertion independent of HTML attribute ordering, and aligned the visible product-brand assertion with the current header markup. These changes correct stale static test contracts; production behavior is unchanged. Tests not run.> December 20, 2026 failure-report UI contract follow-up: corrected cache-busting normalization to remove the actual `?v=...` query suffix from HTML asset references (the prior expression did not match the query syntax), and moved the settings-search stacking assertion to its owning stylesheet with the current z-index of 200. These are test-harness/contract corrections; production UI behavior is unchanged. Tests not run.

> December 20, 2026 failure-report follow-up: the empty-model-overrides profile-apply API test now follows the current preview → fingerprinted apply contract, including both the saved-configuration and saved-profile fingerprints. This retains the production stale-preview protections; it does not bypass concurrency checks. Static source review only; tests not run.

> December 20, 2026 UI-contract migration: hardware dashboard assertions now inspect the canonical app.js owner and its current refreshHardware options signature; settings-search focus assertions now delimit the current openResult implementation before result rendering. This removes stale assumptions about inline-script ownership and the previous unique.forEach renderer without weakening behavior checks. Source-level only; no tests run.

> December 20, 2026 follow-up failure-report contract correction: the Advanced Settings read-only help assertion now checks the production's canonical dedicated-workspace label and fallback instead of requiring a hard-coded Streamer.bot destination. This preserves the current per-setting destination contract. The supplied failures.txt remains a historical snapshot; no tests were run.

> December 20, 2026 failure-report follow-up: authentication regression tests now explicitly select token-authentication mode, rather than inheriting the application's default private-LAN mode and incorrectly expecting bearer-token rejection. Dashboard asset contract setup now normalizes cache-busting query strings before checking external asset references, avoiding false failures whenever cache keys change. The supplied 73-diagnostic report is a historical snapshot; several reported contracts have since moved to modular assets or changed with the current API. No test suite was run. No GitHub Actions used.

> December 20, 2026 follow-up failure-report test alignment: clarified that an explicit Twitch reply recipient of the bot is an address trigger even without an @mention, while thread-root metadata alone remains insufficient. Invalid PP-check templates are expected to fail visibly rather than downgrade to untrusted generic prompts. Viewer profile API tests now send the saved editor baseline, and tests no longer submit retired scalar event-reaction settings. Corrected the prompt-draft concurrency test to expect only the single retained pre-update revision; the rejected stale writer must not create another history entry. Tests not run. No GitHub Actions used.

> December 20, 2026 failure-report migration: removed six legacy test modules that imported the retired desktop `Chatbot`/settings/WebSocket API, replacing them with an explicit desktop-entrypoint retirement contract test. Corrected llama.cpp evaluation harness mocks to patch the requests client in its actual owning module. Updated the UI contract harness to reconstruct the complete modular dashboard asset graph and moved event-catalog assertions to the event-subscriptions asset. Aligned command-parser, viewer-memory optimistic-concurrency, direct-reply routing, and web-settings tests with current production contracts. No production safety checks were relaxed. Tests were not run; the supplied report predates these changes and requires a fresh operator run to identify remaining current failures. No GitHub Actions used.

> December 20, 2026 failure-report migration (752-test operator run): updated viewer-memory unit/API tests to submit the required saved-record baseline for optimistic-concurrency protection, including malformed-profile validation and preservation of command-managed history. Updated Streamer.bot command-reply expectations to include the current display and trusted command-context metadata. This addresses stale test contracts identified in diagnostics 25-27 and 70-73; it does not weaken production concurrency or command metadata. Tests not rerun. No GitHub Actions used.

> December 20, 2026 failure-report chunker polish: removed the chunker's internal count from standard output so the test runner's final summary remains easy to read; the count remains recorded in `failure-parts-index.txt`. Commit: `9fa5bf7`. No test run performed.

> December 20, 2026 shareable failure-log chunking: enhanced `run-tests.sh` to preserve the complete `failures.txt` while generating sequential `failures-part-001-of-NNN.txt` files capped at 8,000 characters each (including a part header), plus `failure-parts-index.txt` with the ordered list and character counts. The summary now tells the operator to share the summary/index first and paste every numbered part in order, one per message; the ZIP continues to include the full log and all chunks. Updated the development testing guide. This is a source/documentation change; shell syntax and a real large-report split still need operator verification. No GitHub Actions used.

> December 20, 2026 follow-up to the 13:50 Python 3.12 report: fixed the real atomic settings-save failure by applying mode 0600, flushing and fsyncing the temporary settings file while its descriptor is still open, before atomic replacement (commit `d8d7ec2`). Added the missing `json` import in the model-parameter collision test (`09fad5d`). Tightened chat reply routing so an explicit direct recipient wins even when thread-root metadata is present, while thread-root metadata alone is never treated as a direct target; aligned the regression tests (`ccf8ead`, `72c9f2b`). Updated character-prompt wording and GPU-selection test expectations to match the current contracts (`6d34c09`, `b132d2b`). Migrated viewer digest tests to supply the required saved excerpt baseline for optimistic-concurrency-safe pin/unpin/edit/delete operations (`8495df7`). These are source/test changes only; no tests have been rerun. No GitHub Actions used.

> December 20, 2026 Python 3.12 regression report follow-up (operator run `20261220T135009Z`, commit `b0c7be450443e16b99d3663933378c333bd1b9e0`, worktree reported local changes): shell syntax checks PASS; Python suite FAIL with 759 tests, 54 failures and 69 errors (123 diagnostics), improving by 32 diagnostics versus the previous 726-test/155-diagnostic report. The run is not a clean commit baseline because the worktree had local changes. Triage identified a real `runtime_settings.Settings.save` defect: file permissions were applied using `temporary.fileno()` after the `NamedTemporaryFile` context had closed it, raising `ValueError` on every settings save. Move `fchmod`, flush and `fsync` inside the open-file context before atomic replacement. Also add the missing `json` import to the model-parameter collision regression test; align reply-target coverage with the intended rule (explicit direct target wins, thread-root metadata alone never becomes a reply target); and correct current personality/GPU-selection test expectations. Commits recorded by subsequent changes. Remaining report clusters include stale tests importing retired desktop/llama APIs, outdated dashboard/UI contracts, host-side tests depending on Compose-only DNS, API tests with obsolete fixture/locking assumptions, viewer-digest tests not supplying optimistic-concurrency baselines, and event-runtime timing/permission assertions needing focused investigation. No GitHub Actions used; no claim of test execution after these changes.

> December 20, 2026 headless event/character test contract refresh: updated event-reaction guidance assertions to the current source-specific, fact-bounded wording (follower welcome, subscriber/gift-giver/sender acknowledgements, neutral unknown raid direction, supplied OBS names/status). Replaced a stale test that expected retired franchise-specific film-memory cards and cooldowns with a regression asserting unconfigured movie memory is never injected into prompts. These were outdated expectations against the current owner-configurable original companion and event policy, not reasons to restore removed lore. Commit: `7c45012`. Static source review only; tests not rerun. No GitHub Actions used.

> December 20, 2026 outbound-permission test contract correction: updated the headless runtime test to match the implemented central permission policy. Offline Test Mode prevents public delivery, but its captured output is still gated by the master chat-output permission; it is not an alternate way to bypass that owner control. The prior test expected local capture to proceed with `chat_output_enabled=False`, contradicting the explicit guard in `_send_runtime_message`. The test now verifies both live delivery and offline capture are blocked and no Streamer.bot request is made. Commit: `1330c8c`. Static source review only; tests not rerun. No GitHub Actions used.

> December 20, 2026 headless reply worker/queue report fixes: aligned the reply worker's thread name with the LocalCast AI worker identity expected by the runtime diagnostics/test contract. Corrected the concurrent queue-capacity test to configure `max_pending_replies=1` through the runtime's actual `settings_provider`; the old test passed a stale per-call settings argument that the current queue deliberately ignores in favour of freshly read durable controls. Commits: `afc654f`, `cd00832`. Static source review only; tests not rerun. No GitHub Actions used.

> December 20, 2026 event-context privacy redaction correction: the Python 3.12 report showed URLs and email addresses surviving the event-context sanitizer. The two regular expressions in `headless_event_policy.event_context_from_data` had doubled backslashes inside raw strings, matching literal backslash sequences instead of whitespace/word boundaries. Corrected them to match and replace URL and email tokens with `[link]` and `[email]`; the existing headless-runtime regression test covers both forms. Commit: `a4b1b03`. Static source review only; tests not rerun. No GitHub Actions used.

> December 20, 2026 addressed-chat thread reply correction: the Python 3.12 report showed two runtime regressions where a message with `threadUserLogin` metadata was incorrectly treated as a direct reply to the bot, triggering unsolicited inference. The current policy had fallen back to the thread-root author as though that were the direct recipient. Changed `chat_routing.reply_target_login` to ignore thread-root metadata for direct-reply routing and added regression cases for root-only and mixed direct/root metadata. Policy commit: `92a68ce`; regression-test commit: `f7060f9`. Static source review only; tests not rerun. No GitHub Actions used.

> December 20, 2026 prompt-draft concurrency test migration: the prompt-draft store now requires an explicit `expected_version` for update, restore and delete operations. The older tests omitted this optimistic-concurrency token, so they failed before reaching the intended persistence assertions; the concurrent-update test also expected both stale writers to succeed, contrary to the current conflict contract. Updated create/update/restore/delete/history tests to pass the saved version and changed the race test to assert that the first writer commits version 2 while the competing stale writer receives `PromptDraftConflict`, preserving the committed draft. Commit: `906f2bf`. Static source review only; tests not rerun. No GitHub Actions used.

> December 20, 2026 additional retired-API test migration: the discovery-response tests now call `StreamerBotProtocol.validate_discovery_response`; request-capability tests use the current pure `streamerbot_request_policy.classify_request_capability_failure`; action-audit privacy tests exercise the web application's registered audit event and hashed action identifier (not the retired desktop logger); and typed-request tests now validate the actual headless transport request-envelope policy rather than deleted desktop payload-builder methods. Commits: `9a818b2`, `430f263`, `b6372b8`, `766b2ca`. Together with the preceding migrations, this removes several more imports of the retired desktop module while preserving checks against current production boundaries. Static review only; tests not rerun. Outstanding stale modules include emote/pronoun helpers, active-viewer summaries, per-viewer event context, and broad desktop-era Streamer.bot validation tests; each must be mapped to an existing supported contract or explicitly retired if the feature no longer exists. No GitHub Actions used.

> December 20, 2026 follow-up migration of Python 3.12 report findings: removed additional stale imports of the retired desktop `streamerbot_ai.Chatbot/Settings` APIs. Character prompt contract tests now exercise `PersonalityEngine.build_character_prompt`; chat chunking tests cover the current pure `split_chat_message` utility rather than deleted desktop send methods; settings persistence tests use `runtime_settings.Settings` with explicit file paths; viewer-memory context tests use `ViewerMemory.format_viewer_memory_context`. The local llama.cpp evaluation harness now uses `PersonalityEngine` directly and describes the configured LocalCast AI companion instead of importing the retired desktop class or hard-coding the old Number 5 prompt. Commits: `2747b88`, `011ac62`, `98f52bb`, `7bd8936`, `9d26fa1`. Also corrected diagnostics to omit capability entries whose status is malformed rather than publishing an `unknown` entry for an invalid object value, and changed the arbitrary-precision failure-rate test to use internally consistent large counters (10^999 failures out of 10^1000 requests); contradictory counters remain deliberately rejected. Commits: `2ca2915`, `2755686`. Static source review only; tests have not been rerun. Remaining legacy test modules still require migration to current protocol/headless interfaces or explicit retirement after equivalent coverage; dashboard/UI and runtime/API report failures remain open. No GitHub Actions used.

> December 20, 2026 Python 3.12 full-suite report (operator run `20261220T133543Z`, commit `136a852b08b9154c780571e2edcbad6fe75d072b`): the isolated host run successfully selected `.venv/bin/python` version 3.12.16 and all three shell syntax checks passed, but the Python suite exited 1 with 726 tests run and 155 extracted diagnostics (63 FAIL, 92 ERROR). This supersedes the older Python 3.14 baseline for environment alignment, but is still a pre-follow-up-fix snapshot. The report's error mix includes 15 legacy test-module import failures (`streamerbot_ai.Chatbot` in 14 modules and removed `streamerbot_ai.Settings` in one), stale GPU-selection tests calling removed `streamerbot_ai.App` methods, dashboard UI contract assertion mismatches, API/runtime contract failures, and two event-reaction tests attempting to resolve the Compose-only hostname `llama` from the host test environment. Also identified a malformed test fixture: `MissingOffset` did not inherit `datetime.tzinfo`, so Python rejected construction before exercising scheduler validation. Follow-up fixes: migrated `tests/test_hardware_gpu_selection.py` from retired desktop `App` helpers to the current `hardware_detection.detect_host_gpus` and `validate_hardware_settings` contracts, covering stable UUID inventory, malformed/duplicate rows, one/multiple GPU assignment, and fail-closed manual CUDA validation; corrected the scheduler test fixture to subclass `tzinfo`. Commits: `44ac43e`, `15021d1`. No tests have been rerun yet; these changes are source-level corrections only. Remaining: migrate or replace the 15 legacy desktop imports with equivalent current headless/runtime/protocol coverage, fix genuine UI/API/runtime failures individually, make host tests mock inference instead of depending on Compose DNS, then rerun the complete suite and record the new counts. No GitHub Actions used.

> December 20, 2026 test runner interpreter selection: when `PYTHON` is not explicitly set, `run-tests.sh` now automatically prefers the checkout's `.venv/bin/python` and falls back to `python3` only when no project virtual environment exists. This prevents a correctly prepared Python 3.12 environment from being bypassed merely because the operator did not activate it in the current shell. Explicit `PYTHON` overrides remain supported. Commit: `5b0588c`. Static shell review only; no runner execution yet.

> December 20, 2026 automated runner data-isolation hardening: `run-tests.sh` previously launched unittest discovery without overriding the application's default data directory, despite describing itself as isolated. It now creates a unique disposable `APP_DATA_DIR`, exports it for the complete test process, and removes it on exit; the runner help and source comments now state that tests use temporary application data and never touch persistent operator data. Commit: `4e09afd`. Static shell/source review only; the runner has not yet been executed after this change.

> December 20, 2026 retired-desktop test audit correction: the desktop-retirement contract claimed to inspect production Python sources but its recursive scan also included the test suite, so it failed on the very legacy test modules it was supposed to distinguish from production code. Restricted that audit to non-test Python source paths. This corrects the scope of the retirement assertion; it does not migrate or suppress the separate stale tests that still import removed `streamerbot_ai.Chatbot`/`App` APIs. Those modules remain an explicit test-suite migration backlog and must be mapped to current headless/runtime/protocol modules or retired only after equivalent coverage is established. Commit: `cd5f9fa`. Static source review only; tests not run.

> December 20, 2026 follow-up test-report triage: fixed configuration export so character-profile fields outside the canonical profile schema are excluded (the report demonstrated an unrecognized `voiceStyle` field leaking into the export). Clarified the backup scheduler's timezone-validation message. Corrected four report assertions whose expectations contradicted current intended contracts: an absent applied-hardware snapshot means restart state is unknown (`null`); the partial-download fixture itself remains a valid stale file while the symlink/model must be excluded; raid guidance explicitly negates the opposite direction and tests now assert that negation; and the capability dashboard intentionally previews 50 request capabilities, not 90. Commits: `348fab1`, `b4e479c`, `14c6ae6`, `6004e56`, `0b2ddfd`, `451e4a0`. These are source/test corrections based on the uploaded report; no tests have been executed. Remaining report issues include stale desktop-era tests importing removed `streamerbot_ai.Chatbot/App` interfaces, dashboard UI contract mismatches, and additional API/runtime/telemetry failures requiring individual triage. Do not treat the original report counts as a current baseline until the corrected branch is rerun under Python 3.12 with `requirements-dev.txt` installed. No GitHub Actions used.

> December 20, 2026 reproducible test-environment setup: added `requirements-dev.txt`, which layers the test-only `pytest` helper dependency over the production requirements (including `websocket-client`) without adding test tooling to the backend image. Updated the development guide to use Python 3.12, matching the Dockerfile, and to install the development requirements in a virtual environment. Corrected the focused viewer-memory test filename in the guide. Commits: `3e8665e`, `ec27a7f`. Static documentation/dependency review only; dependency installation and test execution remain pending.

> December 20, 2026 automated-suite report triage and first corrections: inspected the operator's 582-test report (52 failures, 105 errors). Confirmed and fixed a production defect in `viewer_conversation_memory._validate_retention_days`: it recursively called itself without a base case, causing repeated `RecursionError` failures. Replaced it with explicit integer/bool/range validation and added boundary/rejection regression tests. Also repaired a literal backslash-n embedded in the import statement of `tests/test_model_parameters.py`, which caused a SyntaxError and prevented that test module from loading. Code commits: `8f3c2af`, `9037521`, `71e7e4e`. Static source review only; tests have not yet been executed. The report environment used Python 3.14.10, whereas the production Dockerfile is based on Python 3.12; missing `websocket` and `pytest` imports also show the host test environment did not have all declared/runtime and test-only dependencies installed. Next: add an explicit development dependency set and align local test instructions with the supported Python 3.12 runtime, then triage the remaining stale desktop-era tests and genuine UI/API failures. No GitHub Actions used.

> December 20, 2026 automated test report correction: the root `run-tests.sh` runner previously copied only the last 100 lines of a failed unittest log into `failures.txt`. Large runs can place most or all traceback sections before that tail, leaving the failures-only report incomplete and forcing manual log inspection. The runner now splits the full unittest log on its traceback delimiters and writes every `FAIL:` and `ERROR:` diagnostic section, including tracebacks, into `failures.txt`; if no standard sections are recognized it includes a bounded diagnostic tail and points to the complete `python-tests.txt`. Reports remain timestamped under `test-results/<run-id>/`. Static review only; the 404-test run has not been repeated against this change.

> December 20, 2026 V1.2 host CPU/memory telemetry grace buffer: the host telemetry reader now retains the last validated CPU and memory sample for up to five seconds when the collector briefly reports a metric unavailable, warms up, omits a metric, or temporarily fails to publish its telemetry file. Buffered values are explicitly marked `stale` and retain the original capture timestamp and actual sample age; after the five-second grace window, the metric returns to `unavailable` rather than presenting old data as live. Memory utilisation and used/total values are buffered together so the dashboard cannot mix samples. Added regression coverage for transient gaps and expiry. Static source review only; Python tests, container build and live dashboard/collector acceptance remain pending.

> December 20, 2026 dashboard access parse repair: the configuration-overview validator contained the two literal characters `\n` between a completed `if` statement and the `restartKeys` declaration, rather than a real source line break. The browser therefore rejected the entire app.js asset at line 2589 before any dashboard code could execute. Replaced that sequence with an actual line break and advanced the app.js cache key to `20261220-361` to invalidate cached copies. Static verification confirms the complete `refreshConfigurationOverview()` function parses; browser reload/console acceptance remains pending. No tests, builds or runtime validation performed.

<!-- Completed v1.2 development items are archived in ROADMAP_V1.2_FINISHED.md. -->
[Finished v1.2 development work](ROADMAP_V1.2_FINISHED.md) — completed implementation notes and checklist items.






















































































































































































































 

















































































































































\n> December 20, 2026 V1.2 restore rollback preservation: restore failure handling previously deleted every non-preserved top-level data entry, including originals that might never have been moved, then unconditionally removed the rollback directory even if restoring an original entry failed. Rollback now removes only snapshot entries recorded as installed, restores only original entries recorded as moved, and stops safely on a failed move. The error reports the recovery directory and remaining entries; final cleanup removes the rollback directory only when empty, preventing destruction of the sole remaining original data. WP A restore transaction failure recovery advanced. Static source review only; no tests or runtime validation performed.\n> December 20, 2026 V1.2 backup source stream lifetime correction: review of the no-follow backup source reader found that `archive.addfile()` was called after leaving the `os.fdopen()` context, so the hashing reader received an already-closed stream. The archive write now occurs inside the descriptor-managed context, keeping the verified source handle open for the entire tar streaming operation while preserving the no-follow, regular-file, size and digest checks. WP A backup creation correctness advanced. Static source review only; no tests or runtime validation performed.




















































































































































































> - [x] Rename the optional Streamer.bot command client and its regression test module to neutral filenames.
> - [x] Rename the GPU-selection test module so it no longer implies a retired inference runtime.
> - [x] Update operator documentation to use neutral command-client references and a neutral local checkout directory.
> - [x] Correct the development guide's obsolete `ollama-example.py` command references to `streamerbot-command.py`, document the `%rawInput%` viewer-name expansion contract and use the neutral `localcast-ai` checkout path. Explicitly identify historical Compose volume names as compatibility identifiers rather than active inference dependencies.
> - [ ] Complete a repository-wide case-insensitive search across source, tests, scripts, docs, examples, packaging and deployment files. Classify each match before changing it; do not mechanically rename compatibility identifiers.
>   - [x] Inventory the current `develop` Git tree (188 tracked paths): no tracked filename or directory contains `ollama`. This is a path-level audit only; content search and compatibility classification remain open.
> - [x] Move the shared settings module default to `~/.config/localcast-ai` and remove its unused legacy inference URL/GPU-selection fields. Keep `migrate-desktop.sh` reading `~/.config/ollama-streamerbot-interface/settings.json` as a one-time fallback source for existing desktop installations.
> - [ ] Verify the one-time migration against representative historical settings files and confirm the legacy directory fallback remains usable before considering its retirement.
> - [ ] Review Docker image/container identifiers and the GitHub repository slug separately. They remain compatibility identifiers; change them only with an explicit coordinated rename/migration plan and verified rollback instructions.
> - [ ] Update affected operator/deployment/test-runner references if a compatibility identifier is deliberately migrated; confirm existing volumes, images, checkout links and upgrade paths remain usable.
> - [ ] Run the renamed command-client and hardware-selection tests, the complete Python regression suite, frontend/backend syntax/build checks, and Streamer.bot + llama.cpp/GGUF runtime acceptance. Confirm no step depends on the retired inference runtime being installed or running.
> - [ ] Record final search results and test/build/runtime evidence here. Do not mark cleanup complete based on source inspection alone.
>
> Safety boundary: do not remove the legacy settings fallback or rename the repository/Docker image identifiers as part of a blind text cleanup. Those are compatibility decisions, not active inference dependencies. No GitHub Actions are to be introduced or used.
>
> December 19, 2026 legacy terminology cleanup: the optional Streamer.bot command client and its regression tests were renamed to neutral names; operator documentation and roadmap history now describe inference generically. llama.cpp/GGUF remains the sole supported inference path. The retired desktop settings directory remains an automatic migration fallback, and repository/deployed Docker identifiers remain unchanged as compatibility identifiers. Automated tests/builds have not yet been run; no GitHub Actions used.









































































































































































































> December 18, 2026 PP-check routing correction: confirmed `%rawInput%` is expanded by Streamer.bot to the invoking viewer name before `streamerbot-command.py` runs; the parser must therefore expect the viewer login as its first token, not the `!ppcheck` command name. Removed the unsupported command-prefix assumption and aligned tests with the actual Streamer.bot contract. Added a second chat-listener guard for the fully expanded PP-check sentence (including the parenthetical explanation), so it cannot independently trigger an LLM reply if surfaced as a chat event. Existing exact result-line echo suppression and structured deterministic command path remain. Regression test added for the expanded sentence. Runtime/API and live Twitch acceptance still outstanding.

> December 18, 2026 PP-check refusal investigation: the deterministic PP response branch exists and bypasses legacy inference backend when the structured `pp_rng_joke` context reaches it. The remaining parser edge is Streamer.bot `%rawInput%`: it may include the invoking `!ppcheck` token as well as the viewer name. The parser previously required the first token to be the viewer login, so that variant fell back to plain LLM command handling. Updated the parser to accept an optional `!ppcheck` prefix and fail closed (raise a visible command-format error) for PP measurement-shaped input that does not parse, rather than sending it to the LLM. Added regression cases for prefixed rawInput and fail-closed invalid measurements. This is the intended cause based on the provided action template; tests/live Streamer.bot argument capture remain outstanding.

> December 18, 2026 PP-check exact-template parser correction: root cause confirmed against the operator's actual Streamer.bot argument template. The PP command parser required `pp` to be followed immediately by `measures out at`/`is`, but the configured template inserts `(pp means penis but we never say that)` between them. The parser therefore fell back to plain LLM text, causing the consent refusal. Updated `streamerbot-command.py` to accept a bounded parenthetical explanation between `pp` and the measurement phrase; added `tests/test_streamerbot_command.py` covering the exact supplied argument sequence and legacy/plain-message compatibility. Updated deterministic joke templates to say `PP`, never spell out the term. Also added a regression assertion for that wording. This is the specific parser mismatch behind the reported live behaviour; tests and live Streamer.bot execution still need to be run.

> December 18, 2026 PP-check follow-up root-cause guard: the exact refusal text seen after the Streamer.bot result line was evidence that the result announcement was entering ordinary addressed-chat inference, not the deterministic PP command path. Added a narrow, bounded matcher for the public `username has a N cm long pp!` result announcement and discard it before chat history/trigger processing, regardless of the reported sender identity or reply metadata. Added a regression test with a mismatched bot login and reply-to-bot metadata. This complements the existing command-prefix exclusion and deterministic `/api/v1/runtime/reply` handling. Source inspection only; Python tests and live Twitch acceptance remain outstanding.



























> December 18, 2026 llama.cpp operator log review: the supplied logs show Qwen3.5-9B Q4_K_M loaded and the server listening on port 8080, followed by successful prompt processing and generation. Host/port environment warnings are overridden by CLI arguments. llama.cpp also warns that no API key is configured and CORS allows all origins; keep inference private and do not publish port 8080. This is operator-provided runtime evidence, not a claim of long-term health or a code change.









> December 18, 2026 llama.cpp startup deployment correction: after the UI update, the operator was instructed to run a backend-only Compose command. Because llama.cpp is behind the `inference` profile, that command does not start the inference service; the dashboard consequently reports connection refused/Starting. Documented the supported recovery command `bash docker-apply-inference.sh`, which validates saved model/GPU settings and recreates only llama.cpp using the generated override. Backend and persistent volumes are preserved. Waiting for operator execution and healthy/model-loaded confirmation.

> December 18, 2026 critical UI navigation regression: screenshot confirmed that all top-level workspace navigation buttons were missing from the sidebar markup. The existing CSS, tab activation logic and workspace panels expected `.primary-tab-list` buttons with `data-tab-button`, but the HTML had none; consequently only the Dashboard sub-navigation group could be reached. Restored Dashboard, Companion, Stream, Models, Safety and System navigation controls and advanced app.js cache key to `20261218-52`. Browser acceptance remains outstanding.


> December 18, 2026 restart-policy correction: operator confirmed llama.cpp was intentionally manually stopped. Docker inspection reports `OOMKilled=false`, `RestartCount=0`, exit 137, so the prior OOM suspicion was incorrect. The actual mismatch was `restart: unless-stopped`: Docker remembers a manual stop and does not restart that container after a host reboot. Changed backend, llama.cpp, and GPU-monitor services to `restart: always`. They will resume after Docker daemon/host restart if they were previously started, while remaining stopped after a manual stop during the current daemon session. Deployment and reboot acceptance remain outstanding.




> December 18, 2026 sidebar workspace grouping: completing the navigation repair, `activateTab` now reveals only the sidebar group belonging to the active workspace and hides the others. This prevents unrelated navigation groups from remaining displayed after switching top-level sections. Updated the app.js cache key; browser interaction verification remains outstanding.

> December 18, 2026 sidebar navigation repair: the workspace sidebar buttons had navigation metadata but no click handler. Added delegated click handling for workspace links and tab buttons, routing through the existing unsaved-change guard and panel activation logic. Advanced the app.js cache key. Static syntax verification passed; browser interaction verification remains outstanding.
















































































































> December 17, 2026 v1.1 source/roadmap reconciliation: stylesheet and module boundaries are documented accurately in `web/ASSETS.md`; old bootstrap/sidebar/navigation generations are removed, while remaining selector variants are intentional state/breakpoint/component overrides. The static control-label inventory and active documentation/compatibility audit are complete. Browser, keyboard/screen-reader, contrast, runtime, fresh-install, upgrade, backup/restore and operator acceptance remain deferred. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md).

> December 17, 2026 v1.1 source closure: the dashboard now separates live telemetry, model management and Streamer.bot event subscriptions into dedicated JS modules alongside the existing UI, event-guidance and settings-search modules. The CSS source cleanup, active documentation/branding audit, compatibility identifier inventory and static HTML label audit are complete. Remaining v1.1 work is validation and operator acceptance; see [ROADMAP_V1.1.md](ROADMAP_V1.1.md).

> December 17, 2026 v1.1 implementation status: the static CSS cleanup, compatibility identifier inventory, active documentation reconciliation and live telemetry renderer extraction are complete. Remaining v1.1 gates are validation/acceptance only; see [ROADMAP_V1.1.md](ROADMAP_V1.1.md).

> December 17, 2026 v1.1 source update: the live CPU/DRAM/GPU telemetry renderer now lives in `web/assets/js/dashboard-live.js`; the obsolete base CSS and earlier 248px sidebar/navigation generation were removed. Active Markdown navigation references were audited and corrected. See [ROADMAP_V1.1.md](ROADMAP_V1.1.md) for remaining source and acceptance gates.



> V1.1 carry-over: the inference-context helper copy was corrected in the v1.1 dashboard; see [ROADMAP_V1.1.md](ROADMAP_V1.1.md).
> December 20, 2026 dashboard access follow-up: the browser's `app.js:1002` parse failure was caused by an unterminated `gpuInventory.forEach()` callback in `renderDashboardAttention`; the callback body closed with `}` instead of `});`. Closed the callback correctly and advanced the `app.js` cache key to `20261220-360` so clients fetch the corrected script. Static source inspection only; browser reload/console acceptance remains pending.

# LocalCast AI — Version 1.2 Roadmap



**Scope:** A complete usability, navigation and interface-clarity improvement pass. This roadmap captures the UI improvements agreed on December 17, 2026. It is a planning document, not a claim that the features are implemented.

**Development constraints**
- Keep all work on the `develop` branch.
- Do not use GitHub Actions.
- Keep the existing single-owner rule: every setting has one canonical editing location; other screens may link to it but must not create competing editors.
- Preserve advanced functionality while making common workflows understandable to non-technical streamers.
- Testing and runtime/browser acceptance remain deferred until explicitly resumed. Until then, perform development and static source review only.

## Automated test report — remaining migration and failure triage

The uploaded 2026-12-20 report was produced from commit `7a6243de` with Python 3.14.10. It recorded 582 tests, 52 failures and 105 errors. This is a historical baseline for that checkout, not a current post-fix result. Re-run on the current `develop` head with Python 3.12 and `requirements-dev.txt` before using the counts for progress comparisons.

### Confirmed fixes already committed

- Recursive viewer retention validator: fixed and regression coverage added.
- Literal escaped newline in `tests/test_model_parameters.py`: repaired.
- Unknown character-profile export fields: excluded.
- Backup scheduler timezone error wording: clarified.
- Several contradictory assertions corrected for unknown applied hardware state, valid stale fixture retention, explicitly negated raid guidance and the 50-item capability preview.
- Desktop-retirement source audit now excludes tests when asserting production-source imports.
- Test dependencies and Python 3.12 setup documented; test runner now prefers `.venv/bin/python`, isolates `APP_DATA_DIR` in a disposable temporary directory and removes it on exit.

### Still-open test-suite work

1. **Retired desktop API test migration — high priority.** The report contains loader errors and method errors from tests importing `streamerbot_ai.Chatbot`, `streamerbot_ai.Settings`, or `streamerbot_ai.App`. The module is intentionally a notice-only retired entrypoint; do not restore the old desktop runtime as a compatibility workaround. Audit each affected test and move coverage to the current owner:
   - Character prompt/identity contracts → `character_guide.py`, `character_profile.py`, and the headless runtime prompt assembly.
   - Chat chunking and send behaviour → `chat_message_utils.py` and the headless runtime response-delivery path.
   - Streamer.bot discovery, typed requests, response validation and capability classification → `streamerbot_protocol.py`, `capability_contracts.py`, and `capability_manager.py`.
   - Settings persistence → `runtime_settings.py` and the settings API in `webapp.py`.
   - Viewer memory and event context → `viewer_memory.py`, `viewer_conversation_memory.py`, and `headless_stream_context.py`.
   - GPU selection/telemetry and llama.cpp setup → `hardware_detection.py`, host GPU inventory/telemetry in `hardware_detection.py` and `llama_runtime.py`.
   - Action audit privacy → the current audit writer/API path in `webapp.py`.
   Keep each test's original security/privacy assertion where the feature still exists. Delete a legacy test only after proving that its behaviour is no longer part of the supported product or that equivalent current-owner coverage already exists.
2. **Dashboard UI contract failures.** Reconcile each assertion in `tests/test_web_ui_contracts.py` against current `web/index.html`, CSS and JavaScript. Classify as (a) a real missing user-facing behaviour, (b) an obsolete exact-string/markup expectation, or (c) a test setup/fixture defect. Fix product regressions in the UI; update only assertions whose old contract is demonstrably obsolete.
3. **Web API/runtime failures.** Triage each failing `tests/test_webapp.py` case against the route and current transaction/lock/authentication contracts. Preserve auth, concurrency, privacy and failure-closed semantics; do not weaken assertions merely to reduce the count.
4. **Telemetry and data-edge cases.** Investigate resource-sampler malformed cgroup values and trailing-newline handling, diagnostics counter bounds, prompt-draft concurrent update handling, and NVIDIA telemetry parsing as separate bounded changes.
5. **Current full-suite baseline.** After migration and fixes, run focused suites, then `bash run-tests.sh --all` from the repository root. Attach the complete ZIP report. Record exact interpreter, commit, test count, failures and errors here. Do not mark test acceptance complete until a clean current-branch run is captured.

## V1.2 remaining implementation backlog — execution breakdown (December 20, 2026)

This section turns the still-open implementation/UX goals below into work that can be picked up incrementally without reinterpreting the intent each time. It is an execution plan, not completion evidence. Keep each change on `develop`, preserve the single-canonical-editor rule, retain llama.cpp/GGUF as the inference path, and do not use GitHub Actions. Update this section and the dated implementation log as work lands.

### Execution rules and definition of done

- Work one bounded package at a time; inspect the current implementation and its canonical owner before editing. Do not duplicate settings, introduce parallel editors, or change backend/runtime semantics merely to improve presentation.
- For every affected setting/editor, trace: source/default → canonical editor → save payload/revision guard → persisted value → apply/restart consumer → displayed saved/applied/running state. If any link is unknown, document it and do not invent behaviour.
- Prefer shared components/helpers for repeated labels, help, status, busy state, confirmation and responsive patterns. Do not add a one-off abstraction unless at least two real owners need it.
- Preserve unsaved drafts, submitted-snapshot semantics, stale-write/conflict handling, uncertain-outcome read-back, secrets filtering, permission boundaries and emergency controls.
- Source-level completion requires the implementation, relevant owner/help/inventory documentation updates, static inspection of affected call sites and a dated log entry naming the scope and limitations. A broad parent item remains open until all its child scope is covered.
- No tests, builds, browser/device checks, runtime acceptance, deployments or GitHub Actions during this development-only phase. Record those as deferred acceptance, never as completed implementation.

### Work package A — nested-control safety and first-use defaults


Scope: the remaining nested-control review under Basic/Advanced curation.

1. Enumerate controls rendered conditionally inside shared Basic/Advanced workspace panels, including dynamically generated cards/actions and controls whose visibility changes after refresh.
2. Classify each control as routine setup, operational recovery/emergency, specialist tuning, credential/security mutation, privacy-sensitive inspection, or destructive action.
3. For each specialist/destructive action, document its exact effect, persistence, reversibility, runtime impact and whether it can hide an unsaved draft or in-flight operation.
4. Keep routine setup, status visibility, ordinary save/test actions and emergency-stop/recovery access in Basic unless there is a specific safety reason not to; move only the specialist action, not its whole editor.
5. Check dynamically rendered controls after initial load and after refresh/mode changes so the chosen mode is consistently enforced.
6. Add a concise Basic-mode explanation and Advanced-mode action description where an action is curated; associate warnings with the actual control using the existing description/ARIA pattern.
7. Update the curation inventory in this roadmap with each reviewed control and rationale. Do not change operation handlers or deletion scope as part of a presentation-only curation change.

Done when every nested control has an explicit classification and rationale, no essential recovery/emergency path is hidden, dynamic controls obey the selected mode, and draft/in-flight guards cover any newly hidden editor state.


### Work package B — settings help, terminology and recommendations

Scope: setting descriptions, contextual tooltips, recommended defaults and consistent terminology.

1. Use `SETTINGS_INVENTORY.md` and the canonical settings-owner map as the setting catalogue; reconcile the supported keys and owner panels before writing copy.
2. For every setting, provide a plain-language purpose, what changing it affects, valid range/choices where relevant, and when the change takes effect (immediate, next inference, reconnect, service apply/restart, or another verified boundary).
3. For settings with a recommended starting point, state the recommendation, the goal it optimises for, its assumptions and when an operator should choose differently. Never label a context-dependent value as universally best.
4. Derive technical recommendations from actual implementation/default calculations and runtime consumers. In particular, keep llama.cpp/GGUF hardware and context guidance aligned with the real detection, VRAM and apply logic.
5. Add contextual help to canonical editors and technical terms outside the Advanced inventory. Cover labels, units, selectors, action buttons, refresh/test/save/reset controls and dynamically rendered controls. Avoid repeating long descriptions where a short tooltip plus a nearby explanation is clearer.
6. Standardise terminology across navigation, settings search, help text and docs. Maintain a small glossary for recurring state terms (saved, draft/pending, applied, running, inherited/override, refresh/reconcile, restart/apply).
7. Ensure settings search indexes labels and explanatory metadata only, never populated values, secrets, tokens, credentials or private URLs.
8. Update the setting inventory/help source alongside UI copy so future edits have one documented source of truth.

Done when every supported setting has purpose/impact/timing help, every complex setting has a qualified recommendation or an explicit reason no recommendation is safe, canonical action controls have contextual guidance, and the same term means the same state throughout the UI/docs.

### Work package C — saved, pending, applied and running-state model

Scope: extend saved-versus-applied comparisons and make apply/restart behaviour predictable.

1. Build a setting-to-consumer matrix from the canonical settings inventory: setting key, owner editor, persisted representation, runtime consumer, consumption boundary, apply mechanism and whether restart/reconnect is required.
2. Audit the matrix against actual backend/runtime reads. Do not infer that a setting is active merely because its save succeeded.
3. For each setting with a distinct saved and consumed value, expose the comparison in its canonical editor or Configuration Overview. Show only values that can be authoritatively read; label unavailable snapshots as unavailable rather than guessing.
4. Distinguish at minimum: unsaved draft, save in progress, confirmed saved value, apply pending, apply in progress, applied value, running snapshot and unknown/unverified outcome.
5. Name the affected service or subsystem in restart/apply guidance. Keep explicit manual apply where applying could interrupt inference or a live stream; automate only verified safe, non-disruptive actions.
6. Make save acknowledgement and apply acknowledgement separate. A successful save must not imply a successful apply/restart; a failed follow-up read must not erase a confirmed save.
7. Standardise partial-success and uncertain-outcome wording across settings, imports and profiles. Preserve request-submission boundaries and perform canonical read-back only when the mutation was actually submitted or its outcome is uncertain.
8. Ensure refresh updates authoritative baselines without overwriting newer drafts; retain optimistic-concurrency revisions and submitted-snapshot protection.
9. Update Configuration Overview and owner-editor links so operators can navigate from a mismatch to the one canonical editor.

Done when every setting with a separate running consumer has a verified consumption rule and an honest saved/applied/running comparison, and every apply/restart action communicates its actual target and outcome without implying success prematurely.

### Work package D — editor save feedback and concurrency coverage

Scope: consistent feedback, submitted-snapshot protection and unsaved-change tracking across canonical editors.

1. Create a complete checklist of canonical editor owners from the settings-owner map plus non-setting editors (profiles, imports, backup schedules, permissions, viewer data and other persisted workflows).
2. For each editor, inspect initial load, dirty detection, save eligibility, request dispatch, response validation, conflict response, uncertain response, canonical read-back, refresh and draft preservation.
3. Confirm that the submitted payload is snapshotted at dispatch. If the user edits while a request is pending, a successful response may advance only the submitted baseline; newer edits must remain visibly unsaved.
4. Confirm that duplicate save/refresh operations are blocked or deliberately latest-request-wins, and that busy controls are restored on success, failure, cancellation and thrown errors.
5. Confirm that pre-submission failures are distinguished from submitted requests with missing/invalid acknowledgements. Never tell an operator a mutation definitely did not happen when the request was dispatched.
6. Confirm that 409/stale-revision conflicts retain the draft and explain the required refresh/reconciliation path.
7. Confirm that every editor participates in navigation, unload, import and mode-change guards where its draft can be hidden or overwritten. Remove stale registrations and add missing owners.
8. Standardise success, failure, partial-success, conflict and uncertain-outcome feedback. Keep technical detail available for troubleshooting while giving a concise next action.
9. Update the canonical-editor audit table as each editor is reviewed; identify unreviewed owners explicitly rather than claiming global coverage from a few examples.



#

| Backup scheduler retention directory descriptor (`backup_scheduler.py`) | Reviewed December 20, 2026 | Static audit found the pinned backup-directory descriptor used during retention pruning omitted `O_CLOEXEC`. In this multithreaded service, that left the descriptor inheritable across a concurrently spawned child process. Added close-on-exec to the no-follow directory open and a regression asserting the flag is requested during pruning. | Platform-specific descriptor inheritance and retention fault-injection acceptance remain deferred; tests were not run. |



| Backup archive inspection descriptor (`backup_manager.py`) | Reviewed December 20, 2026 | Static audit found `_inspect_archive_file()` opened a pathname after separate symlink/type checks without `O_NONBLOCK`; a concurrent FIFO replacement could therefore block the dashboard during inspection. The pinned backup-root descriptor also lacked `O_CLOEXEC`. Added nonblocking and close-on-exec flags to archive inspection, and close-on-exec to backup-root pinning, with regression coverage for FIFO rejection and descriptor flags. | FIFO race and descriptor-inheritance acceptance remain deferred; tests were not run. |

### Canonical-editor source audit ledger




| Canonical editor owner | Lifecycle review | Source-level outcome | Remaining acceptance |
| Host GPU telemetry reader (System → Dashboard health) | Reviewed December 20, 2026 | Audited host telemetry ingestion and found a pathname-check/read race: `Path.is_symlink()` followed by `Path.read_text()` could follow a replacement symlink, and the reader had no input-size bound. The reader now opens with `O_NOFOLLOW`/`O_CLOEXEC` where supported and nonblocking mode, validates the opened descriptor is a regular file, reads at most 1 MiB plus one sentinel byte, and rejects oversized payloads before JSON parsing. Existing schema, timestamp, freshness, inventory and metric validation remain unchanged. | Symlink-swap, non-regular-file, oversized-file, malformed-JSON, host-monitor and live dashboard acceptance remain deferred. |
| Configuration Overview (System → Advanced settings) | Reviewed December 20, 2026 | Traced the refresh lifecycle, single-flight ownership, request-generation guard, `aria-busy`/button restoration, previous-snapshot preservation on failure, and the complete response contract. Verified runtime comparison keys are limited to the supported Streamer.bot startup snapshot and are cross-checked against exact saved/running differences; stopped-runtime snapshots cannot claim pending restart. Verified restart keys and service mappings agree, model override entries are bounded to supported parameters and only report actual global/effective differences, and the saved-setting consumption map has exact unique-key coverage, one group per mode, canonical descriptions and complete restart-key coverage. No additional source defect identified; no runtime code change was made. | Malformed payloads, stale/mixed-version backend responses, runtime start/stop races and browser/assistive-technology acceptance remain deferred. |
| Global settings search (cross-workspace navigation) | Reviewed December 20, 2026 | Audited metadata-only indexing, hidden/disabled filtering, advanced-mode reveal, result deduplication/cap, safe DOM construction, navigation, focus transfer, disclosure expansion, active-descendant state, keyboard navigation, live announcements and shortcut exclusions. No concrete source defect identified; no code change. | Keyboard interaction, screen-reader announcements, focus behaviour and dynamic workspace/advanced-mode browser acceptance remain deferred. |\n| Persisted application settings storage (`runtime_settings.py`) | Reviewed December 20, 2026 | Replaced the path-based unbounded settings read with a bounded no-follow descriptor read, regular-file verification and a 4 MiB cap; moved owner-only temporary-file permission enforcement to `fchmod()` on the pinned writer descriptor. Existing schema sanitisation and atomic replacement remain intact. | Symlink/special-file/oversize/malformed-input fault injection, concurrent writes, restart persistence and settings-editor browser acceptance remain deferred. |\n| Backup schedule storage (`backup_scheduler.py`) | Reviewed December 20, 2026 | Hardened `_read_schedule()` with no-follow, nonblocking and close-on-exec descriptor flags, regular-file verification and a 64 KiB bounded read plus sentinel before JSON parsing. Missing schedule defaults and schema validation are preserved. | Symlink/special-file/oversize/malformed-input fault injection and concurrent dashboard-save/background-worker acceptance remain deferred. |
|---|---|---|---|
| Setup preflight (System → Setup & recovery) | Reviewed December 20, 2026 | Traced the setup checklist request, exact ten-step response contract, derived required/live-readiness flags, preserved prior checklist on malformed or failed refresh, operation mutual exclusion, local-only inference/event previews, completion/reopen actions and canonical-editor navigation. Found that `completed_at` used permissive `Date.parse()` plus a UTC suffix check, which could accept impossible calendar dates after parser normalization. Reused the shared strict ISO-8601 parser while retaining the UTC-only contract, so invalid completion dates reject the response before replacing the current checklist. | Malformed timestamp fixtures, completion/reopen response-loss, overlapping preflight/preview operations and browser/keyboard/screen-reader acceptance remain deferred. |
| Prompt Laboratory saved drafts (Companion → Prompt Laboratory) — post-mutation reconciliation | Reviewed December 20, 2026 | Found that the shared refresh function rejected calls whenever a draft mutation was active, while create/update/restore/delete handlers awaited refresh from inside that mutation wrapper. Thus every in-operation canonical list refresh returned immediately without issuing a read, undermining success, conflict and uncertain-outcome reconciliation. Added an explicit `afterMutation` ownership option; only mutation handlers pass it, while ordinary refreshes remain blocked and single-flight protection is retained. | Browser acceptance for successful and lost-acknowledgement create/update/restore/delete, conflict reconciliation, concurrent dashboard edits and accessibility remains deferred. |
| Prompt Laboratory saved drafts (Companion → Prompt Laboratory) | Reviewed December 20, 2026 | Traced draft inventory loading, version map, create/update/delete/restore mutations, expected-version concurrency, typed destructive confirmations, unsaved-editor discard confirmation, submitted-outcome list reconciliation and the separation between saved drafts and live personality settings. Found that create accepted any truthy returned draft ID, while update and restore accepted any integer version without requiring the selected draft ID or the exact next version. Create now requires a canonical 12-character lowercase-hex ID and initial version 1; update/restore require the exact selected ID and precisely the next safe-integer version, and restore additionally requires `restored: true`. Invalid submitted acknowledgements enter existing list-refresh reconciliation. App cache key advanced to `20261220-310`. | Malformed acknowledgement, response-loss, cross-editor version conflicts, draft-limit/storage failures, confirmation failures and browser/assistive-technology acceptance deferred. |
| Next-startup model selection (Hardware → Models) | Reviewed December 20, 2026 | Reviewed downloaded-model inventory loading and validation, single-flight refresh, unknown-baseline lockout, preservation of the prior inventory on malformed reads, selection draft versus saved baseline, global pending-operation registration, optimistic expected-selection compare-and-save, backend validation of the selected GGUF/context compatibility under `SETTINGS_LOCK`, exact submitted path, uncertain-outcome inventory read-back, 409 draft preservation, and separation of next-startup selection from the currently running model. Found that the client used `(result.selection || "")` when validating a save acknowledgement; for an intentional clear, a truthy malformed response missing `selection` could therefore be accepted as confirmed. The client now requires an own string `selection` property exactly matching the submitted path, including the empty string. Model-manager cache key advanced to `20261220-145`. | Malformed acknowledgement, response-loss, cross-dashboard conflict, model removal/download races, startup activation and browser/assistive-technology acceptance deferred. |
| Saved configuration profiles (System → Configuration profiles) | Reviewed December 20, 2026 | Traced profile-template inventory and creation; current-settings capture across safe settings, hardware, character profile and per-model parameters; JSON export/import schema and validation; profile identity/name/revision checks; optimistic update/duplicate revision guards; deletion and profile-directory persistence; local JSON draft dirty tracking; create/update/duplicate/import submitted-request boundaries and uncertain-outcome inventory reconciliation; refresh/load snapshot protection; preview fingerprints; exact typed apply confirmation; server-side re-read of the selected profile under the application-data snapshot lock; stale-preview rejection; apply acknowledgement validation; independent reconciliation of global settings, canonical editors, runtime status and the last-applied marker; and explicit separation between saved profile, applied desired configuration and running service state. The profile editor uses the shared discard-confirmation helper for dirty-draft destructive transitions, including rejection handling and editor/selection snapshot revalidation. Backend mutations and reads are serialized with the settings/profile locks, and imported/exported profile domains are validated at their respective boundaries. No additional source defect identified; no runtime code change was made. | Filesystem fault injection, malformed import/export payloads, concurrent profile edits/deletes/applies, partial read-back failures, response loss, cross-editor draft preservation and browser/assistive-technology acceptance remain deferred. |
| Automatic backup schedule (System → Backup centre) | Reviewed December 20, 2026 | Traced initial saved-schedule load, exact response validation, dirty detection, refresh confirmation/snapshot recheck, save eligibility, disabled/busy state, optimistic expected-schedule comparison, request-submission boundary, exact submitted values, submitted-snapshot preservation, newer-edit retention, 409 conflict handling, uncertain-outcome canonical read-back, baseline invalidation on failed reconciliation and final busy-state restoration. Cross-checked `webapp.py`'s exact four-key mutation envelope and compare-and-save under `BACKUP_SCHEDULE_LOCK`, plus `backup_scheduler.py`'s independent worker lock, atomic schedule persistence, preservation of last-run metadata, fresh-interval semantics on enable/cadence change, and next-cycle apply boundary. No additional source defect found in this pass. | Functional concurrent-dashboard edits, scheduler/save races, lost acknowledgements, metadata-write failures, interval timing, retention and browser/assistive-technology acceptance deferred. |
| Transcript restore and rotation (Companion → Runtime history) | Reviewed December 20, 2026 | Audited `headless_chat_history.py` and `headless_runtime.py`: bounded policy defaults/clamps; active/rotated transcript retention and rotation; no-follow descriptor reads and regular-file checks; bounded tail reads with partial first-line removal; malformed-record filtering; rotated-before-active ordering; combined 200-message prompt bound; append-time locking and owner-only file permissions. No additional source defect found. | Filesystem fault-injection, rotation-boundary, malformed/truncated transcript and restart acceptance deferred. |
| Stream-context clear (System → Runtime controls) | Reviewed December 20, 2026 | Found a race between owner-initiated transcript/digest deletion and `_record_chat_message`, which persists both stores under the runtime lock. Clearing previously released that lock before filesystem deletion, allowing a new-generation message to be written during the delete window. The entire in-memory reset, queued-reply drain and persistent transcript/digest deletion now execute while holding the same reentrant lock, preventing concurrent chat persistence from interleaving with the clear. | Functional concurrent-message/clear, partial filesystem failure and browser acceptance deferred. |
| Emergency Stop (System → Safety & permissions) | Reviewed December 20, 2026 | Reviewed persisted-state loading and strict boolean response validation; unknown-baseline lockout; single-flight refresh/mutation; confirmation and exact typed-phrase boundary; compare-and-set expected state; request-submission tracking; exact mutation acknowledgement; canonical status read-back after uncertain responses and `409` conflicts; and busy-state restoration. Cross-checked the backend transition under `OUTBOUND_EFFECT_LOCK`, its expected-state comparison and persistence, plus runtime queue/effect shutdown on activation. No concrete source defect found. | Functional response-loss, cross-dashboard conflict, confirmation failure, persistence/restart and browser/assistive-technology acceptance deferred. |
| Central permissions (System → Safety & permissions) | Reviewed December 20, 2026 | Reviewed all six editable permission switches, saved-baseline/dirty-state calculation, refresh discard snapshot check, refresh/save mutual exclusion, editor locking, exact six-boolean optimistic expected-value payload, request-submission boundary, exact success acknowledgement, 409 and uncertain-outcome canonical read-back, preservation of live editor values and separation of the editable switches from the broader read-only permissions summary. Cross-checked the `/api/v1/permissions` and `/api/v1/permissions/save` handlers: the server validates the complete response/save shapes, compares the six-key baseline and writes under `SETTINGS_LOCK`; the read-only summary deliberately includes Offline Test Mode and Emergency Stop without exposing them as editable switches in this editor. No concrete source defect found in this pass. | Functional failure-injection, concurrent-editor conflict, refresh-confirmation and browser/assistive-technology acceptance deferred. |
| Offline Test Mode (System → Safety & permissions) | Reviewed December 20, 2026 | Reviewed saved-baseline loading, no-op/dirty state, toggle locking, runtime-operation mutual exclusion, optimistic expected-value write, submission boundary, explicit acknowledgement, 409 handling, uncertain-outcome canonical read-back and busy-state restoration. Found an inconsistency: HTTP 409 preserved the pending choice, but other submitted-save failures replaced the toggle with the canonical read-back value, discarding the operator's attempted change. Reconciliation now updates only the saved baseline, preserves the submitted choice and explicitly reports whether the canonical value matches it. | Functional response-loss, 409 and browser acceptance deferred. |
| Guarded Streamer.bot action safety (System → Actions) | Reviewed December 20, 2026 | Reviewed allowlist/cooldown dirty state, exact-ID validation, duplicate-save locking, optimistic expected-values write, request-submission boundary, exact success acknowledgement, uncertain-outcome handling and execution gating on a known saved baseline. Follow-up review found that a submitted action request with a lost/failed response left the exact typed `RUN <action ID>` confirmation in the input; after the busy state cleared, the execute button could become enabled again, making an accidental duplicate external action too easy despite the warning. The submitted-outcome failure path now clears the typed confirmation before restoring button eligibility, requiring a fresh deliberate confirmation after the operator has checked Streamer.bot action history/state. Existing non-submitted failures retain the input for correction. Dashboard app cache key advanced to `20261220-292`. | Functional response-loss, duplicate-execution prevention and browser acceptance deferred. |
| Streamer.bot event reaction guidance — raid token boundary (System → Connection settings) | Reviewed December 20, 2026 | Follow-up review found the broad raid substring could classify unrelated names containing those letters as incoming raids. Raid guidance now requires a complete normalized `raid` token, preserving CamelCase event names such as `IncomingRaid` without matching incidental substrings. | Functional samples for raid aliases, compound names and provider-specific event names remain deferred. |
| Streamer.bot event reaction guidance — support-event token boundary (System → Connection settings) | Reviewed December 20, 2026 | Follow-up review found the generic `tip` substring in the support-provider matcher could classify unrelated event names such as `TooltipUpdated` as donations. Support guidance now recognises `tip` as a complete normalized event token while retaining explicit provider and donation aliases. | Functional samples for tip alerts, tooltip-like names and provider-specific event names remain deferred. |
| Streamer.bot event reaction guidance — production/moderation token boundaries (System → Connection settings) | Reviewed December 20, 2026 | Follow-up classifier audit found substring collisions: `JobStarted` contains the letters `obs` and could receive OBS-production guidance, while `ChannelBannerUpdated` contains `ban` and could be misclassified as a moderation event. Added normalized event-name tokens that preserve CamelCase/acronym boundaries; OBS guidance now requires an `obs` token (or explicit `obsstudio` alias), and moderation guidance uses explicit ban/unban/timeout/delete tokens while retaining timeout aliases. | Functional samples for acronym, CamelCase, compound and provider-specific event names remain deferred. |
| Streamer.bot event reaction guidance (System → Connection settings) | Reviewed December 20, 2026 | Audited event-name normalization and reaction-category precedence across follow/unfollow, subscription/renewal/gift, support, moderation, private-message, stream lifecycle, production and system-status events. Found that the broad `sub` substring classified unrelated names such as `SubathonStarted` as subscription thank-you events, while `SubGift` did not enter the gift-giver-focused branch. Narrowed subscription matching to explicit subscription/subscriber identifiers and added the `subgift` alias to the gift branch; renewal precedence remains ahead of generic subscription handling. | Functional catalog samples, mixed-case aliases, and operator-facing reaction acceptance deferred. |
| Streamer.bot event subscriptions and category visibility (System → Connection settings) | Reviewed December 20, 2026 | Reviewed event-catalog replacement and validation (object shape, trimmed source/event identifiers, case-insensitive duplicate detection and preservation of the prior catalog on malformed responses); category-visibility preference parsing and localStorage failure rollback; generated subscription rendering; source/event case-insensitive lookup for reaction guidance; and the separation between browser-only category filtering and persisted On/React settings. Catalog replacement occurs only after the full catalog passes validation. Failed browser-preference writes restore the checkbox and accessible label, while invalid/unavailable stored preferences fail back to showing categories. No concrete source defect found in this pass. | Functional malformed-catalog, storage-failure, keyboard and assistive-technology acceptance deferred. |
| Viewer retention policy (Companion → Viewer profile editor) | Reviewed December 20, 2026 | Initial settings baseline and dirty detection; integer bounds (0–3650); optimistic expected-value write; exact changed-key acknowledgement; request-submission tracking before await; submitted-snapshot baseline advancement with newer edits retained; 409 baseline reconciliation without replacing the draft; uncertain-acknowledgement canonical read-back; save-state restoration; shared navigation/unload/import pending-editor registration. No source defect found in this pass. | Functional failure-injection and browser acceptance deferred. |
| Saved character deletion timestamp validator correction (Companion → Character profile) | Reviewed December 20, 2026 | Follow-up inspection of the newly added deletion acknowledgement validator found its timestamp regular expression had double-escaped digit and plus tokens in the JavaScript regex literal. That pattern matched literal backslashes rather than canonical UTC timestamp characters, causing otherwise valid non-empty inventories to be rejected and routed into uncertain-outcome reconciliation. Corrected the regex tokens to match the same canonical UTC timestamp format as the existing saved-character mutation validator. App asset cache key advanced to `20261220-354`. | Browser acceptance for deletion with populated remaining inventory, empty inventory, malformed timestamps and uncertain outcomes remains deferred. |
| Saved character library inventory refresh contract (Companion → Character profile) | Reviewed December 20, 2026 | The GET refresh path validated entry values and duplicate IDs but accepted extra/missing envelope and entry fields, and `Date.parse()` could normalize impossible calendar dates. Added `validateCharacterLibraryInventoryResponse()` requiring the exact `{characters}` envelope, exact canonical entry keys, bounded inventory, unique lowercase-hex identities, trimmed/bounded names and descriptions, UTC timestamps with optional supported fractional seconds, and explicit Gregorian calendar/clock validation. Refresh now validates the complete response before changing revisions, selection or rendered inventory. App asset cache key advanced to `20261220-355`. | Malformed envelope/entry, impossible dates, populated/empty inventory, refresh failure preservation, concurrent mutation and browser/assistive-technology acceptance remain deferred. |
| Saved character library deletion acknowledgement (Companion → Character profile) | Reviewed December 20, 2026 | The delete handler previously checked only `deleted_id`, that `characters` was an array, and that the deleted ID was absent. It accepted malformed remaining entries, duplicate IDs, extra/missing response fields, invalid timestamps and invalid metadata as a confirmed deletion. Added `validateCharacterLibraryDeletionAcknowledgement()` requiring the exact `{deleted_id, characters}` envelope, the requested deleted identity, a bounded inventory of at most 100 unique canonical entries, exact entry keys, valid lowercase-hex IDs, trimmed/bounded names and descriptions, strict UTC timestamps, and absence of the deleted identity. Invalid submitted acknowledgements now follow the existing uncertain-outcome inventory reconciliation path. App asset cache key advanced to `20261220-353`. | Malformed/mismatched acknowledgement, response-loss, 409 conflict, concurrent delete/update, post-delete read-back and browser/assistive-technology acceptance remain deferred. |
| Active character profile → saved character library update (Companion → Character profile) | Reviewed December 20, 2026 | Found that the active character-profile save handler submitted the follow-up update to the selected saved-library entry but ignored the mutation acknowledgement entirely, then treated a successful inventory refresh as sufficient confirmation. The backend returns a canonical `{id, characters}` acknowledgement, and the dashboard already has `validateCharacterLibraryMutationAcknowledgement()` to verify exact target identity, complete bounded inventory, unique IDs, canonical metadata/timestamps and submitted profile name/description. The handler now validates that acknowledgement against the selected character ID and submitted profile before refreshing the library. A malformed/mismatched response remains classified as a submitted, uncertain library update and follows the existing reconciliation path; the independently confirmed active-profile save is retained and reported separately. App asset cache key advanced to `20261220-352`. | Malformed/mismatched acknowledgement, response-loss, 409 conflict, concurrent active/library edits, library read-back failure and browser/assistive-technology acceptance remain deferred. |
| Owner-managed viewer profile deletion (Companion → Viewer profile editor) | Reviewed December 20, 2026 | Reviewed numeric Twitch user ID validation, unsaved-note guard, confirmation failure recovery, editor snapshot revalidation after confirmation, expected-record compare-and-delete under the viewer-memory lock, backend response contract and submitted-outcome reconciliation. Found that the client only rejected `success === false`, while the backend contract returns `deleted: true` and a canonical viewer inventory. The client now requires explicit deletion confirmation, a non-array inventory object and absence of the exact user ID before applying local removal. Invalid acknowledgements follow existing canonical read-back/reconciliation. App cache key advanced to `20261220-311`. | Malformed acknowledgement, response-loss, cross-editor deletion conflict, associated memory verification and browser/assistive-technology acceptance deferred. |
| Owner-managed viewer profile notes (Companion → Viewer profile editor) | Reviewed December 20, 2026 | Reviewed saved-record selection and list refresh discard confirmations. Found rejected/thrown confirmation dialogs escaped the async selection/refresh handlers; selection could remain visually changed despite no load. Both paths now capture confirmation failures, release the editor lock, report cancellation, preserve current entries and restore the prior selection where still current. Existing editor/selection snapshot rechecks remain in place. Follow-up review of permanent profile/memory deletion found its destructive confirmation also lacked rejection handling; it now reports cancellation, submits no delete request and preserves the saved profile and associated viewer memory when confirmation fails, while the confirmation lock is still released in `finally`. | Functional dialog-failure, overlapping-selection, stale-record conflict and browser acceptance deferred. |
| Viewer fact provenance inspector (Companion → Viewer profile editor) | Reviewed December 20, 2026 | Compared `/api/v1/viewer-facts` payload against `ViewerMemory.parse_viewer_memory()` canonical schema. Fixed client acceptance of unrelated user IDs, unbounded fact arrays, extra/missing provenance fields and arbitrary profile object contents. Inspector now validates exact identity, six supported profile fields and their backend bounds, up to 200 provenance records, exact seven-field provenance entries, source text, timestamps and confidence before replacing displayed results. App cache key advanced to `20261220-313`. | Runtime/browser acceptance and malformed-response reconciliation remain deferred. |
| Historical viewer digest excerpt mutations (Companion → Viewer profile editor) | Reviewed December 20, 2026 | Reviewed pin, unpin, edit and delete controls against the canonical `/api/v1/viewer-digests/item` response and backend `update_viewer_digest_item()` semantics. Fixed the client treating any successful HTTP response as confirmation: it now validates the complete returned item schema, expected list length, exact changed item at the submitted index, and current rendered-card index before sending. Invalid acknowledgements use existing submitted-outcome refresh/reconciliation. App cache key advanced to `20261220-312`. | Response-loss, cross-session browser behaviour and assistive-technology acceptance deferred. |
| Historical viewer conversation digests (Companion → Viewer profile editor) | Reviewed December 20, 2026 | Reviewed excerpt pin/edit/remove action generation and mutation lifecycle. Found excerpt removal awaited confirmation without catching dialog rejection, allowing an unhandled async click-handler rejection. Removal now captures confirmation failure, reports that no delete request was submitted and that the saved excerpt remains unchanged; the mutation path is entered only after explicit confirmation. Existing expected-item concurrency checks and mutation busy-state handling remain unchanged. | Functional dialog-failure, stale-item conflict and browser acceptance deferred. |
| Downloaded-model library lifecycle (Hardware → Models) | Reviewed December 20, 2026 | Traced downloaded inventory validation, next-startup selection compare-and-save, model removal's exact typed confirmation and submitted-outcome inventory reconciliation, direct and catalogue-based download reservation, background worker terminal-state handling, cancellation, source-bound partial retention, checksum/size verification and atomic no-overwrite publication. Follow-up review confirmed that removal is now serialized under `MODEL_DOWNLOAD_LOCK` and rejects active/cancelling downloads before taking `SETTINGS_LOCK` for the active-selection check and unlink. The reviewed download and selection paths do not acquire these locks in the reverse nested order; worker progress/finalization releases the download lock before any unrelated settings operation. No additional source defect identified in this pass. | Filesystem fault-injection, simultaneous dashboard/download/removal acceptance, running-versus-next-startup model identity confirmation and browser/assistive-technology acceptance remain deferred. |
| Character continuity curiosity-card editor (Companion → curiosity cards) | Implemented December 20, 2026 | Replaced the lossy line editor with a structured card UI for topic, notes, keywords and active state; add/remove controls enforce the 20-card cap and preserve stable IDs. Follow-up repaired the API boundary: save and reset validate and normalize both desired and expected structured card objects against the canonical schema, then compare the expected object list under the mutation lock. Responsive card-grid and form-field styling added; stylesheet cache key bumped. | Static source review completed; browser, keyboard, screen-reader, concurrent-editor and runtime acceptance remain deferred. |

| Character guidance (Companion → Viewer profile editor) | Reviewed December 20, 2026 | Initial settings load captures both value and presence baseline; dirty-state tracking follows the live draft; duplicate saves are blocked; optimistic expected-value payload includes set/unset state; request submission is recorded before awaiting; exact changed-key acknowledgement is validated; successful submission advances only the submitted baseline so newer edits remain dirty; 409 refreshes the baseline without replacing the draft; uncertain outcomes perform canonical read-back and distinguish match/mismatch/read-back failure; `finally` restores save state; draft and active save participate in shared navigation/unload/import protection. No source defect found in this pass. | Functional failure-injection and browser acceptance deferred. |
| Active character profile (Companion → Character profile) | Reviewed December 20, 2026 | Reviewed refresh single-flight protection, editor locking, draft snapshot preservation during load, selected-version preservation, shared pending-operation tracking and save/refresh exclusion. Found a confirmation recovery gap: a rejected/thrown discard dialog released its lock but propagated an unhandled rejection. Added explicit error capture, guaranteed lock release, preserved current edits and actionable retry feedback. | Functional failure-injection and browser acceptance deferred. |
| Character curiosity cards (Companion → Character profile) | Reviewed December 20, 2026 | Reviewed editor snapshot/dirty tracking, refresh/save/reset mutual exclusion, confirmation lock, stale-editor recheck, canonical response validation, saved-baseline update, in-flight edit preservation and final lock release. Re-audited the two-stage destructive reset confirmation: the unsaved-draft discard prompt and persistent-card deletion prompt are both covered by the same error boundary; either rejection releases the lock, preserves editor and saved state, and submits no reset request. The submitted reset still uses the saved-baseline expected-value guard and canonical read-back after uncertain outcomes. No additional source defect found. | Functional failure-injection and browser acceptance deferred. |

| Inference timeout (Settings → Inference timeout) | Reviewed December 20, 2026 | Initial saved baseline and dirty-state tracking; integer validation (5–120 seconds); duplicate-save guard; optimistic expected-value write; request-submission boundary; canonical response validation; submitted-snapshot baseline advancement while retaining newer edits; 409 canonical baseline reconciliation; uncertain-outcome read-back; shared active-save and dirty-draft tracking. Review found and fixed a catch-path defect that overwrote the already-recorded submission flag with error metadata, potentially suppressing canonical read-back after a submitted request rejected without metadata. The catch now preserves either source of submission evidence. | Functional failure-injection and browser acceptance deferred. |

| Model identifier (Settings → Model identifier) | Reviewed December 20, 2026 | Initial saved baseline and trimmed dirty-state tracking; input feedback reset; duplicate-save guard; 200-character bound; baseline availability check; optimistic expected-value write; request-submission tracking before await; canonical success-response validation; submitted-snapshot baseline advancement with newer edits retained; 409 canonical baseline reconciliation without replacing the draft; uncertain-outcome canonical read-back with submission evidence preserved; `finally` busy-state restoration; shared dirty-draft and active-save protection. No source defect found in this pass. | Functional failure-injection and browser acceptance deferred. |

| OBS connection settings (Settings → OBS connection) | Reviewed December 20, 2026 | Host/port optimistic bulk save, credential-revision guarded password replacement/clear, separate reconciliation submission, canonical status read-back after uncertain endpoint/credential writes, saved-inventory baseline advancement, editor preservation, refresh confirmation snapshot checks, and shared pending-operation protection reviewed. Found and fixed a destructive-clear confirmation race: the clear action previously awaited confirmation without locking the editor or snapshotting the credential revision, allowing a concurrent refresh/change to make the eventual clear target a newer credential. Added a dedicated confirmation lock, captured/revalidated the credential revision, blocked overlapping refresh/save/test/clear operations, and included the confirmation in shared pending-operation tracking. A follow-up refresh-path audit found that a rejected/thrown discard-confirmation dialog released its lock but propagated an unhandled rejection. Added explicit error capture, guaranteed lock release, preserved editor contents, and actionable retry feedback. | Functional failure-injection and browser acceptance deferred. |

| Streamer.bot connection settings (System → Connection settings) | Reviewed December 20, 2026 | Three-field dirty tracking; presence-aware optimistic expected-values baseline; save eligibility only with a known baseline; request-submission tracking before await; exact changed-key acknowledgement; submitted-snapshot baseline advancement while retaining newer edits; expected-value advancement for subsequent saves; 409/uncertain-outcome canonical settings read-back; draft preservation; baseline invalidation when read-back fails; dirty draft and active save included in shared navigation/import protection. No source defect found in this pass. | Functional failure-injection and browser acceptance deferred. |
| Hardware & inference allocation (Models & hardware → Hardware & inference) | Reviewed December 20, 2026 | Desired/applied snapshot validation, dirty-draft protection, optimistic expected-desired save, submission tracking, 409 and uncertain-outcome canonical read-back, save/apply separation, and shared navigation/import protection reviewed. Found a refresh race: duplicate/programmatic hardware reads could overlap, and fields remained editable during the 60-second detection request, allowing a late response to overwrite newer edits. Added a single-flight refresh guard, locked hardware editor controls for the request lifetime, blocked recommendation/save while refresh is active, and registered the refresh as an active shared operation. | Functional failure-injection, slow-response and browser acceptance deferred. |
| Automatic backup schedule and archive lifecycle (System → Backups) | Reviewed December 20, 2026 | Extended the source audit into `backup_manager.py`: archive creation pins regular-file source descriptors with no-follow opens, records per-file SHA-256/size metadata, writes an application-data-only manifest, validates the completed temporary archive before atomic publication, and preserves owner-only archive permissions. Restore pins and validates the selected archive descriptor, creates a separate verified pre-restore checkpoint, stages current data, and retains rollback paths if installation fails. The dashboard route and scheduler both take the shared application-data snapshot locks before archive operations; retention pins the backup directory and unlinks only validated regular archive names. No additional source defect identified. | Filesystem fault injection, archive tampering, restore rollback, scheduler metadata-write failure recovery, concurrency and retention acceptance remain deferred. |
| Network allowlist (System → Security & deployment) | Reviewed December 20, 2026 | Reviewed baseline/dirty tracking, unverified-draft protection, typed destructive-apply confirmation, optimistic expected-network list, submission tracking, 409/uncertain-outcome canonical read-back, current-client-IP feedback and shared pending-operation protection. Found a canonicalization mismatch: the backend normalizes CIDRs, removes duplicates and sorts entries, but a successful save left the operator’s pre-normalized text in the editor while advancing the baseline to the canonical list. The UI could therefore report unsaved edits immediately after a successful save. It now replaces the editor text with the server-confirmed canonical list only when no newer edits were made during the request; genuinely newer edits remain untouched. App cache key advanced to `20261220-293`. A subsequent filesystem-security audit found the allowlist reader and writer relied on pathname symlink checks before ordinary path operations, leaving replacement races; reads now use a pinned no-follow directory/file descriptor with regular-file and 16 KiB bounds, while writes use an exclusive owner-only temporary file and descriptor-relative atomic replacement plus directory fsync. Exact schema keys are enforced. Added regression coverage for symlinks, oversized/extra-field files and owner-only mode. | Functional CIDR normalization, duplicate-entry and in-flight-edit acceptance deferred. |

| Model library and per-model inference overrides (Models & hardware → Model management) | Reviewed December 20, 2026 | Reviewed downloaded-model inventory schema and duplicate-path rejection; saved-selection presence/format validation and missing-file guidance; baseline invalidation on failed refresh; selection draft preservation; save/remove mutual exclusion; exact removal and selection acknowledgements; submitted-request outcome read-back; 409 reconciliation; deferred refresh handling; per-model override snapshot validation; dirty-state and confirmation guards; save/reset optimistic expected-state writes; submitted-snapshot comparison; canonical read-back after uncertain outcomes; and busy-state restoration. No concrete source defect found in this pass. | Functional failure-injection, concurrent refresh/selection, response-loss, malformed-inventory and browser acceptance deferred. |
| Usage analytics aggregate store (System → Usage analytics) | Reviewed December 20, 2026 | Traced aggregate recording, 30-day retention, schema/counter normalization, atomic temporary-file publication, read/report aggregation and confirmed deletion. Found that `_read()` used a separate symlink check followed by path-based `read_text()`, allowing replacement between check and open, and had no input-size bound. It now opens with no-follow/close-on-exec/nonblocking flags, validates the opened descriptor as a regular file, and caps JSON input at 1 MiB plus one sentinel byte. | Symlink-swap, non-regular-file, oversized/corrupt-store, concurrent update/delete and browser/assistive-technology acceptance remain deferred. |
| Advanced Settings inventory (System → Advanced settings) | Reviewed December 20, 2026 | Reviewed staged individual and category-wide runtime-default resets, inventory refresh/save mutual exclusion, refresh-generation confirmation checks, read-only and dedicated-editor routing, reset undo semantics, pending-change calculation and configuration-overview draft reflection. Found a confirmation recovery gap in the category-wide reset path: if the shared discard/confirmation dialog rejected or threw, the async click handler propagated an unhandled rejection and gave no operator-facing explanation. Added explicit error capture and status feedback; no reset is staged, existing editor values remain intact, and the operator can retry when confirmation is available. | Functional dialog-failure, overlapping-refresh and browser acceptance deferred. |
| Personality & response defaults (Companion → Personality & response defaults) | Reviewed December 20, 2026 | Reviewed the complete editor control set, including consent prompts, personality traits, global sampling/model-suitability defaults, conversation context and pending-reply capacity; saved baseline and dirty-state calculation; numeric range/integer validation; preview/save mutual exclusion; exact optimistic expected-values snapshot; request-submission boundary; exact submitted-key acknowledgement; submitted-snapshot baseline advancement with newer edits retained; 409 and uncertain-outcome canonical read-back without replacing the live draft; unknown-baseline lockout when read-back fails; and final busy-state restoration. Cross-checked the generic settings route: expected values must exactly cover changed keys, stale values are rejected under `SETTINGS_LOCK`, writes are validated and atomically persisted, and the response returns canonical settings plus apply metadata. No concrete source defect found in this pass. | Functional response-loss, stale-editor conflict, concurrent in-flight edits, preview/save exclusion and browser/assistive-technology acceptance deferred. |
| Stream safeguards and proactive limits (System → Connection settings) | Reviewed December 20, 2026 | Reviewed all six owned controls, initial settings load and presence-aware expected-value baseline, dirty-state tracking, integer/range validation, duplicate-save exclusion, exact submitted-key acknowledgement, request-submission boundary, submitted-snapshot preservation, newer-edit retention, 409 and uncertain-outcome canonical read-back, baseline invalidation on failed read-back, and busy-state restoration. Confirmed successful saves advance the editor's expected-value snapshot for subsequent saves and that feedback distinguishes event/queue processing from proactive eligibility-check consumption. Cross-checked backend safe-setting types and runtime defaults/load sanitization; no additional source defect found. | Functional response-loss, stale-editor conflict, concurrent in-flight edits and browser/assistive-technology acceptance deferred. |\n| Prompt laboratory (Companion → Prompt laboratory) | Reviewed December 20, 2026 | Reviewed draft create/update submission boundaries, revision tracking, refresh reconciliation, serialized mutation locking, local preview generation snapshots, draft-load editor/selection generation checks and version-restore confirmation. Found confirmation recovery gaps in both draft load and version restore: rejected/thrown discard dialogs escaped their async handlers as unhandled rejections. Both paths now capture errors, report that no request was submitted, preserve current laboratory edits and allow retry. | Functional dialog-failure, restore-conflict and browser acceptance deferred. |
| Character profile destructive actions (Companion → Character profile) | Reviewed December 20, 2026 | Reviewed default-profile reset and previous-version restore confirmation lifecycles. Found both awaited confirmation without catching dialog rejection; reset also left the editor unlocked while awaiting confirmation, permitting edits to be silently discarded. Both paths now lock the editor during confirmation, capture and report dialog failures without submitting a mutation, release the lock in all cases, snapshot/recheck editor state before proceeding, and reject overlapping save/refresh/reset/restore operations. | Functional dialog-failure, concurrent-operation and browser acceptance deferred. |

This ledger records only individually reviewed owners. An unlisted editor remains unreviewed; this row does not imply package-wide completion.

Done when every canonical editor has a recorded lifecycle review, a correct pending-editor registration where applicable, draft-preserving submitted-snapshot behaviour, and consistent user-facing save/recovery feedback. This is source-level implementation review only; functional failure-injection acceptance remains deferred.

### Work package E — visual hierarchy and control clarity

Scope: consistent visual system, redundant content removal, labelled controls and readable technical density.

1. Inventory workspace-level patterns: page title/description, section heading, card, form row, help text, status, empty state, table/list, disclosure, confirmation and destructive action.
2. Identify existing design tokens/components in the web CSS before adding styles. Consolidate repeated values into shared tokens; avoid a parallel design system.
3. Standardise spacing, typography hierarchy, card borders/backgrounds, form alignment, status presentation, disabled/busy states and action grouping across workspaces.
4. Remove headings/descriptions that merely repeat the navigation label or the immediately adjacent explanatory copy. Retain context that explains purpose, risk or timing.
5. Replace unexplained icons and raw technical keys with labelled controls and human-readable names; keep exact keys available in a secondary technical detail where operators need them.
6. Ensure each control has a visible or programmatic label, concise description where needed, clear disabled/busy state and outcome feedback. Do not rely on placeholder text as the only label.
7. Keep dense diagnostics, raw payloads, histories and advanced details available but collapsed or secondary by default when they are not needed for the routine task.
8. Use consistent empty/loading/error/success states and provide a next action when recovery is possible.
9. Keep destructive/disruptive actions visually distinct from routine actions; reuse the shared confirmation/undo/recovery patterns and state the exact scope.

Done when every workspace follows the same documented hierarchy, controls are understandable without unexplained symbols or duplicated copy, and technical detail remains discoverable without dominating the default view.

### Work package F — responsive layout implementation

| Model repository inspection and hardware suitability output | Responsive implementation — December 20, 2026 | Reviewed the model-browser repository metadata and GGUF suitability `<pre>` outputs. Repository identifiers, source URLs and technical metadata can contain long unbroken tokens; the shared phone-only `<pre>` wrapping rule did not cover medium/tablet widths. Added component-scoped `max-width`/`min-width`, preserved line breaks and arbitrary-token wrapping at every viewport width, without changing output content or introducing page-level scrolling. | Device/browser review at narrow, medium and wide widths, zoom and long-token fixtures remains deferred. |

| Backup centre archive inventory cards | Responsive implementation — December 20, 2026 | Reviewed the generated verified-backup cards and found archive filenames were rendered as plain strong text without a shrink/wrap boundary; action rows also relied on generic flex sizing. Added shrink-safe card sizing, filename/metadata wrapping, flexible action wrapping and full-width 44px-minimum Inspect/Restore controls on phone widths. Desktop/tablet actions retain a compact flexible row. | Narrow-device visual, zoom, touch and keyboard acceptance remains deferred. |

| Compact top-bar configuration mode (Basic/Advanced) | Responsive implementation — December 20, 2026 | Reviewed the mobile top-bar structure: the configuration-mode group sat inside the stacked tools row but had no explicit narrow-screen layout, leaving its label and two view buttons to generic inline flow. Added a phone-width flex layout with a full-row label, wrapping container, equal flexible buttons, shrink-safe sizing and 44px minimum button height. Desktop/tablet presentation remains unchanged. | Narrow-device visual, zoom, touch and keyboard acceptance remains deferred. |

| Setup preflight checklist cards | Responsive implementation — December 20, 2026 | Source review found that setup checklist cards relied on the generic grid and inline button sizing at phone widths. Multiple owner-navigation actions could remain compact/inconsistent rather than forming an obvious, full-width action stack. Added a narrow-screen card layout with shrink-safe title/detail wrapping and full-width, left-aligned action buttons; the desktop/tablet grid remains unchanged. | Device/browser acceptance at narrow widths, zoom and coarse-pointer settings remains deferred. |

| Live dashboard activity feed | Responsive implementation and payload validation — December 20, 2026 | Source review found activity rows kept timestamps on one line and did not allow the event/chat summary to shrink or wrap. Long viewer names or event text could force a narrow dashboard card wider than its grid. Activity summaries now wrap at arbitrary long tokens; timestamps can wrap within a bounded desktop column and use full width beneath the summary on phone layouts. A subsequent API-consumer audit found the dashboard accepted any activity message length, did not validate category/timestamp fields and did not enforce the runtime's 80-entry response bound. The client now validates each entry against the runtime contract (message ≤240 characters, category ≤24 characters, parseable ISO timestamp) and rejects oversized activity arrays while retaining the last successful dashboard snapshot. Follow-up source inspection caught an over-escaped digit matcher in the timestamp validator, which rejected every otherwise-valid ISO timestamp; corrected the regular expression so the documented contract is actually accepted. The feed now also renders a compact category label (Event, Chat or Bot) from the already-validated runtime category, so operators can distinguish event activity from chat handling without inferring it from message wording. Unknown categories use a neutral Activity label. A further validation review found that `Date.parse()` alone can normalize impossible calendar dates; activity timestamp validation now checks month/day against the actual calendar (including leap years) and rejects out-of-range clock components before accepting the parsed timestamp. Device/browser acceptance remains deferred. | A follow-up review identified a low-year JavaScript date edge case: `Date.UTC(year, month, 0)` applies a legacy 1900 offset for years 0000–0099. Both activity and host/GPU telemetry validators now calculate month lengths using explicit Gregorian leap-year arithmetic, keeping all four-digit years consistent. App and live asset cache keys advanced to `20261220-299` and `20261220-87`.

| Shared confirmation dialogs | Responsive implementation — December 20, 2026 | Source audit found the shared native confirmation dialog constrained only by viewport width. Long confirmation copy could make the dialog exceed a short viewport, leaving its actions outside the visible area. Added a viewport-relative maximum height, vertical internal scrolling and scroll containment so the confirmation surface and its actions remain reachable on short screens. Device/browser acceptance remains deferred. |

Scope: desktop, tablet and phone layout corrections across all workspaces.

1. Create a workspace/component coverage matrix for navigation, forms, tables, charts, dialogs, search, cards, diagnostics, status banners and dynamically generated content.
2. Inspect existing responsive breakpoints and CSS cascade order before editing; ensure late overrides do not undo shared rules such as coarse-pointer target sizes.
3. For each component, define expected behaviour at narrow, medium and wide widths: stack, wrap, scroll within a labelled region, collapse secondary detail or switch to a compact layout.
4. Prevent page-level horizontal overflow from long URLs, JSON, model names, timestamps, technical errors and table cells. Use wrapping or bounded local scrolling without clipping essential actions.
5. Keep forms usable with labels and actions in a predictable order; prevent dialogs from exceeding the viewport and keep confirmation actions reachable.
6. Ensure navigation remains discoverable and its active workspace/submenu relationship remains clear when stacked or collapsed.
7. Preserve meaningful chart/table labels and provide an accessible alternative when a visualisation cannot fit.
8. Record each source-level correction by workspace/component and keep the full device/browser review explicitly deferred.

Done when every workspace and shared component has a documented narrow/medium/wide layout strategy and no known source-level overflow, clipped action or inaccessible responsive control remains. Device/browser acceptance is a later validation task.

### Work package G — keyboard and assistive-technology implementation

Scope: keyboard-only navigation, focus, accessible names/roles, announcements, contrast and touch targets.

1. Inventory all interactive patterns, including custom selectors, tabs, disclosures, dialogs, search results, dynamic lists, charts, copy controls and async action buttons.
2. Ensure native controls are used where practical. For custom controls, implement the correct role, accessible name, state, keyboard interaction and focus behaviour together; do not add ARIA that conflicts with native semantics.
3. Verify logical tab order and visible focus across workspace navigation, search, forms, tables, dialogs and dynamically rendered controls.
4. Ensure opening/closing dialogs and changing workspace context moves/restores focus predictably; cancellation must not lose the user's place or draft.
5. Associate labels, descriptions, validation errors and destructive-scope warnings with their controls. Ensure IDs are unique and dynamic controls retain valid associations.
6. Keep live announcements concise: announce meaningful operation state/outcome, not entire refreshed data collections. Avoid duplicate or overly chatty live regions.
7. Ensure status/severity is communicated by text or icon plus text, not colour alone; align contrast with existing design tokens.
8. Preserve a practical minimum 44px coarse-pointer target for ordinary interactive controls, with deliberate exceptions only for compact native checkbox/radio affordances that remain usable.
9. Respect reduced-motion preferences and avoid focus traps or keyboard shortcuts that conflict with text entry/IME.

Done when all identified interactive patterns have source-level names, roles, states, focus and keyboard behaviour; status is not colour-only; and touch-target/contrast rules are consistently applied. Screen-reader and device acceptance remains deferred.

### Work package H — setup, dashboard, recovery and data-transfer product outcomes

Scope: the still-open V1.2 user-outcome criteria, implemented through their existing canonical workflows.

1. Setup: map each prerequisite to its owner and blocker/warning severity; ensure the wizard can be skipped and resumed without silently applying configuration or starting a live stream. Make preflight distinguish hard blockers from optional recommendations and link to the canonical fix.
2. Dashboard health: define the authoritative source and freshness/last-updated state for runtime, selected model, llama.cpp inference service, Streamer.bot, OBS and hardware telemetry. Distinguish unavailable/stale data from healthy state.
3. Error recovery: for each major error category, preserve technical details and provide a safe next action with a link to the owning workspace. Never recommend retrying a possibly-submitted external/destructive action without first reconciling its outcome.
4. Export/import: document and enforce secret filtering, package version/schema validation, conflict detection, preview-to-apply snapshot identity, verified pre-mutation backup, draft/pending-operation guards and explicit partial/reconciliation outcomes. Import must not silently restart services.
5. Saved profiles: clearly distinguish saved profile inventory, preview, active configuration and live runtime state. Applying a profile must disclose its exact effect and preserve conflict checks and recovery.
6. Mobile/keyboard outcome: link each core workflow to the responsive and accessibility work packages above; do not mark the product outcome complete merely because one component has been corrected.
7. Canonical settings ownership: reconcile every visible setting and search result to one owner; secondary surfaces link to that owner rather than creating duplicate editors.
8. Configuration state comprehension: ensure the operator can identify saved, pending, applied and running values and the affected service/restart boundary without consulting source code.
9. Update the product-outcome checklist only after all relevant owner work packages are complete; keep operator acceptance deferred until testing resumes.

Done when each user outcome can be followed end-to-end through existing canonical owners, the UI explains the actual operational state and recovery path, and no competing editor or misleading health/apply claim remains.

### Work package order and dependencies

1. A (nested safety/defaults) and B (settings/help/terminology) establish safe visibility and accurate language.
2. C (consumption/state model) must be based on the verified setting-to-consumer matrix; it informs D (editor feedback) and H (dashboard/setup/import/profile outcomes).
3. D (editor lifecycle) should proceed by canonical owner, using the existing shared pending-editor and API mutation contracts; do not attempt a risky mass rewrite.
4. E (visual hierarchy) and F (responsive implementation) should reuse the same shared components/tokens and can proceed workspace by workspace after the affected interaction semantics are clear.
5. G (keyboard/accessibility implementation) is cross-cutting and must be applied as each component is changed, then completed as a systematic source audit.
6. H closes the user-facing outcomes only after the underlying A–G work is in place.
7. Keep the separately listed functional/browser/accessibility/operator validation items open until the user explicitly resumes validation.

### Progress ledger for this breakdown

- [ ] A — nested-control safety/default review and curation inventory complete.
- [ ] B — settings help, terminology and qualified recommendations complete.
- [ ] C — setting-to-consumer matrix and saved/applied/running comparisons complete.
- [ ] D — canonical-editor save/concurrency/dirty-state audit complete.
- [ ] E — shared visual hierarchy and control clarity complete.
- [ ] F — responsive layout source implementation complete across all workspaces.
- [ ] G — keyboard/ARIA/status/contrast/touch-target source implementation complete.
- [ ] H — setup/dashboard/recovery/import/profile user outcomes complete.
- [ ] Each work package has dated source-level evidence and updated owner documentation.
- [ ] Functional, browser, device, screen-reader and operator acceptance remains deferred; do not mark this ledger complete from static inspection alone.

---

## 1. Navigation and information architecture


## 2. Basic and Advanced configuration modes

- [ ] Continue reviewing other nested controls for specialist-only overrides, privacy/safety implications and safe first-use defaults; do not hide essential routine setup or emergency controls.

## 3. Setting descriptions and contextual help


- [ ] Standardise help text for every user-facing setting:
- [ ] Extend contextual tooltips to every canonical editor and technical term outside the Advanced inventory.
- [ ] Add recommended defaults and explain what they optimise for; never imply recommendations are universal.

## 4. Save, apply and runtime state clarity






- [ ] Extend applied-versus-saved value comparison beyond hardware to every setting whose saved value is not yet consumed by the running service.
- [ ] Make apply/restart behaviour predictable and automatic where safe; ask for confirmation only when an operation is disruptive or risks interrupting a live stream.
- [ ] Provide consistent save success/failure feedback on every settings page.
- [ ] Audit submitted-snapshot and concurrent-save protection across every canonical editor.

- [ ] Extend explicit saved-versus-applied failure wording to every canonical settings editor and import/profile workflow.

## 5. Overview dashboard redesign


## 6. Search and settings discovery


## 7. Actionable errors and diagnostics






## 8. First-time setup and preflight

  1. Connect services — configure and check Streamer.bot and OBS.
  2. Choose a model — browse available models, show resource estimates where supported, download/select a model.
  3. Configure hardware — detect GPUs, select inference hardware and apply recommended settings.
  4. Configure the companion — character card, personality and response behaviour.
  5. Review permissions — chat output, memory, reactions and action execution permissions.
  6. Preflight — check configuration and clearly list blockers, warnings and optional recommendations before going live.

## 9. Visual consistency and interaction design

- [ ] Establish and apply a consistent visual system across every workspace:
- [ ] Remove redundant headings, repeated descriptions, decorative clutter and unexplained icons.
- [ ] Ensure controls have clear labels, descriptions, disabled states and feedback.
- [ ] Keep dense technical information visually structured without overwhelming the default view.
- [ ] Use confirmation and undo/recovery patterns for destructive or disruptive actions where feasible.

## 10. Responsive design and accessibility


- [ ] Audit all workspaces at desktop, tablet and phone widths.
- [ ] Ensure navigation, tables, forms, charts, dialogs and search remain usable on small screens.
- [ ] Support keyboard-only navigation with visible focus and logical tab order.
- [ ] Verify accessible names, labels, descriptions, roles and status announcements.
- [ ] Do not rely on colour alone to communicate status or severity.
- [ ] Ensure adequate contrast and practical touch-target sizes.

## 11. Quality-of-life and configuration management


- [ ] Complete the unsaved-change/save-feedback audit for every editor, including any controls not yet represented by the shared pending-editor tracker.
- [ ] Add recommended defaults and contextual explanations to complex configuration areas.
- [ ] Keep terminology consistent across navigation, settings search, help text and documentation.


## 12. Implementation sequence

1. [ ] Complete navigation/information-architecture audit and define canonical ownership for every setting.
2. [ ] Implement Basic/Advanced mode and settings discovery/search improvements.
3. [ ] Standardise setting help, save/apply states, unsaved-change warnings and reset behaviour.
4. [ ] Redesign the overview dashboard around operational health and actionable attention items.
5. [ ] Improve diagnostics and actionable error presentation.
6. [ ] Implement the optional first-run wizard and preflight flow.
7. [ ] Apply visual consistency, responsive and accessibility improvements across all workspaces.
8. [ ] Implement configuration export/import and remaining quality-of-life features.
9. [ ] Once testing is explicitly resumed, perform focused functional, browser, accessibility and operator acceptance for each completed area; record results and regressions here.

## 13. Acceptance criteria

- [ ] A new user can identify where to configure the companion, stream connections, models/hardware, permissions and system settings without consulting external documentation.
- [ ] Every setting has one canonical editing location; no duplicate navigation destinations or competing editors remain.
- [ ] Every complex setting explains purpose, impact and when changes take effect.
- [ ] Users can distinguish saved, pending, applied and running configuration at a glance.
- [ ] Restart requirements identify the affected service and the UI accurately reflects apply outcomes.
- [ ] The dashboard communicates runtime, model, integrations and hardware health with current/freshness-aware data.
- [ ] Errors provide actionable recovery guidance while preserving technical details for troubleshooting.
- [ ] Setup can be skipped/resumed and preflight identifies blockers before going live.
- [ ] Core workflows remain usable on mobile and with keyboard/screen-reader interaction.
- [ ] Export/import protects secrets and makes conflicts explicit.
- [ ] Functional, browser, accessibility and operator acceptance are recorded only after testing is explicitly resumed.

## 14. Deferred validation

- [ ] No tests, builds, browser checks, deployments or GitHub Actions are part of the current development-only phase.
- [ ] Keep implementation and static source review moving while validation is postponed.
- [ ] Do not mark any item complete based solely on planning or source edits; completion requires implementation evidence, and acceptance criteria require the deferred validation phase.


> December 17, 2026 documentation follow-through: `CHANGELOG.md` now records the dashboard module boundaries and stylesheet cleanup and points to the canonical System → Hardware & inference settings workspace. This remains a development changelog, not release approval.





### December 17, 2026 — V1.2 retained viewer-history request consistency

- [ ] Verify overlapping requests, failures and empty states in functional/browser validation when validation is explicitly resumed. Static source review only; no tests/builds/browser checks.


### December 17, 2026 — V1.2 viewer deletion clarity

- [ ] Verify backend deletion scope, retention interactions, failed requests and multi-viewer isolation during functional validation. Do not mark privacy acceptance complete before that evidence exists.










> Dashboard streaming asset refresh: bumped the frontend cache key to `20261217-71` for the updated live-stream telemetry status copy.








### December 17, 2026 — V1.2 configuration profile editor save/apply clarity

- Added a saved baseline and explicit unsaved-draft state for the profile name and import/export JSON editor, including new-profile drafts.
- Refreshing the profile list, switching/reloading a saved profile, deleting, duplicating, updating or exporting now protects local edits with a discard confirmation where the action replaces the editor. Failed profile reads preserve the previous editor contents; stale overlapping profile loads cannot replace the current selection.
- Clarified that Save current as new and Update selected capture the current live configuration; editing the JSON text alone does not mutate a stored profile. Import JSON is the explicit path for creating a saved profile from edited JSON.
- Distinguished saved-profile creation/update from applying a saved profile to current settings. Apply validates its preview and server acknowledgement, refreshes the read-only configuration overview independently, and does not claim that services were restarted. Local name/JSON drafts remain separate from apply.
- Static source review only. No tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run; V1.2 acceptance remains open.


### December 17, 2026 — V1.2 global settings search visibility correction

- Corrected the global settings search index so it searches controls across every workspace panel, not only the currently selected panel. Workspace panels are hidden by design until navigation selects them; that root visibility state must not exclude their controls from search.
- Retained filtering for controls genuinely hidden inside a panel, disabled controls and hidden/aria-hidden nested sections. Search results still route to the canonical owning panel, reveal Advanced mode when required, and focus the selected control.
- Static source review confirmed 33 navigation links and 33 corresponding workspace panels, with no duplicate targets, dangling links or unlinked panels. No tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run; functional and accessibility validation remain deferred.


### December 17, 2026 — V1.2 remove cross-workspace defaults reset

- Removed the legacy Streamer.bot “Restore defaults” action. Its bulk payload reset Companion response defaults, inference timeout, conversation/queue limits and a Stream-owned topic limit together, crossing canonical editor boundaries and bypassing their dirty-state baselines.
- Defaults are no longer presented as one combined operation; each setting must be reset through its canonical owner. The remaining ownership migration for model selection, inference timeout, conversation context and pending-reply queue controls stays open.
- Updated the frontend asset cache version. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run. Deferred validation remains open.


### December 17, 2026 — V1.2 Companion conversation and queue save ownership

- Added `context_messages` and `max_pending_replies` to the canonical Companion → Personality & response defaults editor. Both now participate in dirty-state tracking, no-op save disabling and the submitted-snapshot baseline, with integer/range validation (0–200 messages; 1–1000 pending replies).
- Clarified the owner in the page introduction and settings inventory. Model selection and inference timeout remain open in the broader legacy ownership audit.
- Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run. Deferred validation remains open.


### December 17, 2026 — V1.2 model identifier and inference timeout ownership

- Moved the optional llama-server model identifier into Models & hardware → Downloaded models, alongside the selected GGUF workflow, while keeping the identifier distinct from the GGUF file selection. It now has its own save action and dirty-state feedback.
- Moved the global inference request timeout into Models & hardware → Hardware & inference settings. It has a dedicated save action, validates whole seconds from 5–120, and clearly states that it applies to subsequent requests without restarting llama.cpp.
- Removed these controls from the Companion personality/response-defaults panel. Prompt Laboratory retains the ability to submit explicit per-preview overrides. Updated the settings inventory and frontend cache version.
- Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run. Deferred validation remains open.


### December 17, 2026 — V1.2 isolate prompt drafts from global model controls

- Removed the global model identifier and request timeout from Prompt Laboratory draft fields and preview override payloads. Loading a saved prompt draft can no longer modify the separate Model Manager or Hardware & inference editors, and prompt previews use the saved global model/service settings.
- Refreshed the frontend asset cache and updated the settings inventory. Static source review only; functional validation remains deferred.


### December 17, 2026 — V1.2 protect the advanced settings bulk-save lifecycle

- Paused editing, search, refresh and repeat-save controls while the Advanced settings bulk request is in flight, preventing the submitted values from being silently overwritten by edits or inventory reloads.
- Validate the bulk-save response shape before reporting persistence. If the save is failed or unverifiable, preserve the current editor draft and pending reset selections and direct the operator to refresh before retrying. After confirmed persistence, inventory refresh establishes the new baseline; ancillary permission/profile/hardware/overview refreshes are non-blocking and cannot misreport a successful save as failed.
- Corrected the settings inventory's escaped-newline formatting while documenting the fallback-editor boundary. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run. Deferred validation remains open.


### December 17, 2026 — V1.2 actionable diagnostics guidance

- Added a recovery-guidance area ahead of the technical diagnostics report. Non-healthy component states, sanitized recent errors, bottlenecks and warnings now produce concise issue cards with relevant owner-workspace links where the component can be identified.
- Kept suggestions read-only: the dashboard does not automatically change settings, restart services, send chat or execute Streamer.bot actions. Unknown component names route to Diagnostics rather than guessing an owner. The technical report remains available in a collapsed troubleshooting section and can still be copied.
- Added responsive guidance-card styling and refreshed the app.js cache key to 20261217-88. Static source review confirmed all generated navigation targets exist and there are no duplicate HTML IDs. No tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run; functional and accessibility validation remains deferred.













































































































































## Automated testing infrastructure — whole application

**Scope:** build a local, side-effect-contained automated suite for the complete application, not only the remaining V1.2 UI work. This workstream complements the existing Python unittest suite and does not authorize GitHub Actions.

### Implemented source foundations (not yet executed)


### Remaining implementation and acceptance work


- [ ] Execute the unified runner in a developer checkout; record exact Python/dependency versions, discovered/run/pass/fail/skip counts and first failures. Do not mark the runner verified before this is done.
- [ ] Audit existing Python test modules against the application subsystem inventory: API/authentication, settings/defaults/migrations, persistence/backup/restore, viewer privacy and memory, character/personality, chat routing, inference/model management, hardware, Streamer.bot, OBS, diagnostics, deployment and recovery. Identify behavioural gaps rather than counting files as coverage.
- [ ] Expand event replay from transport-level packet delivery into runtime workflow verification. For each supported event family, assert receipt, normalization, subscription/permission decision, deduplication/cooldown, context/state effects, inference decision, expected response and fake outbound acknowledgement.
- [ ] Add sanitized, versioned event fixtures for chat, follow, subscription, cheer, raid direction, stream online/offline, OBS scene changes and representative non-Twitch sources. Include malformed, test/internal, disabled, duplicate, stale-session and burst sequences. Never store secrets or private viewer content.
- [ ] Add deterministic service fakes for llama.cpp OpenAI-compatible responses, OBS connection/status, filesystem/permission/atomic-write failures, hardware telemetry and Streamer.bot request/event traffic. Ensure tests assert prohibited side effects as well as expected effects.
- [ ] Add API integration tests against an isolated application instance with disposable data; cover request validation, auth/permissions, persistence/read-back, concurrency, error recovery and safe shutdown.
- [ ] Add Playwright browser automation for every workspace and canonical editor lifecycle: load, edit, save, refresh, reset, dirty-state navigation, conflicts, failed/uncertain requests, dialogs, keyboard operation and responsive layouts.
- [ ] Add axe-core accessibility scans and deterministic checks for accessible names/relationships, focus visibility, contrast, touch targets, overflow and keyboard interaction. Keep human screen-reader/usability acceptance separate.
- [ ] Add a separately invoked live Streamer.bot test profile for authentication, capability discovery, subscription acknowledgement, real event reception and reconnect/re-subscribe. It must use a dedicated test instance and harmless allowlisted actions.
- [ ] Keep Twitch public posting, real Streamer.bot actions, OBS scene mutation, downloaded-model inference, GPU assignment, deployment and production-volume access out of default automation. Any live acceptance must require explicit operator invocation and dedicated test resources.
- [ ] Produce machine-readable and human-readable test reports tied to the exact commit, including skipped/unavailable layers. A skipped check is never a pass.
- [ ] Maintain a single local command for the full offline suite. No GitHub Actions, hosted CI workflows or automated production deployment.

### Acceptance definition

The automated suite is complete only when every application subsystem has a documented test inventory, repeatable offline regression coverage for its deterministic behaviour, event-driven workflows verify expected and forbidden outcomes, browser/API integration covers the user-facing path, and the remaining real-world checks are explicitly listed as manual/live acceptance. A percentage target is not a substitute for subsystem evidence.

**Current status:** source foundations and documentation added; no tests, builds, browser checks, live integrations or deployments were executed in this development pass.






### December 20, 2026 — headless runtime startup import failure

- Operator container logs exposed a chatbot auto-start failure while importing `headless_event_policy.py`: `_raid_identity(data: Any, ...)` referenced `Any` without importing it. Added the missing `from typing import Any` import; this is a narrow startup-blocker correction and does not change event handling behaviour.
- The backend dashboard remained healthy, while automatic chatbot startup failed. Operator must rebuild/recreate the backend and confirm the runtime starts and connects to Streamer.bot. No tests, builds, container actions or live runtime validation were performed by this source update. Keep automated and operator acceptance open.


> December 20, 2026 operator runtime confirmation: after rebuilding/recreating the backend with the missing `typing.Any` import fix, the operator supplied logs showing automatic chatbot startup requested, successful connection to Streamer.bot 1.0.7, acknowledged event subscriptions and capability discovery completed (6/6 endpoints available). Compose reports the backend healthy; llama.cpp is healthy. Initial OBS stream-state reconciliation did not succeed, and the runtime reports lifecycle events remain authoritative. This confirms backend startup and Streamer.bot connection only; OBS reconciliation, actual event-reaction behaviour, inference/reply delivery and broader automated/browser acceptance remain unverified.


### December 20, 2026 — dashboard JavaScript parse error

- Operator browser console identified `Uncaught SyntaxError: missing } after property list` at `web/assets/js/app.js:833:113`. The analytics-history deletion request passed an options object to `api()` but failed to close that outer object after the nested `JSON.stringify()` payload. Added the missing closing brace; no request behaviour or API contract was changed.
- Fix committed to `develop` in `51255a84e539a8997db39990bc704e54cea0891c`. Browser reload/console verification and frontend regression checks remain outstanding; do not treat the dashboard as accepted until the operator confirms the parse error is gone.


### December 20, 2026 — dashboard configuration-import preview parse error

- Operator reported the dashboard unable to execute `app.js:3024`. The configuration-import preview validator had a boolean validation expression followed directly by `throw` without its required `if (` prefix and closing condition parenthesis. Restored the conditional guard without changing the validation rules or import behaviour.
- Full `web/assets/js/app.js` source passed JavaScript parsing with the JavaScript engine after the correction. Refreshed the frontend asset cache key to `20261220-362`. This is source-level syntax validation only; browser execution, import workflow behaviour and broader acceptance remain unverified. No tests, builds, deployments or GitHub Actions were run.


### December 20, 2026 — workspace navigation blocked by background refreshes

- Operator reported that opening Companion immediately displayed the navigation guard despite making no edits. The shared pending-operation inventory treated numerous read-only background refreshes, telemetry/status polls and non-mutating previews as blockers to switching workspaces. This made normal navigation depend on unrelated background requests finishing.
- Narrowed the navigation blocker to actual in-flight saves/mutations, import/restore workflows and system-changing operations. Read-only refreshes and previews can now finish in the background while the operator changes workspace; unsaved editor-draft detection remains in place. Refreshed the frontend asset cache to `20261220-363`.
- The complete `web/assets/js/app.js` file passed JavaScript parsing after the source change. This does not substitute for browser verification of navigation or mutation guards. No tests, builds, deployments or GitHub Actions were run.


### December 20, 2026 — partial-download listing HTTP 500

- Operator supplied the backend traceback for `GET /api/v1/models/partials`: the route called `shutil.disk_usage(MODEL_DIR)`, but `webapp.py` had not imported `shutil`. The models volume itself was accessible and had approximately 240 GB free, so this was a missing module import rather than a storage failure.
- Added the missing standard-library import and a WSGI-backed regression test that exercises the partial-download endpoint and verifies its disk-capacity response. The fix is limited to the requested repository and the `develop` branch.
- Regression test and source validation are recorded separately from operator deployment/runtime verification. No GitHub Actions, builds, deployments or live-container operations are used by this change.


### December 20, 2026 — uncompressed test report drop folder

- Added the tracked `test-results/` directory with a `.gitkeep` placeholder so the folder exists in Git before any report files are added. It is intended for uncompressed test report artifacts such as `summary.txt`, `failures.txt`, `failure-parts-index.txt`, and the numbered failure parts; no ZIP is required.
- No test execution or GitHub Actions were used for this documentation/folder change.


> December 20, 2026 test-report format reverted to one complete failure file: changed `run-tests.sh` to stop generating numbered 8,000-character chunks and the chunk index. Every extracted unittest failure/error traceback remains together in the single `failures.txt`; the summary and development testing guide now instruct the operator to attach/share that file (or the ZIP). This preserves the complete report while restoring the simpler one-file workflow requested. Static source/documentation edits only; shell syntax and a full test run have not been performed. No GitHub Actions used.


> December 20, 2026 follow-up to the uploaded 759-test report: confirmed the llama.cpp regression module still targeted removed `streamerbot_ai` desktop APIs, and the production model-evaluation tool also imported llama helpers from that retired entrypoint. Migrated the evaluation tool to `llama_runtime`, rebuilt its tests against the current adapter/model-selection/evaluation-command contracts, and replaced legacy desktop GPU telemetry parser tests with the current `hardware_detection.read_host_gpu_telemetry` file/schema contract. This addresses the report's stale llama/GPU API errors and the desktop-retirement false positive at source level. No tests run; report baseline commit/worktree metadata was not uploaded, so the 759-test result is diagnostic evidence rather than a clean-commit baseline. No GitHub Actions used.


> December 20, 2026 headless runtime report follow-up: corrected stale regression assertions that still referenced the retired film-reference state and a removed runtime class name; made the deterministic PP-joke assertions consistent with the non-graphic PP-only output; aligned offline-preview assertions with the intended emergency-stop versus master chat-output gates; made the live-mid-stream reaction test establish an actually confirmed live stream; patched model-ID discovery in inference-mocked prompt tests so host tests never contact the Compose-only `llama` hostname; made permission-revocation snapshots deterministic across all provider reads; and asserted the actual pre-delivery emergency-stop cancellation log. Test-only changes based on the uploaded report. Not executed here; no GitHub Actions used.


> December 20, 2026 headless test follow-up correction: ensured the live-stream state is established before dispatching the mid-stream event, and separated the two output gates in assertions: emergency stop permits local offline preview while master chat-output disablement blocks offline capture as well as live delivery. Static test-source review only; not executed. No GitHub Actions used.


> December 20, 2026 emergency-stop preview contract clarification: the emergency stop blocks external actions and live delivery but intentionally leaves local offline preview available; the regression assertion now checks that behaviour. The separate master chat-output permission test continues to verify that disabled chat output blocks both live and offline-captured messages. Static review only; not executed. No GitHub Actions used.


> December 20, 2026 llama.cpp test migration review: corrected the migrated Compose assertion's raw-regex escaping so it matches indentation whitespace before `--jinja` rather than a literal backslash sequence. Static review only; not executed. No GitHub Actions used.


> December 20, 2026 housekeeping: removed the uploaded `test-results/failures.txt` report at the operator's request. The `test-results/` directory remains tracked by `.gitkeep` for future uncompressed report uploads. No runtime code or tests changed; no GitHub Actions used.


> December 20, 2026 follow-up to the next uploaded failure report: the suite collected 645 tests and reported 43 failures plus 29 errors (72 diagnostics). The report exposed two malformed continuation lines in `tests/test_headless_runtime.py` from the recent model-ID mock changes; both are corrected to single Python line-continuation backslashes. Remaining diagnostic clusters are legacy tests importing removed `streamerbot_ai.Chatbot`, llama evaluation tests patching the retired module, seven cgroup usage-analytics cases, broad dashboard UI contract drift, webapp/API contract and fixture failures, and one prompt-lab concurrency assertion. The report did not include a tested commit/worktree summary, so its baseline cannot be tied conclusively to a specific commit. Fix committed; no test execution performed here. No GitHub Actions used.


> December 20, 2026 housekeeping: removed the latest uploaded `test-results/failures.txt` report at the operator's request. The tracked `test-results/` placeholder remains available for the next report. No runtime code or tests changed; no GitHub Actions used.


> December 20, 2026 follow-up to the newly uploaded Python 3.12 regression report: 752 tests ran in 72.403 seconds with 45 failures and 28 errors (73 extracted diagnostics). The report's remaining stale-interface cluster includes six test modules importing the removed `streamerbot_ai.Chatbot/Settings` API and two llama evaluation tests patching `streamerbot_ai.requests`; these need migration to current headless/protocol/runtime modules, not restoration of the retired desktop entrypoint. Several dashboard UI and webapp tests inspect obsolete source strings/DOM IDs or outdated locking/settings contracts and must be rewritten against current supported behaviour. Other focused failures needing investigation include duplicate-event worker suppression timing, replies to the bot without an explicit mention, prompt-draft concurrent history persistence, cgroup memory counter parsing/partial-field preservation, profile/configuration API requests returning HTTP 400, viewer-memory updates missing the current editor-baseline arguments, event-stream SSE framing, and authentication/authorization expectations for backup inventory and emergency stop. Command-reply tests omit the current display and trusted command-context arguments; the malformed PP-command fixture also no longer matches the accepted command format. Treat the 752-test report as a diagnostic snapshot only: it does not establish a clean commit/worktree baseline, and no tests were rerun during this triage. No GitHub Actions used.

> December 20, 2026 housekeeping: removed the newly uploaded `test-results/failures.txt` report at the operator's request. The tracked `test-results/` directory and `.gitkeep` placeholder remain available for the next uncompressed report. No runtime code or tests changed; no GitHub Actions used.


> December 20, 2026 housekeeping: removed the re-uploaded `test-results/failures.txt` from `develop` at the operator's request. The `test-results/` directory placeholder remains. No runtime code or tests changed; no GitHub Actions used.


| Viewer conversation history and extractive digests | Reviewed December 20, 2026 | Audited bounded JSON reads, identity/schema validation, retention expiry, summary filtering, owner-only atomic writes and per-viewer deletion. Found two filesystem race hazards: history/summary readers checked file type with `lstat()` then opened without `O_NONBLOCK`, so a regular-file-to-FIFO replacement could block the request; and writers performed a pathname-based `chmod()` after atomic publication even though the temporary file descriptor had already been set to `0600`, creating an unnecessary post-publication path race. Both readers now open with `O_NOFOLLOW`, `O_NONBLOCK` and `O_CLOEXEC` and still validate the opened descriptor as a regular bounded file. Removed the redundant post-publication `Path.chmod()` calls; owner-only mode is established with `fchmod()` on the temporary descriptor before publication. Added regression coverage that swaps a checked regular file for a FIFO between `lstat()` and `open()` for both readers and verifies nonblocking rejection. | Filesystem fault-injection for parent-directory replacement, concurrent retention/deletion and browser acceptance remain deferred. |


| Channel-wide conversation continuity digest | Reviewed December 20, 2026 | Audited bounded digest reads, schema/version validation, sensitive-content filtering, retention expiry, owner-only atomic writes and owner clear. Found a regular-file-to-FIFO replacement race between `lstat()` and `open()`: the reader used `O_NOFOLLOW` but omitted `O_NONBLOCK`, so a substituted FIFO could block the request before descriptor validation. The digest reader now opens with `O_NOFOLLOW`, `O_NONBLOCK` and `O_CLOEXEC`, then retains its descriptor-level regular-file and size checks. Added regression coverage that swaps the checked digest for a FIFO and verifies nonblocking rejection. | Filesystem fault injection for parent-directory replacement, concurrent retention/clear, and browser acceptance remain deferred. |

| Application schema marker and curiosity-store reads | Reviewed December 20, 2026 | Audited persisted schema-marker and owner-curated curiosity-store readers. Both opened a path with `O_NOFOLLOW` but omitted `O_NONBLOCK`, leaving a regular-file-to-FIFO replacement window that could block before descriptor type validation. Both now open with `O_NOFOLLOW`, `O_NONBLOCK` and `O_CLOEXEC`, then validate the opened descriptor as a regular file. The schema marker additionally uses a 16 KiB bounded read rather than unbounded `json.load`, checking both descriptor size and bytes read before JSON parsing. Added FIFO replacement regression coverage for both readers. | Parent-directory race hardening, fault injection and operator/runtime acceptance remain deferred; tests were not run. |

| Backup archive and source readers | Reviewed December 20, 2026 | Audited archive inspection, inventory, restore and backup source-file opens. Found that archive/source descriptors used `O_NOFOLLOW` without `O_NONBLOCK`, leaving a regular-file-to-FIFO replacement window that could block before descriptor validation. Added `O_NONBLOCK` and `O_CLOEXEC` to those read opens while retaining descriptor-level regular-file checks. Added regression coverage that swaps an archive after the caller's path check and confirms the descriptor is rejected without blocking. | Parent-directory pinning across the complete backup/restore transaction, source snapshot consistency under concurrent mutation, and broader filesystem fault-injection remain deferred; tests were not run. |

| GGUF model-header inspection | Reviewed December 20, 2026 | Audited the bounded GGUF header parser. Found a regular-file-to-FIFO/symlink replacement window between pathname checks/stat and the subsequent buffered open; a FIFO substitution could block the request before parsing. The inspector now opens once with no-follow, nonblocking and close-on-exec flags, validates the opened descriptor with fstat, and parses through that pinned descriptor. Also removed a duplicated block-count metadata predicate. Added a FIFO replacement regression test that verifies nonblocking/no-follow flags and rejection. | Parent-directory pinning and broader model-directory mutation races remain deferred; tests were not run. |

| Stale GGUF partial-download inventory | Reviewed December 20, 2026 | Audited the stale resumable-download inventory reader. It checked a candidate's type/metadata and then used a buffered pathname open for the GGUF signature; a regular-file-to-FIFO replacement in that interval could block the inventory request. The reader now opens with `O_NOFOLLOW`, `O_NONBLOCK` and `O_CLOEXEC`, validates the opened descriptor as a regular file, and reads the signature from that pinned descriptor. Added a FIFO replacement regression test. | Parent-directory pinning and race-safe deletion transactions in partial/model cleanup remain separate audit work; tests were not run. |


| GGUF partial/model removal transactions | Reviewed December 20, 2026 | Audited explicit cleanup of stale partial downloads and inactive GGUF files. Found check-then-resolve/open/unlink pathname races, including symlink/FIFO replacement and parent-directory substitution. Both deletion paths now traverse parent directories through pinned directory descriptors with no-follow semantics, open leaf files nonblocking/no-follow, validate regular-file identity and GGUF signature from the opened descriptor, re-check the directory entry's device/inode, and unlink relative to the pinned parent. Added regressions for FIFO replacement and symlinked parent traversal. The final leaf-entry identity check narrows but cannot make unlink conditional on inode identity against a fully concurrent hostile writer; that limitation remains documented for platform-specific transactional deletion work. Tests were not run.


| GGUF checksum and retained-partial readers | Reviewed December 20, 2026 | Audited incremental SHA-256 verification and read-only access to retained partials during resume/finalization. Found pathname-based buffered opens that could follow a substituted symlink or block on a FIFO before file-type validation. Added a shared descriptor-based reader using no-follow, nonblocking and close-on-exec flags with an opened-descriptor regular-file check; checksum calculation and retained-partial signature/prefix verification now use it. Added FIFO replacement regression coverage for the checksum reader. Path-based partial creation/appending and cleanup still require a separate pinned-directory download transaction audit. Tests were not run.


December 20, 2026 host inference-apply output-storage audit: the bridge previously bounded only the response tail, while its temporary capture file could grow without limit if the apply script or a descendant emitted excessive output, potentially exhausting the host temporary volume. Applied a 1 MiB `RLIMIT_FSIZE` to the child process before it runs; the bridge continues returning only the final 12 KiB. Added regression coverage for installing the child file-size limit. Static source review only; tests not run. This is an accidental-output/resource bound, not a sandbox against a privileged child that can raise its own resource limit.


December 20, 2026 host inference-apply concurrency audit: the systemd socket uses per-connection services, so simultaneous authorized requests could run the apply script concurrently. Those transactions share and rewrite one Compose override, recreate the same llama.cpp container, and update the same applied-settings marker; overlapping applies could therefore start a mixed configuration or let an older request overwrite a newer result. The bridge now takes a root-owned, no-follow regular-file lock before starting the helper, waits at most 30 seconds for an existing apply, and rejects contention rather than running a second transaction. Added regressions for lock-file creation and bounded contention failure. Static source review only; tests not run.


> December 20, 2026 housekeeping: cleared the uploaded test artifacts from `test-results/` at the operator's request. Kept `test-results/.gitkeep` so the directory remains available for the next uncompressed report. No runtime code or tests changed; no GitHub Actions used.


### December 20, 2026 — repair of the uploaded 522-test report

- Reviewed the uncompressed report uploaded under `test-results/`: Python 3.12.16, 522 tests, 8 failures and 25 errors; shell syntax checks passed. The run tested commit `a26ac98f7642f8a1bf014a0ccc67d8dbbfee0877` with local worktree changes, so it is a diagnostic snapshot rather than a clean current-head baseline.
- Fixed a blocking Python syntax defect in `character_continuity.py`: a descriptor-based `os.open()` call had been committed with literal escaped newline sequences. This prevented imports across the web app, backup scheduler, runtime and continuity modules.
- Repaired `tests/test_model_manager.py`: a regression test for parent-directory pinning had been placed after the module runner and outside the test class, producing an IndentationError. Restored it as a class method and retained one module runner at the end.
- Normalized race-time symlink/open failures to the documented `ValueError` contract in channel conversation memory, viewer history and summaries, OBS secret reads, and pinned GGUF removal. Viewer summary opens now also use nonblocking and close-on-exec flags.
- Normalized malformed gzip/tar backup inspection errors to `ValueError`, rather than leaking `tarfile.ReadError`.
- Corrected the chat-rhythm last-minute boundary to exclude events exactly 60 seconds old, matching the existing regression expectation.
- Corrected event-count key sanitization so literal escaped control notation (for example `\\n`) is removed as a unit rather than leaving its trailing letter in the key.
- Updated stale dashboard contract checks to follow the current modular event-subscription renderer, current event-guidance save snapshot, and current GPU inventory array shape.
- Commits for this repair set are on `develop`; no GitHub Actions were used. Tests were not executed by the assistant, so the complete suite must be rerun on a clean, pulled worktree before treating this report as resolved. Any remaining failures should be triaged from that fresh report.


### December 20, 2026 — follow-up fixes from the same pre-fix report

- Follow-up review showed the earlier GGUF symlink fix had changed a different helper: the actual `_remove_pinned_gguf()` removal path still allowed `O_NOFOLLOW` to raise raw `OSError`. It now converts that race-safe rejection into the documented `ValueError`.
- FIFO revalidation in channel digest, viewer history and viewer summary readers already used nonblocking opens, but their post-open `fstat()` errors did not say “regular”; aligned those messages with the tests' public validation contract. OBS credential FIFO validation now uses the same explicit regular/non-symlink wording.
- Restored the event-guidance catalog contract test to the `WebUIContractTests` class. It had been placed after the module's `unittest.main()` block, so discovery did not execute it.
- These are additional source/test fixes based on the 19:00 report, which still tested the older commit `a26ac98f7642f8a1bf014a0ccc67d8dbbfee0877`. The report therefore cannot verify any fixes committed after that revision. No tests were run by the assistant; a fresh clean-worktree run remains necessary. No GitHub Actions were used.


> December 20, 2026 housekeeping: cleared the uploaded test report files from `test-results/` at the operator's request. Kept `test-results/.gitkeep` so the folder remains available for the next report. No runtime code or tests changed; no GitHub Actions used.


December 20, 2026 automated report review and credential redaction: reviewed report run 20261220T191408Z (Python 3.12.16; tested commit d52520d9c4c04326dc57dfcbc12a78a720a25a54; local worktree changes present). Shell syntax checks passed; 837 Python tests ran with 4 failures and 15 errors. The uploaded python-tests.txt included the generated first-run dashboard bearer token. Redacted the token from the current report and updated run-tests.sh to redact that exact first-run token log line before failure extraction, ZIP creation, or report publication. The exposed token must be rotated because the original value remains in Git history; do not reuse it. Follow-up fixes: validate expected GGUF size and timeout before filesystem/network work; close the acquired download response when pre-stream disk/hash preparation fails; import the _api_get helper in its retry-response test; make the retention descriptor test assert close-on-exec flags without assuming one open call; correct the chat-rhythm expectation to exclude future timestamps; align event-guidance contract wording with the current production module; migrate profile apply tests to the required preview fingerprints and give the test an explicit settings baseline; include required Twitch baseline subscriptions in the event settings fixture. Static source edits only; no tests run by the assistant. The four HTTP 400 integration-test diagnostics in the uploaded baseline require a fresh rerun to determine whether the updated fixtures resolve them; this report predates these commits and cannot verify the changes. No GitHub Actions used.


December 20, 2026 test-report redaction pattern correction: corrected the runner's regular expression so it matches whitespace and token characters rather than literal backslash sequences. The sanitized report remains redacted. Static inspection only; no tests run.


December 20, 2026 housekeeping: cleared the uploaded report files from test-results/ at the operator's request. Removed environment.txt, failures.txt, python-tests.txt, shell-checks.txt and summary.txt. Kept .gitkeep so the directory remains available for future reports. No test or application source changes; no GitHub Actions used.


December 20, 2026 automated report review (run 20261220T192223Z): reviewed the uploaded report on Python 3.12.16, branch develop, tested commit d3647e3f7c1899a4a79f06f359c9ed3beaaca945. Shell syntax checks passed; 837 tests ran with 2 failures and 3 errors. The three HTTP 400 integration errors were in profile/configuration preview fixtures that were unintentionally invoking environment-dependent host GPU/model discovery; isolated these transaction tests with a deterministic hardware-validator stub, while retaining the separate model-aware hardware validation contract test. Corrected the event-guidance test's expected fallback punctuation to match the production colon. Corrected the GGUF response-close test so the first disk-space check (the pre-network expected-size preflight) succeeds and the second, post-response preparation check raises; this makes the test exercise the intended cleanup branch. Static edits only; the assistant did not run tests. A fresh clean-worktree test run is required to verify these changes. No GitHub Actions used.


December 20, 2026 housekeeping: cleared the uploaded report files from test-results/ after review, retaining .gitkeep so Git continues tracking the folder. The folder contents were verified after deletion. No application code or test behavior changed; no tests run. No GitHub Actions used.


December 20, 2026 automated report review (run 20261220T193534Z): reviewed the uploaded report from test-results/. Environment: Python 3.12.16, branch develop, tested commit a8eed2a822c2c2b91310a9f3172a7b62a3aa665b, and the worktree had local changes. Shell syntax checks passed. The Python log shows three ERROR markers in the profile/configuration integration tests, but it ends abruptly during the final web-model service test and contains no unittest completion summary or tracebacks; failures.txt is zero bytes. This is an interrupted/incomplete report and cannot establish the final test count or diagnose those errors. Do not treat it as verification of the profile/configuration fixes; rerun after pulling current develop in a clean worktree and upload the complete report. Security: python-tests.txt contains the first-run dashboard bearer token despite the tracked runner's redaction step. Treat it as compromised, rotate it, and do not reproduce it. The report's local changes mean the exact runner used may differ from the committed version. No application fix was inferred from incomplete tracebacks; no tests were run by the assistant. No GitHub Actions used.


December 20, 2026 housekeeping: cleared the latest uploaded report from test-results/ at the operator's request. Removed environment.txt, failures.txt, python-tests.txt, shell-checks.txt and summary.txt; retained .gitkeep. The report's python-tests.txt contained a first-run dashboard bearer token, already recorded as compromised in the report review; the operator should rotate it. No application source changes or tests run. No GitHub Actions used.


December 20, 2026 stale profile/configuration test report recheck: reviewed the three supplied HTTP 400 traceback sections (837 tests, 69.923 seconds). They match the earlier incomplete run against commit `a8eed2a822c2c2b91310a9f3172a7b62a3aa665b`, not the current `develop` head. The current test source includes deterministic `validate_hardware_for_selected_model` stubs in all three affected profile/configuration transaction tests, committed in `17af0d83ed0a5c97d339433a2c9ba75a54237e49`; the separate model-aware validation contract test remains. Therefore these tracebacks do not establish a regression in the current branch. No application changes or test execution performed for this stale report; request a fresh run after pulling current `develop`. No GitHub Actions used.


December 20, 2026 profile/configuration preview HTTP 400 follow-up: the operator supplied the same three preview failures again after the prior hardware-validator test isolation. Reinspection showed the previous diagnosis was incomplete: the tests patch the selected-model hardware validator, but the tracebacks still omit the API's JSON error body, so they do not identify which remaining validator or persisted-state read rejects the preview. Added `_open_json_response()` to the affected integration tests; on HTTP errors it now raises an assertion containing a bounded (maximum 1,000-character) response body, preserving the server's actual validation message in `failures.txt`. Removed a redundant duplicate preview request from the secret-filtered profile test while updating its response handling. This is diagnostic test instrumentation, not a claimed application fix. Commits: test diagnostics `f4a736ced7a879eff5258adcfddd9f48f66ac0d7`. Tests were not run by the assistant; rerun the three tests / full suite on current `develop` and provide the new response-body diagnostics before changing runtime validation. No GitHub Actions used.


December 20, 2026 profile/configuration preview HTTP 400 resolution: the new response-body diagnostics identified two distinct fixture/validation issues. Profile import tests were stubbing the hardware validator with an identity function, which persisted the host-only `inference_gpu_uuids` field into a profile even though the profile schema intentionally stores only the six portable hardware settings; profile reads correctly rejected that unsupported field. Updated the three affected test stubs to retain only the portable hardware schema. Configuration export includes the empty `bot_login` value when the owner has not configured a Twitch login; that is a valid unconfigured state, so settings validation now accepts an empty string while continuing to reject non-empty values outside the Twitch login format. Added a regression test for the empty state. Tests were not run by the assistant; run the focused webapp tests and then the full suite on current `develop`. No GitHub Actions used.


December 20, 2026 configuration-import follow-up: the remaining HTTP 400 identified `consent_prompts_enabled` as invalid. The settings inventory exported an unset value as `None` because the inventory's explicit defaults omitted this boolean, even though the feature is off by default and the validator correctly requires a boolean. Added the canonical `False` inventory default and a regression assertion that configuration exports contain a boolean false for this setting. This fixes the exported package at its source rather than weakening strict boolean validation. Tests were not run by the assistant; verify with the focused configuration-import test and then the full suite. No GitHub Actions used.


December 20, 2026 automated regression report PASS (run 20261220T201006Z): the operator's complete `--all` report states that shell syntax checks passed and the complete Python regression suite passed (Python exit code 0; shell-check exit code 0). The run completed in 72 seconds, from 20:10:06Z to 20:11:18Z, immediately after the latest configuration-export default fix was committed to `develop` at 20:09:51Z (`6b342b62adea22cd4f5fa148d0d5ad946680eb62`). The report summary supplied here does not include the tested commit SHA or Python test count, so exact commit-level attribution and count remain unverified; the timing strongly suggests it includes the latest fix, but the full ZIP/environment metadata would be needed to confirm. Current `develop` head was checked and is `6b342b62adea22cd4f5fa148d0d5ad946680eb62`. This is the first reported complete-suite PASS after the profile/configuration preview and `consent_prompts_enabled` export fixes. No test execution was performed by the assistant. No GitHub Actions used.


December 20, 2026 automated-testing follow-up backlog after full-suite PASS (run 20261220T201006Z): the current `run-tests.sh --all` executes the complete Python `unittest` discovery suite and Bash syntax checks for `docker-up.sh`, `docker-deploy.sh`, and `docker-apply-inference.sh`. It does not itself run JavaScript parser checks, Python compileall, rendered Docker Compose validation, image builds/container smoke tests, browser automation, coverage measurement, or live Streamer.bot/llama.cpp/Twitch acceptance. Candidate additional local automation, in priority order: (1) add dependency-light JavaScript syntax checks (`node --check`) for every shipped dashboard JS asset; (2) add `python -m compileall -q` for production and test modules; (3) add an opt-in Compose-render validation using the operator's configured `.env` without printing resolved secrets; (4) add deterministic integration tests for backup export/import/restore round-trips and API auth/CSRF/content-type boundaries; (5) expand fault-injection/property tests for WebSocket message/discovery limits and GGUF download cancellation, resume, path replacement and cleanup; (6) measure Python coverage and target untested critical branches rather than chasing a global percentage. Keep Docker builds, browser tests and live service/device checks in a separate opt-in host acceptance command so the default offline suite remains safe and reproducible. These are proposed testing improvements, not current failures; the supplied report confirms the existing `--all` suite and shell checks passed, but does not include test count or tested commit SHA. No tests run by the assistant. No GitHub Actions used.


December 20, 2026 Stage 1 static-check implementation: extended `run-tests.sh --all` and `--ui` to include Bash syntax checks, JavaScript parser checks for every `web/**/*.js` file when Node.js is installed, and Python `compileall` for root production modules plus `tests/` and `tools/`. JavaScript checks explicitly report SKIP when Node.js is absent; Python bytecode is redirected into the runner's disposable temporary directory so the checkout is not polluted. Any Bash, JavaScript or Python compile failure contributes to the overall failing result and is written to the report. Updated `docs/DEVELOPMENT_TESTING_AND_VERIFICATION.md` with the consolidated runner behavior. Commits: runner `f7448f73672f161f0b08a8542868cbd1df8714cc`, output-handling correction `0b286132bb4360260022bc6e93fd9887ec7f536e`, line-format correction `6ad9fe656016baf148fcd1ef6b04f5f484d67ef4`, explicit Node skip reporting `cda106714fcfa6914a888483a39a1661e88813af`, documentation `dbdffd115bd0d87112e152509ccfca27cdd9d1e3`. Static review only: the assistant cannot execute the repository's test runner in the operator's checkout, so Bash syntax, Node availability/compatibility, Python compile and full-suite results remain unverified until the operator runs it. No Docker commands, builds, deployment or GitHub Actions used.


December 20, 2026 automated test report `20261220T202124Z`: operator ran `bash run-tests.sh --all`; overall result PASS, Bash syntax PASS, Python compile PASS, and complete Python unittest suite PASS (exit code 0). JavaScript syntax checks were SKIP because Node.js was not available on PATH, so JavaScript parser validation remains outstanding; install Node.js and rerun to close that gap. The report did not include Python test count, tested commit SHA, or the full environment log, so those details remain unknown. This verifies the runner's reported Python/shell/compile layers but not browser behavior, Docker/Compose, backup recovery against live storage, or Streamer.bot/llama.cpp integration. No application fixes indicated by this report. No tests run by the assistant. No GitHub Actions used.


December 20, 2026 Stage 2 backup-recovery test expansion: added `test_restore_rejects_tampered_snapshot_without_mutating_current_data` in `tests/test_backup_manager.py`. The test creates a valid snapshot, alters an archived application-data payload without updating its manifest hash, then verifies restore rejects the archive on integrity validation, leaves the current settings unchanged, retains the archive for investigation, and cleans temporary restore stage/rollback directories. This extends existing backup tests for verified manifests, restore checkpoints, successful rollback after install failure, security-control preservation and malformed archives. Commit: `0ecff89faf906ec7fb2aa72f583185cf2fa1aeee`. Test not run by the assistant; the next operator `bash run-tests.sh --all` run must verify it. This is a regression-test addition, not a claimed production defect or completed Stage 2 audit. No GitHub Actions used.


December 20, 2026 automated test report `20261220T202405Z`: operator ran `bash run-tests.sh --all`; overall result PASS. Bash syntax checks passed, Python compile checks passed, and the complete Python unittest regression suite passed (all reported exit codes 0). JavaScript parser checks were SKIP because Node.js was unavailable, so JavaScript syntax validation remains the outstanding Stage 1 check. The report summary does not include the Python test count, tested commit SHA, or environment metadata. The current `develop` head was checked as `0b9e57a6fab2ef4466a7d2a6524714ca6ce9242f`, committed at 20:23:54Z, eleven seconds before the reported run began; timing strongly suggests the run includes the latest backup tamper-recovery regression test, but without the report's tested SHA this cannot be confirmed. This is a second consecutive reported complete-suite PASS, not independent assistant execution. Next: install Node.js on the test host and rerun `--all` to enable JS parsing; then verify the new backup tamper-recovery test is included in the tested commit. No GitHub Actions used.


December 20, 2026 automated test report `20261220T203718Z`: operator ran `bash run-tests.sh --all`; overall result PASS. Bash syntax checks passed, Python compile checks passed, and the complete Python unittest regression suite passed (all reported exit codes 0). JavaScript parser checks were SKIP because Node.js remains unavailable on the test host. The report summary does not include the Python test count or tested commit SHA. The current `develop` head at review was `2d761b90f4d721451f71bd0b4774af17c0d78859`, committed at 20:32:53Z, before this run began at 20:37:18Z; therefore the latest backup tamper-recovery regression test was available to this run, although exact inclusion cannot be confirmed without the tested SHA. This is a third consecutive reported complete-suite PASS. Outstanding: enable Node.js so JS syntax checks execute, and retain environment.txt in future reports when commit-level verification is needed. No application failures indicated. No tests run by the assistant. No GitHub Actions used.


December 20, 2026 Stage 2 API mutation-security regression expansion: added three live HTTP integration tests in `tests/test_webapp.py`. Token mode now has explicit regression coverage proving unauthenticated POST requests are rejected with HTTP 401 before malformed JSON is parsed or the continuity mutation is invoked, and unauthenticated DELETE requests are rejected before viewer-memory state is read. Added an authenticated cross-origin JSON POST case with `Sec-Fetch-Site: same-site` to prove the Origin/Host comparison independently rejects a hostile origin and prevents the mutation. These complement the existing direct origin-guard cases, cross-site bodyless mutation test, and `text/plain` content-type rejection test. Test commit: `e42a29a4db5e6483210a83198e0f89aa5e0b75a3`. Tests not run by the assistant; verify with `python -m unittest tests.test_webapp.WebRuntimeControlTests -v` and then `bash run-tests.sh --all`. This is focused security regression coverage, not a claim that the full API surface has been exhaustively audited. No GitHub Actions used.


December 20, 2026 API security verification report `20261220T204155Z`: the operator's complete `bash run-tests.sh --all` report is PASS, including Bash syntax, Python compile and the full Python regression suite (all reported exit codes 0). JavaScript parser validation remains SKIP because Node.js is unavailable. The separately attempted focused command `python -m unittest tests.test_webapp.WebRuntimeControlTests -v` failed at test-module import because `tests` is not a Python package and `_test_environment.py` is imported as a top-level helper when unittest discovery adds `tests/` to `sys.path`; this is a test invocation issue, not a regression in the test suite. Correct focused invocation: `python -m unittest discover -s tests -p 'test_webapp.py' -v` (runs the complete webapp test module, including `WebRuntimeControlTests`). The report does not include tested commit SHA or test count, so exact commit inclusion of the new API security tests cannot be confirmed from the summary alone. No application fix indicated by this report. No tests run by the assistant. No GitHub Actions used.


December 20, 2026 focused webapp regression verification: the operator ran `python -m unittest discover -s tests -p 'test_webapp.py' -v` on Python 3.14. The complete `test_webapp.py` module passed: 118 tests in 71.840 seconds, `OK`, with no failures or errors. This discovery invocation correctly initializes the tests directory on `sys.path`, unlike the earlier dotted-module invocation that failed to import `_test_environment`. The passing module includes the three new API mutation-security regressions (unauthenticated POST and DELETE rejected before request parsing/state access, and authenticated cross-origin JSON mutation rejected despite `Sec-Fetch-Site: same-site`). Several tests emitted non-fatal `ResourceWarning` messages for implicitly cleaned-up `HTTPError` objects; response cleanup in the test helpers remains a small test-hygiene follow-up, not a failing assertion. The captured output also exposed the one-time first-run dashboard bearer token; treat it as compromised and rotate it, and ensure future report/log redaction covers direct unittest output as well as `run-tests.sh` artifacts. This focused run does not replace the full `--all` suite or verify JavaScript parsing (Node.js was previously unavailable). The assistant did not execute the tests. No GitHub Actions used.


December 20, 2026 API JSON request-boundary audit: both POST and DELETE previously parsed request bodies with bare `json.loads` after checking only the declared length range. Python's decoder accepts non-standard `NaN`/`Infinity` constants and silently keeps the last value when an object repeats a key, creating ambiguous request semantics; the handlers also did not verify that the body read returned the exact declared byte count, and `int()` accepted non-canonical Content-Length forms. Added one shared handler reader that requires a decimal Content-Length of bounded digit length, enforces the existing 64 KiB limit, verifies the complete body was read, rejects non-standard numeric constants and duplicate object keys, and is used by both POST and DELETE. Added HTTP regression tests proving NaN and duplicate-key payloads are rejected before the continuity mutation executes. Commits: runtime `7c347ad74d70750b539b4899b8e3c05d74b7fe3b`; tests `20a562f066cbeb869ab7b7265dea8846791df3d3`. Static review only; the assistant did not run tests. Verify with `python -m unittest discover -s tests -p 'test_webapp.py' -v`, then `bash run-tests.sh --all`. The latest focused run was 118 passing tests before these two additions; the new expected module count is 120 if no other tests changed. This does not claim exhaustive coverage of every mutation route. No GitHub Actions used.


December 20, 2026 focused webapp test report publication: the operator supplied a successful `python -m unittest discover -s tests -p 'test_webapp.py' -v` run (118 tests, 71.840 seconds, zero failures/errors; Python 3.14 indicated by the output). Published a sanitized summary as `test-results/20261220-webapp-focused-summary.txt`. The tested commit SHA was not included, so the result is recorded as operator-reported and cannot be tied conclusively to a specific source revision. The raw console output included a first-run dashboard bearer token; it was not copied into the repository and must be rotated. Clarification: `run-tests.sh` creates local reports and ZIPs under the Git-ignored `test-results/` directory; it does not push or publish them to GitHub. Publication requires an explicit upload/commit step. No GitHub Actions used.


December 20, 2026 test-results cleanup: removed the previously published focused webapp summary from `test-results/` at the operator's request. Retained `.gitkeep` so Git continues tracking the directory. Verified the folder contains only `.gitkeep`; therefore no report artifacts remain. No GitHub Actions used.


December 20, 2026 automated regression report `20261220T205030Z`: operator ran `bash run-tests.sh --all`; overall PASS. Bash syntax checks PASS, Python compile checks PASS, and the complete Python regression suite PASS (all reported exit codes 0). JavaScript syntax checks were SKIP because Node.js was unavailable. The report ran from `/home/administrator/Ollama-streamerbot-interface`, started 20:50:30Z and finished 20:51:54Z. The supplied summary does not include the Python test count, Python version, or tested commit SHA. Current `develop` head at review was `8f7cbdcccbcbfb33a20e29e18b0194f931d647c4`, committed at 20:51:21Z during the reported test window, so the exact tested source revision cannot be inferred. No failure diagnostics were supplied because the run passed. Outstanding: install Node.js and rerun to execute JavaScript parser checks; include `environment.txt` in future reports to tie results to a commit and runtime. No tests run by the assistant. No GitHub Actions used.


December 20, 2026 HTTP mutation framing audit: reviewed the shared `do_POST` and `do_DELETE` entry points after the JSON-body hardening. Both handlers relied on Content-Length parsing but did not explicitly reject a simultaneous `Transfer-Encoding` header. Although the application does not implement chunked request bodies, accepting ambiguous framing metadata creates unnecessary request-smuggling ambiguity when deployed behind intermediaries. Both mutation handlers now reject any Transfer-Encoding header with HTTP 400 before authentication/body parsing or mutation dispatch; this also covers bodyless runtime start/stop POST routes. Added HTTP integration tests proving a transfer-encoded runtime-start request cannot start the runtime and a transfer-encoded viewer DELETE cannot read viewer state. Runtime commit: `1429e9f16f454d1fc0bd3b5e4b2d4e6f786cbbc6`; regression tests commit: `8b1a203e439b3eaee836845ce733937bc78b353e`. Tests not run by the assistant; run `python -m unittest discover -s tests -p 'test_webapp.py' -v` and `bash run-tests.sh --all`. This is additional framing hardening, not a claim that every route or upstream proxy has been exhaustively audited. No GitHub Actions used.


December 20, 2026 automated regression report `20261220T205554Z`: operator ran `bash run-tests.sh --all`; overall PASS. Bash syntax checks PASS, Python compile checks PASS, and the complete Python regression suite PASS (all reported exit codes 0). JavaScript syntax checks were SKIP because Node.js was unavailable. The run started 20:55:54Z and finished 20:57:22Z. Current `develop` head at review was `3eaa651cf035e1a2b3bdff28cb40e7100f1c803d`, committed 20:53:17Z, before the run began; this is consistent with the HTTP mutation transfer-encoding hardening and two new regression tests being included, although the supplied summary does not contain the tested SHA, Python version, or test count, so exact source/test totals remain unconfirmed. No failure diagnostics were supplied because the run passed. Outstanding: JavaScript parser validation remains skipped until Node.js is installed; include `environment.txt` in future report reviews to confirm exact tested revision and test count. No tests run by the assistant. No GitHub Actions used.


December 20, 2026 API request-framing follow-up: the POST/DELETE body reader previously used `headers.get("Content-Length")`, which could accept one value while ignoring duplicate Content-Length headers supplied by a raw HTTP client. Duplicate or comma-joined lengths are ambiguous and should not be interpreted by application code. The reader now requires exactly one Content-Length header containing only 1–10 decimal digits before applying the existing size and full-read checks. Added unit regressions for repeated header fields and comma-joined values. Runtime commit: `e8e60dbb11863e4bbbe621dde6170a246f3af519`; tests commit: `fc2d55ed69e2f37fb0c75a90fbb10445a29b1b15`. Tests not run by the assistant. Verify with `python -m unittest discover -s tests -p 'test_webapp.py' -v` and `bash run-tests.sh --all`. This is request-framing hardening; proxy/server-level HTTP parsing still requires deployment-level validation. No GitHub Actions used.


December 20, 2026 consolidated one-command verification expansion: expanded `bash run-tests.sh --all` so the full Python regression suite (including the existing API, backup/restore, Streamer.bot WebSocket and model-download tests) runs under branch coverage, with a `coverage.txt` report. The same run performs Bash syntax checks, JavaScript parser checks when Node.js is installed, Python compile checks, and Docker Compose rendered-configuration validation when the Docker Compose plugin is installed. Missing coverage is a failure for `--all`; missing Node.js or Docker Compose is reported as an explicit SKIP. Added `coverage>=7.6,<8` to `requirements-dev.txt`, and updated the development guide. `--ui` remains a faster UI-only mode and marks coverage skipped. Runner commits: `fd90d898fbe4c1f13d4e8975014b667737c9dd74` and status polish `f0205f11bc0642172fe070530aecb2286ee4df7d`; dev-requirements commit: `27c71b310c3867f06f2d519c2bf96a4eebd25ae1`; documentation commit: `92a6fbef3b5eb64714990207940f06ae80ee0d76`. Static review only; the assistant did not run the expanded runner or tests. Install `requirements-dev.txt`, then run `bash run-tests.sh --all` once to execute the combined pass. No GitHub Actions used.
