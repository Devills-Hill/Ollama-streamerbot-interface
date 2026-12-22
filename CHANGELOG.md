## December 22, 2026
- V1.3: completed `Elgato.ControlCenterDeviceBrightnessChanged` audit. The official WebSocket documentation explicitly says **No Schema Available**; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling and dedicated guidance; brightness value/level/percentage/scale/units/prior-current setting/dimming state, device identity/name/type/model/manufacturer/serial number/firmware/capabilities/configuration/connection state, location/network details, person/channel identities, content and timestamp remain unknown. Added adversarial regression coverage for injected brightness/device/identity/firmware/capability/configuration/location/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.ControlCenterDeviceConfigurationChanged`.

- V1.3: completed `Elgato.ControlCenterDeviceAdded` audit. The official WebSocket documentation explicitly says **No Schema Available**; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling and dedicated guidance; device identity/name/type/model/manufacturer/serial number/firmware/capabilities/connection state/settings/configuration/location/network details, person/channel identities, content and timestamp remain unknown. Added adversarial regression coverage for injected device/identity/firmware/capability/settings/location/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.ControlCenterDeviceBrightnessChanged`.

- V1.3: completed `Elgato.CameraHubWebcamWhiteBalanceTintChanged` audit. The official WebSocket documentation explicitly says **No Schema Available**; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling and dedicated guidance; tint value, white-balance tint, color cast, green/magenta shift, scale, percentage, units, color temperature/Kelvin, automatic/manual mode, previous/current setting, white-balance value, exposure, ISO, gain, brightness, camera/webcam/device identity, media properties, person/channel identities, content and timestamp remain unknown. Added adversarial regression coverage for injected tint/white-balance/color-shift/temperature/mode/settings/exposure/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamZoomChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamWhiteBalanceChanged` audit. The official WebSocket documentation explicitly says **No Schema Available**; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling and dedicated guidance; white-balance value, color temperature/Kelvin, tint, color cast, automatic/manual mode, previous/current setting, exposure, ISO, gain, brightness, camera/webcam/device identity, media properties, person/channel identities, content and timestamp remain unknown. Added adversarial regression coverage for injected white-balance/temperature/tint/mode/settings/exposure/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamWhiteBalanceTintChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamSnapshotTaken` audit. The official WebSocket documentation explicitly says **No Schema Available**, defines no properties, and shows subscription/logging only; Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling and dedicated guidance; snapshot image/photo data, file path, URL, filename, format, dimensions, resolution, timestamp, capture settings, camera/webcam/device identity, media properties, person/channel identities and content remain unknown. Added adversarial regression coverage for injected image/file/URL/format/dimensions/settings/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamWhiteBalanceChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamShutterSpeedChanged` audit. The official WebSocket documentation explicitly says **No Schema Available**; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling and dedicated guidance; shutter-speed value, exposure duration, fractions, units, frame rate, automatic/manual mode, previous/current setting, ISO, gain, brightness, exposure, white balance, camera/webcam/device identity, media properties, person/channel identities, content and timestamp remain unknown. Added adversarial regression coverage for injected shutter/exposure/frame-rate/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamSnapshotTaken`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamSharpnessChanged` audit. The official WebSocket documentation explicitly says **No Schema Available**; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling and dedicated guidance; sharpness value, detail level, edge enhancement, scale, percentage, units, previous/current setting, sharpening mode, resolution, focus, contrast, brightness, camera/webcam/device identity, media properties, person/channel identities, content and timestamp remain unknown. Added adversarial regression coverage for injected sharpness/detail/edge/settings/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamShutterSpeedChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamSaturationChanged` audit. The official WebSocket documentation explicitly says **No Schema Available**; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling and dedicated guidance; saturation value, color intensity, scale, percentage, units, previous/current setting, color profile, contrast, brightness, exposure, camera/webcam/device identity, media properties, person/channel identities, content and timestamp remain unknown. Added adversarial regression coverage for injected saturation/color/settings/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamSharpnessChanged`.

## December 22, 2026\n- V1.3: completed `Elgato.CameraHubWebcamrDisconnected` audit. The official WebSocket documentation explicitly says **No Schema Available**; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling and dedicated guidance; disconnect reason, connection state, prior/next state, device availability, device/person/channel identities, media properties, content and timestamp remain unknown. Added adversarial regression coverage for injected state/reason/error/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamSaturationChanged`.\n\n## December 22, 2026\n- V1.3: completed `Elgato.CameraHubWebcamPanChanged` audit. The official WebSocket documentation explicitly says **No Schema Available**; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling and dedicated guidance; pan position, direction, coordinates, angle, distance, units, movement, previous/current setting, device identity, media properties, person/channel identities, content and timestamp remain unknown. Added adversarial regression coverage for injected pan/position/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamrDisconnected`.\n\n## December 22, 2026
- V1.3 roadmap reconciliation: re-audited the next unchecked item, `Elgato.CameraHubPrompterFontSizeChanged`. The official WebSocket documentation explicitly says **No Schema Available**. Its exact-source opaque/silent policy helper, dispatch, dedicated reaction guidance and adversarial tests were already present and match the documented no-schema disposition; the roadmap contained stale unchecked duplicates despite the existing completion record. Corrected both checklist entries to complete without duplicating implementation or tests. Existing tests remain unexecuted; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next distinct unchecked event: `Elgato.CameraHubWebcamMirrored`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamLiveWhiteBalanceTintChanged` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; tint value, color temperature, color shift, units, automatic/manual mode, previous/current setting, white balance, exposure, brightness, ISO, gain, shutter speed, camera/webcam/device identity/model, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected tint/color/exposure/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamMirrored`.

- V1.3: completed `Elgato.CameraHubWebcamLiveWhiteBalanceChanged` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; live white-balance value, temperature, tint, color shift, units, automatic/manual mode, previous/current setting, exposure, brightness, ISO, gain, shutter speed, camera/webcam/device identity/model, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected white-balance/color/exposure/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamLiveWhiteBalanceTintChanged`.

- V1.3: completed `Elgato.CameraHubWebcamLiveShutterSpeedChanged` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; live shutter-speed value, exposure duration, fractions, units, frame rate, automatic/manual mode, previous/current setting, ISO, gain, brightness, exposure, white balance, camera/webcam/device identity/model, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected shutter/exposure/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamLiveWhiteBalanceChanged`.

- V1.3: completed `Elgato.CameraHubWebcamLiveISOChanged` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; live ISO value/sensitivity, gain, units, automatic/manual mode, previous/current setting, exposure, brightness, shutter speed, white balance, lens/camera/webcam/device identity/model, media properties, prompter, channel, identities, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamLiveShutterSpeedChanged`.

- V1.3: completed `Elgato.CameraHubWebcamLensChanged` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; lens identity/name/type/model, focal length, aperture, zoom, field of view, mount, camera/webcam/device identity/model, media properties, previous/current setting, prompter, channel, identities, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamLiveISOChanged`.

- V1.3: completed `Elgato.CameraHubWebcamISOChanged` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; ISO value/sensitivity, gain, units, automatic/manual mode, previous/current setting, exposure, brightness, shutter speed, white balance, lens/camera/webcam/device identity/model, media properties, prompter, channel, identities, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamLensChanged`.

- V1.3: completed `Elgato.CameraHubWebcamFocusChanged` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; focus state, focus mode, focus distance/value/units, autofocus state, focus lock, previous/current setting, lens/camera/webcam/device identity/model, media properties, prompter, channel, identities, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamISOChanged`.

- V1.3: completed `Elgato.CameraHubWebcamFlipped` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; flip state, orientation, rotation, horizontal/vertical direction, previous/current setting, camera/webcam/device identity/model, media properties, lens, prompter, channel, identities, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamFocusChanged`.

- V1.3: completed `Elgato.CameraHubWebcamFlashEnabled` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; flash state/enablement result, mode, intensity, brightness, strobe/frequency, previous/current setting, camera/webcam/device identity/model, media properties, lens, prompter, channel, identities, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamFlipped`.

- V1.3: completed `Elgato.CameraHubWebcamDeactivated` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; deactivation state/reason, camera/webcam/device identity/model, availability, settings, media properties, lens, prompter, channel, identities, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamDeviceOrientationChanged`.

- V1.3: completed `Elgato.CameraHubWebcamContrastChanged` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; contrast value/scale/units, previous contrast, brightness, exposure, gain, media properties, camera/lens/webcam/device identity/model, prompter, channel, identities, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamDeactivated`.

- V1.3: completed `Elgato.CameraHubWebcamConnected` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; connection state/result, webcam/camera/device identity or model, availability, settings, media properties, lens, prompter, channel, identities, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamContrastChanged`.

- V1.3: completed `Elgato.CameraHubWebcamBrightnessChanged` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; brightness value/scale/units, previous brightness, exposure, gain, contrast, media properties, camera/lens/webcam/device identity/model, prompter, channel, identities, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamConnected`.

- V1.3: completed `Elgato.CameraHubWebcamBitrateChanged` audit. The official WebSocket page explicitly says **No Schema Available** and defines no payload properties; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; bitrate, bandwidth, units, previous bitrate, frame rate, resolution, encoding, stream/recording state, camera/lens/webcam/device identity/model, media properties, prompter, channel, identities, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamBrightnessChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamAutoFocusEnabled` audit. The official WebSocket page explicitly says No Schema Available; implemented exact-source opaque/silent handling. Autofocus state/mode, focus distance, focus lock, lens/camera/webcam/device identity or model, media properties, identities, content and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected focus/lens/device/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamAutoWhiteBalanceDisabled`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamAutoFocusDisabled` audit. The official WebSocket page explicitly says No Schema Available; implemented exact-source opaque/silent handling. Autofocus state/mode, focus distance, focus lock, lens/camera/webcam/device identity or model, media properties, identities, content and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected focus/lens/device/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamAutoFocusEnabled`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamAutoExposureEnabled` audit. The official WebSocket page explicitly says No Schema Available; implemented exact-source opaque/silent handling. Auto-exposure state/value, exposure lock, brightness, shutter speed, ISO, webcam/camera/device identity or model, media properties, identities, content and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected exposure/settings/device/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamAutoFocusDisabled`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamAutoExposureDisabled` audit. The official WebSocket page explicitly says No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. Auto-exposure state/value, exposure lock, brightness, shutter speed, ISO, webcam/camera/device identity or model, media properties, identities, content and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected exposure/settings/device/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamAutoExposureEnabled`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamARLensChanged` audit. The official WebSocket page explicitly says No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. AR lens, lens identity/selection, effects/filters, camera/webcam/device identity or model, media properties, identities, content and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected lens/effect/device/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamAutoExposureDisabled`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamAntiFlickerChanged` audit. The official WebSocket page explicitly says No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. Anti-flicker state/frequency/value, webcam/camera/device identity or model, media properties, prompter, channel, identities, content and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected anti-flicker/frequency/value/webcam/camera/device/media/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamARLensChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamActivated` audit. The official WebSocket page explicitly publishes No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. Webcam activation state, webcam name/identifier, camera/device model or state, activation result, settings, prompter, channel, owner, identities, content and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected activation/webcam/camera/device/settings/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamAntiFlickerChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubTiltChanged` audit. The official WebSocket page explicitly publishes No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. Tilt/value/units, previous tilt, camera orientation/position, device/model, adjustment state, prompter, webcam, channel, owner, identifiers and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected tilt/orientation/camera/device/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamActivated`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubSelectedWebcamChanged` audit. The official WebSocket page explicitly publishes No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. Selected/current/previous webcam, webcam name/identifier, camera/device model or state, selection state, prompter, channel, owner, identifiers and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected webcam/camera/device/selection/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubTiltChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterSelectedChapterChanged` audit. The official WebSocket page explicitly publishes No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. Selected/current/previous chapter, chapter name/identifier/count, selection state, prompter, script, channel, device, owner, identifiers and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected chapter/selection/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterSelectedScriptChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterSelectedChannelChanged` audit. The official WebSocket page explicitly publishes No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. Selected/current/previous channel, channel name/identifier/count, selection state, prompter, chapter, script, device, owner, identifiers and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected channel/selection/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterSelectedChapterChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterScrollSpeedChanged` audit. The official WebSocket page explicitly publishes No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. Scroll speed/value/units, previous speed, scrolling/auto-scroll settings, prompter, chapter, script, channel, device, owner, identifiers and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected speed/value/unit/scroll-state/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterSelectedChannelChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterOpacityChanged` audit. The official WebSocket page explicitly publishes No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. Opacity/value/units, previous opacity, transparency/display settings, prompter, chapter, script, channel, device, owner, identifiers and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected opacity/value/unit/transparency/display/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterScrollSpeedChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterModeChanged` audit. The official WebSocket page explicitly publishes No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. Mode/name/value, previous mode, prompter state, reading/display behavior, chapter, script, channel, device, owner, identifiers and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected mode/state/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterOpacityChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterLineSpacingChanged` audit. The official WebSocket page explicitly publishes No Schema Available and defines no payload properties; implemented exact-source opaque/silent handling. Line spacing/value/units, previous spacing, typography/layout settings, prompter, chapter, script, channel, device, owner, identifiers and timestamp remain unknown. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected spacing/value/unit/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Corrected stale unchecked roadmap entries for the already-completed font-size and horizontal-margin events. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterModeChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterHorizontalMarginChanged` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. No horizontal margin, margin value/units, previous margin, layout settings, prompter, chapter, script, channel, device, owner, identifiers or timestamp is inferred. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected margin/value/unit/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterLineSpacingChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterFontSizeChanged` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. No font size/value, previous font size, typography settings, prompter, chapter, script, channel, device, owner, identifiers or timestamp is inferred. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected size/value/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterHorizontalMarginChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterFontColorChanged` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. No font color, color channels, hex/RGB/RGBA values, previous color, typography settings, prompter, chapter, script, channel, device, owner, identifiers or timestamp is inferred. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected color/channel/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterFontSizeChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterFontChanged` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. No font family/name, previous font, typography settings, prompter, chapter, script, channel, device, owner, identifiers or timestamp is inferred. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected font/typography/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterFontColorChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterDisconnected` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. No prompter, device, connection state, channel, chapter, script, owner, address, identifiers or timestamp is inferred. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected device/prompter/connection/channel/identity/address/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterFontChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterCrosshairImageChanged` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. No image, image URL/path/content, previous image, crosshair settings, prompter, chapter, script, channel, device, owner, identifiers or timestamp is inferred. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected image/location/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterDisconnected`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterCrosshairEnabled` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. No crosshair enabled/disabled state/settings, prompter, chapter, script, channel, device, owner, content or timestamp is inferred. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected state/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterCrosshairImageChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterCrosshairDisabled` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. No crosshair enabled/disabled state/settings, prompter, chapter, script, channel, device, owner, content or timestamp is inferred. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected state/identity/content fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterCrosshairEnabled`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterCrosshairColorChanged` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. No crosshair color/previous color, prompter, chapter, script, channel, device, owner, content or timestamp is inferred. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected color/identity/fact fields, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterCrosshairDisabled`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterContrastChanged` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. No contrast values, previous values, prompter, chapter, script, channel, device, owner, content or timestamp are inferred. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected contrast/identity/fact fields, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterCrosshairColorChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterConnected` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. Prompter, device, connection state, channel, chapter, script, owner, address, content and timestamp remain unknown. Elgato trigger variables are not WebSocket schema. Added adversarial regression tests for injected identity/fact fields, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterContrastChanged`.

## December 22, 2026
- V1.3: completed `Elgato.CameraHubPrompterChannelsChanged` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. Channel names, identifiers, counts, selection, prompter, chapter, script, device, owner, content and timestamp remain unknown. Added adversarial regression tests for injected channel/identity/fact fields, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterConnected`.

## December 21, 2026
- V1.3: completed `Elgato.CameraHubPrompterBrightnessChanged` audit. The official WebSocket page explicitly publishes no schema and no properties; empty schema/example objects are not a payload contract. Implemented exact-source opaque/silent handling. No brightness values, previous values, prompter, chapter, script, channel, device, owner, content or timestamp are inferred. Elgato Action trigger variables are not WebSocket schema. Added adversarial regression tests for injected brightness/identity/fact fields, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterChannelsChanged`.

## December 21, 2026
- V1.3: completed `Elgato.CameraHubPrompterBackgroundColorChanged` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. Separate Action trigger variables for current/previous colors and RGBA channels are not WebSocket schema. No color values, prompter, chapter, script, channel, device, owner, content or timestamp are inferred. Added adversarial regression tests for injected color/identity/fact fields, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterBrightnessChanged`.

## December 21, 2026
- V1.3: completed `Elgato.CameraHubPrompterAutoScrollEnabled` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. Prompter, chapter, script, channel, device, owner, auto-scroll state, content and timestamp remain unknown; Elgato trigger variables are not WebSocket schema. Added adversarial regression tests for injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterBackgroundColorChanged`.

## December 21, 2026
- V1.3: completed `Elgato.CameraHubPrompterAutoScrollDisabled` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. Prompter, chapter, script, channel, device, owner, auto-scroll state, content and timestamp remain unknown; Elgato trigger variables are not WebSocket schema. Added adversarial regression tests for injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterAutoScrollEnabled`.

## December 21, 2026
- V1.3: completed `Elgato.CameraHubPrompterAutoScrollChapterEnabled` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. Prompter, chapter, script, channel, device, owner, auto-scroll state, content and timestamp remain unknown; Elgato trigger variables are not WebSocket schema. Added adversarial regression tests for injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterAutoScrollDisabled`.

## December 21, 2026
- V1.3: completed `Elgato.CameraHubPrompterAutoScrollChapterDisabled` audit. The official WebSocket page explicitly publishes no schema or payload properties; implemented exact-source opaque/silent handling. Prompter, chapter, script, channel, device, owner, auto-scroll state, content and timestamp remain unknown; Elgato trigger variables are not WebSocket schema. Added adversarial regression tests for injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterAutoScrollChapterEnabled`.

## December 21, 2026
- V1.3: completed `Crowd Control.GameSessionStart` audit. The official WebSocket page explicitly publishes no schema or properties; implemented exact-source opaque/silent handling. Requester, target, broadcaster, actor, game, session, start reason, duration, message and timestamp remain unknown; separate Action trigger variables are not WebSocket payload schema. Added adversarial regression tests for injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Crowd Control.TimedEffectEnded`.

## December 21, 2026
- V1.3: completed `Crowd Control.GameSessionEnd` audit. The official WebSocket page explicitly publishes no schema or properties; implemented exact-source opaque/silent handling. Requester, target, broadcaster, actor, game, session, end reason, duration, message and timestamp remain unknown; separate Action trigger variables are not WebSocket payload schema. Added adversarial regression tests for injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Crowd Control.GameSessionStart`.

## December 21, 2026
- V1.3: completed `Crowd Control.EffectSuccess` audit. The official WebSocket page explicitly publishes no schema or properties; implemented exact-source opaque/silent handling. Requester, target, broadcaster, actor, effect, game, pack, success result, price, currency, request identifier, message and timestamp remain unknown; separate Action trigger variables are not WebSocket payload schema. Added adversarial regression tests for conflicting injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Crowd Control.GameSessionEnd`.

## December 21, 2026
- V1.3: completed `Crowd Control.EffectRequest` audit. The official WebSocket page explicitly publishes no schema or properties; implemented exact-source opaque/silent handling. Requester, target, broadcaster, actor, effect, game, pack, effect type, duration, price, currency, request identifier, message and timestamp remain unknown; separate Action trigger variables are not WebSocket payload schema. Added adversarial regression tests for conflicting injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Crowd Control.EffectSuccess`.

## December 21, 2026
- V1.3: completed `Crowd Control.EffectFailure` audit. The official WebSocket page explicitly publishes no schema or properties; implemented exact-source opaque/silent handling. Requester, target, broadcaster, actor, effect, game, pack, failure reason, price, currency, request identifier, message and timestamp remain unknown; separate Action trigger variables are not WebSocket payload schema. Added adversarial regression tests for conflicting injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Crowd Control.EffectRequest`.

## December 21, 2026
- V1.3: completed `Twitch.SuspiciousUserMessage` audit. The official WebSocket page explicitly publishes no schema; the Action trigger catalogue also marks its documentation Docs Needed. Implemented an exact-source opaque/silent contract; no user, moderator, broadcaster, target, message content, reason, status or timestamp is inferred or exposed. Added adversarial regression tests for conflicting injected identities, sensitive text, unsupported fields, null/non-object payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SuspiciousUserUpdate`.

## December 21, 2026
- V1.3: completed `Twitch.SubCounterRollover` audit. The official WebSocket page explicitly has no schema/properties; exact-source contract remains opaque and silent. The separate Action trigger variables `rollover`, `rolloverCount` and `subCounter` are not WebSocket payload fields and are not imported. No identity, counter, threshold, count or timestamp is inferred. Added adversarial regression tests for conflicting injected identities/facts, null/non-object payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SuspiciousUserMessage`.

## December 21, 2026
- V1.3: completed schema-backed `Twitch.Sub` (`TwitchChatNotification_SubEvent`). Kept nullable subscriber identity separate from broadcaster channel context; extracted only documented bounded subscription facts with strict role/numeric/boolean validation; withheld message IDs, system text, badges and badge image URLs; ignored unsupported gifter/actor/source fields. Added adversarial regression tests for conflicting identities, null/malformed data, withheld content and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SubCounterRollover`.

## December 21, 2026
- V1.3: completed the `Twitch.StreamUpdateGameOnConnect` audit. The official WebSocket event page publishes no payload schema, so the exact-source contract remains opaque and silent: no broadcaster/channel/game/actor/viewer identity or game/title/timestamp/connection facts are inferred; Action trigger variables and generated examples are not treated as WebSocket evidence. Added adversarial regression tests for conflicting injected identities/facts, null/non-object payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.Sub`.

## December 21, 2026
- V1.3: completed `Twitch.StreamUpdate` against the published `TwitchChannelUpdateEvent` WebSocket schema. Kept nullable broadcaster as channel context only; extracted bounded channel ID/name, createdAt, current/previous status, and separate old/new game identifiers/names/IGDB IDs with strict Shared Chat/test flags. Withheld game box-art URLs and ignored unsupported top-level stream ID/type, tags, viewer count and Action-trigger-only change flags. Added adversarial regression tests for role separation, old/new facts, null/malformed metadata, strict types, withheld URLs and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.StreamUpdateGameOnConnect`.

## December 21, 2026
- V1.3: completed `Twitch.StreamOnline` against the published `TwitchStreamOnlineEvent` WebSocket schema. Kept nullable broadcaster as channel context only; extracted bounded channel/stream identifiers, createdAt/startedAt, status, game metadata, bounded tags and strict Shared Chat/test flags. Withheld game BoxArtUrl and ignored unsupported actor/viewer/title fields (the documented title property is status). Added adversarial regression tests for null/malformed metadata, strict types, role isolation, bounds and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.StreamUpdate`.

## December 21, 2026
- V1.3: completed `Twitch.StreamOffline` against the published `TwitchStreamOfflineEvent` WebSocket schema. Kept nullable broadcaster identity as channel context only; extracted bounded broadcaster identity, createdAt, endedAt and strict Shared Chat/test flags. No human actor or undocumented stream metadata is inferred; injected Action-trigger-only streamId and unsupported user/moderator/title/game fields are ignored. Added adversarial regression tests for null/malformed broadcaster, strict metadata, unsupported fields and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.StreamOnline`.

## December 21, 2026
- V1.3: completed `Twitch.ShoutoutReceived` against the published `TwitchShoutoutReceivedEvent` WebSocket schema. Kept nullable `data.user` (shoutout creator) distinct from nullable `data.broadcaster` (receiving channel); added bounded identities, signed integer viewer count, createdAt and strict Shared Chat/test flags. Ignored unsupported target, moderator, shoutout ID and cooldown fields. Added adversarial regression coverage for role conflicts, null/malformed fields, strict facts and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.StreamOffline`.

## December 21, 2026
- V1.3: completed `Twitch.ShoutoutCreated` against the published `TwitchShoutoutCreatedEvent` WebSocket schema. Kept nullable `data.user` as event-associated identity and broadcaster as separate channel context; did not guess creator/recipient direction or import Action trigger variables as payload schema. Added bounded viewer count, documented timestamps/cooldowns and strict Shared Chat/test flags; ignored injected target/moderator identities. Added adversarial regression coverage for role conflicts, null/malformed fields, strict facts and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.ShoutoutReceived`.

## December 21, 2026
- V1.3: completed `Twitch.ShieldModeEnd` against the published `TwitchChannelShieldModeEndedEvent` WebSocket schema. Kept nullable moderator as the sole documented person identity; added bounded moderator identity, created/ended timestamps and strict shared-chat/test flags. No broadcaster, target or other participant identity is inferred; unsupported injected fields are ignored. Added adversarial regression coverage for conflicting roles, null/malformed moderator, strict metadata and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.ShoutoutCreated`.

## December 21, 2026
- V1.3: completed `Twitch.ShieldModeBegin` against the published `TwitchChannelShieldModeStartedEvent` WebSocket schema. Kept nullable moderator as the sole documented person identity; added bounded moderator identity, created/started timestamps and strict shared-chat/test flags. No broadcaster or target identity is inferred. Added adversarial regression coverage for injected conflicting roles, null/malformed moderator, strict metadata and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.ShieldModeEnd`.

## December 21, 2026
- V1.3: completed `Twitch.SharedModiversary` against the published `TwitchChatNotification_SharedModiversary` WebSocket schema. Kept anniversary subject, receiving broadcaster and shared-chat source distinct; separated top-level anniversary months from user subscription months; added bounded metadata and strict flags; withheld message content, IDs and badges. Added adversarial regression coverage for role conflicts, null/malformed identities, malformed facts and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.ShieldModeBegin`.

## December 21, 2026
- V1.3: completed `Twitch.SharedChatUserUntimedout` against the official `TwitchChannelModerateSharedUntimeoutEvent` WebSocket schema. Kept nullable moderator actor, untimed-out target, receiving broadcaster and shared-chat source distinct. Added bounded identities, timestamp and strict shared-chat/test flags. The schema defines no reason or duration, so injected values and separate Action trigger variables are ignored. Added adversarial regression coverage for role conflicts, null/malformed roles, unsupported fields and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SharedModiversary`.

## December 21, 2026
- V1.3: completed `Twitch.SharedChatUserUnbanned` against the official `TwitchChannelModerateSharedUnbanEvent` WebSocket schema. Kept nullable moderator actor, unbanned target, receiving broadcaster and shared-chat source distinct. Added bounded identities, timestamp and strict shared-chat/test flags. The schema defines no reason or duration, so injected values and separate Action trigger variables are ignored. Added adversarial regression coverage for role conflicts, null/malformed roles, unsupported fields and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SharedChatUserUntimedout`.

## December 21, 2026
- V1.3: completed `Twitch.SharedChatUserTimedout` against the official `TwitchChannelModerateSharedTimeoutEvent` WebSocket schema. Kept nullable moderator actor, timed-out target, receiving broadcaster and shared-chat source distinct. Added bounded identities, timestamp, non-negative integer timeout duration, redacted untrusted reason and strict shared-chat/test flags; Action trigger variables were not treated as WebSocket schema. Added adversarial regression coverage for role conflicts, null/malformed roles, invalid durations, reason sanitization and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SharedChatUserUnbanned`.

## December 21, 2026
- V1.3: completed `Twitch.SharedChatResub` against the official `TwitchChatNotification_SharedResubEvent` WebSocket schema. Kept nullable renewing subscriber, optional original gifter, broadcaster and shared-chat source as distinct roles. Enforced `gifterIsAnonymous` (true suppresses even populated gifter identity; false permits it; null/missing/invalid leaves it unknown). Extracted bounded subscriber metadata, cumulative/duration/streak months, tier, timestamp and strict Prime/gift/shared-chat/test flags; withheld text, parts, message IDs, system message, badges and image URLs. Added adversarial regression coverage for role conflicts, anonymity, null/malformed subscriber, strict fields, withheld content and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SharedChatSessionBegin`.

## December 21, 2026
- V1.3: completed `Twitch.SharedChatRaid` against the official `TwitchChatNotification_SharedRaid` WebSocket schema. Kept nullable `user`, receiving `broadcaster` and shared-chat `source` identities separate. The schema does not specify whether `user` is the raider, recipient or initiator, so the contract deliberately preserves it as a raid-associated user without guessing; the Shared Chat Raid Action trigger page is also marked Documentation Needed. Extracted bounded documented user metadata, non-negative viewerCount, createdAt and strict shared-chat/test flags; withheld message IDs, system text, badges and image URLs. Added adversarial regression coverage for role conflicts, null/malformed user, strict fields, withheld data and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SharedChatResub`.

## December 21, 2026
- V1.3: completed `Twitch.SharedChatPrimePaidUpgrade` against the official `TwitchChatNotification_SharedPrimePaidUpgradeEvent` WebSocket schema. Kept nullable Prime-upgraded subscriber, receiving broadcaster and shared-chat source distinct; never substitutes channel identities for the subscriber. Confirmed the schema defines no gifter role or anonymity flag. Extracted bounded documented subscriber identity/subscription fields, upgrade tier facts, timestamp and strict shared-chat/test flags; withheld message IDs, system text, badges and image URLs. Added adversarial regression coverage for role conflicts, null/malformed subscriber, upgrade facts, withheld fields and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SharedChatRaid`.

## December 21, 2026
- V1.3: completed `Twitch.SharedChatPayItForward` against the official `TwitchChatNotification_SharedPayItForwardEvent` WebSocket schema. Kept the nullable forwarding user, original `gifterUser` and shared-chat source as separate roles. Implemented the exact schema spelling `gifter_is_anonymous` and fail-closed handling for missing/invalid anonymity; suppressed populated original-gifter identity when anonymous. Extracted bounded documented user subscription facts and strict shared-chat/test flags; withheld message IDs, system text, badges and image URLs. Added adversarial regression coverage for role conflicts, anonymity, null/malformed user, withheld fields and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SharedChatPrimePaidUpgrade`.

## December 21, 2026
- V1.3: completed `Twitch.SharedChatMessageDeleted` against the official `TwitchChannelModerateSharedDeleteEvent` WebSocket schema. Kept nullable moderator actor, deleted-message author (`targetUser`) and shared-chat origin source distinct; no broadcaster field is assumed. Extracted bounded documented identities and strict shared-chat/test flags, withheld `messageId`, and did not import deleted text or Action trigger variables into the WebSocket contract. Added adversarial regression coverage for role conflicts, unsupported fields, null/malformed roles and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SharedChatPayItForward`.

## December 21, 2026
- V1.3: completed `Twitch.SharedChatGiftPaidUpgrade` against the official `TwitchChatNotification_SharedGiftPaidUpgradeEvent` schema. Kept nullable upgraded subscriber, original gifter, receiving broadcaster and shared-chat source identities distinct. Enforced suppression of populated gifterUser when gifterIsAnonymous is true and fail-closed unknown gifter when anonymity is missing/invalid. Added bounded documented subscriber metadata and strict shared-chat/test flags; withheld system message, message IDs, badges and image URLs. Added adversarial regression coverage for role conflicts, anonymity, null/malformed roles, withheld fields and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SharedChatMessageDeleted`.


## December 21, 2026
- V1.3: completed `Twitch.SharedChatCommunitySubGift` against the official `TwitchChatNotification_SharedCommunitySubGiftEvent` schema. Kept nullable gifter, gifted-recipient list, receiving broadcaster and shared-chat source as distinct roles; null gifter remains unknown. Added bounded documented subscription/gift facts, strict numeric/boolean validation, capped recipient rendering, and withheld system message, message IDs, badges and image URLs. Added adversarial regression coverage for role conflicts, null/malformed values, withheld fields and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SharedChatGiftPaidUpgrade`.


- Completed `Twitch.SevenTVEmoteAdded` against the official `EmoteHandlerEmoteData` WebSocket schema. Treated it as an emote resource event with no human actor/subject; retained bounded name/type and strict boolean zeroWidth, withheld imageUrl, and ignored unknown/injected identities. Added adversarial regression tests for nullable/invalid fields and source isolation. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SevenTVEmoteRemoved`.

- Completed `Twitch.RewardUpdated` as an opaque/silent exact-source contract because its official WebSocket event page explicitly publishes No Schema Available; the client example only demonstrates subscription. Separate Action trigger variables were not treated as WebSocket schema. No reward ID/title/cost/prompt/settings, updater, creator, broadcaster, actor, user or timestamp is inferred, and public reaction is prohibited. Added adversarial regression coverage for injected fields, null/non-object payloads and source isolation. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.SevenTVEmoteAdded`.

- Completed `Twitch.RewardRedemptionUpdated` against its official WebSocket schema. Kept `data.user` (redemption updater), `data.broadcaster` (channel context) and `data.reward` (reward resource) distinct; null/malformed identities remain unknown. Extracted documented reward metadata, redemptionId/status, createdAt and shared-chat/test flags; withheld untrusted userInput and ignored counters/redeemedAt absent from this event schema. Added adversarial regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.RewardUpdated`.

- Completed `Twitch.PyramidBroken` as a schema-backed exact-source contract. Kept `data.user` (person who broke the pyramid) separate from `ownerId`/`ownerUsername`/`ownerDisplay` (person who initiated it); no broadcaster substitution. Extracted documented pyramid facts and validated user metadata; null/malformed identities remain unknown. Added adversarial regression coverage for conflicting roles, nulls, malformed fields, non-object payloads and source isolation. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PyramidSuccess`.

- Completed `Twitch.PrimePaidUpgrade` as a schema-backed exact-source contract. `data.user` is the upgrading subscriber and `data.broadcaster` is channel context only; no gifter role is documented or inferred. Added bounded subscriber metadata, upgrade tier, timestamp and shared-chat/test facts while withholding systemMessage, messageId, badges and image URLs. Added regression coverage for conflicting roles, null/missing identities, malformed fields, withheld data and source isolation. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PyramidBroken`.

- Completed `Twitch.PresentViewers` as an opaque/silent exact-source contract because the official WebSocket page explicitly publishes no payload schema; the client example only demonstrates subscription. No viewer list/count, identity, broadcaster/channel, timestamp or presence facts are inferred, and public reaction is prohibited. Added adversarial payload, null/non-object and source-isolation regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PrimePaidUpgrade`.

- Completed `Twitch.PredictionUpdated` as an opaque/silent exact-source contract because the official WebSocket page explicitly publishes no payload schema. Excluded separate Prediction Updated Action trigger variables and all guessed prediction, outcome, vote, point, timing and participant facts; no public reaction is authorized. Added adversarial payload, null/non-object and source-isolation regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PresentViewers`.

- Completed `Twitch.PredictionLocked` as an opaque/silent exact-source contract because the official WebSocket page explicitly publishes no payload schema. Excluded separate Prediction Locked Action trigger variables and all guessed prediction, outcome, vote, point, timing and participant facts; no public reaction is authorized. Added adversarial payload, null/non-object and source-isolation regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PredictionUpdated`.

- Completed `Twitch.PredictionCreated` as an opaque/silent exact-source contract because the official WebSocket page explicitly publishes no payload schema, properties or schema fields. Excluded separate Prediction Created Action trigger variables and all guessed prediction, outcome, vote, point, timing and participant facts; no public reaction is authorized. Added adversarial payload, null/non-object and source-isolation regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PredictionLocked`.\n\n## December 21, 2026 — V1.3 event contracts
- Completed schema-backed `Twitch.PowerUpRedemption`: exact-source contract maps `user` only to redeemer and `broadcaster` only to channel context; null identities stay unknown. Added bounded typed counters/timestamps/shared-chat facts, sanitized untrusted text, constrained emote fields, and opaque handling for unconstrained `parts`; withheld image/source URLs. Added adversarial role, malformed-value, sanitization and source-isolation regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PredictionCanceled`.

## December 21, 2026 — V1.3 event contracts
- Completed `Twitch.PollUpdated` as an opaque/silent exact-source contract because the official WebSocket page explicitly publishes no payload schema. Excluded Poll Updated Action trigger variables and all guessed poll, choice, vote, reward-vote, duration, timing and participant facts; no public reaction is authorized. Added adversarial payload, null/non-object and source-isolation regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PowerUpRedemption`.

## December 21, 2026 — V1.3 event contracts
- Completed `Twitch.PollTerminated` as an opaque/silent exact-source contract because the official WebSocket page explicitly publishes no payload schema. Excluded Poll Terminated Action trigger variables and all guessed poll, choice, vote, winning-choice, duration, timing and participant facts; no public reaction is authorized. Added adversarial payload, null/non-object and source-isolation regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PollUpdated`.

## December 21, 2026 — V1.3 event contracts
- Completed `Twitch.PollCreated` as an opaque/silent exact-source contract because the official WebSocket page explicitly publishes no payload schema. Excluded Poll Created Action trigger variables and all guessed poll, choice, vote, reward-vote, duration, timing and participant facts; no public reaction is authorized. Added adversarial payload, null/non-object and source-isolation regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PollTerminated`.

## December 21, 2026 — V1.3 event contracts
- Completed `Twitch.PollCompleted` as an opaque/silent exact-source contract because the official WebSocket page explicitly publishes no payload schema. Excluded Poll Completed Action trigger variables and all guessed poll, vote, reward-vote, winner, timing and participant facts; no public reaction is authorized. Added adversarial payload, null/non-object and source-isolation regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PollCreated`.

## December 21, 2026 — V1.3 event contracts
- Completed `Twitch.PollArchived` as an opaque/silent exact-source contract because the official WebSocket page explicitly publishes no payload schema. Excluded poll Action trigger variables and all guessed poll, vote, winner, timing and participant facts; no public reaction is authorized. Added adversarial payload, null/non-object and source-isolation regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PollCompleted`.

## December 21, 2026 — V1.3 event contracts
- Completed `Twitch.PermittedTermsDeleted` against the official WebSocket schema. Kept `moderator` (deletion actor) separate from `broadcaster` (channel context), preserving unknown identities instead of substituting roles. Extracted only bounded identity/timestamp/boolean facts and a validated deleted-term count; withheld actual term strings as moderation configuration data. Preserved exact schema casing `FromAutoMod` and `Terms`; added adversarial regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PollArchived`.

## December 21, 2026 — V1.3 event contracts
- Completed `Twitch.PermittedTermsAdded` against the official WebSocket schema. Kept `moderator` (actor) separate from `broadcaster` (channel context), preserving unknown identities instead of substituting roles. Extracted only bounded identity/timestamp/boolean facts and a validated term count; withheld actual permitted-term strings as moderation configuration data. Preserved exact schema casing `FromAutoMod` and `Terms`; added adversarial regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PermittedTermsDeleted`.

## December 21, 2026 — V1.3 event contracts
- Completed `Twitch.PayItForward` against the official WebSocket schema. Kept `user` (forwarding user), `gifterUser` (original gifter), and `broadcaster` (channel context) separate; honored `gifterIsAnonymous` by suppressing original-gifter identity even when supplied. Added strict metadata validation, withheld systemMessage/messageId/badge URLs, and adversarial regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PermittedTermsAdded`.

## December 21, 2026 — V1.3 event contracts
- Completed `Twitch.Modiversary` against the official WebSocket schema. Kept `user` (anniversary subject) separate from `broadcaster` (channel context); null/malformed subjects remain unknown and are never replaced with the broadcaster. Extracted only bounded identity fields, `createdAt`, integer `months`, and documented shared-chat/test flags; withheld message text, systemMessage, parts, badges and message identifiers. Added adversarial regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.PayItForward`.

## December 21, 2026 — V1.3 event contracts
- Completed `Twitch.ModeratorRemoved` against the official WebSocket schema. Kept `moderator` (actor), `targetUser` (removed moderator), and `broadcaster` (channel context) as separate nullable roles; added bounded identity extraction, no-fallback guidance, and adversarial regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.Modiversary`.

## December 21, 2026 — V1.3 event contracts
- Completed `Twitch.ModeratorAdded` against the official WebSocket schema. Kept `moderator` (actor), `targetUser` (new moderator), and `broadcaster` (channel context) as separate nullable roles; added bounded field validation, no-fallback guidance, and adversarial regression coverage. Tests added but not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions. Next event: `Twitch.ModeratorRemoved`.

## December 21, 2026\n- V1.3: completed the sequential `Twitch.HypeTrainLevelUp` event contract. Official Streamer.bot WebSocket documentation publishes no payload schema; separate Action trigger variables (including level and top-contributor fields) are not treated as WebSocket facts. Added source-scoped opaque/silent handling and adversarial regression coverage; updated the V1.3 roadmap. Tests not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions.\n\n## December 21, 2026\n- V1.3: completed the sequential `Twitch.HypeTrainEnd` event contract. Official Streamer.bot WebSocket documentation publishes no payload schema, so the event is source-scoped opaque/silent; no broadcaster, participant, contributor, level, progress, goal, reward or timestamp is inferred. Added adversarial regression coverage and updated the V1.3 roadmap. Tests not run; no builds, browser checks, live integrations, runtime validation, deployments or GitHub Actions.\n\n## December 21, 2026 — V1.3 event contracts
- Processed `Twitch.HypeChatLevel` sequentially against its exact official WebSocket event page. The page publishes no event payload schema or properties, so added source-scoped opaque handling and no-public-reaction guidance. No sender, broadcaster, message, amount, currency, hype level, tier, timestamp or identity is inferred from undocumented payload fields or separate trigger variables. Added adversarial regression coverage for conflicting identities and injected Hype Chat level-like fields, including source isolation. Tests added but not run; no builds, browser checks, runtime validation, live integrations, deployments or GitHub Actions. Next event: `Twitch.HypeTrainEnd`.

## December 21, 2026 — V1.3 event contracts
- Processed `Twitch.HypeChat` sequentially against its exact official WebSocket event page. The page publishes no event payload schema or properties, so added source-scoped opaque handling and no-public-reaction guidance. No sender, broadcaster, message, amount, currency, hype level, tier, timestamp or identity is inferred from undocumented payload fields or separate trigger variables. Added adversarial regression coverage for conflicting identities and injected Hype Chat-like fields, including source isolation. Tests added but not run; no builds, browser checks, runtime validation, live integrations, deployments or GitHub Actions. Next event: `Twitch.HypeChatLevel`.

## December 21, 2026 — V1.3 event contracts
- Processed `Twitch.GuestStarSlotUpdate` sequentially against its exact official WebSocket event page. The page explicitly publishes no schema or properties, so added source-scoped opaque handling and no-public-reaction guidance. Separate Guest Star slot Action parameters (source/destination slots, audio/video/live settings and volume) are not WebSocket payload evidence and are not inferred. Added adversarial regression coverage for injected slot/action-like values, guest/moderator/broadcaster identities, session/state and source isolation. Tests added but not run; no builds, browser checks, runtime validation, live integrations, deployments or GitHub Actions. Next event: `Twitch.HypeChat`.

## December 21, 2026 — V1.3 event contracts
- Processed `Twitch.GuestStarSettingsUpdate` sequentially against its official `TwitchGuestStarSettingUpdateEvent` WebSocket schema. Added exact-source handling for documented `createdAt`, nullable `groupLayout`, integer `slotCount`, and six boolean setting/shared-chat/test flags. The schema defines no human identity roles; injected broadcaster, guest, moderator, session, slot and state fields are ignored. Added regressions for all documented fields, strict type/null handling, adversarial identity injection and source isolation. Tests added but not run; no builds, browser checks, runtime validation, live integrations, deployments or GitHub Actions. Next event: `Twitch.GuestStarSlotUpdate`.

## December 21, 2026 — V1.3 event contracts
- Processed `Twitch.GuestStarSessionEnd` sequentially against its exact official WebSocket event page. The page explicitly publishes no payload schema or properties, so added source-scoped opaque handling and no-public-reaction guidance. The separate Action trigger variables `%sessionId%`, `%startedAt%` and `%endedAt%` are not treated as WebSocket schema; no session/time, broadcaster, guest, participant, slot, status or identity facts are inferred from undocumented fields. Added adversarial regression coverage for injected conflicting identities, Guest Star-like fields and source isolation. Tests added but not run; no builds, browser checks, runtime validation, live integrations, deployments or GitHub Actions. Next event: `Twitch.GuestStarSettingsUpdate`.

## December 21, 2026 — V1.3 event contracts
- Processed `Twitch.GuestStarSessionBegin` sequentially against its exact official WebSocket event page. The page explicitly publishes no payload schema or properties, so added source-scoped opaque handling and no-public-reaction guidance. The separate Action trigger variables `%sessionId%` and `%startedAt%` are not treated as WebSocket schema; no session, time, broadcaster, guest, participant, slot, status or identity facts are inferred from undocumented fields. Added adversarial regression coverage for injected conflicting identities, Guest Star-like fields and source isolation. Tests added but not run; no builds, browser checks, runtime validation, live integrations, deployments or GitHub Actions. Next event: `Twitch.GuestStarSessionEnd`.

## December 21, 2026 — V1.3 event contracts
- Processed `Twitch.GuestStarGuestUpdate` sequentially against its exact official WebSocket event page. The page explicitly publishes no schema or properties, so added source-scoped opaque handling and no-public-reaction guidance; no guest, broadcaster, slot, session, status or identity facts are inferred from undocumented payload keys or Action trigger variables. Added regression coverage for injected Guest Star-like fields, conflicting identities and source isolation. Static review also found and repaired a missing GoalEnd formatter introduced during the preceding GoalProgress change; restored its dedicated schema-backed `endedAt` handling and added a regression preventing GoalEnd/GoalProgress contract crossover. Tests added but not run; no builds, browser checks, runtime validation, live integrations, deployments or GitHub Actions. Next event: `Twitch.GuestStarSessionBegin`.

## December 21, 2026 — V1.3 event contracts\n- Processed `Twitch.GoalProgress` sequentially against the official `TwitchChannelGoalEvent` WebSocket schema. Added exact-source handling for documented goal ID/type/description, current/target amounts, created/started timestamps and shared-chat/test flags. Broadcaster remains channel context only; no contributor, actor, recipient or target is inferred. Invalid amounts and injected unsupported identity/currency/reason/endedAt fields are ignored. Added regression coverage for schema facts, null/malformed values, identity injection and source isolation. Tests added but not run; no builds, browser checks, runtime validation, live integrations, deployments or GitHub Actions. Next event: `Twitch.GuestStarGuestUpdate`.\n\n## December 21, 2026 — V1.3 event contracts
- Processed `Twitch.GoalEnd` sequentially against its official WebSocket schema (`TwitchChannelGoalEndedEvent`). Added a source-scoped contract for documented goal metadata, amounts, timestamps and shared-chat/test flags. Kept broadcaster as channel context only; no actor/target role is inferred and injected user/moderator/target/currency/reason fields are ignored. Added regression coverage for schema fields, null/malformed values, identity injection and source isolation. Tests added but not run; no builds, browser checks, runtime validation, live integrations, deployments or GitHub Actions. Next event: `Twitch.GoalProgress`.

## December 21, 2026 — V1.3 event contracts
- Processed `Twitch.GoalBegin` sequentially against its exact official WebSocket event page. Because the page explicitly publishes no schema or properties, added a source-scoped opaque context contract and no-public-reaction guidance; did not misuse Goal Begin Action trigger variables as WebSocket fields. Added an adversarial regression for conflicting injected identities/goal-like fields and source isolation. Tests added but not run; no builds, browser checks, runtime validation, live integrations, deployments or GitHub Actions. Next event: `Twitch.GoalEnd`.

- Completed the sequential `Twitch.GiftSub` contract on `develop` from the official `TwitchChatNotification_SubGiftEvent` WebSocket schema. Kept nullable `data.user` (gift-giver), `data.recipient` (gifted subscriber), and `data.broadcaster` (channel context) distinct; null roles remain unknown. Extracted documented duration, `cumlativeTotal` (published spelling), community-gift counters/flags, tier, IDs, timestamp, gifter subscription metadata and shared-chat/test flags. Sanitized untrusted `systemMessage`; ignored undocumented roles and badge image URLs. Added identity-conflict, null-role, source-isolation and sanitization regressions. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Completed the sequential `Twitch.GiftPaidUpgrade` contract on `develop` from the official `TwitchChatNotification_GiftPaidUpgradeEvent` WebSocket schema. Kept `data.user` (upgrading subscriber), `data.gifterUser` (original gifter), and `data.broadcaster` (channel context) as separate nullable roles; retained `gifterIsAnonymous` and documented subscriber metadata, IDs, timestamp and shared-chat/test flags. Sanitized the untrusted system message and ignored undocumented roles. Added regressions for conflicting identities, null roles, anonymity, sanitization and source isolation. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Completed the sequential `Twitch.GiftBomb` contract on `develop` from the official `TwitchChatNotification_CommunitySubGiftEvent` WebSocket schema. `data.user` is the gifter, each `data.recipients` entry is a gifted-user recipient, and `data.broadcaster` is channel context only; null gifter identity remains unknown and identities are never substituted. Added bounded extraction of documented totals, cumulative total, identifiers, tier, timestamp, selected gifter subscription metadata, shared-chat/test flags and redacted untrusted system message. Added regressions for conflicting identities, multiple recipients, null gifter, documented facts, redaction and source isolation. Checked off the V1.3 roadmap item. Static source/documentation review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions. Next event: `Twitch.GiftPaidUpgrade`.
- Completed the sequential `Twitch.Follow` contract on `develop` from the official `TwitchChannelFollowEvent` WebSocket schema. `data.targetUser` is the person who followed; nullable `data.broadcaster` is channel context only and never a fallback. Added bounded extraction of documented `createdAt`/`followedAt` timestamps and shared-chat/test flags; undocumented actor, recipient, moderator and reason-like fields are ignored. Added regressions for conflicting identities, null followed-user identity, documented facts and source isolation. Checked off the V1.3 roadmap item. Static source/documentation review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions. Next event: `Twitch.GiftBomb`.
- Completed the sequential `Twitch.FirstWord` contract on `develop` from the official `TwitchMessageEvent` WebSocket schema. `data.user` is the current message sender; broadcaster/shared-chat source are channel context only and reply identity remains the replied-to author. Null/incomplete sender stays unknown. Reused the chat-message fact formatter under exact FirstWord dispatch and dedicated guidance; documented metadata, message, emote and shared-chat facts are bounded, while untyped `parts`, reply body and image URLs remain excluded. `meta.firstMessage` is not inferred true from the event name. Added regressions for conflicting identities, null sender, metadata distinction, redaction, unsupported fields and source isolation. Also corrected double-escaped URL/email redaction regexes in the preceding custom-power-up formatter. Checked off the V1.3 roadmap item. Static source/documentation review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions. Next event: `Twitch.Follow`.
- Completed the sequential `Twitch.CustomPowerUpRedemption` contract on `develop` from the official `TwitchCustomPowerUpRedemptionAddEvent` WebSocket schema. The nullable `user` is the redeemer and nullable `broadcaster` is channel context only; null/incomplete redeemer identity remains unknown. Added bounded extraction of documented redemption metadata, counters, custom-power-up definition fields and shared-chat/test flags, strict primitive checks, URL/email redaction and untrusted-text guidance for user input/power-up prompts. Unsupported recipient/moderator/transaction fields are ignored. Added regressions for conflicting identities, null redeemer, nested documented facts, redaction, invalid types and source isolation; checked off the V1.3 roadmap item. Static source/documentation review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions. Next event: `Twitch.FirstWord`.
- Completed the sequential `Twitch.CommunityGoalEnded` audit on `develop`. The official WebSocket page explicitly says **No Schema Available** and its client example only subscribes/logs the event envelope. Added exact-source opaque handling and event-specific guidance: no contributor, broadcaster, recipient, community goal, final amount, target, progress, currency, completion time or message facts are inferred; no public reaction is generated. The legacy Community Goal Ended Action trigger variables were not treated as WebSocket schema evidence; the historical v0.2.7 changelog notes those PubSub-dependent triggers no longer function, which is recorded separately from WebSocket event delivery. Added regression coverage for misleading injected fields and source isolation. Checked off `Twitch.CommunityGoalEnded`; next event is `Twitch.CustomPowerUpRedemption`. Tests were not executed; no live packet acceptance, builds, browser checks, deployments or GitHub Actions.
- Completed the sequential `Twitch.CommunityGoalContribution` audit on `develop`. The official WebSocket page explicitly says **No Schema Available** and its client example only subscribes/logs the event envelope. Added exact-source opaque handling and event-specific guidance: no contributor, broadcaster, recipient, community goal, contribution amount, currency, progress, timestamp or message facts are inferred; no public reaction is generated. Added regression coverage for misleading injected fields and source isolation. Checked off `Twitch.CommunityGoalContribution`; next event is `Twitch.CommunityGoalEnded`. Tests were not executed; no live packet acceptance, builds, browser checks, deployments or GitHub Actions.
- Completed the sequential `Twitch.CoinCheer` audit on `develop`. The official event page explicitly says **No Schema Available** and its client example only subscribes/logs the event envelope. Added exact `Twitch.CoinCheer` opaque handling and event-specific guidance: no cheerer, broadcaster, recipient, amount/coin value, currency, message, timestamp or transaction facts are inferred; no public reaction is generated. The ordinary `Twitch.Cheer` schema and trigger variables are not substituted as payload evidence. Added regression coverage for misleading injected fields and source isolation. Checked off `Twitch.CoinCheer`; next event is `Twitch.CommunityGoalContribution`. Tests were not executed; no live packet acceptance, builds, browser checks, deployments or GitHub Actions.\n- Completed the sequential `Twitch.Cheer` contract on `develop` from the official `TwitchCheerEvent` WebSocket schema. `data.user` is the cheerer; `broadcaster` and `sharedChatSource` remain separate channel-context identities, and anonymous/null/incomplete cheerer identity stays unknown. Added bounded extraction for bits, redacted untrusted cheer text, message/timestamp, documented emote and cheer-emote metadata, and shared-chat/test flags; untyped `parts`, arbitrary metadata and image URLs are excluded. Added regressions for conflicting identities, anonymous/null identity, supported fields, redaction, withheld data and source isolation. Checked off `Twitch.Cheer`; next event is `Twitch.CoinCheer`. Tests were not executed; no live packet acceptance, builds, browser checks, deployments or GitHub Actions.\n## December 21, 2026

- Completed the sequential `Twitch.ChatUniqueModeOn` contract from its published WebSocket schema. The nullable moderator is the action actor and broadcaster is channel context only; reused the schema-identical Unique Mode Off field formatter while retaining exact event dispatch and On-specific prompt guidance. Added strict extraction of `uniqueChat`, `createdAt` and documented shared-chat/test flags, with null moderator remaining unknown. The Action trigger variable `%uniqueMode%` was not treated as WebSocket schema evidence. Added regressions for conflicting identities, unsupported fields, strict booleans and source isolation. Updated the V1.3 event ledger. Static documentation/source review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.ChatUniqueModeOff` contract from its published WebSocket schema. The nullable moderator is the action actor and broadcaster is channel context only; added strict extraction of `uniqueChat`, `createdAt` and documented shared-chat/test flags, with null moderator remaining unknown. Added exact source/event dispatch, event-specific prompt guidance and regressions for conflicting identities, unsupported fields, strict booleans and source isolation. Updated the V1.3 event ledger. Static documentation/source review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.ChatSubscriberModeOn` audit. Its official WebSocket page explicitly says No Schema Available; the separate Action trigger variable `%subscriberOnly%` is not treated as WebSocket payload evidence. Added an exact source/event opaque handler, prompt guidance prohibiting identity/state inference and public reaction, regression coverage for misleading injected fields and source isolation, and the V1.3 roadmap audit entry. Tests not run; static review only, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.ChatSubscriberModeOff` contract from its published WebSocket schema. The nullable moderator is the action actor and broadcaster is channel context only; added strict extraction of `subscriberOnly`, `createdAt` and documented shared-chat/test flags, with null moderator remaining unknown. Added exact source/event dispatch, event-specific prompt guidance and regressions for conflicting identities, unsupported fields and source isolation. Updated the V1.3 event ledger. Static documentation/source review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.ChatSlowModeOn` contract from its published WebSocket schema. The nullable moderator is the action actor and broadcaster is channel context only; added strict extraction of `slowMode`, integer `slowModeWaitTime`, `createdAt` and documented shared-chat/test flags, with null moderator remaining unknown. Added exact source/event dispatch, activation-specific prompt guidance and regressions for conflicting identities, unsupported fields and source isolation. Updated the V1.3 event ledger. Static documentation/source review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.ChatSlowModeOff` contract from its published WebSocket schema. The nullable moderator is the action actor and broadcaster is channel context only; added strict extraction of `slowMode`, integer `slowModeWaitTime`, `createdAt` and documented shared-chat/test flags, with null moderator remaining unknown. Added source/event-specific prompt guidance and regressions for conflicting identities, unsupported fields, zero wait time and source isolation. Updated the V1.3 event ledger. Static documentation/source review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.ChatSlowModeChanged` audit. Its official WebSocket page explicitly has No Schema Available; Action trigger variables `%slowMode%` and `%slowModeWaitTime%` are not treated as WebSocket payload evidence. Added an exact source/event opaque handler, prompt guidance prohibiting identity/state/duration inference and public reaction, regression coverage for misleading fields and source isolation, and the V1.3 roadmap audit entry. Tests not run; static review only, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.

## December 21, 2026

- Implemented the documented `Twitch.ChatMessageDeleted` WebSocket contract. The nullable moderator is the action actor, nullable `targetUser` is the deleted-message author/target, and nullable broadcaster is channel context only; none can substitute for another. Added bounded timestamp/message-ID/shared-chat metadata, withheld deleted message content and undocumented reason fields, source/event-specific guidance, and regressions for conflicting/null identities and source isolation. Updated the V1.3 event ledger. Static documentation/source review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.

## December 21, 2026

- Implemented the documented `Twitch.ChatMessage` WebSocket contract with explicit current-sender, broadcaster, shared-chat source and replied-to-author separation. Added bounded/redacted untrusted message text, documented emote/metadata/shared-chat facts, exact source/event guidance against prompt-injection instructions, and regressions for null sender, identity collisions, unsupported fields and source isolation. Updated the V1.3 event ledger. Static documentation/source review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.

- Implemented the documented `Twitch.ChatFollowerModeOn` WebSocket contract from its exact official schema (the same schema as FollowerModeOff): nullable `moderator` actor and `broadcaster` channel context remain separate; follower-mode state/duration, timestamp and shared-chat/test flags are type-checked. Added source/event-specific prompt guidance and regressions for conflicting identities, ignored unsupported fields, null moderator and source isolation. Updated the V1.3 event ledger. Static documentation/source review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.

- Corrected the earlier `Twitch.ChatEmoteModeOff` audit disposition after fresh inspection of its official WebSocket page confirmed a published schema (nullable moderator/broadcaster, createdAt, emoteOnly and shared-chat/test flags). Replaced the opaque handler with exact moderator/channel attribution and documented-field extraction, and replaced the opaque regression with schema-backed identity/unsupported-field coverage. The earlier “No Schema Available” statement was incorrect. Tests were not executed; static source review only.

## December 21, 2026

- Completed the sequential `Twitch.ChatEmoteModeOn` V1.3 event contract from its published WebSocket schema. The nullable moderator is the action actor and broadcaster is channel context only; added bounded extraction of createdAt, emoteOnly and documented shared-chat/test flags, explicit unknown handling, neutral prompt guidance and regression coverage for conflicting identities, injected fields and null moderator. Tests were added but not executed. Static source review only; no builds, browser checks, runtime validation, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.ChatEmoteModeOff` V1.3 contract. Its official WebSocket page says “No Schema Available”; the client example does not define payload fields. The event is safely opaque: actor, broadcaster, affected users and mode details are not inferred, and public reactions are prohibited. Added regression coverage; tests were not executed. Static source review only; no builds, browser checks, runtime validation, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.ChatCleared` V1.3 contract from its published WebSocket schema. The nullable `moderator` is the action actor; `broadcaster` is channel context only and never a fallback. Added bounded extraction of documented timestamp/shared-chat/test flags, explicit unknown handling, neutral prompt guidance and regression coverage for conflicting identities and unsupported fields. Tests were not executed. Static source review only; no builds, browser checks, runtime validation, deployments or GitHub Actions. Also removed a pre-existing duplicate `Twitch.ChatEmoteModeOff` inventory entry so the official Twitch event list remains 139 unique events.

## December 21, 2026

- Completed the sequential `Twitch.CharityStarted` V1.3 contract. Its official WebSocket page says “No Schema Available”; charity trigger variables are not WebSocket payload evidence. The event is safely opaque: donor, campaign, charity, broadcaster and fundraising details are not inferred, and public reactions are prohibited. Added regression coverage; tests were not executed. Static source review only; no builds, browser checks, runtime validation, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.CharityProgress` V1.3 contract. Its official WebSocket page says “No Schema Available”; charity trigger variables are not WebSocket payload evidence. The event is safely opaque: donor, campaign, charity, broadcaster and fundraising details are not inferred, and public reactions are prohibited. Added regression coverage; tests were not executed. Static source review only; no builds, browser checks, runtime validation, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.CharityDonation` V1.3 contract. Its official WebSocket page says “No Schema Available”; charity trigger variables are not WebSocket payload evidence. The event is safely opaque: donor, campaign, charity, broadcaster and donation details are not inferred, and public reactions are prohibited. Added regression coverage; tests were not executed. Static source review only; no builds, browser checks, runtime validation, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.CharityCompleted` V1.3 contract. Its official WebSocket page says “No Schema Available”; charity trigger variables are not WebSocket payload evidence. The event is safely opaque: donor, campaign, charity, broadcaster and fundraising facts are not inferred, and public reactions are prohibited. Added regression coverage; tests were not executed. Static source review only; no builds, browser checks, runtime validation, deployments or GitHub Actions.

## December 21, 2026

- Completed the sequential `Twitch.BroadcasterEventSubDisconnected` V1.3 contract. The official WebSocket page publishes no payload schema, so the event is explicitly opaque: account, bot, viewer, session, subscription and disconnect-reason fields are not inferred, and the event cannot trigger a public reaction. Added regression coverage; tests were not executed. Static source review only; no builds, browser checks, runtime validation, deployments or GitHub Actions.

- Completed `Twitch.BroadcasterEventSubConnected` with a safe opaque/internal-status disposition because its official WebSocket event page says “No Schema Available”. The event name alone supports the connected state; no broadcaster/bot account, viewer, session, subscription details or token are inferred. Prompt guidance prohibits a public reaction. Added regression tests with injected identity/session/subscription/token fields. Checked off `Twitch.BroadcasterEventSubConnected` as opaque; next event is `Twitch.BroadcasterEventSubDisconnected`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Completed `Twitch.BroadcasterChatDisconnected` with a safe opaque/internal-status disposition because its official WebSocket event page says “No Schema Available”. The event name alone supports the chat-disconnected state; no account, bot, viewer, session, credential or disconnect reason is inferred. Prompt guidance prohibits a public reaction. Added regression tests with injected identity/session/token/reason fields. Checked off `Twitch.BroadcasterChatDisconnected` as opaque; next event is `Twitch.BroadcasterEventSubConnected`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Completed `Twitch.BroadcasterChatConnected` with a safe opaque/internal-status disposition because its official WebSocket event page says “No Schema Available”. The event name alone supports the chat-connected state; no account, bot, viewer, session or credential data is inferred. Prompt guidance prohibits a public reaction. Added regression tests with injected identity/session/token fields. Checked off `Twitch.BroadcasterChatConnected` as opaque; next event is `Twitch.BroadcasterChatDisconnected`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Completed `Twitch.BroadcasterAuthenticated` with a safe opaque/internal-authentication disposition because its official WebSocket event page says “No Schema Available”. The event name alone supports the authenticated state; no account identity, user ID, token, permissions or payload fields are inferred. Prompt guidance prohibits a public reaction. Added regression tests with injected account/user/token/scope data. Checked off `Twitch.BroadcasterAuthenticated` as opaque; next event is `Twitch.BroadcasterChatConnected`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Implemented `Twitch.BotWhisper` with schema-backed sender attribution and private-content protection. The exact-source parser labels `data.user` as the whisper sender, preserves unknown sender state, and withholds `whisperText` and `whisperId` entirely. Event guidance forbids repeating, summarizing, quoting or acknowledging the whisper publicly and suppresses public reactions. Added regression tests for sender identity, unknown sender and content/ID non-disclosure. Checked off `Twitch.BotWhisper`; next event is `Twitch.BroadcasterAuthenticated`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Completed `Twitch.BotEventSubDisconnected` with a safe opaque/internal-status disposition because its official WebSocket event page says “No Schema Available”. The event name alone supports the disconnected state; no bot account, broadcaster, viewer, session, subscription details or disconnect reason are inferred. Prompt guidance prohibits a public reaction. Added regression tests with injected identity/session/reason fields. Checked off `Twitch.BotEventSubDisconnected` as opaque; next event is `Twitch.BotWhisper`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Completed `Twitch.BotEventSubConnected` with a safe opaque/internal-status disposition because its official WebSocket event page says “No Schema Available”. The event name alone supports the connected state; no bot account, broadcaster, viewer, session or subscription payload fields are inferred. Prompt guidance prohibits a public reaction. Added regression tests with injected identity/session fields. Checked off `Twitch.BotEventSubConnected` as opaque; next event is `Twitch.BotEventSubDisconnected`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Implemented `Twitch.BlockedTermsDeleted` as a schema-backed moderation event. The exact-source parser labels `moderator` as actor and `broadcaster` as channel context only, preserves nullable identities, reports only a bounded count of lowercase `terms` while withholding term text, and handles lowercase `fromAutomod` exactly (distinct from the Added event's capitalized field names). Added regression tests for conflicting identities, null moderator, withheld terms and exact casing. Checked off `Twitch.BlockedTermsDeleted`; next event is `Twitch.BotEventSubConnected`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Implemented `Twitch.BlockedTermsAdded` as a schema-backed moderation event. The exact-source parser labels `moderator` as actor and `broadcaster` as channel context only, preserves nullable identities, and reports only a bounded count of the `Terms` array while withholding term text. It handles exact-cased `FromAutoMod` and documented timestamps/flags with strict types. Added regression tests for conflicting identities, unknown moderator, withheld terms and malformed fields. Checked off `Twitch.BlockedTermsAdded`; next event is `Twitch.BlockedTermsDeleted`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Implemented `Twitch.BitsBadgeTier` as a schema-backed identity event. The exact-source parser labels `data.user` as the badge-tier recipient and `data.broadcaster` as channel context only, preserves nullable identities, and includes only documented tier/message/timestamp/shared-chat facts with strict type checks. Added regression tests for conflicting identities, null recipient and text redaction. Checked off `Twitch.BitsBadgeTier`; next event is `Twitch.BlockedTermsAdded`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Implemented `Twitch.BetterTTVEmoteRemoved` as a schema-backed resource-only event. The exact-source parser exposes bounded emote name/type and strict `zeroWidth` state, excludes image URLs and arbitrary payload identities, and explicitly states that no human actor or subject is defined. Added regression tests for resource classification, injected user/moderator fields and URL exclusion. Checked off `Twitch.BetterTTVEmoteRemoved`; next event is `Twitch.BitsBadgeTier`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Implemented `Twitch.BetterTTVEmoteAdded` as a schema-backed resource-only event. The exact-source parser exposes bounded emote name/type and strict `zeroWidth` state, excludes image URLs and arbitrary payload fields, and explicitly states that no human actor or event subject is defined. Added regression tests for resource classification, injected identity fields and malformed metadata. Checked off `Twitch.BetterTTVEmoteAdded`; next event is `Twitch.BetterTTVEmoteRemoved`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Completed `Twitch.AutoModMessageUpdate` with a safe opaque disposition because its official WebSocket event page explicitly says “No Schema Available”. Trigger variables such as category/status/message are not substituted for the WebSocket schema. The event context exposes no participant, held content, category, status or moderation decision; guidance requires silence and prohibits a public reaction. Added regression coverage for conflicting identities and trigger-variable-shaped payload fields. Checked off `Twitch.AutoModMessageUpdate` as opaque; next event is `Twitch.BetterTTVEmoteAdded`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Completed `Twitch.AutoModMessageHeld` with a safe opaque disposition because its official WebSocket event page explicitly says “No Schema Available”. Did not substitute AutoMod trigger variables for the WebSocket contract. The event context exposes no participant, held message, category, level or moderation decision; event guidance requires silence and prohibits a public reaction. Added regression coverage for hostile/conflicting payload fields and silent guidance. Checked off `Twitch.AutoModMessageHeld` as opaque; next event is `Twitch.AutoModMessageUpdate`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Implemented `Twitch.AutomaticRewardRedemption` as the next sequential V1.3 event contract. The exact-source parser labels `data.user` as redeemer and broadcaster as channel context only, preserves nullable identities, and handles documented reward type, points/counters, redemption timestamps, shared-chat/test flags and unlocked-emote metadata with strict type/bounds checks. Arbitrary `parts` and image URLs are excluded; redemption text redacts URLs and email addresses. Added regression tests for conflicting identities, null redeemer, malformed facts and text redaction. Checked off `Twitch.AutomaticRewardRedemption`; next event is `Twitch.AutoModMessageHeld`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Implemented `Twitch.Announcement` as the next sequential V1.3 event contract. The exact-source parser labels `data.user` as announcement author and `data.broadcaster` as channel context only, preserves unknown nullable identities, and includes only bounded documented announcement text/system text/color/message ID/timestamp/shared-chat flags. URLs and email addresses in announcement text are redacted; arbitrary `parts` payloads are not promoted into trusted context. Added regression tests for conflicting identities, null participants, bounded content and redaction. Checked off `Twitch.Announcement`; next event is `Twitch.AutomaticRewardRedemption`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Implemented `Twitch.AdRun` as the next sequential V1.3 event contract. The parser is scoped to the exact source/event pair and follows the official WebSocket schema: requestor and broadcaster are distinct nullable identities; broadcaster is channel context only; requestor semantics are not embellished beyond the documented field. Added bounded length, strict boolean flags and bounded timestamp facts, plus regression tests for conflicting identities, null participants, malformed values and untrusted nested data. Checked off `Twitch.AdRun`; next event is `Twitch.Announcement`. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Implemented the first V1.3 event contract, `Twitch.WatchStreak`, on `develop`. Event context now requires the exact Twitch + WatchStreak pair, explicitly labels `data.user` as the streak owner and `data.broadcaster` as channel context only, preserves provider ID/login/display name separately, accepts only bounded non-negative integer streak/points facts, and leaves absent/null/malformed viewer identity unknown rather than substituting the broadcaster. Passed source through the runtime context call. Added offline regression tests for conflicting identities, unknown viewer variants and source/event collision isolation. Checked off only `Twitch.WatchStreak` in the roadmap; next event is `Twitch.AdRun` per the sequential Twitch queue. Tests were not executed; no live acceptance, builds, browser checks, deployments or GitHub Actions.

- Expanded `ROADMAP_V1.3.md` with an individual unchecked checklist entry for every event in the official Streamer.bot WebSocket Events reference: all 47 source groups and 539 documented event types (139 Twitch, 31 YouTube, 369 across the other 45 groups). Preserved official source/event spelling, including documentation spellings, and kept all events subject to the mandatory sequential 12-step schema/role/fact/fixture/test/review protocol. Updated the roadmap's Step 0 and next-action notes: the documentation-derived inventory is now explicit; connected-instance `GetEvents` remains an optional compatibility comparison. Official catalogue: https://docs.streamer.bot/api/websocket/events. Documentation-only change; no tests, builds, browser checks, live integrations, deployments or GitHub Actions.

- Updated V1.3 catalogue strategy after rechecking the official Streamer.bot WebSocket documentation: the official Events reference is the baseline for complete documented-event coverage, and user-supplied live `GetEvents` output is no longer a prerequisite or blocker. The connected-instance `GetEvents` catalogue is retained as an optional compatibility comparison for installed-version availability and runtime-only extensions. Step 0 and release gates now distinguish documented, instance-available and runtime-only events; documented events with no schema must receive safely opaque handling rather than being skipped or guessed. Official sources reviewed: WebSocket Events catalogue, Receiving Events and WebSocket Requests. Documentation/roadmap change only; no tests, builds, browser checks, live integrations, deployments or GitHub Actions.

- Clarified V1.3 Step 0 catalogue capture using the existing authenticated `/api/v1/streamerbot/capabilities` endpoint: collect only the installed Streamer.bot version and complete successful `GetEvents` result, exclude unrelated capability data/secrets, and stop rather than infer an inventory if discovery failed. No production code or catalogue was changed because the connected instance's live response is not available from the repository. No tests, builds, browser checks, live integrations, deployments or GitHub Actions.

## 2026-12-21
- Implemented the documented `Twitch.ChatFollowerModeOff` WebSocket contract from its exact official schema: nullable `moderator` actor and `broadcaster` channel context remain separate; `followerMode`, integer `followerModeDuration`, timestamp and shared-chat/test flags are type-checked. Added source/event-specific prompt guidance and regressions for conflicting identities, ignored unsupported fields and null moderator. Updated the V1.3 event ledger. Static documentation/source review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.
- Audited `Twitch.ChatFollowerModeChanged` against its exact official WebSocket event page. The page publishes no payload schema; the similarly named trigger documentation exposes trigger variables only and is not treated as a WebSocket contract. Added an exact-source/event opaque disposition that withholds all payload identities and facts and prohibits public reaction, plus regression coverage for conflicting injected identities/fields and source isolation. Updated the V1.3 event ledger. Static source/documentation review only; tests not run, no live packet acceptance, builds, browser checks, deployments or GitHub Actions.

- Added a mandatory official Streamer.bot documentation-conformance audit to the V1.3 roadmap. It records protocol-level alignment for the documented event envelope, Subscribe, GetEvents and request correlation, and records concrete current gaps: source is dropped before event-context extraction, role maps are keyed by event type only, generic recursive identity extraction remains, and moderation target/actor inference searches generic aliases. Added exact WatchStreak WebSocket-schema cross-check and a rule separating trigger-variable documentation from WebSocket payload contracts. Requires a documentation URL/schema record or explicit opaque disposition for every event. Static source inspection and official documentation review only; no tests, builds, browser checks, live integrations, deployments or GitHub Actions.

## 2026-12-21
- Established the focused V1.3 event identity and complete event coverage roadmap after the WatchStreak subject-attribution failure (viewer EONERT incorrectly attributed to broadcaster Devills_Hill). The plan requires a complete connected-instance GetEvents manifest, source-aware contracts keyed by source + event type, explicit identity roles with unknown-preserving behaviour, and sequential per-event schema/fixture/test/documentation/verification work across every discovered event. Captured the official documentation snapshot of 139 Twitch and 31 YouTube event types plus all other documented source groups; exact installed-instance inventory remains pending GetEvents capture. Moved the old event support matrix under the V1.3 docs name, clarified that FUTURE_IDEAS.md is a later-release backlog, and updated README navigation. Planning and static source inspection only; no tests, builds, browser checks, live integrations, deployments or GitHub Actions.

## 2026-12-21
- Continued future-ideas documentation and event-contract work: corrected the last stale V1.1 deployment warning in README, verified README local Markdown targets and referenced shell-script paths against the develop tree, and updated FUTURE_IDEAS.md with evidence-based progress for event contract inventory and Priority 12 documentation consistency. The event inventory remains in progress pending provider-specific payload evidence, focused test execution, complete command/workspace verification and live acceptance. Static inspection only; no tests, builds, browser checks, live integrations, deployments or GitHub Actions.

## 2026-12-21
- Began V1.3 Step 1: corrected README release status/navigation to identify V1.2.0 as stable and V1.3 on `develop`; added a source-reviewed Streamer.bot event support matrix covering the actual fallback subscriptions, fixture-backed Twitch/OBS event shapes, normalized envelope version 1, unknown/malformed/duplicate handling and the proposed trace disposition/reason vocabulary. Added `NORMALIZED_EVENT_CONTRACT_VERSION = 1` and focused contract regressions for field shape, partial timestamps, unknown provider extensions, legacy metadata and malformed envelopes. The matrix explicitly distinguishes fixture evidence from live provider acceptance and does not claim broader event support. Tests were added but not run; README command/link audit remains incomplete. Static source review only; no builds/browser checks/live validation/deployments/GitHub Actions.

- Hardened event identity/count boundaries: event source/type identifiers must be text instead of invoking arbitrary `str()` conversions, and stable event IDs are accepted only as bounded strings or bounded integers. Invalid normalized envelopes return no stable key. Added regressions for hostile objects and malformed/oversized IDs. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Repaired `tests/test_streamerbot_protocol.py`: restored the split imports and moved the `unittest.main()` guard after all test methods so the module parses and its appended protocol regression cases remain class members. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Hardened Streamer.bot chat event payload extraction: falsey but present invalid message/user values no longer bypass shape validation; missing and null fields retain their compatibility defaults. Added regression coverage. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Hardened capability manifest consistency: reject self-dependencies, reversed minimum/maximum application compatibility ranges, and oversized compatibility version strings. Added regression coverage; compatibility bounds are now compared as numeric semantic-version tuples. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Tightened capability manifest schema validation to require an exact integer schema version. The previous boolean guard still allowed `1.0` through Python numeric equality; added regression coverage for boolean, float, and string schema values. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.\n\n- Fixed OBS Awareness event preset classification: substring matching incorrectly treated unrelated categories such as `Jobs` as OBS. The preset now matches only normalized `OBS` and `OBSStudio` categories; added a regression proving unrelated categories are excluded.

- Fixed settings JSON serialization to append an actual newline instead of the literal `\n` escape characters. Strengthened the save regression to assert a real trailing line-feed and reject the literal escape sequence. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Fixed runtime settings saves when `config_file` and `app_dir` refer to different directories: the temporary file is now created beside the destination, keeping `os.replace()` on the destination filesystem and preserving atomicity. Fsync the destination directory after replacement for durable rename publication. Added a regression for separate paths. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Hardened Streamer.bot `GetBroadcaster` discovery validation to reject NaN and positive/negative infinity in numeric account fields. Python's JSON decoder can accept these non-standard constants, so type checks alone were insufficient. Finite numeric values and existing supported scalar types remain accepted. Added regression coverage. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Fixed Streamer.bot request timeout validation for arbitrarily large integers: avoid converting integer values through `math.isfinite()`, which can raise `OverflowError` instead of the expected `ValueError`. Retained finite checks for floats and existing range constraints. Added focused regression tests. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Hardened usage analytics persistence: require an actual integer schema version (rejecting JSON booleans), set private mode through the open temporary-file descriptor before atomic publication, and fsync the parent directory after replacement. Added regression coverage for schema typing and descriptor-based permissions. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Hardened OBS credential persistence: reads and revision tokens now use a shared no-follow, nonblocking descriptor opener, validate regular-file type and size, and derive metadata from the opened inode. Password reads are bounded. Secret-save permissions are set through the temporary file descriptor before atomic replacement, avoiding a post-replace pathname chmod race. Added FIFO, symlink and oversized-file regressions. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Hardened emergency-stop persistence reads: use descriptor-relative no-follow/nonblocking opens, require a regular file, cap JSON at 16 KiB, and require an actual integer schema version. Invalid, oversized, symlink and FIFO states fail closed rather than blocking the outbound authorization path. Added regression coverage. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Tightened persisted network allowlist schema validation to require an actual integer schema version; JSON `true` previously passed because Python treats booleans as integers for equality. Added a regression test. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Hardened saved configuration profile reads: profile documents and the active-profile marker now use no-follow, nonblocking, close-on-exec descriptors, regular-file checks, and strict size caps (1 MiB profiles; 64 KiB marker). This prevents FIFO hangs and unbounded JSON reads. Added regression coverage for FIFO and oversized inputs. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Increased the inference-apply systemd service start timeout to 16 minutes while retaining the bridge's 15-minute child timeout. This gives Python time to reap a timed-out helper, release its serialization lock and return a structured error before systemd terminates the service. Added a static timeout-contract regression. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- Corrected inference override YAML serialization: the atomic writer now emits actual newline characters instead of literal `\\n` sequences, which could make the generated Compose override invalid. Strengthened the static regression to catch the literal-escape regression. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

## December 20, 2026
- Hardened host GPU discovery reads for both inventory and telemetry: use no-follow, nonblocking, close-on-exec descriptors; reject non-regular files; cap JSON input at 1 MiB. This closes symlink-swap/FIFO-blocking and unbounded-read risks in hardware discovery. Added regression coverage for FIFO, symlink and oversized inputs. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

## December 20, 2026
- Made inference Compose override publication atomic and durable: write to a same-directory temporary file, fsync contents, set mode 0600, atomically replace the active override, fsync the directory, and clean up leftovers. This prevents interrupted or disk-full writes from truncating the last usable configuration. Added static regression coverage. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

## December 20, 2026
- Hardened backup archive inspection against a FIFO replacement race: archive descriptors now open nonblocking and close-on-exec, and pinned backup-root descriptors are close-on-exec. Added regression coverage for FIFO rejection and open flags. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

## December 20, 2026
- Hardened scheduled-backup retention by marking its pinned backup-directory descriptor close-on-exec, preventing descriptor inheritance by child processes in the multithreaded service. Added a focused regression for the open flags. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

## December 20, 2026
- Fixed Hugging Face metadata response cleanup: _json_get now closes API responses on success and all parsing/status error paths. Added regression coverage for successful parsing, malformed JSON and not-found responses. Tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

## December 20, 2026
- Hardened GGUF download argument validation: expected sizes must be non-negative integers and timeouts must be finite positive numbers. Invalid values are rejected before filesystem/network work. Added regression coverage; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

## December 20, 2026
- Fixed a GGUF download response leak: exceptions during free-space inspection or retained-partial hashing now close the already-acquired HTTP response before propagating. Added regression coverage for disk-usage failure during resume preparation. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

## December 20, 2026
- Hardened GGUF destination setup by creating/traversing nested repository directories relative to pinned descriptors and rejecting symlink components. Non-resume retries now reuse the original transaction directory descriptor rather than re-resolving the path. Hardened atomic publication by validating that the hard-linked target is the same regular-file inode opened for verification and only unlinking the partial when its entry still identifies that inode. Added symlink and no-overwrite regressions. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

## December 20, 2026
- Pinned the GGUF download parent directory for the full transaction, from preflight through network I/O, resume verification, cleanup, target checks, and atomic no-overwrite publication. Partial file operations are now relative to the retained descriptor, preventing parent-path replacement from redirecting the transaction. Added a regression for path replacement during descriptor-bound operations. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

## December 20, 2026
- Hardened GGUF partial-file I/O by opening read, write, and hash descriptors relative to a parent directory traversed with no-follow directory opens. Applied to resume hashing, 416 completion verification, resumed-prefix hashing, final signature checks, partial writes, and exception cleanup inspection. Added read/write/hash and symlink regressions. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run. Pathname-based partial unlink operations and transaction-wide descriptor lifetime remain open.

## December 20, 2026
- Added a GGUF preflight regression proving symlinked partial entries are rejected without following or modifying the referenced file. Complements FIFO and missing-entry coverage. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run. Full transaction descriptor pinning remains open.

## December 20, 2026
- Hardened GGUF download preflight using a pinned parent-directory descriptor for target-existence checks, partial-file size inventory, resume offset selection, and oversized-partial removal. Partial inventory rejects symlinks/special files without blocking. Added descriptor-relative preflight regression tests. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run. Network-phase read/write/hash/cleanup still require full-transaction descriptor-relative handling.

## December 20, 2026
- Extended GGUF publication hardening to reject symlinks in every ancestor directory component, traversing from the filesystem anchor and retaining the pinned descriptor for atomic publication and cleanup. Added a symlinked-ancestor regression test. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run. Full download/resume transaction parent pinning remains open.

## December 20, 2026
- Hardened GGUF partial promotion by pinning the shared parent directory and performing the no-overwrite hard link and partial unlink relative to its descriptor. Added a parent-path replacement regression test. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run. Full-transaction parent pinning and ancestor traversal remain open.

## December 20, 2026
- Hardened GGUF partial-download exception cleanup: removed a blocking pathname read and now validates retained prefixes through a no-follow, nonblocking descriptor before preserving them. Invalid/special-file replacements are discarded. Added FIFO-replacement regression coverage. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run. Parent-directory pinning and descriptor-relative partial lifecycle remain open.

## December 20, 2026
- Hardened resumable GGUF partial-file writes: append/truncate now uses a no-follow, nonblocking, close-on-exec descriptor and verifies a regular file before modifying it. Added FIFO-replacement regression coverage. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run. Parent-directory pinning and descriptor-relative partial lifecycle remain open.

## December 20, 2026
- Hardened GGUF checksum and retained-partial read paths with no-follow/nonblocking descriptor opens and regular-file validation. Incremental hashing and resume/finalization read checks now reject substituted symlinks/FIFOs before reading. Added a FIFO-replacement regression test. Partial-file creation/appending and cleanup remain a separate audit item. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

## December 20, 2026
- Hardened GGUF partial/model deletion against pathname substitution: parent traversal is descriptor-pinned and no-follow, leaf opens are nonblocking/no-follow, and deletion verifies the opened inode still matches the directory entry before unlinking relative to the pinned parent. Added FIFO-replacement and symlink-parent regressions. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.

- December 20, 2026: code audit hardened stale GGUF partial-download inventory against regular-file-to-FIFO/symlink replacement races. The inventory now uses a no-follow, nonblocking, close-on-exec descriptor, validates the opened inode as a regular file, and reads the GGUF signature from that descriptor. Added a FIFO race regression test. Static review only; tests not run. No builds, browser checks, deployments or GitHub Actions.
- December 20, 2026: code audit hardened GGUF model-header inspection against regular-file-to-FIFO/symlink replacement races. The parser now opens once with no-follow, nonblocking and close-on-exec flags, validates the pinned descriptor as a regular file, and parses through that descriptor; also removed a duplicated metadata predicate. Added a FIFO race regression test. Static review only; tests not run. No builds, browser checks, deployments or GitHub Actions.
- December 20, 2026: code audit hardened backup archive inspection, inventory, restore and source-file reads against FIFO replacement races by adding nonblocking and close-on-exec flags before descriptor validation. Added a targeted archive-reader race regression test. Static review only; tests not run. No builds, browser checks, deployments or GitHub Actions.
- December 20, 2026: code audit hardened migration schema-marker and curiosity-store reads against regular-file-to-FIFO replacement races using no-follow, nonblocking and close-on-exec opens with descriptor validation. Bounded schema-marker reads to 16 KiB and added targeted FIFO race regression tests. Static review only; tests not run. No builds, browser checks, deployments or GitHub Actions.
- December 20, 2026: audited channel-wide conversation continuity storage. Fixed a FIFO replacement race by opening the bounded digest with no-follow, nonblocking and close-on-exec flags before descriptor validation; added a targeted race regression test. Static review only; tests not run. No builds, browser checks, deployments or GitHub Actions.
- December 20, 2026: audited viewer conversation history and digest persistence. Hardened history/summary opens with no-follow, nonblocking and close-on-exec flags plus descriptor revalidation; removed redundant pathname chmod operations after atomic publication because temporary descriptors are already assigned owner-only permissions. Added FIFO replacement-race regression coverage for both readers. Static review only; tests not run. No builds, browser checks, deployments or GitHub Actions.
- December 20, 2026 code audit — network allowlist storage: fixed a filesystem TOCTOU gap in `network_access.py`. The previous reader checked `is_symlink()` and then called `Path.read_text()`, and the writer performed pathname-based chmod/replace operations after a separate check. Reads now pin the application-data directory and allowlist file with `O_NOFOLLOW`, verify a regular file, enforce a 16 KiB bound and exact schema; writes create a random exclusive 0600 temporary file relative to the pinned directory, fsync it, atomically replace the destination relative to that same directory, and fsync the directory. Added tests for symlink rejection, oversized and extra-field payloads, and file permissions. Static review only; tests not run. No builds, browser checks, deployments or GitHub Actions.
- December 20, 2026: corrected the hardware-mode help regression assertion to inspect the owning HTML help text rather than `app.js`; diagnostic 10 remains classified as addressed in the historical report. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected further historical test contracts for current UI module ownership, event guidance dependencies, nested hardware snapshots, Streamer.bot capability refresh, setup snapshot locking and viewer-delete optimistic concurrency/content type. Removed addressed diagnostics 1 and 6–13 from `test-results/failures.txt`; retained unresolved diagnostics 2–5 and 14. Tests not run; this is not a fresh test result. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: strengthened the event catalog regression contract to require `notifyEventSettingsChanged()` after updating subscription JSON and before filtering. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected remaining stale dashboard UI contracts for responsive header CSS, app.js dashboard startup ordering, sidebar CSS/workspace persistence ownership, event subscription change notification, and the minimal external-script error-reporting bootstrap. Removed all 53 diagnostics from the historical `test-results/failures.txt` snapshot after matching them to current source/test corrections; replaced them with an explicit stale-report/verification caveat. Tests not run; no builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: isolated the empty-model-overrides profile API test from ambient `MODEL_FILE` selection, matching the other profile/config import fixtures. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected the SSE snapshot event test assertion to match the actual newline-terminated event frame. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected the concurrent duplicate-event regression test so its generator mock remains active until the blocked worker enters inference. Production event-worker behavior unchanged. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: isolated profile and configuration import API fixtures from ambient `MODEL_FILE` overrides so model-aware hardware validation does not depend on the host's configured GGUF. Production validation unchanged. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected the authenticated SSE regression test to read the `event: snapshot` line before the JSON `data:` line. Production event-stream framing unchanged. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: added the required `reset_keys: []` field to the event subscription/cooldown bulk-settings API regression request. Production validation unchanged. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: updated static configuration transaction tests for the current snapshot-lock hierarchy across profile apply, config import, migrations, hardware, model selection/removal, character profile and settings mutations. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: added the required `expected_enabled` baseline to emergency-stop API test requests so the regression test reaches the intended typed-confirmation authorization check. Production behavior unchanged. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected the viewer-memory API regression test to include the complete six-field optimistic-concurrency baseline for a new viewer record. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected the stream-context clear API test mock to return a mapping, matching the endpoint's response merge contract. Production behavior unchanged. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: aligned dashboard startup polling contracts with token-or-LAN `hasDashboardSession()` state and settings-search focus contracts with reduced-motion-aware scrolling. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected cgroup telemetry test mocks to use `autospec=True` when their side effects inspect `Path.name`, restoring the bound `Path` argument. The reported missing resource counters were caused by mock binding, not a production parser defect; parser behavior unchanged. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: aligned the live-dashboard UI contract with the current bot-activity panel and checked the dashboard API request in `app.js`, where it is implemented. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: aligned event-catalog bulk-listening and Events & reactions UI contracts with the current change-event implementation, React-preference preservation behavior, navigation markup, and safe reaction-guidance property updates. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected dashboard header/search contracts for current topbar layout and z-index 200 dropdown ownership, migrated global-search assertions to the current metadata-only ranked search implementation, and scoped inline-notice CSS checks to the notice rules rather than unrelated modal backdrop styles. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: updated stale sidebar/navigation and Streamer.bot UI contracts for the current six workspace categories, dynamic unique link/panel equality, saved workspace restoration, responsive primary-tab layout, capability refresh options/polling, and current section/header markup. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: aligned the Advanced Settings read-only/pending-reset accessibility contract with the composed `aria-describedby` description list. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected setup action accessibility contracts to reference their dedicated help text, moved model-download guidance checks to `model-manager.js`, and recognized the intentionally non-announcing GPU telemetry status (`aria-live="off"`). Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: narrowed the dashboard announcement contract to allow direct text updates for the character-guidance and viewer-retention editor-local validation/dirty-state fields; shared runtime announcements remain helper-backed. Tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected UI contracts for intentional native confirmation during unsaved Basic-mode navigation and moved model-download help assertions to the owning `model-manager.js` module. Test-only corrections; tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: aligned three dashboard UI contract checks with current production markup and behavior: hardware refresh validation/source boundary, character import button attributes, and the LocalCast AI header element. Test-only corrections; tests not run. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026: corrected dashboard test-harness cache-buster normalization to strip `?v=...` from asset URLs and aligned the global-search stacking contract with `settings-search.css` (z-index 200). Tests not run. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026: aligned the empty-model-overrides profile-apply regression test with the current preview/fingerprint/confirmation transaction. Both preview fingerprints are carried into apply, preserving stale-profile and stale-configuration rejection. Tests not run. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026: migrated two stale dashboard UI contract checks to the current source layout: hardware refresh is asserted in app.js using its current options signature, and settings-search focus behavior is bounded by the current result-rendering boundary. No tests/builds/browser checks/deployments/GitHub Actions run.

- December 20, 2026 failure-report follow-up: updated the Advanced Settings read-only help contract to validate the canonical per-setting dedicated-workspace label and fallback rather than a hard-coded Streamer.bot tab. Tests not run; the supplied failures.txt is a historical snapshot. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2 failure-report follow-up: token-authentication tests now explicitly set token mode, and static dashboard asset checks ignore cache-busting query values while still validating asset paths/order. The supplied diagnostic report predates prior migrations and is not a current test result. Tests not run. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2 follow-up: aligned direct-reply routing, invalid PP-check handling, viewer editor baselines, event-reaction settings schema and prompt-draft concurrency history assertions with current production contracts. Tests not run. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2 failure-report follow-up: retired desktop-only test modules were replaced with explicit retirement coverage; evaluation harness mocks now target the correct HTTP client; UI contract setup includes all modular dashboard assets; command, viewer-memory, direct-reply and settings tests were migrated to current API contracts. No production safety checks were relaxed. Tests not run; the supplied report predates these changes. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2 failure-report follow-up: migrated viewer-memory tests to the required expected-record baseline and aligned Streamer.bot command-reply assertions with the current display/command-context contract. Production validation and concurrency semantics are unchanged. Static review only; tests not rerun. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2: added deterministic coverage for concurrent duplicate event dispatch while the first worker waits for the inference lock. The in-flight guard rejects the second worker before model generation, and the first worker releases its reservation after proceeding. Also corrected test placement so the existing unknown-catalog-event guidance test is discoverable by unittest. Tests were not executed. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2: added deterministic coverage for activating the durable global emergency stop while an event reaction is generating. The real delivery interlock blocks the Streamer.bot request, preserves the sent counter and releases in-flight state. Live operator acceptance and storage fault injection remain open; tests were not executed. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2: added regression coverage for the runtime live-output gate closing during event-reaction generation. The real outbound boundary rejects delivery after `stream_live` clears, with no SendMessage request or sent-counter increment and with in-flight state released. OBS reconciliation timing and provider acceptance remain open; tests were not executed. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2: added regression coverage for Streamer.bot connection loss during event-reaction generation. The reconnect lifecycle invalidates the session/live gate, blocks the outbound request, leaves the sent counter unchanged and releases the in-flight reservation. Provider/socket timing and other live-state acceptance remain open; tests were not executed. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2: added a controlled regression for event-reaction permission revocation during model generation. Revoking the master switch and removing the event from React before delivery now has explicit coverage proving no outbound send occurs and the in-flight reservation is released. Other live-state races and provider delivery remain open; tests were not executed. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2: added deterministic regression coverage for per-event cooldown and identical-reaction in-flight suppression. Both denied paths are verified not to start an inference worker and to emit the expected diagnostic. Real-time scheduling, concurrent worker races, queued setting changes, late permission revocation and connected provider delivery remain open; tests were not executed. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2: added production headless-runtime regression coverage for event-reaction dispatch denial when master permission, saved On/listening, saved React/response, Streamer.bot connection, or live-output gate requirements are not met. Inference is stubbed to ensure denied events do not enter model generation. Cooldown timing, permission changes during inference, connected delivery and live provider acceptance remain open; tests were not executed. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2: extended the synthetic Streamer.bot fixture replay into the production headless event handler in Offline test mode. Added coverage for runtime event accounting, duplicate suppression, distinct same-timestamp bursts and lifecycle-event isolation from real stream state/outbound effects. Live provider acceptance, connected permission/cooldown dispatch and chat inference remain open; tests were not executed. No builds/browser checks/deployments/GitHub Actions.

- December 20, 2026 V1.2: added a versioned, sanitized Streamer.bot event fixture corpus covering chat, follow, subscription, cheer, raid, stream online/offline, OBS scene changes, duplicate deliveries, ordered bursts and malformed envelopes. Added isolated in-memory packet-dispatch replay coverage and fixture secret-hygiene checks. Runtime routing, permissions, cooldown/deduplication, inference and outbound-effect verification remain separate open work; the suite was not executed. No builds/browser checks/deployments/GitHub Actions.
- December 20, 2026 V1.2: fixed a parse-time JavaScript syntax error in the Companion saved-character inventory refresh. The function awaited the API response but had lost its `async` declaration, preventing the dashboard app script from loading. Restored the asynchronous function declaration and advanced the app asset cache key to `20261220-356`. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- December 20, 2026 V1.2: hardened the saved-character library refresh contract. The client now rejects malformed response envelopes and entry shapes, duplicate/invalid IDs, invalid metadata, unsupported timestamps and impossible calendar/clock values before replacing the visible inventory or revision map. Advanced the app asset cache key to `20261220-355`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- December 20, 2026 V1.2 follow-up correction: fixed double-escaped digit and plus tokens in the saved-character deletion acknowledgement timestamp regex. The prior pattern rejected valid UTC timestamps in populated inventories; the corrected expression matches canonical UTC timestamp characters consistently with the existing mutation validator. Advanced the dashboard app asset cache key to `20261220-354`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- December 20, 2026 V1.2 saved character deletion acknowledgement fix: the Companion character-library delete handler previously accepted any response with the requested `deleted_id`, an array-valued `characters` field and no remaining matching ID. Added strict validation of the exact response envelope and the complete bounded remaining inventory, including canonical unique IDs, exact entry fields, trimmed/bounded metadata and valid UTC timestamps. Malformed submitted acknowledgements now enter the existing uncertain-outcome reconciliation path. Advanced the dashboard app asset cache key to `20261220-353`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- December 20, 2026 V1.2 character profile/library save reconciliation fix: the active character-profile save workflow previously ignored the response from its follow-up saved-library update and accepted a subsequent inventory refresh as confirmation. It now validates the backend `{id, characters}` acknowledgement with the existing strict validator, requiring the exact selected character ID, a complete bounded/unique canonical inventory and metadata matching the submitted profile before refresh. Malformed or mismatched submitted acknowledgements enter the existing uncertain-outcome reconciliation path without undoing the separately confirmed active-profile save. Advanced the dashboard app asset cache key to `20261220-352`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- December 20, 2026 V1.2 saved configuration profile lifecycle audit: reviewed the complete profile editor and `config_profiles.py`/`webapp.py` contract, including templates, current-settings capture, JSON import/export, revision-guarded update/duplicate/delete, draft-preserving uncertain-outcome reconciliation, preview fingerprints, exact apply confirmation, locked server-side profile re-read, apply acknowledgement and independent post-apply read-backs. Confirmed dirty-draft transitions use the shared confirmation helper with rejection handling and editor/selection snapshot revalidation. No additional source defect identified and no runtime code changed. Filesystem, concurrency, malformed-payload, response-loss, partial-reconciliation and browser/assistive-technology acceptance remain deferred; static source review only, no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- December 20, 2026 V1.2 backup schedule storage boundary: hardened schedule reads with no-follow/nonblocking/close-on-exec descriptor flags, regular-file verification and a 64 KiB plus sentinel read bound before JSON parsing. Existing defaults and strict schema validation are preserved; filesystem fault-injection and concurrent save/worker acceptance remain deferred. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- December 20, 2026 V1.2 persisted settings storage boundary: hardened settings loading with a no-follow, nonblocking, close-on-exec descriptor, regular-file verification and a 4 MiB plus sentinel read cap. The atomic writer now applies mode 0600 through the open temporary-file descriptor rather than its pathname. Existing validation and atomic replacement are preserved; filesystem fault-injection and concurrent-write acceptance remain deferred. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.\n\n- December 20, 2026 V1.2 global settings-search accessibility and privacy lifecycle audit: reviewed metadata-only cross-workspace indexing, hidden/disabled filtering, advanced-mode reveal, safe result rendering, keyboard/ARIA state, focus management and shortcut exclusions. No source defect identified and no code change was required; keyboard, screen-reader and browser acceptance remain deferred. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.\n\n- December 20, 2026 V1.2 usage-analytics file read boundary: replaced the analytics store's check-then-open symlink guard and unbounded JSON read with a no-follow, close-on-exec, nonblocking descriptor open, regular-file verification and a 1 MiB plus sentinel read cap. Existing missing-file defaults, schema validation and counter normalization are preserved. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- December 20, 2026 V1.2 setup-state bounded descriptor read: hardened the first-run completion marker against blocking special-file opens and unbounded JSON input. The reader now opens nonblocking without following symlinks, verifies the opened descriptor is a regular file, caps accepted input at 64 KiB plus a sentinel byte, and preserves strict schema/UTC timestamp validation. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- December 20, 2026 V1.2 Prompt Laboratory post-mutation refresh ownership: the draft-list refresh rejected every call while `promptDraftMutationInFlight` was true, but create/update/restore/delete handlers awaited that refresh from inside the mutation wrapper. Consequently, successful writes and uncertain-outcome reconciliation could never refresh the canonical list; the UI reported refresh failure despite the mutation lock being correctly held. `refreshPromptDrafts` now accepts an explicit mutation-owner refresh flag, and only the owning mutation handlers use it. Ordinary refreshes remain excluded during mutations, and the single-flight refresh guard remains authoritative. This restores canonical list/version reconciliation after success, conflict and uncertain outcomes without releasing the editor lock early. Dashboard app cache key advanced to `20261220-351`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Advanced Settings per-setting runtime-default reset controls now follow the same refresh/save exclusion as group resets. They are disabled during inventory refresh, restored from the current read-only/saving state in the refresh `finally` path, and guarded against direct/programmatic invocation during an active operation. Dashboard app cache key advanced to `20261220-350`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Advanced Settings inventory validation now checks semantic type integrity as well as field presence: only backend-supported `bool`, `str`, `int` and `number` tags are accepted; values/defaults must match their declared type; numeric bounds must be finite and ordered; integer values must be safe integers. Both normal refresh and uncertain-save read-back share this validation. Dashboard app cache key advanced to `20261220-349`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Follow-up to Advanced Settings inventory validation: aligned the shared validator with every field emitted by backend `settings_inventory()`, requiring apply mode, default, options, nullable numeric bounds and dedicated-editor routing metadata as well as the previously checked fields. Missing/mistyped metadata is rejected consistently during normal refresh and uncertain-save read-back. Dashboard asset cache key advanced from `20261220-347` to `20261220-348`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Hardened Advanced Settings uncertain-outcome reconciliation: the read-back path previously trusted records after checking only key and `is_set`. A shared inventory validator now enforces unique keys and the complete editor/help/apply/restart/saved-state record shape for both normal refresh and post-submission canonical read-back, preventing malformed records from becoming a trusted baseline. Draft and pending reset preservation are unchanged. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Re-audited the Advanced Settings bulk-save acknowledgement contract against the earlier Work Package D gap. The current editor validates exact changed/reset keys, exact apply-info coverage and canonical mode descriptions, derives the restart-key set, and requires the exact affected-service map before announcing success; malformed acknowledgements remain on the uncertain-submission reconciliation path. Closed the stale source-level finding; delayed-response, malformed-payload, response-loss and concurrency acceptance remain deferred. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.\n- Strengthened Configuration Overview consumption-map validation to require exact canonical mode descriptions, rejecting stale/fabricated apply timing and unsupported legacy modes while preserving setting coverage, runtime comparison and restart-service checks. App asset cache key advanced to `20261220-347`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.\n- Strengthened Advanced settings bulk-save acknowledgement validation: every changed/reset key must have the exact canonical apply-mode description, and restart-required keys plus their affected service map must match the backend contract, including model reload targeting the llama.cpp inference service. App asset cache key advanced to `20261220-346`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.\n- Applied `box-sizing:border-box` to the shared input/select/textarea padding rule so width-constrained controls (including Advanced settings fields and event-catalog filters) include padding and borders inside their declared width instead of extending beyond grid/card tracks. CSS cache key advanced to `20261220-143`. Static source review only; no tests/builds/browser/device validation/deployments/GitHub Actions.
- Applied a shared responsive sizing rule to dashboard textareas (`width:100%`, `min-width:0`, `max-width:100%`, border-box) so JSON, prompt and other multi-line editors remain within their workspace/card at narrow and multi-column widths. Existing specialized sizing and touch-target rules remain intact. CSS cache key advanced to `20261220-142`. Static source review only; no tests/builds/browser/device validation/deployments/GitHub Actions.
- Clarified personality preview and Prompt Laboratory input workflows, including local-only preview output, transient sample messages, A/B comparison consistency and the separate steps to save or activate a prompt. Associated persistent help with the preview and candidate textareas using `aria-describedby`; no preview or persistence behaviour changed. Static markup/source review only; no tests/builds/browser/assistive-technology/runtime validation/deployments/GitHub Actions.
- Expanded configuration import/export JSON editor guidance and associated it with the textarea using `aria-describedby`. The help distinguishes generated exports, pasted packages for preview, copy-only behaviour and the replacement scope of applying an import. No export exclusions, safeguards or apply behaviour changed. Static markup/source review only; no tests/builds/browser/assistive-technology/runtime validation/deployments/GitHub Actions.
- Clarified Streamer.bot connection apply timing: Twitch bot login is consumed dynamically for subsequent event-driven replies without a chatbot restart, while a changed WebSocket URL requires a chatbot runtime restart. No defaults or runtime behaviour changed. Static markup/source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Restricted workspace-level settings-search matches to panel title, navigation group and explicit search/description/help metadata. Removed broad rendered-panel-text indexing, which could include dynamic status/output or user-specific content; control-level labels and metadata remain searchable, and live field values remain excluded. Settings-search cache key advanced to `20261220-87`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.\n- Hardened the shared confirmation-dialog fallback: if native `showModal()` throws after partially opening the dialog, the helper now attempts to close it before falling back to `window.confirm()`. Listener cleanup and safe cancellation remain intact. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Audited all seven dynamic input/select/textarea construction branches in `app.js`; generated Advanced settings, continuity-card fields and GPU assignment controls have label/name and description associations. No defaults or runtime behaviour changed; runtime and assistive-technology acceptance remain open.
- Audited all 26 dynamic button-construction sites in `app.js`; generated buttons provide visible text or explicit accessible names, including contextual names for repeated row actions. No runtime behaviour changed; keyboard and assistive-technology acceptance remain open.
- Audited all 160 static dashboard button elements for accessible naming; every button has visible text or an explicit accessible naming attribute. Dynamic runtime controls and assistive-technology acceptance remain open.
- Clarified the shared privacy recommendation: viewer memory and aggregate analytics remain opt-in; enabling viewer memory should use a finite retention period, and `0` explicitly means no time-based expiry rather than immediate deletion. Analytics is separately described as local aggregate metrics without chat text or viewer IDs. Defaults and persisted data are unchanged. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Completed frontend apply-acknowledgement description coverage for the backend-defined `model_reload`, `next_obs_reconciliation`, `next_memory_operation` and `next_analytics_sample` modes. This keeps the shared validator aligned with the canonical backend consumption contract for future and existing editor integrations. Dashboard asset cache key advanced to `20261220-345`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Preserved pre-existing hidden state when releasing Basic/Advanced mode visibility. Advanced-only controls that were already hidden by their owning workspace remain hidden after mode changes or marker removal; the mode synchronizer restores only the visibility state it previously took ownership of. Dashboard asset cache key advanced to `20261220-344`. Static source review only; no tests/builds/browser checks/assistive-technology/runtime validation/deployments/GitHub Actions.\n\n- Corrected shared mutation feedback so an omitted `restart_dependency_services` map is treated as incomplete metadata, not as confirmation that no restart is required. The UI now directs operators to reconcile the owning editor when the service mapping is missing. Dashboard asset cache key advanced to `20261220-343`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.\n\n- Reconciled dynamically managed Basic/Advanced visibility when an element loses its Advanced marker. The synchronizer now tracks visibility it owns and clears only that state, preserving independently hidden controls. Dashboard asset cache key advanced to `20261220-342`. Static source review only; no tests/builds/browser checks/assistive-technology/runtime validation/deployments/GitHub Actions.\n\n- Enforced Basic/Advanced visibility for dynamically rendered controls. A shared synchronizer and MutationObserver now apply the current mode to newly inserted or newly marked `data-config-advanced` controls, closing a gap where asynchronous refresh results could expose Advanced actions in Basic mode. Dashboard asset cache key advanced to `20261220-341`. Static source review only; no tests/builds/browser checks/assistive-technology/runtime validation/deployments/GitHub Actions.\n\n- Isolated Offline Test Mode lifecycle events from retained stream context. They can still exercise optional reaction templates, but no longer leave event labels that could influence later real-stream proactive prompts. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.\n\n- Hardened transcript rotation permissions: validate the active transcript through a no-follow descriptor and apply owner-only mode before rename, rather than chmodding the backup through its pathname after rotation. Append-time permission enforcement remains in place. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Removed the redundant post-replacement pathname chmod from viewer-memory atomic persistence. The temporary file is already owner-only before publication, avoiding a destination-substitution race that could redirect chmod to another file. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Removed a post-replacement pathname chmod from channel-digest atomic writes. The temporary file already receives owner-only permissions through its open descriptor before publication, avoiding a race where destination-path substitution could redirect chmod to another file. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


> December 20, 2026 V1.2 stream-context session-atomicity correction: topic counts and event-context labels were committed under separate runtime-lock acquisitions. A stream-session reset between those acquisitions could clear the old context and then allow the second update—or leave topic counts from the previous generation in the new session. The runtime now sanitizes the optional event label first, then validates the expected session generation and commits topic counts plus event-context metadata together under one lock. A stale event is discarded before either mutation. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 stream-memory event-permission boundary: event-derived topic extraction was previously committed to shared stream topics before the current event On/React permissions were checked. A queued event whose reaction permission was disabled could therefore influence later proactive prompts indirectly even though its event label was excluded. The runtime now rechecks current stream-memory and event permissions after topic extraction but before mutating either topic counts or retained event context; disabled event payloads are discarded as a whole. Chat-derived stream topics and enabled event context retain their existing behaviour. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
> December 20, 2026 V1.2 Offline Test Mode reply-queue permission parity: the final offline-capture boundary now requires the current shared `chat_output_enabled` permission, but reply queue admission still exempted that permission whenever Offline Test Mode was enabled. This allowed addressed messages to enter the queue and consume inference time even though their eventual offline capture was guaranteed to be suppressed. Reply admission now always honours the chat-output master permission, while preserving the intentional emergency-stop exception for Offline Test Mode. This aligns queue admission with the final capture boundary and avoids generating replies that cannot be recorded or delivered. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Offline Test Mode chat-output master-permission parity: the offline-capture helper revalidated session identity and event/proactive feature permissions, but its generic chat-reply path returned allowed without checking the shared `chat_output_enabled` master switch. Because offline capture ran before the ordinary live-output permission gate, disabling chat output while inference was in progress could still record pending replies, event reactions or proactive messages in the offline transcript. The helper now requires the current saved chat-output master permission for every offline-captured output kind, matching the common live-delivery gate while retaining Offline Test Mode's separate emergency-stop simulation policy. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Offline Test Mode event-cooldown parity: the shared offline-capture feature gate rechecked current event On/React permissions but did not reapply the latest per-event cooldown. A cooldown lengthened while inference was running could therefore suppress live delivery yet still record the reaction in the offline transcript. Offline event capture now reads the current cooldown and last successful reaction timestamp at the capture boundary, suppressing the simulated reaction when the newly saved cooldown remains active. This applies to both initial offline capture and a transition into Offline Test Mode during chunked delivery. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Offline Test Mode feature-permission boundary: the shared outbound helper's offline capture branches rechecked the mode and session, but could bypass event-reaction or proactive-feature permissions changed while inference was running. Offline capture now applies the same current-session/connection/activity guard and revalidates the originating feature: event reactions require the master switch plus current On/React state; proactive output requires the feature and stream memory to remain enabled, retained event context to remain permitted, and current quiet-period, cooldown and hourly limits to remain eligible. The checks run for both initial offline capture and a transition to Offline Test Mode between public chunks. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Chat-reply Offline Test Mode session-generation guard: the newly serialized offline-capture path still needed the same session freshness guarantee as public delivery. A Stop/Start or owner context clear during inference could advance the session generation before the reply was captured, allowing stale generated text to enter the new session's offline transcript. Both initial offline capture and a mid-delivery transition into Offline Test Mode now verify the original generation and active connection state under the runtime lock while holding the outbound-effect interlock. Stale remaining output is suppressed instead of being attributed to a later session. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Chat-reply Offline Test Mode delivery-boundary correction: the direct chat-reply path sampled Offline Test Mode after inference but did not serialize transcript capture or recheck the mode inside the public-send interlock. Enabling Offline Test Mode during generation could therefore still allow a public SendMessage, while a stale enabled snapshot could capture output after the mode was disabled. The reply path now checks current saved mode under the outbound-effect interlock before capture and before every public chunk. A transition to Offline Test Mode captures only the unsent remainder; otherwise the current chat-output permission, emergency stop, session/connection identity and destination are checked immediately before sending. Offline replies remain excluded from persistent conversation and viewer history. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Offline Test Mode outbound transition serialization: the outbound helper previously trusted an offline_test argument captured before entering its offline-capture branch. If the owner disabled Offline Test Mode while a response was finishing, a stale true argument could still route that response into the offline transcript after the saved mode had changed. The capture branch now enters the shared outbound-effect interlock, reloads durable settings, and captures only if Offline Test Mode is still enabled. If it was disabled while waiting, the message continues through the ordinary live-delivery permission, emergency-stop, stream-state and connection checks. This preserves the no-public-output guarantee while making the saved mode transition authoritative. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Event-reaction Offline Test Mode transition correction: the event worker previously captured Offline Test Mode at initial dispatch and reused that stale value after inference. Its final permission gate also applied the emergency-stop veto unconditionally, despite the established pre-inference policy allowing explicitly enabled Offline Test Mode to capture simulated reactions without public output. The delivery decision now uses the latest saved Offline Test Mode value, and applies the emergency-stop veto only when public/live operation is active. On/React and master event-reaction permissions remain required, and the outbound send boundary still decides whether output is captured or publicly delivered. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Event-reaction cooldown history consistency: successful event reactions previously updated the cooldown timestamp only when the cooldown value captured at initial dispatch was positive. If an operator enabled a cooldown while inference was running, the delivery boundary could honour the new cooldown but the completed reaction would fail to establish the timestamp needed to enforce it on the next event. The runtime now records the monotonic completion time for every successfully delivered or Offline Test Mode-captured event reaction, independently of the current cooldown value. The current configured cooldown alone determines whether that timestamp suppresses a later reaction, so enabling a cooldown after a prior reaction has a valid baseline. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Event-reaction cooldown inference-boundary correction: an event worker may wait behind another inference after its initial cooldown check. If the per-event cooldown is lengthened or a prior reaction completes during that wait, the worker should not spend model time on a reaction that is already ineligible. After acquiring the inference lock and refreshing current settings, the worker now recalculates the current event cooldown against the latest successful-reaction timestamp and skips inference when the window remains active. The existing delivery-boundary cooldown check remains authoritative for changes made during generation. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Event-reaction inference apply-boundary correction: an event reaction could wait behind an addressed chat inference while event-reaction permission, On/React selections, Offline Test Mode or stream state changed. The delivery boundary already rechecked current permissions, but stale settings could still trigger unnecessary inference and use outdated personality/prompt configuration. The event worker now refreshes durable settings after acquiring the inference lock, rechecks generation, current master and per-event On/React gates, emergency-stop and stream-state eligibility, then generates using that current settings snapshot. The final delivery checks remain authoritative for changes made during generation. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Queued-reply inference apply-boundary correction: after a reply entered the bounded queue, it could wait behind another inference while personality, prompt, context, retention or other `next_inference` settings changed. The queue-insertion refresh alone did not guarantee those later settings were consumed by the inference that eventually started. `_generate_and_send()` now reloads persisted settings only after acquiring the inference lock and passes that current snapshot into prompt construction and inference. Thus queued work consumes the latest saved inference configuration at the actual inference-start boundary, while the queue-capacity and admission checks remain at event/queue insertion. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Reply-queue consumption-boundary correction: `_queue_reply()` previously enforced `max_pending_replies`, `chat_output_enabled` and `offline_mode` using the settings snapshot captured earlier while parsing/enriching the incoming chat event. A save made before queue insertion could therefore be missed even though queue insertion is the next-message/next-event boundary. The producer now reloads durable settings immediately before applying those gates, calculates the current backlog limit, and stores that current snapshot with the queued reply so subsequent inference begins from the latest available configuration. Existing emergency-stop and session-generation serialization, plus atomic queue-size/insert handling, remain intact. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Stream-memory topic-limit apply-boundary correction: `_remember_stream_context()` now refreshes persisted settings after topic extraction and rechecks that stream memory remains enabled before mutating retained context. It applies the latest `stream_memory_max_topics` limit on every accepted stream-context event, including event-only updates, rather than only when a chat message contributed topics. This means a newly reduced limit is enforced at the next stream-context event and disabling memory during extraction prevents that pending update. Existing topic ranking, generation guard and 1–50 bound are preserved. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Event deduplication-window apply-boundary correction: the runtime previously stored an expiry computed using the window active when each event arrived. A later save that lengthened the window could therefore fail to suppress a duplicate that should still be inside the newly configured window; shortening it could leave an old duplicate reservation active too long. The bounded in-memory ledger now stores each event's monotonic observation time and evaluates/prunes prior entries using the latest window on the next event, matching the declared `next_event` consumption boundary. Stable event identity, disabled-deduplication behavior and the 5,000-entry cap remain unchanged. Static source-flow review only; no tests, builds, browser checks, runtime validation or deployments performed; no GitHub Actions used.

> December 20, 2026 V1.2 Event-reaction cooldown delivery-boundary recheck: re-read the latest per-event cooldown and last successful reaction timestamp inside the outbound-effect interlock immediately before the first public chunk. A cooldown lengthened while a reaction is being generated now suppresses that pending reaction when the previous successful delivery is still inside the new window; shortened or disabled cooldowns are honoured. The check is limited to the first chunk so one multi-chunk reaction is not blocked by its own delivery. Static source review only; no tests, builds, browser or runtime validation performed.\n\n> December 20, 2026 V1.2 Proactive outbound-interlock enforcement: repeated the quiet-period, cooldown and rolling hourly-cap eligibility check inside the shared outbound-effect lock, using the latest durable settings immediately before each Streamer.bot send request. This closes the remaining gap between the post-inference check and the actual public side effect: a settings save that wins the interlock can now suppress the pending proactive message before delivery. The earlier post-inference check remains as an inexpensive preflight; this locked check is authoritative. Static source review only; no tests, builds, browser or runtime validation performed.\n\n> December 20, 2026 V1.2 Proactive delivery-boundary limit recheck: re-evaluated the latest saved quiet period, cooldown and hourly cap after inference and immediately before public delivery. Settings tightened while a proactive response is being generated now suppress that pending message rather than relying only on the limits captured before generation. The recheck also refreshes the rolling one-hour send window and uses current queue/activity state. Static source review only; no tests, builds, browser or runtime validation performed.\n\n> December 20, 2026 V1.2 Stream safeguards apply-boundary guidance: added a visible explanation beside the canonical save control distinguishing the three event-consumed settings (deduplication, deduplication window and temporary topic limit) from the three proactive-check settings (quiet period, cooldown and hourly cap). The guidance states that saving does not replay an event, interrupt inference already running or immediately send a proactive message. This aligns the editor's plain-language timing with the backend apply metadata and runtime read points. Static source review only; no tests, builds, browser or runtime validation performed.

> December 20, 2026 V1.2 Configuration Overview state glossary follow-up: expanded the read-only glossary with `Restart pending`, `Desired vs applied hardware` and `Next operation`. The definitions distinguish saved startup changes from the still-running service, saved hardware intent from the inference service's reported applied profile, and future consumption boundaries from work already in progress. This closes a terminology gap in the existing saved/pending/applied/running model without claiming that the overview itself performs an apply or restart. Dashboard app asset cache key advanced to `20261220-340`. Static source review only; no tests, builds, browser or runtime validation performed.

> December 20, 2026 V1.2 Configuration Overview terminology: added a read-only state glossary distinguishing persisted Saved values, unsaved Draft/Pending edits, submitted Applied configuration, the configuration actually held by a Running service, blank per-model Inherited overrides, and Reconcile as status comparison rather than a save/apply/restart. The definitions explicitly avoid treating a successful apply submission as proof of live consumption and reinforce the separate consumption-boundary map. Dashboard app asset cache key advanced to `20261220-339`. Static source review only; no tests, builds, browser or assistive-technology validation performed.

> December 20, 2026 V1.2 GGUF download-start response reconciliation: audited both repository-file and direct-URL download starts. The start endpoints could return successfully with a malformed/missing download snapshot; the renderer retained the previous display and announced invalid status, but the start handlers did not read back canonical download state. The renderer now reports whether a snapshot was accepted, and both start paths perform a status read-back when the successful start response lacks a valid snapshot. Feedback explicitly preserves the server-accepted start outcome and distinguishes an invalid follow-up snapshot from a failed/lost start acknowledgement; operators are told to refresh status before starting another download. Model Manager asset cache key advanced to `20261220-149`. Static source-flow review only; no tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 GGUF download-cancellation acknowledgement correction: reviewed the Model Manager cancellation flow and found that it treated a failed follow-up status read as though the cancellation acknowledgement itself were uncertain, even after the cancel endpoint had returned successfully. The handler now records server acceptance separately from the subsequent status refresh. A successful cancellation response remains explicitly confirmed if rendering or reading the refreshed download status fails; the operator is directed to refresh status before taking further action. Only a missing/failed cancellation acknowledgement uses the uncertain-submission read-back path. Model Manager asset cache key advanced to `20261220-148`. Static source-flow review only; no tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 GGUF partial-download cleanup outcome correction: audited the Model Manager's stale partial-file cleanup flow and found that it conflated a confirmed deletion with a later inventory-refresh failure. Once the server had returned the exact-path `removed=true` acknowledgement, a failed follow-up refresh entered the generic uncertain-submission branch and could incorrectly imply that deletion itself was unconfirmed. The editor now records the exact deletion acknowledgement separately; if only the subsequent inventory refresh fails, it reports deletion as confirmed and asks for an inventory refresh before further cleanup. Genuine lost/malformed deletion acknowledgements still use canonical inventory read-back and retry-safety guidance. Model Manager asset cache key advanced to `20261220-147`. Static source-flow review only; no tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 runtime-control uncertain-outcome feedback correction: reviewed the shared start/stop/clear runtime-control workflow against the dashboard API helper's actual submission contract. The API helper already distinguishes pre-submission failures, explicit 4xx rejections and submitted requests with uncertain outcomes, but `runRuntimeControl()` collapsed every error into “<operation> failed,” which could falsely tell an operator that a destructive stream-context clear or runtime transition did not happen after a lost acknowledgement. The shared runtime-control renderer now preserves the submission boundary: unsubmitted operations are described as not started, explicit client rejections as rejected, and submitted non-4xx failures as unconfirmed with instructions to refresh runtime status and inspect saved data/logs before retrying. Dashboard app cache key advanced to `20261220-338`. Static source-flow review only; no tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 allowlisted-action apply-boundary correction: traced the action-settings editor, shared `next_action` apply metadata and runtime execution path. The runtime initially checked the cooldown before waiting for `OUTBOUND_EFFECT_LOCK`, but re-read only Offline Test Mode, the global action switch and the allowlist at the actual outbound-effect boundary. A cooldown edit made while a request waited for that lock could therefore be bypassed by that already-queued request, contrary to the declared next-action boundary. The runtime now re-reads and validates the current 1–3600 second cooldown immediately before sending, and rechecks elapsed time against the preceding completed/attempted action. A newly lengthened cooldown blocks the queued request; a shortened cooldown is honoured. Pre-send rejection restores the prior reservation through the existing rollback path. Static source-flow review only; no tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 viewer-retention editor apply/concurrency audit: traced the canonical Viewer profile & retention editor from its loaded saved-value/presence baseline through bulk-save submission, backend validation, runtime consumer and exact apply metadata. Confirmed the save carries the expected persisted-value and `is_set` baseline, stale-editor conflicts refresh canonical state without replacing the draft, uncertain submitted outcomes trigger read-back, and success requires the exact `next_memory_operation` contract. The backend enforces the 0–3650 day range and reads the current retention value at each viewer-memory read, so the declared next-memory-operation boundary matches the consumer. No defect was found; no source behaviour changed. Static source audit only; no tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 analytics apply-boundary feedback correction: traced the analytics preference save through its exact `next_analytics_sample` apply metadata and runtime consumer. The dedicated success announcement incorrectly said the running runtime simply reads the current setting, omitting the declared sample boundary and failing to clarify that existing aggregate records are unchanged. The message now states that new collection is consumed at the next analytics/inference sample and that existing records are unaffected. Dashboard app cache key advanced to `20261220-337`. Static source-flow review only; no tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 OBS IPv6 endpoint correction: static tracing of the OBS endpoint validator and WebSocket client found that unbracketed IPv6 literals were accepted by settings validation but interpolated directly into `ws://host:port`, producing an invalid WebSocket URL. The client now normalizes valid bracketed or unbracketed IPv6 literals to URL bracket syntax and rejects malformed colon-containing hosts before opening the socket. DNS names and IPv4 endpoints retain their existing URL form. Static source review only; no tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 OBS stream-state freshness correction: when OBS host configuration is cleared or cannot be loaded, the runtime now invalidates a previously OBS-WebSocket-derived `live`/`offline` state, clears the live flag and timestamp, and returns to `unknown` while waiting for Streamer.bot lifecycle events. Streamer.bot-derived state is preserved because those events remain authoritative. The existing reconciliation revision also invalidates any older in-flight OBS query. This prevents a status confirmed against a previous OBS endpoint from being presented as current after OBS reconciliation is disabled. Static source review only; no tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 OBS consumption-boundary correction: traced the canonical Connections editor through its host/port save, optional credential save and `/api/v1/obs/reconcile` request into the runtime's one-shot OBS query. The previous setting-application description incorrectly claimed saving never triggers an immediate query and implied that connected runtimes wait for reconnection. It now documents the actual boundary: the editor schedules reconciliation after save when the runtime is connected; when disconnected, the saved settings are consumed on the next Streamer.bot connection/reconnection. This remains a status reconciliation, not proof of a successful OBS connection test. Static source review only; no tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 assigned-GPU recommendation follow-up: a subsequent static source review caught a malformed docstring introduced in the preceding recommendation change and removed a duplicated GGUF-size predicate. Corrected both. The same review found hardware warnings still measured VRAM from the first detected GPU; warnings now use the complete, valid VRAM inventory for the saved assigned-device set and are suppressed when the inference backend is CPU-only or assigned-device inventory is incomplete. Recommendation input handling also ignores non-string UUID entries during estimation so canonical payload validation can return the intended validation error instead of failing while building a set. No tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 hardware recommendation correction: model-aware GPU-layer estimates previously used the first detected GPU’s VRAM, even when the operator had assigned a different device or multiple devices. Recommendations now use only the explicitly assigned GPU UUIDs, reserve at least 1536 MiB or 20% of each selected device’s reported VRAM, and combine the remaining budgets for the approximate layer estimate. The dashboard calculates against the saved assignment; hardware validation calculates against the submitted assignment. Updated the Hardware guidance and settings inventory to explain the per-device estimate and its limitations. Static source review only; no tests, builds, browser checks or runtime validation performed.

> December 20, 2026 V1.2 settings-search documentation correction: reconciled the inventory contract with `web/assets/js/settings-search.js`. Search indexes labels, identifiers, associated descriptions/help metadata and static workspace explanatory text; it does not read live control values. Corrected the inventory's inaccurate claim that populated values were indexed and documented the distinction between inactive workspace panels (searchable) and controls hidden within a panel (excluded), plus disabled-fieldset filtering. No runtime behaviour changed. Static source/documentation review only; per-control metadata coverage and browser/privacy acceptance remain open.

> December 20, 2026 V1.2 event-catalog announcement lifecycle follow-up: moved the debounced search announcement timer to module scope and cancel it whenever the subscription catalogue is re-rendered. This prevents a delayed match count from an old catalogue/filter view being announced after a capability refresh or category-visibility change has replaced that view. Search filtering remains immediate, with the 350 ms settled-count announcement and immediate explicit-filter announcements preserved. Event-subscriptions asset cache key advanced to `20261220-17`. Browser and screen-reader acceptance remain open.

> December 20, 2026 V1.2 event-catalog search announcement refinement: filtering remains immediate while typing, but the live-region result count is now debounced by 350 ms so assistive technology receives the settled match count rather than a new announcement for every keystroke. Explicit source and enabled-only filter changes still announce immediately. Pending announcements are cancelled when a newer filter state supersedes them. Event selection, saved settings and subscription semantics are unchanged. Event-subscriptions asset cache key advanced to `20261220-16`. Browser and screen-reader acceptance remain open.

> December 20, 2026 V1.2 live telemetry chart accessibility: host CPU/DRAM and per-GPU SVG charts now expose a concise accessible summary containing the latest plotted percentage, observed minimum/maximum and sample count for the visible 30-second window. When no live samples exist, the chart description says so rather than exposing an empty graphic with an uninformative label. Existing visible current-value/status text, freshness gating, graph history and rendering are unchanged. Dashboard-live asset cache key advanced to `20261220-88`. Static source review only; browser and screen-reader acceptance remain open.

> December 20, 2026 V1.2 global settings-search keyboard and accessibility audit: reviewed the combobox/listbox markup and `settings-search.js` end to end, including global indexing across inactive workspaces, exclusion of hidden/disabled/Basic-mode Advanced-only controls, privacy-safe metadata-only matching, result deduplication/limit/status, active-descendant selection, Up/Down/Home/End/Enter/Escape/Tab handling, slash-shortcut IME/modifier/text-entry guards, Advanced-mode reveal, disclosure opening, reduced-motion scrolling and focus transfer. Confirmed result indices remain aligned with enabled rendered options, the empty-result option is excluded from active navigation, and result activation returns focus to the owning control or workspace heading. No source defect identified. Cross-browser keyboard, screen-reader announcement, focus visibility and mobile acceptance remain open; this audit does not close Work Package G.

> December 20, 2026 V1.2 downloaded-model library lifecycle audit: reviewed inventory refresh, next-startup selection concurrency, destructive removal confirmation/reconciliation, both download entry points, download reservation, worker completion/cancellation, source-bound partial handling, checksum/size verification and atomic publication. Confirmed the removal/download race correction serializes deletion with active download state and that the reviewed nested lock order has no reverse acquisition in the download/selection paths. No further source defect identified. Runtime concurrency, filesystem fault-injection, running-versus-next-startup model identity and browser/assistive-technology acceptance remain open.

> December 20, 2026 V1.2 downloaded-model removal/download race correction — traced the model-library remove handler against `start_model_download()` and its background worker. Removal previously held only `SETTINGS_LOCK`, while download status transitions and progress/finalization are serialized by `MODEL_DOWNLOAD_LOCK`; consequently, an operator could remove a GGUF while its download worker was writing or finalizing the same target. The remove route now acquires `MODEL_DOWNLOAD_LOCK`, rejects removal while a download is `downloading` or `cancelling`, and then acquires `SETTINGS_LOCK` for the existing active-model check and safe deletion. This preserves serialization with model selection and prevents concurrent deletion of a live download target. Static source/lock-order inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 inference hardware apply acknowledgement correction — traced the confirmed host-side llama.cpp recreation endpoint and its post-apply snapshot. The frontend previously treated any desired/applied objects and any boolean restart flag as a successful apply acknowledgement, even if the returned applied profile did not match the saved profile or the endpoint still reported pending changes. Added strict success-response validation against the exact desired profile captured before submission: both returned desired and applied configurations must contain exactly the seven canonical fields and match that saved profile, `restart_required` must be exactly false, and optional command output must be text. Any incomplete or inconsistent response now follows the existing canonical hardware read-back path and cannot be announced as a confirmed apply. Dashboard app cache key advanced to `20261220-336`. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 hardware desired-state save acknowledgement correction — traced the Hardware editor's optimistic `expected_desired` request through `save_hardware_settings()` and `hardware_dashboard_snapshot()`. The frontend previously treated any truthy `desired`/`applied` objects and a boolean restart flag as confirmation, even if the returned desired profile differed from the submitted values or its apply/restart metadata was missing or contradictory. Added strict acknowledgement validation for the exact seven-field desired profile, submitted GPU assignment, applied-state object, explicit-apply/already-applied mode and canonical description, restart-required key list, and exact llama.cpp dependency mapping. Invalid acknowledgements now use the existing uncertain-outcome canonical hardware read-back path; the server's saved state is not falsely announced as matching the submitted draft. Dashboard app cache key advanced to `20261220-335`. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 configuration-import apply acknowledgement correction — traced the import preview, transactional backend apply response and frontend submitted-outcome reconciliation. The successful import path previously checked only the imported flag, checkpoint filename, restart boolean and a structurally valid summary. It did not validate the backend's `configuration_import` apply metadata, duplicated restart-key list or dependency map, and it did not ensure the acknowledged summary exactly matched the reviewed preview. Added strict validation of the exact preview summary, checkpoint field, derived `manual_apply`/`next_consumption` mode, canonical backend-generated description, restart-required settings and affected-service map. Invalid acknowledgements now enter the existing canonical preview/read-back recovery rather than being announced as confirmed. Dashboard app cache key advanced to `20261220-334`. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 saved-configuration profile apply acknowledgement correction — reviewed the profile preview/apply contract across `web/assets/js/app.js` and the `/api/v1/profiles` backend. The preview already validates the profile identity and fingerprints, but the successful apply path previously accepted only `applied`, the profile name and a valid summary. It did not verify the returned `apply_info`, `restart_required_settings` or `restart_dependency_services`, so a malformed/incomplete apply-boundary acknowledgement could be announced as confirmed. Added strict validation of the exact profile name, canonical summary, derived `manual_apply`/`next_consumption` mode and exact backend-generated description, restart-key list and service dependency map. Invalid acknowledgements now enter the existing submitted-outcome preview/read-back reconciliation instead of being presented as success. Dashboard app cache key advanced to `20261220-333`. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 model-specific inference override apply-acknowledgement correction — traced both save and clear/reset mutations through the model-manager client and `/api/v1/models/parameters` backend response. The backend returns canonical parameter values plus `apply_info`, `restart_required` and `restart_dependency_services`, but the client previously validated only the returned model identity and parameter map. A malformed or incomplete apply-boundary acknowledgement could therefore be presented as a confirmed save/reset. Added one strict mutation-response validator shared by save and reset: exact submitted model and parameter snapshot, exactly one `model_parameters` apply-info entry with the canonical `next_inference` description, an empty restart-required list and an empty non-array dependency map. Invalid acknowledgements now enter the existing canonical read-back path while preserving editor values. Model-manager cache key advanced to `20261220-146`. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 stream-settings concurrent-save and uncertain-outcome audit — reviewed the event-subscription/reaction editor and stream-safeguard/proactive editor from dirty-state calculation through validation, optimistic `expected_values`, exact changed-key/apply-metadata acknowledgement, successful submitted-snapshot baseline advancement, preservation of edits made during an in-flight save, HTTP 409 handling and canonical settings read-back. Confirmed that each editor advances its concurrency baseline from the acknowledged submission on success, while uncertain outcomes replace the saved baseline with canonical server values without overwriting the current editor draft. Apply timing remains split correctly between transport subscription reconnect, next matching event/queue operation and next proactive eligibility check. No concrete defect identified; no runtime code change was made. Static source-flow inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 next-startup model-selection lifecycle audit — traced downloaded-model inventory refresh, selection-baseline establishment, preservation of a picker draft during refresh, optimistic `expected_selection` mutation, exact selection acknowledgement, stale-write conflict handling, uncertain-outcome inventory read-back and the separate model-override refresh. Confirmed that an unverified inventory disables selection/removal, stale concurrent writes preserve the operator's draft while adopting the canonical saved baseline, and a successful selection is explicitly next-startup only (the running model is not restarted). Model-selection drafts and model-parameter drafts are both represented in the global pending-editor registry; in-flight model operations block mode/navigation transitions. No concrete source defect identified, so no runtime code change was made. Static source-flow inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 Basic-mode hidden-draft safeguard audit — traced the Advanced-to-Basic transition against the actual workspace markup and the pending-editor registry. Confirmed that each mixed-mode workspace with editable Advanced-only drafts has an explicit label-to-panel mapping (personality/defaults, character profile, stream safeguards, hardware allocation, backup schedule and viewer deletion target); wholly Advanced workspaces are guarded by their panel-level marker. The model-library panel's Advanced-only controls are immediate destructive operations rather than editable drafts, while model selection and inference overrides remain visible in Basic mode, so its intentionally empty draft-label mapping is appropriate. The transition checks in-progress operations before hiding controls and preserves draft values in memory after confirmation. No source defect identified; no runtime code changed. Static source/markup comparison only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 cross-workspace pending-editor registry audit — reviewed `pendingConfigurationEditorEdits()` against the canonical editor inventory and the page-exit/configuration-mode guards. Confirmed explicit dirty-state coverage for personality/defaults, offline mode, analytics, Streamer.bot and OBS connections, network allowlist, character guidance/profile/continuity, viewer notes and retention, model identifier/timeout/selection/overrides, stream subscriptions/safeguards, guarded actions, Prompt Laboratory, central permissions, hardware tuning, configuration profiles, Advanced Settings and backup scheduling. Also confirmed that in-flight saves, refreshes, previews, imports, mutations and system operations are represented by the shared busy-state guard, while the before-unload handler blocks navigation when the registry reports pending work. No missing editor registration or source defect was identified in the reviewed registry; this is source-level coverage evidence, not proof of every editor's internal dirty-state calculation or browser navigation behaviour. No runtime code changed. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 Runtime comparison single-source consistency — removed the separately maintained restart-pending calculation. The backend now builds the saved-versus-startup comparison from the authoritative two-key startup set, then derives `runtime_restart_pending_settings` directly from those comparison rows. This prevents the pending list and displayed value pairs from drifting when a restart-bound setting is added or its effective saved value changes. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 Bot-login apply-boundary presentation cleanup — completed the follow-through after `bot_login` was reclassified as `next_event`: Advanced settings metadata still populated its `restart_service` label using a stale hard-coded key list, and the Configuration Overview's healthy-state explanation still claimed bot login was part of the startup comparison. The service label now derives from the authoritative `SETTING_RESTART_KEYS` set, and the overview description names only event subscriptions and the effective WebSocket endpoint. Frontend cache key advanced to `20261220-332`. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 Runtime restart-comparison whitelist follow-up — after reclassifying `bot_login` as a next-event setting, found one stale frontend response-validator whitelist that still accepted it as a pending restart key. Removed `bot_login` from the only permitted runtime restart-pending key set. The validator now requires pending keys to be a subset of the two authoritative startup comparison keys (`stream_url`, `stream_events_json`), while preserving exact comparison coverage and pending-value consistency. Frontend cache key advanced to `20261220-331`. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 Bot-login consumption-boundary correction — traced `bot_login` from the connection editor through persisted settings and the runtime event handler. The runtime reads the current saved bot login when processing each chat event; it is not captured as a startup-only value and does not require a reconnect. Reclassified it from `runtime_restart` to `next_event`, removed it from restart dependencies and the runtime startup comparison, and retained exact startup comparison for the effective WebSocket URL and event subscription transport configuration. Updated the connection editor's apply acknowledgement and success guidance, Configuration Overview's expected comparison keys, and the settings inventory. This separates bot identity filtering (next event) from transport/subscription state (runtime reconnect) instead of falsely reporting a pending restart. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 Configuration Overview runtime-state reconciliation audit — reviewed the saved-settings snapshot, runtime startup capture, effective Streamer.bot WebSocket endpoint resolution, restart-pending calculation, service dependency map, setting-consumption groups and frontend response validation/rendering as one cross-workspace state flow. Confirmed that the runtime snapshot records only non-secret startup-bound values; environment-overridden endpoints are compared using the effective URL actually loaded, not the saved placeholder; the pending-key list is derived from exact saved-versus-loaded comparisons; and the client rejects duplicate/missing comparison keys, inconsistent pending lists, unsupported consumption modes, incomplete setting coverage and incorrect restart-service mappings before replacing the displayed overview. No source defect was identified in this flow, so no runtime behaviour was changed. The roadmap's broader exact live read-back acceptance remains open for settings consumed at later inference/event/message/action boundaries; this audit does not claim those operations have already consumed new values. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 Analytics preference apply-acknowledgement fix — the aggregate-analytics enable/disable control now validates the backend apply metadata before confirming a preference change. `usage_analytics_enabled` must return the exact one-key apply-info entry with mode `next_analytics_sample` and canonical description `Controls collection at the next analytics/inference sample; it does not change existing records.` Restart metadata must remain empty. Invalid acknowledgements use the existing canonical analytics refresh/read-back path, preserving the checkbox's verified saved state and avoiding false success feedback. Frontend cache key advanced to `20261220-329`. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 Character-guidance apply-acknowledgement fix — the dedicated character-guidance editor now validates the backend apply metadata before confirming its save. `custom_instructions` must return the exact one-key apply-info entry with mode `next_inference` and canonical description `Takes effect on the next model inference request.` The existing exact changed-key check, optimistic concurrency, uncertain-outcome canonical read-back and draft preservation remain intact; malformed or incomplete apply metadata cannot produce a false save confirmation. Frontend cache key advanced to `20261220-328`. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 Viewer-memory retention apply-acknowledgement fix — the dedicated viewer-retention editor now validates the backend apply metadata before confirming its save. `viewer_memory_retention_days` must return the exact one-key apply-info entry with mode `next_memory_operation` and the canonical description `Takes effect on the next memory read, write or retention operation.` The existing changed-key check, optimistic concurrency, uncertain-outcome canonical read-back and draft preservation remain intact; malformed or incomplete apply metadata can no longer produce a false success message. Frontend cache key advanced to `20261220-327`. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 20, 2026 V1.2 Action safety settings apply-acknowledgement fix — the action allowlist and cooldown editor now validates the backend's complete apply metadata before confirming its submitted settings. Both `action_allowlist_json` and `action_cooldown_seconds` must report `next_action`, with the exact canonical description: `Takes effect before the next allowlisted action is considered or executed.` The shared validator enforces exact apply-info coverage, canonical mode/description pairs, and the empty restart-required/dependency metadata expected for these non-restart settings. Invalid acknowledgements follow the existing submitted-outcome canonical read-back path, preserving the editor draft and avoiding false save confirmation. Frontend cache key advanced to `20261220-326`. Static source review only; no tests/builds/runtime validation performed.

> December 20, 2026 V1.2 Streamer.bot connection apply-acknowledgement fix — the connection editor now validates the backend's complete apply metadata before confirming its three submitted values. `stream_url` must report `runtime_restart`; `bot_login` must report `next_event`; `send_platform` must report `next_message`. This historical entry is updated to reflect the later December 20 runtime-consumption audit, which established that bot login is read dynamically for each event and does not require a reconnect. The shared validator now recognizes the backend's canonical `next_message` description and enforces exact apply-info coverage, canonical mode/description pairs, the exact restart-required keys, and the `chatbot runtime` dependency map. Invalid acknowledgements use the existing submitted-outcome settings read-back recovery and preserve newer editor drafts. Frontend cache key advanced to `20261220-325`. Static source review only; no tests/builds/runtime validation performed.

> December 20, 2026 V1.2 Personality and response-defaults apply-acknowledgement fix — the 20-field personality/response editor now validates the backend's complete apply metadata before accepting the submitted settings as saved. Personality, consent-prompt, generation and response fields must report `next_inference`; the legacy global context target `num_ctx` must report `model_suitability`; and `max_pending_replies` must report `next_event`. Validation requires exact key coverage, canonical `{mode, description}` entries and descriptions, the exact restart-required list, and the matching dependency map. Invalid or incomplete acknowledgements enter the existing submitted-outcome canonical read-back path, retaining the editor draft and avoiding false save confirmation. Frontend cache key advanced to `20261220-324`. Static source review only; no tests/builds/runtime validation performed.

> December 20, 2026 V1.2 Stream safeguards and proactive-limits apply-acknowledgement fix — the six-setting stream-behaviour editor now validates the backend's complete apply metadata before accepting a submitted snapshot as saved. Event deduplication, deduplication window and temporary stream-memory topic limits must each report `next_event`; proactive quiet period, cooldown and hourly limit must each report `next_proactive_check`. Exact key coverage, canonical `{mode, description}` entries and descriptions, an empty restart-required list, and an empty restart-dependency map are required. Invalid or incomplete acknowledgements follow the existing submitted-outcome canonical settings read-back path while preserving the editor draft. Frontend cache key advanced to `20261220-323`. Static source review only; no tests/builds/runtime validation performed.

> December 20, 2026 V1.2 Event subscription and reaction settings apply-acknowledgement fix — the event-settings bulk editor now validates the backend's complete apply metadata before adopting the submitted editor snapshot as saved. Exact coverage is required for all four submitted keys: Streamer.bot subscriptions must report `runtime_restart` with the canonical reconnect/restart description, while response-event selection, reaction guidance and cooldowns must report `next_event` with the canonical event/queue description. The validator also requires the exact restart-required key list and chatbot-runtime dependency map. Missing, extra or inconsistent metadata enters the existing submitted-outcome canonical settings read-back path; the draft remains protected. Frontend cache key advanced to `20261220-322`. Static source review only; no tests/builds/runtime validation performed.

> December 20, 2026 V1.2 Model identifier and inference-timeout apply-acknowledgement fix — the dedicated model-identifier and inference-timeout editors now validate the complete single-setting `setting_apply_metadata()` contract before adopting the submitted value as their saved baseline. The shared validator requires exact one-key `apply_info` coverage, exact `{mode, description}` entry shape, the backend's canonical `model_reload` or `next_inference` mode and description, an empty `restart_required` array, and an empty non-array `restart_dependency_services` map. Incomplete or inconsistent metadata follows each editor's existing submitted-outcome canonical read-back path, preserving its draft and preventing misleading apply guidance. Frontend cache key advanced to `20261220-321`. Static source review only; no tests/builds/runtime validation performed.

> December 20, 2026 V1.2 Central Permissions apply-acknowledgement fix — the six-switch Central Permissions editor now validates the complete `setting_apply_metadata(permission_keys)` response before adopting its submitted values as the saved baseline. It requires exact coverage of all six keys, exact `{mode, description}` entries, the backend-defined consumption mode for each permission (`next_message`, `next_event`, `next_action`, `next_proactive_check`, or `next_memory_operation`), canonical non-empty descriptions, an empty `restart_required` array, and an empty non-array `restart_dependency_services` map. Incomplete or inconsistent metadata enters the existing submitted-outcome canonical read-back path, preserving the editor's draft instead of announcing an authoritative save. Frontend cache key advanced to `20261220-320`. Static source review only; no tests/builds/runtime validation performed.

> December 20, 2026 V1.2 Offline Test Mode apply-acknowledgement fix — the dedicated Offline Test Mode editor now validates the complete backend `setting_apply_metadata(["offline_mode"])` contract before adopting the submitted checkbox value as its saved baseline. It requires the exact one-key `apply_info` envelope, exact `{mode, description}` entry, `next_message` consumption mode, non-empty canonical description, empty `restart_required`, and an empty non-array `restart_dependency_services` map. Missing or inconsistent metadata now enters the existing submitted-outcome canonical read-back path and keeps the editor from treating the response as confirmed. Frontend cache key advanced to `20261220-319`. Static source review only; no tests/builds/runtime validation performed.

> December 20, 2026 V1.2 Advanced Settings apply-metadata acknowledgement fix — the bulk settings editor now requires the `apply_info` map to cover exactly every changed/reset key, validates each entry's exact `{mode, description}` schema and supported consumption mode, and requires `restart_required` plus `restart_dependency_services` to match the restart modes and backend service mapping exactly. Changed/reset/restart key arrays are also checked for duplicates and exact membership. A malformed or incomplete apply contract now follows the existing submitted-outcome reconciliation path instead of being announced as a confirmed save. Frontend cache key advanced to `20261220-318`. Static source review only; no tests/builds/runtime validation performed.

> December 20, 2026 V1.2 Advanced Settings bulk-save acknowledgement audit — reviewed the shared Advanced Settings editor's inventory baseline, draft/reset capture, expected-value compare-and-save, submitted-request boundary, exact changed/reset key acknowledgement, conflict and uncertain-outcome read-back, draft preservation, and lock restoration against `/api/v1/settings/bulk`. The audit identified a remaining acknowledgement gap: after confirming `saved`, `changed_keys` and `reset_keys`, the editor accepts the response without validating the required `apply_info`, `restart_required` and `restart_dependency_services` metadata returned by `setting_apply_metadata()`. A malformed or inconsistent metadata envelope can therefore be presented as authoritative restart/apply guidance even though the saved values themselves were accepted. This is recorded as an open Work Package D correction; the next implementation slice should validate exact touched-key coverage, apply metadata entries, and restart/service consistency before reporting save success. No source changes in this audit. Static source review only; no tests/builds/runtime validation performed.

> December 20, 2026 V1.2 canonical-editor lifecycle audit — Aggregate Analytics preference: reviewed the analytics enabled toggle across report loading, saved-baseline establishment, busy-state exclusion, per-key optimistic compare-and-save, exact successful acknowledgement, 409 conflict handling, uncertain-submission read-back and preservation of the last valid report. Cross-checked the `/api/v1/analytics` read path and `/api/v1/settings` mutation handler: the report exposes the saved preference, the client does not enable mutation until that baseline is known, the server compares the expected value under `SETTINGS_LOCK`, and conflict/uncertain outcomes refresh the canonical report before advising a retry. Analytics history deletion remains a separate confirmed operation and is not conflated with disabling collection. No additional source defect identified in this bounded review. Browser concurrency, response-loss and malformed-payload acceptance remain deferred; no tests/builds/runtime validation performed.

> December 20, 2026 V1.2 saved-character UTC acknowledgement validator correction — Follow-up source inspection caught an over-escaped digit pattern in the new saved-character inventory timestamp validator. The pattern matched a literal backslash sequence rather than the backend's canonical ISO UTC timestamps, so otherwise valid create/update/import acknowledgements could be misclassified as unconfirmed. Replaced it with a correctly escaped strict UTC timestamp parser and explicit calendar/time component round-trip checks, rejecting normalized impossible dates. Dashboard app cache key advanced to `20261220-317`. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 saved-character library acknowledgement contract — Strengthened the Companion → saved-character library mutation and load response handling. Create, update and import acknowledgements now require the exact response envelope, a bounded complete inventory with exact per-entry fields, unique canonical IDs, valid UTC timestamps and a matching target record; the target name and description must match the submitted profile after canonical normalization. Saved-character load now uses the same strict canonical profile normalizer as active-profile refresh/save, validates the complete version history and exact apply/restart metadata envelope, and compares read-back against normalized profile data. This prevents a partial or malformed inventory acknowledgement from being accepted as a successful library mutation. Dashboard app cache key advanced to `20261220-316`. Static source review only; malformed-response, response-loss, concurrency and browser acceptance remain deferred.

> December 20, 2026 V1.2 canonical-editor contract fix — Character profile save now validates the complete canonical profile returned by the backend, normalizes it using the same trimming, whitespace and duplicate-list rules as `character_profile.py`, and requires it to match the submitted snapshot. It also validates the returned version-history entries before advancing the saved baseline. The canonical response becomes the optimistic-concurrency baseline; if no newer edits were made during the request, the editor adopts the canonical values, while edits made in flight remain untouched as a draft. Refresh uses the same strict profile normalizer. This prevents a whitespace-normalized save from leaving a stale raw expected baseline that would cause the next save to conflict. Dashboard app cache key advanced to `20261220-315`. Static source review only; response-loss, malformed-acknowledgement, concurrent-edit and browser acceptance remain deferred.

> December 20, 2026 V1.2 follow-up — Completed the Character Continuity contract repair discovered after introducing the structured card editor. The POST save and reset handlers now validate desired and expected card-object lists with the canonical curiosity-store schema, normalize them identically to persisted records, and compare the normalized expected object list under the continuity lock before mutation. This removes the prior string-only baseline check that rejected structured cards. Added responsive card-grid, fieldset, label, keyword-help and active-toggle styling; bumped the stylesheet cache key. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 implementation — Character continuity now uses a structured card editor instead of the incompatible newline textarea. The UI renders topic, notes, comma-separated keywords and active state for each card, supports adding/removing cards (maximum 20), preserves stable card IDs, and sends canonical five-field objects for save, optimistic concurrency and reset. Refresh/read-back and mutation acknowledgements validate the exact object schema; unconfirmed saves and resets reconcile against canonical read-back while preserving newer drafts. Existing cards remain owner-curated and do not trigger inference until normal prompt matching. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 canonical-editor contract audit — Character continuity (Companion → curiosity cards): the editor currently models saved cards as newline-delimited strings, and its refresh/read-back validators require `continuity.interests` to contain strings. The canonical store and runtime contract instead require card objects with `id`, `topic`, `notes`, `keywords` and `active`; the POST handler also validates `expected_interests` as strings before comparing it with the object list returned by the store. Consequently, existing non-empty stores cannot pass the optimistic baseline comparison, and the editor's string payload cannot satisfy the canonical card schema. Save, refresh and reset are therefore contract-incompatible. No source change made in this audit; the follow-up must replace the lossy line editor with a card-aware editor/serialization contract and validate exact canonical card objects end-to-end. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 viewer conversation prompt-text normalization: flattening whitespace alone still preserved Unicode bidirectional override/isolate characters and non-whitespace C0/C1 controls in viewer-authored excerpts. Those invisible formatting controls could make prompt/log text render in a misleading order or carry hidden control bytes. The shared excerpt normalizer now removes bidi controls and C0/C1 controls before whitespace flattening, covering both persisted history and digest content. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 viewer conversation retention-policy boundary: history and digest readers previously returned early for missing files before validating retention_days, and append could return early for empty content without validating the policy at all. Centralized strict integer/range validation and apply it before filesystem or empty-content shortcuts, making invalid retention settings fail consistently whether or not a viewer has stored history. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 viewer conversation timestamp and append-boundary validation: constrained restored timestamps to the supported non-negative epoch range and required string roles before append-time set membership. This prevents malformed timestamps from distorting digest chronology and ensures invalid unhashable roles are rejected through the normal validation path. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 curiosity-card privacy filter alignment: the owner-curated continuity-card validator blocked email/URLs, a small set of credential/contact terms and nothing for long numeric identifiers. Compared with the established viewer-note and channel-digest privacy boundaries, it could still retain obvious API/access tokens, phone-like digit sequences and several sensitive personal-data categories. Expanded the card validator to reject those credential, contact, sensitive-data and long-numeric patterns consistently before persistence or prompt-context use. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 viewer conversation prompt-boundary hardening: viewer-controlled display names and chat excerpts are interpolated into prompt context. Persisted role values were also checked for set membership without first requiring strings, so malformed JSON containing an array/object role could raise an uncaught TypeError. The history and digest readers now require string roles, accept only absent-or-boolean pin state, reject excerpts beyond their writer bounds, sanitize display labels to one plain-text line, and flatten chat excerpts to prevent embedded newlines from forging adjacent speaker/context lines. New writes apply the same display/content normalization. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 channel digest prompt-boundary hardening: persisted and newly appended speaker labels were interpolated directly into prompt context. A crafted label containing line breaks or control/punctuation characters could escape the intended speaker/excerpt presentation and imitate additional prompt instructions. Speaker labels are now normalized to plain alphanumeric/space/underscore/hyphen text, whitespace-collapsed and capped at 60 characters on both write and read. The reader also rejects persisted excerpts longer than the writer's 200-character limit instead of silently truncating them. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 channel digest version-type validation: the persisted channel digest reader compared its schema version to integer 1 using equality alone. In Python, JSON boolean true compares equal to integer 1, so a malformed document with a boolean version could pass the version gate. The reader now requires a non-boolean integer version exactly equal to 1 before accepting the digest envelope. Static source review only; malformed-file and recovery acceptance remain deferred.

> December 20, 2026 V1.2 persisted-settings load/save boundary audit: reviewed `runtime_settings.py` from JSON parsing through dataclass construction, enum/range normalization and atomic persistence. Confirmed unknown keys are ignored; oversized JSON integers are rejected without aborting the whole document; booleans are not accepted as integers; floating-point settings require finite values; enum and numeric values fall back to declared defaults when invalid; GPU identifiers are constrained; and writes use a same-directory temporary file, restrictive file mode, atomic replacement and temporary cleanup. No additional source defect was identified in this bounded audit. Static source review only; malformed-file, permission and interrupted-write acceptance remain deferred.

> December 20, 2026 V1.2 transcript writer identity-bound consistency: user transcript content previously interpolated the original username even though the separate username field was normalized to 100 characters. An unusually long display name could therefore consume the content budget and produce a record whose visible identity differed from its canonical username field. The writer now builds user content from the same bounded username value stored in the record, and normalizes login once before serialization. The final content remains capped at 1,000 characters. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 transcript timestamp integer-overflow guard: the transcript writer and restore decoder checked `math.isfinite()` before applying the supported timestamp range. Python can raise `OverflowError` when `math.isfinite()` receives an extremely large integer, so malformed persisted input or a direct helper caller could escape the intended reject/skip path. Both boundaries now compare against the finite supported range first and call `math.isfinite()` only for in-range numeric values. Static source review only; no tests or runtime validation performed.

> December 20, 2026 V1.2 transcript restore record validation: the prompt-history decoder previously trusted any JSON object with a supported role and string content, even when its persisted timestamp was missing, non-finite, boolean, negative or outside the supported date range; it also silently truncated overlong content and allowed caller-supplied limits above the intended 200-message bound. Restored context now requires a valid bounded timestamp and non-empty content no longer than the writer's 1,000-character limit, rejects malformed input types, and clamps the requested result count to 200. Corrupt records are skipped rather than injected into prompt context. Static source-flow review only; corrupted-file and runtime recovery acceptance remain deferred.

> December 20, 2026 V1.2 transcript write timestamp integrity: the shared chat-history entry builder accepted arbitrary timestamp values and passed them directly to JSON serialization. Although the runtime supplies `time.time()`, the helper is also the boundary used to shape persistent transcript records; non-finite, boolean, negative or out-of-range values could create records that cannot be consistently read by the dashboard timeline. The builder now accepts only finite non-boolean numeric Unix timestamps within the supported JavaScript Date range, normalizes accepted values to float, and declines to create invalid entries. Static source-flow review only; malformed-clock and persistence acceptance remain deferred.

> December 20, 2026 V1.2 viewer fact-provenance timestamp bounds: backend viewer-memory loading accepted NaN, infinity and timestamps outside JavaScript's representable Date range because it checked only numeric type and non-negativity. The dashboard already requires finite timestamps within 0–8,640,000,000,000 seconds; backend validation now enforces the same bound, safely converts oversized integers, and rejects non-finite values before storing provenance. This prevents malformed persisted facts from leaking into API responses that cannot be represented consistently by the inspector. Static backend/client contract review only; persistence-corruption and browser acceptance remain deferred.

> December 20, 2026 V1.2 viewer fact-provenance response validation: the Companion inspector validated individual fact values but accepted oversized fact inventories, extra/missing provenance fields, an unrelated returned user ID, and arbitrary profile object contents. It now requires the exact requested user ID, validates the six supported profile fields with backend-matching list/string bounds, caps provenance at 200 entries, and requires the exact seven-field provenance schema with bounded timestamps, source text and confidence. Invalid data is rejected before replacing the currently displayed inspector results. App cache key advanced to `20261220-313`. Static comparison with `ViewerMemory.parse_viewer_memory()` and the `/api/v1/viewer-facts` response only; runtime/browser acceptance remains deferred.

> December 20, 2026 V1.2 historical viewer-digest mutation acknowledgement: the dashboard previously treated any successful HTTP response as confirmation for pin, unpin, edit or delete, even though the endpoint returns the canonical updated `items` list. The client now validates the complete returned item schema and exact expected list length; pin/unpin/edit must match the requested item fields at the submitted index, while delete must remove exactly one item. Missing, malformed or contradictory acknowledgements enter the existing submitted-outcome refresh/reconciliation path and are not announced as confirmed. The loaded digest card must also still contain the submitted index before a mutation is sent. App cache key advanced to `20261220-312`. Static client/backend contract review only; response-loss and browser acceptance remain deferred.

> December 20, 2026 V1.2 viewer-profile deletion acknowledgement: the owner-managed viewer deletion client previously rejected only an explicit `success: false` response. The backend's canonical contract is `{deleted: true, viewers, apply_info, restart_required, restart_dependency_services}`; a malformed truthy response with no `deleted` flag could therefore be treated as confirmed and remove the record from the local UI. The client now requires `deleted === true`, a non-array viewer inventory object, and absence of the exact deleted user ID from that returned inventory before applying local deletion. Any malformed or contradictory submitted response follows the existing canonical read-back/reconciliation path; no deletion is reported as confirmed on an incomplete acknowledgement. App cache key advanced to `20261220-311`. Static client/backend contract review only; response-loss, malformed acknowledgements, concurrent deletion and browser acceptance remain deferred.

> December 20, 2026 V1.2 prompt-draft mutation acknowledgement consistency: Prompt Laboratory create previously accepted any truthy draft ID; update and version restore accepted any integer version without checking the returned draft ID or whether the version advanced exactly once. A malformed or mismatched acknowledgement could therefore be announced as a successful mutation for the selected draft. Create now requires a canonical 12-character lowercase-hex ID and initial version 1. Update and restore require the exact selected draft ID and the precise next safe-integer version; restore also requires `restored: true`. Invalid submitted acknowledgements enter the existing list-refresh reconciliation path rather than being reported as success. App cache key advanced to `20261220-310`. Static client/backend contract review only; response-loss, malformed acknowledgements, concurrent editors and browser acceptance remain deferred.

> December 20, 2026 V1.2 next-startup model selection acknowledgement: the model picker compared `(result.selection || "")` with the submitted path. When the operator intentionally cleared the selection (`submittedPath === ""`), a truthy but malformed response with no `selection` field—or a non-string/empty-like value—could pass that comparison and be treated as a confirmed clear. The client now requires a plain response object with its own `selection` property, requires that property to be a string, and compares it exactly with the submitted path, including the empty-string case. Invalid acknowledgements follow the existing submitted-outcome canonical inventory read-back path; the currently running model remains untouched. Model-manager cache key advanced to `20261220-145`. Static client/backend contract review only; malformed acknowledgement, response-loss and browser acceptance remain deferred.

> December 20, 2026 V1.2 backup restore acknowledgement consistency: the restore flow freshly inspects and verifies the selected archive before confirmation, including its manifest-derived `file_count`, but the subsequent restore acknowledgement accepted any non-negative count. A malformed or inconsistent response could therefore be reported as a successful restore even when its count disagreed with the exact archive inspected and confirmed. The client now requires the restored file count to equal the verified inspection count before treating the restore acknowledgement as confirmed; mismatch follows the existing submitted-outcome reconciliation and inspect-before-retry guidance. Dashboard app cache key advanced to `20261220-309`. Static client/backend contract review only; malformed acknowledgement, response-loss and restore acceptance remain deferred.

> December 20, 2026 V1.2 backup creation acknowledgement contract: traced `POST /api/v1/backups` through `create_backup()` and found the dashboard treated any non-empty returned filename as confirmation, even though the backend returns a six-field record containing the UTC creation timestamp, archive size, file count, application-data scope and explicit model-exclusion flag. A partial or contradictory acknowledgement could therefore be announced as a verified recovery point. Added a strict plain-object validator requiring the exact backend field set, canonical archive filename, valid UTC timestamp, positive safe-integer archive size, non-negative safe-integer file count, application-data-only scope and `includes_models: false`. Invalid acknowledgements now enter the existing submitted-outcome inventory reconciliation path instead of reporting success. Dashboard app cache key advanced to `20261220-308`. Static backend/client contract review only; response-loss and malformed-acknowledgement acceptance remain deferred.

> December 20, 2026 V1.2 canonical-editor ledger — automatic backup schedule: completed and recorded the Work Package D lifecycle review for the System → Backup centre schedule editor. Cross-checked the browser editor, `/api/v1/backups/schedule` GET/POST handlers and the scheduler worker. Reviewed exact response shape, dirty and refresh-confirmation snapshots, optimistic compare-and-save, submitted-outcome reconciliation, preservation of edits made during a request, lock ordering, last-run metadata preservation, interval reset semantics and next-cycle application. No additional source defect identified; concurrency, timing, filesystem-failure and browser acceptance remain deferred. The canonical-editor ledger now records this owner explicitly rather than relying only on the earlier narrative audit entry.

> December 20, 2026 V1.2 automatic-backup schedule response contract: the schedule editor's initial load and uncertain-outcome read-back used a strict validator, but a successful save acknowledgement checked only the three editable fields. It could therefore advance the saved baseline and report success for a response with malformed scheduler metadata or unsupported extra fields. The validator now requires the exact five-field backend schedule shape, and the save acknowledgement uses that same validator before advancing the baseline. The timestamp calendar check also now uses explicit Gregorian leap-year arithmetic, avoiding JavaScript's 1900-year `Date.UTC()` adjustment for years 0001–0099. Dashboard app cache key advanced to `20261220-307`. Static backend/client contract review only; malformed-response and browser acceptance remain deferred.

> December 20, 2026 V1.2 event-catalog mobile filter touch target: a responsive override reduced the event-catalog visibility toggle's label row to a 32px minimum height on screens at or below 720px, despite the dashboard's 44px touch-target baseline. The checkbox itself retained its dedicated control sizing, but the surrounding label hit area was unnecessarily short. Raised the mobile label row to 44px while preserving the single-column toolbar layout and checkbox alignment. Stylesheet cache key advanced to `20261220-140`. Static CSS cascade review only; device and touch acceptance remain deferred.

> December 20, 2026 V1.2 event-subscription responsive touch targets: reviewed the Streamer.bot event catalog's source-level responsive rules against the roadmap's practical touch-target requirement. The per-source “Listen to all” and “Stop all” bulk controls had an explicit 31px minimum height, below the 44px target already used elsewhere in the dashboard. Increased their minimum height to 44px, with proportionate padding and a small text-size adjustment; the existing wrapping behaviour at narrow widths is preserved. No subscription selection, confirmation, persistence or reconnect behaviour changed. The app stylesheet cache key advanced to `20261220-139`. Static CSS/markup review only; device-width, pointer and touch acceptance remain deferred.

> December 20, 2026 V1.2 Streamer.bot event-category discovery clarity: the event catalog validator intentionally permits a source with an empty event list, but both category visibility and subscription rendering previously treated that source as a discovered category. This could expose a visibility checkbox for a category with no selectable events and leave an empty source card that filtering immediately hid. Both views now derive their categories from non-empty validated event lists, so visibility controls, source filters, event counts and subscription cards describe the same usable catalog. Empty source lists remain valid backend discovery data and are not treated as malformed. Event-subscriptions cache key advanced to `20261220-15`. Static source review only; live Streamer.bot catalog and browser/assistive-technology acceptance remain deferred.

> December 20, 2026 V1.2 configuration overview model-override schema: cross-checked the browser's Configuration Overview renderer against `configuration_overview()` and `apply_model_parameters()`. The response's model-specific override map is a plain object keyed only by the seven supported inference parameters; each entry contains exactly finite numeric `global` and `effective` values, and entries are emitted only when those values differ. When the override store is unavailable, the backend deliberately returns an empty map with a separate availability flag. The client previously accepted arrays and arbitrary nested values because it checked only for a non-null object, then rendered those entries as if they were trustworthy effective settings. It now rejects array maps, unsupported keys, malformed entry shapes, non-finite/non-numeric values, equal-value entries, and non-empty maps marked unavailable before replacing the last successful overview. Dashboard app cache key advanced to `20261220-306`. Static backend/client contract review only; malformed-response and browser acceptance remain deferred.

> December 20, 2026 V1.2 model-specific override response schema: cross-checked the model-parameter editor's response normalizer against both GET and POST `/api/v1/models/parameters` contracts. The backend returns the supported override map separately from `model`, `context_limit` and apply metadata; its save path accepts only the seven declared model-parameter keys. The client previously silently discarded unknown keys in a returned `parameters` object while accepting the rest as canonical, potentially treating a schema-drifted or malformed response as a complete saved baseline. The normalizer now rejects any unknown override key before updating editor state or reconciling a save. Known nullable/inherited fields and finite numeric values retain their existing handling. Model-manager cache key advanced to `20261220-144`. Static API/source review only; malformed-response and browser acceptance remain deferred.

> December 20, 2026 V1.2 model identifier and inference-timeout editor lifecycle audit: reviewed both canonical Hardware/Models single-setting editors against the shared settings API and the dashboard's pending-editor lifecycle. Confirmed duplicate-save exclusion, bounded input validation, optimistic expected-value writes, request-submission tracking before awaiting acknowledgement, exact submitted-value acknowledgement, independent advancement of the saved baseline, preservation of newer in-flight edits, HTTP 409 canonical baseline refresh without replacing drafts, uncertain submitted-outcome read-back, unknown-baseline lockout after failed reconciliation, and save-state restoration. Cross-checked the contextual help and recommendations: blank model ID remains the single-model default; the 90-second timeout is a workload-dependent starting point with a 5–120 second range and next-inference apply boundary. The editors are included in global pending-edit and in-flight-operation protection. No additional source defect identified in this bounded audit. Static source review only; response-loss, stale-editor, concurrent-edit, browser and assistive-technology acceptance remain deferred.

> December 20, 2026 V1.2 OBS credential revision lifecycle: the OBS editor previously kept its pre-mutation `credential_revision` until the follow-up status refresh completed. If the password save/clear was acknowledged but that refresh failed, the editor could retain a stale optimistic-concurrency token and the old endpoint baseline. The editor now adopts the returned revision and canonical credential-presence/source state immediately after an acknowledged credential mutation, and advances its host/port baseline after their separate acknowledged save. Follow-up refresh remains responsible for full canonical reconciliation. Credential acknowledgements now require a non-empty returned revision. Dashboard app cache key advanced to `20261220-305`. Static source review only; response-loss and live OBS acceptance remain deferred.

> December 20, 2026 V1.2 setup completion UTC suffix correction: source review against `setup_wizard.py::mark_setup_complete()` found the completion timestamp validator's plus-sign alternative had been over-escaped. The backend emits `datetime.now(timezone.utc).isoformat(timespec="seconds")`, which uses `+00:00`; the malformed regular expression accepted `Z` but rejected this canonical backend timestamp, causing valid setup completion acknowledgements to enter uncertain-outcome reconciliation. Corrected the matcher to recognise a literal `+00:00`, preserving UTC-only validation, and advanced the dashboard app cache key to `20261220-304`. Static source review only; no browser/runtime validation performed.

> December 20, 2026 V1.2 setup completion acknowledgement: the setup mutation client previously accepted `{completed:true}` as sufficient confirmation even though the backend's completion response also returns the persisted schema-versioned completion record and UTC completion timestamp. A malformed or incomplete record could therefore be treated as a confirmed mutation until the follow-up checklist refresh exposed a discrepancy. Completion now requires the returned `state` to confirm schema version 1, `completed:true` and a parseable UTC `completed_at`; invalid acknowledgement follows the existing submitted-request reconciliation path and cannot be reported as confirmed. Reopen acknowledgement remains scoped to its documented `{completed:false}` response. Dashboard app cache key advanced to `20261220-303`. Static source review only; response-failure injection and browser/operator acceptance remain deferred.

> December 20, 2026 V1.2 maintenance migration UI lifecycle audit: traced update-status loading, strict migration/backup inventory validation, the known/unknown pending-count gate, typed confirmation, request-submission boundary, exact applied-migration and target-version acknowledgement, required empty pending list, safety-checkpoint metadata validation, post-apply status refresh and uncertain-outcome reconciliation. Confirmed the client does not treat the initial HTTP response alone as sufficient: it validates the completed schema state, then separately refreshes maintenance status; a submitted request with missing/invalid acknowledgement triggers status reconciliation and explicit inspect-before-retry guidance. Cross-checked the existing backend transaction contract: migration and pre-update checkpoint creation/verification share the application-data snapshot lock and coordinated store → schedule → archive lock order. No additional source defect found. Static source review only; migration failure injection, concurrent backup/restore and browser/operator acceptance remain deferred.

> December 20, 2026 V1.2 configuration-mode legacy workspace redirect: Basic-mode switching previously reconstructed the active workspace from raw session-storage keys after already resolving the active panel through the canonical tab aliases and validated saved-panel ownership. A legacy `streamerbot`/`personality`/`memory` tab key or stale panel key could therefore make the post-hide redirect miss the actual Advanced-only panel, leaving the operator on a hidden workspace. The redirect now reuses the already validated `currentWorkspacePanel()` result, keeping draft checks and visibility recovery anchored to the same panel. Dashboard app cache key advanced to `20261220-302`. Static source review only; legacy-session and browser navigation acceptance remain deferred.

> December 20, 2026 V1.2 configuration-mode JavaScript parse blocker: source review found `applyConfigurationMode()` declared `activePanel` twice with `const` in the same function scope: once for the current editor's unsaved-draft/in-flight guard and again for the selected workspace panel used by the Basic-mode redirect. This is an early syntax error that prevents the complete dashboard script from parsing. Renamed the second local to `visibleActivePanel` and updated only its redirect reference; the original draft guard continues to use `activePanel`. Advanced-mode cache key advanced to `20261220-301`. Static source inspection only; no browser/runtime validation performed.

> December 20, 2026 V1.2 first-visit configuration mode regression: a follow-up source audit found the runtime initializer and static document had both drifted back to Basic, contradicting the documented first-visit Advanced default. Restored Advanced as the no-preference default while preserving an explicitly saved Basic or Advanced choice. Updated the root `data-configuration-mode` and initial `aria-pressed` values to Advanced so pre-initialisation visibility and accessibility state agree with the runtime; app cache key advanced to `20261220-300`. Existing saved preferences are unchanged. Static source review only; first-visit and persisted-preference browser acceptance remains deferred.

> December 20, 2026 V1.2 Gregorian year-boundary validation: `Date.UTC(year, month, 0)` applies a legacy 1900-year offset for years 0000–0099. Replaced that day-count calculation in both dashboard activity and host/GPU telemetry timestamp validators with explicit Gregorian leap-year arithmetic, so low four-digit years use the same calendar rules as all other years. Dashboard app and live asset cache keys advanced to `20261220-299` and `20261220-87`. Static source review only; browser/API acceptance remains deferred.

> December 20, 2026 V1.2 dashboard activity timestamp calendar validation: follow-up review found that a regular-expression shape check plus `Date.parse()` can accept normalized impossible calendar dates on some JavaScript engines. Tightened the activity validator to parse timestamp components and validate month/day against the actual calendar (including leap-year length), plus hour/minute/second bounds, before accepting the parsed timestamp. This prevents malformed API entries from being rendered as if their timestamps were valid. Dashboard app cache key advanced to `20261220-298`. Static source review only; browser/API acceptance remains deferred.

> December 20, 2026 V1.2 dashboard activity category clarity: the activity API already supplied a bounded `category` value for event, chat and bot entries, and the dashboard validated it, but the feed omitted it when rendering rows. Added a compact category label beside each activity message, mapping known categories to Event/Chat/Bot and using a neutral Activity fallback for unknown values. Added responsive-compatible badge styling and advanced the app asset cache key to `20261220-297`. Static source review only; browser/device acceptance remains deferred.

> December 20, 2026 V1.2 dashboard activity timestamp validator correction: follow-up review of the new ISO timestamp check found the digit matcher was over-escaped in the JavaScript regular expression, causing valid timestamps to fail validation and the dashboard to retain its previous activity snapshot. Corrected the matcher to recognize the runtime's timezone-qualified ISO timestamp format and advanced the app asset cache key to `20261220-296`. Static source review only; browser/API acceptance remains deferred.

> December 20, 2026 V1.2 live dashboard activity payload validation: aligned the dashboard response validator with `headless_runtime.py::_record_activity()` and its 80-entry snapshot. The client now rejects malformed activity records, non-ISO/unparseable timestamps, messages over 240 characters, categories over 24 characters and arrays larger than 80 entries. Invalid snapshots are rejected before rendering, preserving the previous successful dashboard view. Advanced the app asset cache key to `20261220-295`. Static source review only; device/browser and malformed-response acceptance remain deferred.

> December 20, 2026 V1.2 stream safeguards and proactive-limits editor lifecycle audit: reviewed all six editor controls and the complete save/reconciliation lifecycle, including presence-aware optimistic concurrency, validation bounds, submitted-snapshot handling, newer edits, conflict and uncertain-outcome read-back, and next-save expected-value advancement. Cross-checked the backend safe-setting contract and runtime defaults/load sanitization. No additional source defect found; functional failure-injection and browser/assistive-technology acceptance remain deferred.

> December 20, 2026 V1.2 transcript restore/rotation audit: reviewed bounded transcript policy, active/rotated segment retention and rotation, no-follow reads, regular-file validation, bounded tail decoding, malformed-record filtering, chronological merge and the 200-message prompt limit. No additional source defect found; filesystem fault-injection and restart acceptance remain deferred.

> December 20, 2026 V1.2 stream-context clear/persistence serialization: kept the runtime's reentrant chat-persistence lock held across the complete in-memory reset, queued-reply drain and transcript/digest deletion. This prevents a concurrent new-generation chat message from being written during owner-initiated clearing. Static source review only; concurrency acceptance remains deferred.

> December 20, 2026 V1.2 Companion personality and response-default editor lifecycle audit: reviewed all owned controls and the complete save path, including consent prompts, personality traits, global response defaults, conversation context and queue capacity. Confirmed dirty-state/range validation, preview-save exclusion, optimistic expected-value concurrency, exact acknowledgement, submitted-snapshot preservation, 409 and uncertain-outcome read-back, unknown-baseline lockout and busy-state restoration. Cross-checked backend validation and atomic persistence under `SETTINGS_LOCK`; no additional source defect found. Updated the settings inventory ownership/lifecycle note and the canonical-editor ledger. Functional response-loss, concurrent-edit, preview/save and browser/assistive-technology acceptance remain deferred.\n\n- Event subscription bulk-selection now handles confirmation-dialog failures explicitly: it announces the failure, confirms no checkbox selections changed, and preserves the draft for retry. Event-subscriptions asset cache key advanced to `20261220-14`; browser and assistive-technology acceptance remain deferred.

- Event subscription bulk-action confirmation now accurately describes unsaved listening-selection changes, points to Save event settings and the Streamer.bot reconnect apply boundary, and clarifies that React preferences are unchanged. Event-subscriptions asset cache key advanced to `20261220-13`; browser and reconnect acceptance remain deferred.

- Event subscription bulk-action no-op feedback now describes the current editor selections instead of implying the selected listening state is already live or persisted. It points to Save event settings when selections are unsaved and retains the runtime reconnect apply boundary. Event-subscriptions asset cache key advanced to `20261220-12`; browser and reconnect acceptance remain deferred.

- Event subscription bulk Listen to all / Stop all actions now report that they changed unsaved editor selections, direct operators to Save event settings, and explain that saved subscription changes take effect after the Streamer.bot runtime reconnects. This avoids implying a live subscription change before the draft is persisted. Event-subscriptions asset cache key advanced to `20261220-11`; browser and reconnect acceptance remain deferred.

- Shared mutation failure feedback now uses operation-neutral wording because the global request helper handles both settings saves and other mutations. Pre-submission, conflict/rejection and uncertain-outcome states remain distinct without falsely describing every operation as a settings save; canonical-state reconciliation guidance is preserved. Dashboard app cache key advanced to `20261220-294`; operation-specific failure and browser acceptance remain deferred.

## 2026-12-20
- Shared confirmation dialogs now apply destructive/disruptive styling to discard, replace, overwrite, apply, restart and stop prompts as well as existing destructive verbs. This closes a presentation gap where draft replacement and service-impacting confirmations could look like routine continuations. UI-core cache key advanced to `20261220-80`; browser and assistive-technology acceptance remain deferred.

## 2026-12-20
- Extended the backup audit through archive creation and restore: source descriptors use no-follow regular-file checks, manifests record hashes and sizes, completed archives are validated before atomic publication, restore pins and validates the archive, creates a verified safety checkpoint and retains rollback staging. Added filesystem fault injection, archive tampering, rollback and scheduler metadata-write recovery to the outstanding acceptance list; no source defect was established by static review.

## 2026-12-20
- Audited the automatic-backup schedule editor through the backend scheduler worker, including compare-and-save locking, interval reset semantics, verified backup creation, retention pruning, and restore/snapshot lock ordering. No additional source defect was found; functional concurrency, timing and retention acceptance remain outstanding.

## 2026-12-20
- Network allowlist saves now reconcile the textarea with the backend's canonical CIDR list after a confirmed save, preventing normalized prefixes, duplicates or ordering from appearing as unsaved edits. Any genuinely newer edits made during the request remain preserved. Dashboard app cache key advanced to `20261220-293`; CIDR normalization and in-flight-edit acceptance remain deferred.

## 2026-12-20
- Guarded Streamer.bot action execution now clears its exact typed confirmation when a request was submitted but its outcome is unconfirmed. This prevents the execute control from becoming immediately eligible for an accidental duplicate external action; the operator must inspect Streamer.bot state/history and deliberately re-enter the confirmation. Non-submitted failures still retain the input. Dashboard cache key advanced to `20261220-292`; response-loss acceptance remains deferred.

## 2026-12-20
- Audited Emergency Stop end-to-end across dashboard state loading, confirmation, compare-and-set mutation and backend outbound-effect serialization. Confirmed unknown-state lockout, exact typed confirmation, stale-dashboard conflict handling, uncertain-outcome read-back, persisted state and runtime shutdown on activation. No source defect found; functional and accessibility acceptance remains deferred.

## 2026-12-20
- Audited the Central permissions editor and its backend read/save contract. Confirmed six-switch optimistic concurrency, complete boolean validation, save/refresh mutual exclusion, draft-preserving conflict and uncertain-outcome read-back, and deliberate separation of editable master permissions from the broader read-only permissions summary. No source defect found; functional and accessibility acceptance remains deferred.

- Tightened incoming-raid guidance to require a complete normalized `raid` token, avoiding incidental substring matches while retaining CamelCase names such as `IncomingRaid`; advanced the dashboard asset cache version. Functional catalog acceptance remains deferred.
- Tightened support-event classification so incidental `tip` substrings (for example, `TooltipUpdated`) no longer receive donation thank-you guidance; `tip` must be a complete normalized event token, while provider/donation aliases remain supported. Advanced the dashboard asset cache version. Static source review only; catalog and operator acceptance remain deferred.
- Prevented false-positive Streamer.bot event guidance from substring collisions: `JobStarted` no longer matches OBS production guidance and `ChannelBannerUpdated` no longer matches moderation guidance. Added CamelCase/acronym-aware event tokens for OBS and explicit moderation event identifiers; advanced the dashboard asset cache version. Static source review only; catalog and operator acceptance remain deferred.
- Corrected Streamer.bot event reaction classification: `SubathonStarted` no longer falls into generic subscription thanks, and `SubGift` now receives gift-giver-focused guidance. Kept renewal and gift classification ahead of generic subscription handling; updated the dashboard asset cache key. Static source review only; functional event-catalog acceptance remains deferred.
- Audited Streamer.bot event subscription catalog and category-visibility lifecycle: malformed/duplicate catalog entries preserve the last valid catalog; browser-only visibility preference failures roll back the control; On/React subscription choices remain distinct from local category filtering. No source defect found. Functional malformed-catalog, storage-failure, keyboard and assistive-technology acceptance remain deferred.
- Tightened saved-profile apply-effect validation: `takes_effect` must now exactly match the backend summary's precedence for service restart, selected-model reload, per-model inference-parameter activation or subsequent runtime operations. Contradictory effect guidance is rejected before profile confirmation. Dashboard app cache key advanced to `20261220-287`. Static source review only; malformed-response and browser acceptance remain deferred.\n- Tightened saved-profile apply-summary consistency: every `hardware_changed_keys` entry must also appear in `restart_required_keys`, matching the backend's union-of-hardware-and-restart-dependent-settings contract. Incomplete summaries can no longer omit an inference-service apply requirement. Dashboard app cache key advanced to `20261220-286`. Static source review only; malformed-response and browser acceptance remain deferred.\n- Tightened saved-profile apply-summary key validation: `changed_keys`, `hardware_changed_keys` and `restart_required_keys` now reject whitespace-padded identifiers as well as empty and duplicate entries. This keeps model-reload and affected-service consistency checks bound to canonical setting keys. Dashboard app cache key advanced to `20261220-285`. Static source review only; malformed-response and browser acceptance remain deferred.
- Fixed saved-profile apply-summary validation to recognize hardware-changed keys as llama.cpp inference-service dependencies, matching the backend contract. Valid hardware profile applications are no longer rejected by a validator that incorrectly classified every non-model restart key as a chatbot-runtime dependency. Dashboard app cache key advanced to `20261220-284`. Static source review only; profile hardware-response and browser acceptance remain deferred.
- Tightened saved-profile apply-summary validation: `model_reload_required` must now agree exactly with whether `changed_keys` contains `model`. Contradictory summaries are rejected rather than displayed as complete apply results. Dashboard app cache key advanced to `20261220-283`. Static source review only; malformed-response and browser acceptance remain deferred.
- Fixed shared mutation feedback accepting an explicitly present but empty `apply_info: {}` object as valid apply guidance. Empty maps now produce an incomplete-consumption warning and direct operators to refresh the owning editor and verify the actual apply boundary. Dashboard app cache key advanced to `20261220-282`. Static source review only; response fault-injection and browser acceptance remain deferred.
- Tightened shared successful-mutation apply-guidance validation: every `apply_info` entry must now have a non-empty, trimmed mode and description and a non-empty, trimmed key. Missing/blank metadata is excluded from trusted guidance and reported as incomplete rather than being presented as complete. Dashboard app cache key advanced to `20261220-281`. Static source review only; response fault-injection and browser/screen-reader acceptance remain deferred.
- Audited Streamer.bot runtime startup-snapshot lifecycle: verified resolved custom/default/environment WebSocket endpoint capture, non-secret startup settings, snapshot exposure, stop invalidation and restart replacement. Configuration Overview compares the captured endpoint with the current effective endpoint only while the runtime is running and the full baseline is available; retained historical metadata while stopped is not presented as pending restart. No source defect identified. Static source review only; timing/race/reconnect validation remains deferred; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Updated the Advanced settings inference recommendation to match the documented optional general-chat sampling starting point (temperature 0.7, Top P 0.9, Top K 40, repeat penalty 1.1), explicitly qualifying the values as exploratory rather than runtime defaults or universal advice. Context, output and timeout guidance remains bounded by model and hardware support. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Audited Configuration Overview's persisted-state snapshot boundary, runtime supervisor read, effective Streamer.bot startup URL comparison, pending-restart derivation and setting-consumption groups. Persisted configuration domains remain coordinated under the shared snapshot lock, and runtime comparison is withheld unless the complete startup-setting baseline is available. No additional source defect identified. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Re-audited the OBS connection editor across endpoint saves, credential replacement/clear, reconciliation scheduling, connection tests and uncertain-outcome read-back. Existing endpoint/credential submission boundaries, revision conflicts, pending-draft protection and lock cleanup remain consistent; no additional source defect was identified. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Saved-profile preview and apply summary validation now checks the exact affected service for every restart-required setting, rejecting incorrect or swapped service labels instead of displaying misleading restart guidance. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Shared mutation feedback now cross-checks `restart_required` against per-setting `apply_info`: every setting requiring a service restart/recreation must also carry valid consumption timing metadata. Missing entries are called out explicitly as inconsistent guidance instead of presenting a partial success summary. No backend behaviour changed. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Strengthened Configuration Overview cross-validation so the restart-dependent settings list must exactly match keys classified as `runtime_restart` or `model_reload` in the complete setting-consumption map. Duplicate, missing or extra restart classifications now invalidate the snapshot instead of allowing contradictory saved-setting guidance. No backend behaviour changed. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Tightened Configuration Overview restart-service validation: each restart-dependent key must map to its canonical affected service (`model` to llama.cpp inference service; other restart-bound settings to chatbot runtime). Malformed, swapped or empty service mappings now invalidate the snapshot instead of producing misleading guidance. No backend behaviour changed. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Tightened Configuration Overview consumption-map validation to reject blank and whitespace-padded setting keys, alongside existing type, duplicate and completeness checks. Malformed keys can no longer appear as empty or ambiguous labels in the read-only settings-consumption map. No backend behaviour changed. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Fixed a Configuration Overview validation mismatch: the renderer and backend consumption taxonomy include `next_runtime_operation`, but the client allowlist omitted it. Valid settings-consumption groups using that mode could therefore be rejected, blocking the complete overview refresh. Added the missing mode to the validator; no backend behavior changed. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Tightened Configuration Overview runtime comparison validation: the pending-restart key list must exactly match the saved-versus-startup value differences, and a stopped runtime cannot report pending restart keys. This prevents inconsistent snapshots from being presented as an up-to-date or restart-pending state. No backend/runtime behaviour changed; static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Corrected the repository-browser GGUF selector's misleading tooltip, which described remote repository files as already-local model files. Added persistent screen-reader-associated help explaining that the listed files are remote, what to review before downloading, and that selection alone does not download, activate or load a model. No model selection or download behaviour changed; static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Added persistent, screen-reader-associated guidance to saved-profile selection clarifying that “last applied” is historical profile metadata, not proof that running services currently consume every saved value. Operators are directed to Configuration Overview and runtime status for current apply/restart state. No profile state or apply behaviour changed; static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Added persistent, screen-reader-associated help to saved configuration-profile name and built-in-template fields. The guidance distinguishes profile naming from settings behaviour and clarifies that templates seed only the editor; saving and applying remain separate operations. Static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Re-audited the character curiosity-card reset lifecycle: both the unsaved-draft discard prompt and persistent-card deletion prompt are covered by the confirmation error boundary; failures preserve editor/saved state, release the lock and submit no reset request. The mutation retains its expected-baseline guard and uncertain-outcome read-back. No source change was warranted. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Fixed owner-managed viewer-profile deletion confirmation recovery: rejected/thrown destructive confirmation dialogs now produce actionable cancellation feedback, submit no deletion request, and preserve the saved viewer profile and associated viewer memory. The confirmation lock is released in all cases; existing draft protection and expected-record concurrency checks remain intact. Updated the V1.2 canonical-editor audit ledger. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Fixed historical viewer conversation-digest excerpt removal confirmation recovery: rejected/thrown confirmation dialogs are now handled with actionable cancellation feedback, no deletion request is submitted on failure, and the saved excerpt remains unchanged. Existing expected-item concurrency protection is preserved. Updated the V1.2 canonical-editor audit ledger. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Fixed owner-managed viewer profile discard-confirmation recovery: switching saved viewer profiles and refreshing the viewer list now handle rejected/thrown dialogs without unhandled rejections, preserve the current editor draft, release the confirmation lock, and report actionable cancellation; failed selection confirmation restores the prior selection when still current. Updated the V1.2 canonical-editor audit ledger. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Fixed character profile destructive-action confirmation recovery: default reset and previous-version restore now handle rejected/thrown dialogs without unhandled rejections or mutation requests, preserve editor drafts, and reject overlapping operations. The editor is locked and its snapshot rechecked while confirmation is pending. Updated the V1.2 roadmap audit ledger. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Fixed Prompt laboratory draft-load confirmation recovery: rejected/thrown discard dialogs now cancel safely with actionable status feedback; no load request is submitted and current unsaved laboratory edits remain preserved. Updated the canonical-editor audit ledger. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Fixed Prompt laboratory version-restore confirmation recovery: rejected/thrown discard dialogs now cancel safely with actionable status feedback; no restore request is submitted and current unsaved laboratory edits remain preserved. Added the editor to the V1.2 canonical-editor audit ledger. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Fixed stream-context clearing confirmation recovery: a rejected/thrown destructive-action confirmation now produces explicit cancellation feedback and submits no clearing request; runtime and saved conversation data remain untouched. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Fixed Advanced Settings category-wide reset confirmation recovery: rejected/thrown confirmation dialogs now produce actionable status feedback instead of an unhandled promise rejection, and no staged resets or editor values are changed on failure. Updated the V1.2 canonical-editor audit ledger; static source review only, no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Audited the Model management workspace's downloaded-model inventory, next-startup selection and per-model inference override lifecycles. Confirmed duplicate-path/schema validation, saved-baseline invalidation, selection/save/remove mutual exclusion, exact acknowledgements, submission-aware canonical read-back, 409 reconciliation, override draft preservation, reset confirmation and busy-state restoration. No concrete source defect found; functional failure-injection and browser acceptance remain deferred. Recorded the owner in the V1.2 canonical-editor audit ledger.
- Prevent a null dereference while reporting malformed restart metadata in shared mutation feedback. Invalid restart requirement containers or entries can leave the validated requirement list unavailable; the warning formatter now handles that state safely and still presents the inconsistency warning. Dashboard cache key advanced to `20261220-280`. Static source review only; response rendering remains deferred.
- Flag malformed shared apply-feedback payloads: if a successful mutation explicitly includes `apply_info` as null, a scalar or an array, the dashboard now warns that consumption guidance is malformed and requires an owning-workspace refresh rather than silently showing generic completion. Cache key advanced to `20261220-279`. Static source review only; malformed apply-payload rendering remains deferred.
- Validate shared apply-feedback restart metadata containers: a present but wrongly typed `restart_dependency_services` map or `restart_required` list now triggers the inconsistent-metadata warning rather than being silently treated as missing. Known valid service mappings remain visible; dashboard cache key advanced to `20261220-278`. Static source review only; malformed response rendering remains deferred.
- Fix legacy workspace-state fallback: resolve both the saved panel ID under the stored tab name and the canonical tab name independently. A stale but truthy legacy alias ID previously masked a valid canonical-tab panel ID, causing navigation to fall back to the visible default rather than restore the last valid panel. Only panel IDs belonging to the active tab are accepted. Dashboard app cache key advanced to `20261220-277`. Static source review only; no browser/session-migration validation.
- Fix navigation draft-guard workspace identity: `activateTab()` now resolves the current panel through the shared tab-aware `currentWorkspacePanel()` helper instead of trusting a saved session-storage panel ID. A stale ID pointing into another tab could otherwise cause navigation to miss unsaved drafts or in-progress operations in the workspace being left, or inspect an unrelated panel. The resolver validates ownership and falls back to the active tab's visible panel. Dashboard app cache key advanced to `20261220-276`. Static source review only; no browser/session-migration validation.
- Validate restored workspace identity before applying Basic/Advanced transition safeguards. A saved session-storage panel ID is now accepted only when the panel still belongs to the active tab; stale or cross-tab IDs fall back to the active tab's visible panel. Legacy `personality`, `memory` and `streamerbot` tab aliases are normalized during lookup. This prevents stale session state from making mode-transition draft checks inspect the wrong workspace. Dashboard app cache key advanced to `20261220-275`. Static source review only; no browser/session-migration validation.
- Fix configuration import self-blocking: the import workflow's own preparation marker was included in its pending-operation check immediately after being set, causing every import to stop before preview. Its initial and final draft checks now exclude only that self-owned marker; the shared navigation/unload guard and competing-operation checks still include it. Dashboard app cache key advanced to `20261220-274`. Static source review only; no browser/runtime validation.
- Correct event reaction guidance for `unfollow`: classify it before the broader `follow` substring so it cannot be mistaken for a new follower welcome. Guidance now recommends only a neutral, non-pressuring acknowledgement when appropriate. No browser/runtime validation performed.
- Require persisted event-reaction cooldown values to be JSON numbers (integers from 0 to 86400); numeric strings and booleans are no longer coerced into cooldown settings. No browser/runtime validation performed.
- Validate top-level JSON containers in the event subscription editor before treating them as source/event maps. Malformed arrays in subscriptions, response selections, reaction guidance or cooldowns now fall back safely; guidance/cooldown setters also validate their re-read containers before writing. No browser/runtime validation performed.
- Harden event reaction-guidance and cooldown editing against malformed nested arrays. Arrays are no longer treated as event-name mappings, preventing named-property edits from being silently discarded by JSON serialization. No runtime validation performed.
- Re-audited per-model editor participation in the shared navigation/import/Basic-mode operation guard. Confirmed its exported operation predicate covers override save/load/confirmation, model-selection save/inventory refresh, partial-download inventory/cleanup and download start/cancel/active states, and that the shared dirty-state guard invokes it. Corrected the roadmap's outstanding source-coverage note; no code change was necessary. Interactive concurrency acceptance remains deferred.
- Make the shared OBS endpoint validator enforce the same strict decimal-integer port contract as configuration loading. Fractional floats, booleans, signed strings and whitespace-padded strings are rejected instead of being silently coerced by int(). Added direct-validator regression coverage. Tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Tighten OBS connection configuration parsing: reject malformed, boolean, fractional, non-decimal and out-of-range ports instead of silently substituting the default; reject non-text hosts and validate configured hostnames. Setup preflight can now report malformed saved endpoints as invalid instead of attempting a probe against a fallback port. Added focused parser regression coverage. Tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Improve OBS setup preflight diagnostics by distinguishing invalid/unreadable connection settings from an intentionally unconfigured optional integration and from a failed WebSocket probe. The setup API now exposes configuration-validation status, and malformed settings remain an actionable attention item. Added regression coverage. Tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Align setup preflight Twitch identity readiness with the actual settings validator: only 1–25 character Twitch logins containing letters, digits or underscores are accepted. Invalid non-empty values no longer falsely satisfy a required step. Added regression coverage for malformed, overlong and empty logins. Tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Tighten setup preflight personality readiness to accept only supported preset values (`Balanced companion` or `Quiet observer`) unless non-empty owner instructions provide the character identity. Arbitrary non-empty preset strings no longer falsely satisfy a required step. Added regression coverage. Tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Correct the backup-restore blocker message shown when the companion runtime is running; it now clearly instructs operators to stop the companion before restoring application data. Added a regression assertion to the existing restore lifecycle-lock source audit. Tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Tighten setup preflight character readiness: only non-empty string personality presets or custom instructions satisfy the required identity step; malformed structured/numeric settings no longer pass through string coercion. Added regression coverage. Tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Bound Streamer.bot capability diagnostic reports: cap category counts, event/subscription previews, action/command/trigger formatting and request-capability rows; disclose omitted totals instead of traversing and rendering arbitrarily large snapshots. Added large-snapshot regression coverage. Tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Reject dashboard GPU/system telemetry snapshots timestamped more than 60 seconds in the browser's future; prevents clock-skewed samples from poisoning chronological graphs and blocking later valid samples. Invalid snapshots preserve the previous cards. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Harden configuration-transfer secret filtering against camelCase, acronym-style and punctuation-separated key spellings. Recursive exports now redact and imports reject equivalent secret names such as `apiKey`, `accessToken`, `streamUrl` and `private.key`; added coverage for nested export and import payloads. Tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Reject duplicate per-model override keys after path normalization in both persisted-store reads and incoming bundle validation. Equivalent spellings such as `models/a.gguf` and `models//a.gguf` can no longer silently overwrite each other. Added regressions for both boundaries; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Validate saved-profile settings, hardware, character profile and per-model parameters before export. Corrupted or tampered persisted profile data is rejected at the outbound export boundary rather than being emitted without the domain validation already applied during preview/apply. Added an HTTP regression for malformed persisted model parameters; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Revalidate every populated structured section when duplicating saved profiles. The duplicate route now supplies the real hardware, character-profile and model-parameter validators instead of identity-copy lambdas, preventing malformed saved data from being propagated into a new profile. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Preserve the Central Permissions boundary during configuration import by reusing the saved-profile protected settings validator. Imported packages can no longer silently turn `proactive_enabled` back on; preview and apply retain the current owner-controlled value. Extended webapp import regression coverage and included the required preview fingerprint in apply. Tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Harden usage-analytics persistence recovery: skip malformed daily row containers and normalize negative, boolean or non-integer counters to zero before recording and reporting. Corrupt current-day rows no longer crash updates and invalid historical values cannot skew totals. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Fix missing regular-expression import used by strict usage-analytics cgroup counter parsing; without it, inference recording could raise `NameError` during resource sampling. Added regression coverage for retaining load-average data when cgroup counters are unavailable. Tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Correct usage-analytics cgroup newline handling and regression fixtures: compare against an actual line-feed character, accept the kernel's single trailing newline, and ensure extra-line cases contain real newline characters. Added positive and negative regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Validate usage-analytics cgroup memory samples against kernel-style ASCII counters, allowing only one trailing newline and enforcing unsigned 64-bit bounds. Malformed or oversized readings no longer enter resource history or generate utilization percentages. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.\n- Suppress contradictory inference latency aggregates when average latency exceeds maximum latency, preventing impossible performance data and false latency bottleneck warnings. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Suppress contradictory inference success/failure counters when their sum exceeds total requests, preventing impossible aggregate outcome totals and false failure-rate bottleneck warnings. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Normalize malformed top-level capability snapshots before diagnostics status and endpoint extraction; null/list/string values previously bypassed nested-map fallback and raised on the later status lookup. Added regression coverage confirming a safe unknown/empty capability summary; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Preserve strict boolean enabled/disabled action state in the sanitized Streamer.bot capability dashboard; non-string label filtering had otherwise rendered valid boolean action status as unknown. Added regression assertion; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Refine capability-dashboard label allowlist to use an explicit simple character class and preserve common !command names while continuing to reject URL, key/value and path syntax. Tests not executed; no builds/browser checks/runtime validation/deployments/GitHub Actions.
- Validate Streamer.bot capability-dashboard discovery labels before rendering; malformed URLs and key/value/control-bearing metadata across instance, platform, event, subscription, action, command and trigger fields now use safe fallbacks. Added regression coverage while preserving ordinary labels; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Protect the Streamer.bot capability dashboard from leaking raw WebSocket request exception text; show only a validated exception class, with bounded timezone-aware timestamps and safe fallbacks. Added regression coverage for credential-bearing messages and malformed error metadata; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Harden diagnostics GPU inventory-source validation against non-string, unhashable runtime values; malformed list/dictionary source metadata now falls back to `unknown` instead of aborting the complete report. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Validate the scheduler clock's effective UTC offset, not merely the presence of a `tzinfo` object; datetimes whose `utcoffset()` is `None` are rejected before due-time comparison. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Correct cgroup diagnostics regression fixtures to exercise actual tab/newline characters rather than literal backslash sequences, ensuring whitespace rejection and the valid trailing-newline case test the intended parser boundary. Tests not executed; no builds/browser checks/runtime validation/deployments/GitHub Actions.
- Require diagnostics cgroup memory files to contain only the counter token plus an optional single trailing newline; reject surrounding whitespace and extra lines rather than normalizing malformed contents. Added regression coverage for malformed and valid kernel-formatted values; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Bound diagnostics cgroup memory counters to at most 20 decimal digits and the unsigned 64-bit maximum; oversized numeric text now reports unavailable rather than being parsed and exported as an impossible kernel counter. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Require cgroup memory counters to use kernel-style ASCII decimal digits; reject plus-prefixed and underscore-separated forms instead of accepting Python's broader integer syntax. Preserve the literal `max` memory-limit sentinel. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Validate cgroup memory counters before diagnostics export: negative usage and zero numeric limits now report unavailable; the literal unlimited `max` limit remains supported. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Validate the diagnostics one-minute load-average sample before export; malformed, negative and non-finite readings now report unavailable rather than emitting non-standard JSON numeric values. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Filter diagnostic CPU/GPU hardware labels before export; reject URL/control-character and credential-like metadata while preserving ordinary hardware model names. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Make diagnostics container-memory pressure threshold exact and overflow-safe using integer arithmetic; arbitrarily large counters no longer risk float-division overflow. Preserve the strict above-90% threshold and reject invalid counter types. Added boundary/oversized-integer regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Restrict diagnostics GPU inventory source to the exact static identifiers emitted by hardware detection; arbitrary runtime strings (including credential-like metadata) now report `unknown`. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Restrict diagnostics inference-summary `backend_mode`/`tuning_mode` fields to the validated hardware-setting enums; arbitrary strings are omitted rather than copied into reports. Numeric tuning summaries remain unchanged. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Make diagnostics failure-rate threshold comparison integer-safe; arbitrarily large malformed analytics counters can no longer trigger float-division overflow and break the report. The 10% threshold semantics are unchanged. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Constrain diagnostics `capability_status` to recognized status identifiers; arbitrary runtime strings (including credential-like metadata) now fall back to `unknown` instead of being copied into reports. Added regression coverage; tests not executed. No builds/browser checks/runtime validation/deployments/GitHub Actions.
- Validate runtime-provided error timestamps before exposing them in diagnostics; arbitrary short metadata strings can no longer leak through `recent_errors` or issue `observed_at` fields. Invalid/naive timestamps fall back to report generation time. Added regression coverage; tests not executed.
- Make diagnostics token-throughput conversion overflow-safe; an arbitrarily large integer in malformed analytics data no longer raises during float conversion and breaks the complete diagnostics response. Unrepresentable/non-finite values are reported unavailable. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Recheck pending dashboard drafts and active editor/system operations after the final backup-restore confirmation; cancel restore if the set changed while the confirmation was open, preventing newly created edits from being silently discarded. Static source-flow review only; confirmation-race/browser acceptance remains deferred.
- Prevent saved-profile preview/apply from changing `proactive_enabled`, the Central Permissions master switch for unsolicited proactive output. Existing profile data remains readable for compatibility, but applying a saved `true` value can no longer silently re-authorize outbound proactive behaviour; operators must change that permission explicitly in Central Permissions. Static source-flow review only; profile UI/runtime acceptance remains deferred.
- Expand recursive configuration-export redaction and import rejection to API/private keys, credential fields and cookies; normalize hyphenated or spaced key names before sensitive-fragment matching. This closes gaps beyond the existing password/token/secret/authorization/Streamer.bot URL filter without changing supported configuration fields. Static source review only; export/import compatibility acceptance remains deferred.
- Count unique case-insensitive source/event identities in setup preflight's selected reaction total. Case-variant duplicate source keys could previously inflate the count for the same logical event. Existing bounds, enabled-state requirement and execution behaviour are unchanged. Static source review only; setup UI/runtime acceptance remains deferred.
- Require setup preflight's Twitch bot login to be a non-empty string before reporting the identity prerequisite ready; malformed truthy objects/lists can no longer pass through string coercion. Reporting only; settings validation and connection behaviour are unchanged. Static source review only; setup UI/runtime acceptance remains deferred.
- Align setup event-reaction readiness detail with its actual state: selected events while the feature is disabled are now explicitly reported as disabled, rather than appearing ready by implication. Readiness requires literal boolean enablement and at least one validated selection; no permission or execution behaviour changes. Static source review only; setup UI/runtime acceptance remains deferred.
- Reject saved configuration-profile records whose creation or update timestamp is missing, malformed, timezone-naive or non-UTC; inventory/detail views now receive only valid UTC timestamp metadata. New writes already emit UTC timestamps. Static source review only; historical profile compatibility acceptance remains deferred.
- Require the setup GPU readiness indicator and its explanatory detail to agree on literal boolean availability; malformed truthy hardware metadata no longer reports a GPU as available. Reporting only; hardware detection and allocation are unchanged. Static source review only; setup UI/runtime acceptance remains deferred.
- Exclude `proactive_enabled` from desktop settings migration because it is a Central Permissions master switch capable of authorizing unsolicited outbound behaviour. Keep proactive timing and volume preferences migratable; require explicit opt-in on the destination installation. Static source review only; representative migration acceptance remains deferred.
- Require literal boolean `true` when setup preflight reports Offline Test Mode as enabled, matching the go-live blocker and avoiding misleading safety claims for malformed truthy persisted values. Reporting only; no safety setting or outbound policy is changed. Static source review only; setup UI/runtime acceptance remains deferred.
- Make configuration import previews and acknowledgements distinguish model reload from chatbot runtime restart. A changed selected model now appears in preview/confirmation/success feedback and backend apply guidance directs operators to reload it separately in Model Management; no service is restarted automatically. Static source review only; import/model-reload acceptance remains deferred.
- Align setup memory-step detail with its strict readiness check: malformed truthy permission values no longer produce an “enabled” explanation when the step is correctly classified as optional. No permission is changed. Static source review only; setup UI/runtime acceptance remains deferred.
- Preserve the submitted Offline Test Mode toggle during uncertain-save canonical read-back; advance only the saved baseline and report whether it matches the pending choice. This aligns uncertain outcomes with the existing 409 draft-preservation path and avoids silently discarding an operator change. Static source review only; response-loss/browser acceptance remains deferred.
- Normalize guarded Streamer.bot action allowlist JSON before recording the submitted/saved editor snapshot and comparing uncertain-outcome read-back, so valid whitespace-formatted drafts do not remain falsely dirty or report a false reconciliation mismatch. Exact IDs, optimistic concurrency and execution safeguards are unchanged. Static source review only; browser/failure-injection acceptance remains deferred.
- Align legacy runtime-settings loading with the supported `top_p` range: a persisted zero is now rejected and reset to the runtime default, while the documented positive lower bound and inclusive upper bound are preserved. Static source review only; legacy settings-load acceptance remains deferred.
- Fix configuration-profile apply summaries to classify hardware restart dependencies using the existing `hardware_changed` set; avoid a `NameError` when a profile preview contains restart-required changes. Static source review only; profile apply API/runtime acceptance remains deferred.
- Require literal boolean `true` for viewer-memory or stream-memory permission before setup preflight reports memory/continuity as ready; truthy malformed values no longer produce false readiness. No permission is changed. Static source review only; setup UI/runtime acceptance remains deferred.
- Preserve the supported `action_cooldown_seconds` guarded-action pacing preference during desktop migration with the current 1–3600 range check; execution permission and action allowlists remain excluded. Static source review only; historical migration acceptance remains deferred.
- Make setup preflight count only bounded, structurally valid, non-empty event-reaction names; malformed entries no longer inflate the selected-event count. Require the reaction permission to be literal boolean `true` before reporting the optional event-reaction step ready. Static source review only; setup UI/runtime acceptance remains deferred.
- Validate the full legacy Streamer.bot subscription map before migration, including bounded category/event shapes; normalize whitespace and case-insensitive duplicates and retain required Twitch baseline events. Invalid maps fall back to the safe default rather than carrying malformed unrelated categories forward. Static source review only; historical migration acceptance remains deferred.
- Preserve legacy `event_response_events_json` event-reaction selections only when the JSON map satisfies the current backend shape and bounds; invalid/oversized maps are discarded. Keep `event_reactions_enabled` excluded so migration does not enable reaction execution. Static source review only; historical migration acceptance remains deferred.
- Preserve six additional supported legacy behaviour settings during desktop migration: event deduplication, deduplication window, stream-memory topic limit and proactive quiet/cooldown/hourly limits. Apply current backend type/range validation; sensitive action permissions, viewer-retention policy and retired fields remain excluded. Static source review only; historical migration acceptance remains deferred.
- Preserve the supported legacy `max_pending_replies` queue limit during desktop settings migration, validating it against the current 1–1000 range; invalid values remain excluded. Static source review only; historical migration acceptance remains deferred.
- Preserve the supported `model` selection during desktop settings migration by adding it to the allowlist; its existing non-empty/type/length validation remains in force. Legacy inference URLs and hardware-selection fields remain excluded. Static source review only; historical migration acceptance remains deferred.
- Validate detected GPU UUIDs, uniqueness, names and memory bounds before rendering hardware choices; require desired GPU assignments to be unique and present in the current inventory. Invalid hardware snapshots are rejected before replacing the editor. Dashboard app cache key `20261220-269`; static source review only.
- Reject duplicate GGUF file paths in repository inspection responses before replacing the current inspection or file picker, preserving the previous successful selection when the response is ambiguous. Model-manager cache key `20261220-143`; static source review only.
- Reject GPU telemetry when reported VRAM usage exceeds reported capacity, including the zero-capacity case; zero/zero remains valid. Dashboard live cache key `20261220-86`; static source review only.
- Normalize settings-search text with locale-independent Unicode lowercase after NFKC normalization, avoiding browser-locale-dependent query matches. Settings-search cache key `20261220-86`; static source review only.
- Give the settings-search listbox a dedicated single-column, bounded-scroll layout instead of inheriting the generic responsive multi-column `.grid`; add clear hover/active selection, readable context and 44px minimum result targets. Stylesheet cache `20261220-138`; static source review only.
- Include dynamically rendered settings-search `role=option` results in the forced-colors focus-visible rule, preserving a system-colour outline for keyboard focus in high-contrast mode. Stylesheet cache `20261220-137`; static CSS/markup review only.
- Use the same locale-independent lowercase normalization for Streamer.bot catalog duplicate detection as the subscription, reaction, cooldown and visibility identity maps, avoiding locale-dependent disagreement about source/event collisions. Event-subscriptions cache key `20261220-10`; static source review only.
- Apply case-insensitive hidden-category matching in the event subscription catalog itself, completing the visibility identity fix so case-only source renames remain hidden consistently. Event-subscriptions cache key `20261220-9`; static source review only.
- Normalize saved Streamer.bot hidden-category preferences case-insensitively for display and updates, so a source whose name changes only by letter case retains its browser-only visibility choice. Event-subscriptions cache key `20261220-8`; static source review only.
- Clear CPU, memory and GPU utilization history for stale/unavailable telemetry only when the snapshot is chronological; delayed older stale responses no longer erase newer retained live history. Dashboard live cache key `20261220-85`; static source review only.
- Keep CPU, memory and GPU utilization histories chronological when telemetry snapshots arrive out of order: exclude future-dated points from the rendered window and preserve newer history rather than replacing it with an older sample. Dashboard live cache key `20261220-84`; static source review only.
- Reject Streamer.bot event catalogs with source names that collide case-insensitively, preventing normalized On/React maps from merging distinct-looking categories and later edits from overwriting the wrong source. Invalid catalogs preserve the previous list and selections. Event-subscriptions cache key `20261220-7`; static source review only.
- Use null-prototype temporary source lookup maps when rendering Streamer.bot On/React selections, so an externally supplied `__proto__` source is treated as a normal category rather than mutating the lookup map and breaking selection rendering. Event-subscriptions cache key `20261220-6`; static source review only.
- Serialize externally supplied Streamer.bot source/event names as own JSON properties in reaction-guidance, cooldown and subscription maps, preventing special keys such as `__proto__` from being interpreted as prototype mutation instead of persisted configuration. Event-subscriptions cache key `20261220-5`; static source review only.
- Audit dashboard-shell form-control naming across all 121 input/select/textarea elements. All exposed controls have IDs and associated labels or accessible names; the five hidden raw-JSON backing textareas are intentionally not user-facing controls. Dynamic rendering and assistive-technology acceptance remain deferred.
- Add operation-specific guidance to the global unsolicited-consent-reminders checkbox, clarifying its scope and that it does not replace required privacy protections or platform permissions. Default-off behaviour is unchanged; static markup review only.
- Prune GPU utilization-history entries when UUIDs disappear from the accepted inventory, preventing removed/replaced devices from accumulating stale in-memory history; an empty inventory clears all device histories. Dashboard live cache key `20261220-83`; static source review only.
- Validate configuration-import preview and apply impact metadata as one consistent contract: canonical unique keys, exact restart-service coverage and backend-defined service values, plus restart-flag/list agreement. Dashboard app cache key `20261220-268`; static source review only.
- Use each setting inventory entry's canonical editor label as the workspace guidance heading and show the underlying setting label separately when they differ, improving traceability from guidance to its actual control. Dashboard app cache key `20261220-267`; static source review only.
- Keep model selection, activation and completed-model removal disabled after a failed inventory refresh until canonical selection read-back succeeds; retain the read-only refresh action. Model-manager cache key `20261220-142`; static source review only.
- Prevent duplicate unsaved-draft confirmation when switching from an Advanced-only workspace to Basic mode by aligning the mode-switch acknowledgement signature with workspace navigation. Dashboard app cache key `20261220-266`; static source review only.
- Validate viewer digest inventories against canonical numeric viewer IDs and persisted summary bounds; reject malformed identities, oversized lists/content/display labels, unsupported roles, invalid timestamps and pin states while preserving the previous display. Dashboard app cache key `20261220-265`; static source review only.
- Validate retained viewer timeline responses against backend bounds and role contract; reject oversized/unsupported records and invalid timestamps/previews while preserving the previous display. Dashboard app cache key `20261220-264`; static source review only.
- Align viewer fact-provenance response validation with the persisted schema: enforce supported field/origin/status values, bounded non-empty values, confidence in `[0,1]`, non-negative bounded timestamps and bounded source-message text; malformed responses retain the prior display. Dashboard app cache key `20261220-263`; static source review only.
- Reject overlapping conversation-timeline and viewer-fact provenance reads with clear feedback; preserve the active request's busy-state ownership instead of superseding it with repeated loads. Dashboard app cache key `20261220-262`; static source review only.
- Reject malformed, blank, whitespace-padded or duplicate restart requirements and invalid service dependency mappings in mutation feedback; prevent malformed metadata from being silently filtered into a false no-restart claim. Dashboard app cache key `20261220-261`; static source review only.
- Ensure shared status helpers initialize role, polite live-region and atomic announcement attributes even when status text/class already match; UI helper cache key `20261220-79`; static source review only.
- Open collapsed `<details>` ancestors when navigating to a settings-search control so the selected destination is visible before scroll/focus. Settings-search cache key `20261220-85`; static source review only.
- Restrict curated Streamer.bot event-description lookups to own map entries so names such as `constructor` and `toString` use generic guidance rather than inherited object functions. Event-guidance cache key `20261220-74`; static source review only.
- Require CPU and memory telemetry values to agree with their explicit metric states; live/stale states need valid readings, unavailable/warming-up states need null readings, and DRAM usage/total must be a complete consistent pair. Dashboard live cache key `20261220-82`; static source review only.
- Validate the complete Streamer.bot event catalog before replacing rendered controls; reject malformed sources/names and case-insensitive duplicate event identities while preserving the previous event list and selections. Event-subscriptions cache key `20261220-3`; static source review only.
- Reuse the complete backup-schedule response validator for post-save uncertain-outcome read-back; malformed timestamps and missing/invalid filename metadata can no longer establish a trusted baseline only on the reconciliation path. Cache key `20261220-260`; static source review only.
- Validate automatic-backup schedule last-run timestamps as UTC ISO 8601 values with real calendar dates and in-range clock components; reject rollover dates before formatting schedule status. Cache key `20261220-259`; static source review only.
- Require backup inventory, inspection and restore-preflight timestamps to be timezone-qualified UTC ISO 8601 values with valid calendar dates and matching parsed instants; reject rollover dates such as February 31. Dashboard app cache key `20261220-258`; static source review only.
- Reject duplicate archive filenames in verified-backup inventory responses before replacing recovery-point cards; invalid inventories retain the previous list and show the existing refresh warning. Dashboard app cache key `20261220-257`; static source review only.
- Validate downloaded GGUF inventory entries and saved selection identities; reject malformed, whitespace-padded and duplicate file paths while preserving the previous picker state. Cache key `20261220-141`; static source review only.
- Validate the complete model repository search inventory before replacing results; reject malformed, whitespace-padded or duplicate repository identities instead of silently filtering them. Preserve the previous result/inspection state on invalid responses. Cache key `20261220-140`; static source review only.
- Add contextual title guidance to the shared confirmation dialog's Continue action, complementing the existing Cancel explanation. Static markup review only.
- Include the Advanced viewer-deletion target in shared unsaved-editor tracking so navigation and browser-unload warnings protect the destructive-action draft; remove the duplicate Basic-mode special case. Cache key `20261220-256`; static source review only.
- Reject impossible calendar dates and out-of-range clock components in timezone-qualified GPU telemetry timestamps before parsing. Cache key `20261220-81`; static source review only.
- Require timezone-qualified ISO 8601 capture timestamps in live GPU telemetry before parsing or recording sample history; preserve explicit null timestamps for unavailable snapshots. Cache key `20261220-80`; static source review only.
- Reject duplicate GPU UUIDs in live telemetry snapshots before rendering, preventing repeated device cards and ambiguous UUID-keyed history. Cache key `20261220-79`; static source review only.
- Apply strict integer schema-version validation to the GPU inventory telemetry fallback as well as the primary telemetry reader; reject boolean `true` rather than accepting it as integer `1`. Static source review only.
- Require the GPU telemetry schema marker to be an actual integer `1`; reject JSON boolean `true`, which Python otherwise treats as equal to `1`. Invalid markers follow the existing unavailable-telemetry path. Static source review only.
- Validate dashboard telemetry ranges, resource-pair consistency, sample freshness and capture timestamps before rendering; preserve supported missing-GPU and unavailable-snapshot states. Cache key `20261220-78`; static source review only.
- Deduplicate settings-search results by actual DOM control/panel identity so distinct same-label controls without IDs are not collapsed. Cache key `20261220-84`; static source review only.
- Report the total unique settings-search match count and explicitly disclose when the visible result list is capped at 25, rather than presenting the cap as the full result count. Cache key `20261220-83`; static source review only.
- Fix settings-search Home/End handling so first/last result navigation works before an active option is established. Cache key `20261220-82`; static source review only.
- Publish character-history snapshots through the already-pinned history directory descriptor, keeping snapshot creation and retention operations within the same verified directory. Static source review only.\n- Correct the literal `.json` suffix matcher used by descriptor-based character-history listing and retention. Static source review only.\n- Pin character-profile reads, history listing, restore reads and snapshot retention to no-follow directory descriptors; reject non-regular files and use descriptor-relative history pruning. Static source review only.\n- Preserve canonical trailing-newline JSON serialization after moving character writes to descriptor-relative temporary files. Static source review only.
- Harden character JSON storage writes with a pinned no-follow parent directory, exclusive descriptor-relative temporary files, descriptor-based restrictive permissions, atomic descriptor-relative replacement and directory fsync; apply history-directory permissions through a verified descriptor. Static source review only.
- Require character-version restore records to carry a canonical UTC microsecond timestamp matching the requested version ID before changing the active profile; malformed history entries can no longer bypass list-time validation. Static source review only.
- Prevent character-version timestamp/ID drift by deriving both from one UTC instant; validate version-store object shape, strict schema type and canonical timestamp-to-ID consistency, and reject boolean schema versions on restore. Static source review only.
- Require exact microsecond UTC version timestamps and verify timestamp-derived character version IDs match their recorded creation times. Cache key `20261220-255`; static source review only.
- Validate complete active-character version-history records, canonical IDs, unique entries, UTC timestamps, bounded metadata and history size before updating the version selector. Cache key `20261220-254`; static source review only.
- Correct saved-character export list whitespace normalization to reject noncanonical entries reliably. Cache key `20261220-253`; static source review only.
- Match saved-character export validation to backend Unicode field limits, list/item bounds, canonical unique list entries and example conversation constraints. Cache key `20261220-252`; static source review only.
- Validate saved-character export envelope, strict schema version, complete profile fields, list types and example-pair shape before generating the JSON download. Cache key `20261220-251`; static source review only.
- Validate saved-character deletion acknowledgements against the exact deleted ID, response inventory and canonical refreshed inventory absence. Backend now returns `deleted_id`; malformed or inconsistent responses enter uncertain-outcome reconciliation. Cache key `20261220-250`; static source review only.
- Validate saved-character load acknowledgement shape, complete profile data, version-history container and next-inference/no-restart apply metadata; compare the canonical active-profile read-back to the acknowledged profile before selecting the library entry. Cache key `20261220-249`; static source review only.
- Validate named-character create/update/import acknowledgements: require a canonical 16-hex ID, match update responses to the selected ID, require the returned inventory to contain that identity, and confirm create/import identities survive canonical refresh. Cache key `20261220-248`; static source review only.
- Validate the complete saved-character inventory before save, delete or import mutations; import duplicate detection no longer skips malformed entries. Corrupt inventory now blocks writes before commit rather than causing a post-write inventory failure. Static source review only.
- Made named-character inventory listing fail closed on malformed records, duplicate/noncanonical IDs, invalid profiles and missing/malformed/non-UTC timestamps, rather than silently returning a partial list. Aligns backend output with strict dashboard inventory validation. Static source review only.\n- Tightened named-character storage and import schema validation: require an actual integer schema version of exactly 1; reject boolean values that otherwise compare equal to integer 1 in Python. Static source review only.
- Hardened saved-character inventory refresh: enforce the 100-entry store limit, canonical unique 16-hex IDs, bounded trimmed names/descriptions and valid UTC creation/update timestamps before changing revisions or selector contents. Invalid payloads preserve the prior inventory. Cache key `20261220-247`; static source review only.
- Hardened built-in profile-template inventory rendering: validate bounded canonical names/descriptions, entry shape, inventory size and name uniqueness before replacing the selector; invalid responses preserve the prior list. Cache key `20261220-246`; static source review only.
- Tightened saved-profile import acknowledgement validation to require the generated profile ID and the normalized name from the submitted JSON, reusing the shared creation identity contract. Cache key `20261220-245`; static source review only.
- Validated saved-profile update acknowledgements against the selected ID, normalized requested name, valid creation/update timestamps, changed revision and complete saved data domains before confirming an update. Cache key `20261220-244`; static source review only.
- Corrected the saved-profile detail timestamp validator's JavaScript regex escapes for UTC `Z` and `+00:00` revisions. Static source review only.
- Validated saved-profile detail responses against the selected profile ID, canonical name, complete object domains and current inventory revision before loading editor contents. Cache key `20261220-243`; static source review only.
- Validated saved-profile creation, template and duplication acknowledgements against the requested normalized name and canonical 12-hex ID before loading the returned entry. Cache key `20261220-242`; static source review only.
- Hardened saved-profile JSON export/import acknowledgements: validate the complete secret-free export object and require a generated profile ID plus valid name before treating an import as confirmed. Cache key `20261220-241`; static source review only.
- Hardened saved-profile preview, apply acknowledgement and uncertain-outcome read-back contracts; validate profile identity, complete impact metadata, unique key lists and restart dependency consistency before treating the operation as confirmed. Cache key `20261220-240`; static source review only.
- Pinned saved-profile activation to one application-data directory descriptor for both profile validation and last-applied marker publication, preventing cross-generation pathname substitution. Static source review only.
- Corrected the UTC offset escape in the saved-profile inventory timestamp regex so `+00:00` timestamps are accepted alongside `Z`. Static source review only.
- Corrected the saved-profile inventory UTC timestamp regex escape sequences so valid timestamps match the intended ISO format. Static source review only.
- Hardened saved-profile inventory response validation: require unique generated IDs, valid names and UTC timestamps, nonnegative safe-integer inventory counts, and consistent last-applied compatibility flags. Cache key `20261220-239`; static source review only.
- Closed the saved-profile directory descriptor on verification or permission-application failure, avoiding descriptor leaks on fail-closed paths. Static source review only; no tests/runtime validation performed.
- Pinned saved-profile last-applied marker reads, writes and removals to the application-data directory descriptor; inventory uses a single pinned root for marker and profile reads, and obsolete pathname-based helpers were removed. Static source review only; no tests/runtime validation performed.
- Hardened saved-profile filesystem operations by pinning the verified no-follow profiles directory for listing/read/create/update/delete, using descriptor-relative atomic writes and no-overwrite creation, and requiring regular profile files with strict schema-version types. Static source review only; no tests/runtime validation performed.
- Pinned setup-state read/write/reopen operations to a no-follow application-data directory descriptor; use exclusive temporary creation, descriptor-relative atomic replacement/unlink and directory sync, while keeping reads/reopen non-creating. Static source review only; no tests/runtime validation performed.\n- Hardened setup-state filesystem handling: no-follow descriptor reads with regular-file verification, descriptor-based `0600` permissions for atomic writes, and reliable descriptor cleanup on write failure. Static source review only; no tests/runtime validation performed.\n- Hardened persisted setup-state reads: reject boolean schema versions and completed records with missing, malformed, or non-UTC timestamps; invalid completion metadata safely falls back to incomplete. Static source review only; no tests/runtime validation performed.\n- Strengthened setup preflight consistency validation: require all ten unique checklist steps, canonical required flags, valid completion timestamp state, readiness derived from required steps, go-live readiness derived from blockers, and warning/blocker text consistent with the checklist. Cache key `20261220-238`; static source review only.
- Hardened setup preflight response validation: require complete non-destructive/completion metadata, known unique checklist IDs, valid states, required flags and complete warning/blocker text before replacing the displayed checklist. Cache key `20261220-237`; static source review only.
- Fixed migration completion response validation to accept backend migration identifiers as strings and require confirmed target schema, no pending migrations, and a valid safety-checkpoint reference. Prevents successful migrations from being misreported as unconfirmed. Cache key `20261220-236`; static source review only.
- Hardened update-status response validation: verify ordered unique pending migration versions and complete last-backup metadata, and only enable migration actions after the entire response passes validation. Cache key `20261220-235`; static source review only, no tests/runtime validation performed.
- Hardened pre-update checkpoint response validation: require generated archive identity, UTC timestamp, safe file/byte counts, application-data-only scope and explicit model exclusion before announcing a verified recovery point. Cache key `20261220-234`; static source review only, no tests/runtime validation performed.
- Tightened scheduled-backup metadata integrity: require UTC `last_run_at` timestamps in persisted schedule state and validate parseable UTC timestamps plus generated archive names in dashboard schedule responses. Cache key `20261220-233`; static source review only, no tests/runtime validation performed.\n- Tightened restore completion response validation: require explicit success, exact selected archive identity, safe restored-file count, distinct generated safety-checkpoint filename, explicit model/backup preservation and confirmation that runtime was not restarted. Cache key `20261220-232`; static source review only, no tests/runtime validation performed.\n- Hardened the destructive restore path to validate the full backup-inspection response before opening confirmation, applying the verified archive identity, UTC metadata, safe count/size, recovery-scope, model-exclusion, integrity, restore-effect, unique-path and SHA-256 contract. Cache key `20261220-231`; static source review only, no tests/runtime validation performed.\n- Strengthened backup inspection response validation: require complete UTC/archive metadata, safe counts and sizes, explicit application-data-only/model-exclusion scope, verified integrity and restore-effect metadata, unique file paths, and valid per-file SHA-256 digests before announcing inspection success. Cache key `20261220-230`; static source review only, no tests/runtime validation performed.\n- Hardened verified-backup inventory response validation: enforce generated archive filename format, nonnegative safe-integer file counts/sizes, parseable UTC creation timestamps, application-data-only scope and explicit model exclusion. Malformed inventory is rejected before rendering, preserving the previous list. Cache key `20261220-229`; static source review only, no tests/runtime validation performed.\n- Tightened diagnostics response validation for report metadata, privacy/read-only declarations, hardware/resource/metric containers, component error metadata, sanitized issue/error records and event timestamps. Malformed partial records are rejected before rendering, preserving the previous report. Cache key `20261220-228`; static source review only, no tests/runtime validation performed.\n- Backup archive validation now rejects missing, malformed, timezone-naive or non-UTC manifest creation timestamps before listing, inspection or restore can treat the archive as verified. Generated archives already use UTC; static source review only, no tests/runtime validation performed.
- Audited central-permissions and emergency-stop workflows: verified submitted-snapshot and concurrent-save recovery, preservation of newer drafts, confirmation/typed-phrase boundaries, stale-state conflict handling, uncertain-mutation read-back and shared operation-guard coverage. No source defect found; no implementation change required. Static source review only; no tests/runtime validation performed.
- Character continuity reset now handles rejected confirmation promises: clears the confirmation lock, preserves the editor and saved cards, and reports that no reset request was submitted. Existing snapshot rechecks and post-submission reconciliation remain unchanged. Cache key `20261220-227`; static source review only, no tests/runtime validation performed.
- Audited declared asynchronous save/refresh/mutation/confirmation flags against the shared workspace-operation guard; all flags in the inspected inventory are already covered. Reviewed network-allowlist discard confirmation and save recovery paths; draft preservation, concurrent-conflict read-back and uncertain-submission handling are intact. No source change required. Static source review only; no tests/runtime validation performed.
- Saved-character library load/delete now catch rejected confirmation promises, preserve the active draft on load cancellation, and report that deletion was not sent when confirmation fails. Cache key `20261220-226`; static source review only, no tests/runtime validation performed.
- Added `configurationImportStarting` to the shared workspace-operation guard so transitions remain blocked while configuration import checks drafts, previews the package and waits for confirmation, not only after the POST begins. Removed duplicate backup-schedule confirmation tracking. Cache key `20261220-225`; static source review only, no tests/runtime validation performed.
- Added the automatic-backup schedule editor's discard-refresh confirmation state to the shared in-progress operation guard. Workspace transitions now account for the asynchronous confirmation before reload; existing draft/baseline checks remain unchanged. Cache key `20261220-224`; static source review only, no tests/runtime validation performed.
- Added the OBS saved-settings refresh discard-confirmation state to the shared in-progress operation guard. Workspace transitions now account for the open asynchronous confirmation; existing snapshot rechecks and draft-preservation behaviour are unchanged. Cache key `20261220-223`; static source review only, no tests/runtime validation performed.
- Added the live dashboard snapshot refresh to the shared in-progress operation guard, so navigation, browser-exit, configuration import and configuration-mode transitions account for its active read. Existing single-flight and snapshot validation/order handling are unchanged. Cache key `20261220-222`; static source review only, no tests/runtime validation performed.
- Added Configuration Overview, Advanced Settings, profile-template, named-character and Prompt Laboratory inventory refreshes plus setup preview/test operations to the shared in-progress operation guard. Navigation, browser-exit, configuration import and mode transitions now account for these active reads/previews. Existing local single-flight and response handling remain unchanged. Cache key `20261220-221`; static source review only, no tests/runtime validation performed.
- Added viewer digest refresh, timeline loading and fact-provenance loading to the shared in-progress operation guard, so navigation, browser-exit, import and mode transitions account for these active reads. Existing request-generation and stale-response handling are preserved. Dashboard cache key advanced to `20261220-220`; static source review only, no tests/runtime validation performed.
- Pinned the backup directory during scheduled retention pruning; validate archive entries and unlink them relative to the verified directory descriptor so pathname replacement cannot redirect cleanup. Retention policy and archive ordering are unchanged. Static source review only; no tests/runtime validation performed.
- Tightened analytics metric integrity: reject daily container-memory maxima above 100%, aggregate memory averages/maxima above 100%, and derived token totals that are unsafe integers or do not equal prompt plus completion tokens. Invalid metrics cannot be rendered or exported. Static source review only; no tests/runtime validation performed.\n- Tightened aggregate analytics daily-series validation: daily entries must be strictly chronological and unique before rendering/export, matching the backend's sorted date-keyed report contract. Malformed ordering or duplicate dates are rejected while preserving the previous report. Static source review only; no tests/runtime validation performed.\n- Validate aggregate analytics period/retention metadata, calendar-valid daily dates, all daily and total counters as non-negative safe integers, and derived metrics as finite non-negative numbers or null before rendering or making a report exportable. Malformed responses preserve the last successful report. Static source review only; no tests/runtime validation performed.
- Invalidate the previously loaded aggregate analytics report and CSV export source after any submitted deletion request, including uncertain outcomes, so a failed read-back cannot leave potentially deleted history displayed/exportable as current. A successful refresh is now required before exporting again. Static source review only; no tests/runtime validation performed.
- Removed unnecessary pathname-based chmod operations from backup archive publication. `mkstemp()` already creates the temporary archive as owner-only, and tar writing plus atomic replacement preserve that inode mode; the archive remains `0600` without reopening a pathname permission race. Static source review only; no tests/runtime validation performed.
- Tightened backup schema-version validation in both scheduled-backup metadata and archive manifests: schema versions must be actual integers, so JSON `true` can no longer pass as version `1`. Archive format and supported version are unchanged; static source review only, no tests/runtime validation performed.
- Bounded timeline, digest and optional fact-observation timestamps to the supported JavaScript Date range, preventing extreme finite values from rendering as `Invalid Date`; Unix epoch zero remains valid.\n- Tightened viewer-digest timestamp validation to reject non-finite numbers and corrected digest/fact date rendering so timestamp zero is treated as a valid Unix epoch rather than missing data.\n- Added strict viewer-fact provenance response validation for profile shape, required record strings, finite confidence values, optional timestamps and source-message text. Invalid payloads are rejected before replacing displayed results. Static source review only; no tests/runtime validation performed.\n- Tightened viewer-timeline API response validation for message content, role, finite timestamps, optional display labels and optional context-preview text. Malformed payloads are rejected before replacing the currently displayed timeline; static source review only, no tests/runtime validation performed.\n- Added client-side validation to viewer-digest excerpt editing: blank text and content over 180 characters are rejected before submission, and accepted text is trimmed. The saved excerpt remains unchanged on validation failure; static source review only, no tests/runtime validation performed.\n- Protected viewer-profile deletion from silently discarding unsaved notes: deletion is blocked when the matching profile editor is dirty, editor controls are locked during destructive confirmation, and the operation is cancelled if the editor or selected profile changes before confirmation completes. Existing deletion concurrency checks and retention boundaries are unchanged; static source review only, no tests/runtime validation performed.\n- Clarified the Configuration profiles JSON workflow with persistent, screen-reader-associated help on both the JSON editor and Import action. It distinguishes editing a local draft, importing JSON into a saved profile, previewing/applying a saved profile, and saving/updating from current application settings. No profile schema or mutation behaviour changed; static markup review only, no tests/runtime validation performed.
- Added persistent, screen-reader-associated guidance across the Character identity editor fields. It explains where to put identity, voice, preferences, unwanted habits, boundaries and representative examples, and clarifies that character guidance does not grant platform permissions or override safety controls. No profile schema, values or save behaviour changed; static markup review only, no tests/runtime validation performed.
- Added persistent, screen-reader-associated help to all six Personality trait controls: Curiosity, Humour, Enthusiasm, Sarcasm, Friendliness and Eccentricity. The descriptions distinguish humour style from humour frequency and clarify that friendliness does not change moderation, permissions or safety rules. No trait values or save behaviour changed; static source review only, no tests/runtime validation performed.
- Added persistent, screen-reader-associated guidance to the Personality → Response length selector. It distinguishes the concise/balanced/detailed style preference from the separate maximum reply-token hard cap; no setting values, save behaviour or inference limits changed. Static markup/source review only; no tests or runtime validation performed.
- Added persistent, screen-reader-associated guidance to the Personality preset selector. It clarifies that presets populate editable trait values and do not save or activate the character profile; no preset or save semantics changed. Static markup/source review only; no tests or runtime validation performed.
- Added persistent, screen-reader-associated help to the additional character-guidance editor. The help distinguishes durable response preferences from character identity/profile content, states protected safety/permission boundaries, and clarifies that this setting saves independently of character-profile activation. No runtime or save semantics changed; static source review only.
- Clarified viewer-memory retention scope in the canonical editor: the inactivity timer applies to the complete owner-managed viewer-memory store, so all profiles and their stored notes/context expire together; it is not a per-viewer or per-note timer. Distinguished this lifecycle from temporary stream-topic memory, Twitch chat history and aggregate analytics. No retention values or expiry behaviour changed; static source review only, no tests/runtime validation performed.
- Hardened saved-profile storage boundaries: `profiles/` is opened with directory/no-follow flags, verified as a directory, and permissioned through its pinned descriptor. Atomic profile and last-applied marker writes now apply mode `0600` with `fchmod()` before writing and replacing, removing pathname-based temporary-file chmod. Profile schema and mutation semantics are unchanged; static source review only, no tests/runtime validation performed.
- Hardened initial migration directory setup: each protected data directory is now opened with directory/no-follow flags, verified through its descriptor, and permissioned with `fchmod(0700)` on that pinned descriptor rather than a raceable pathname. Symlink/non-directory substitutions fail closed. Migration sequencing is unchanged; static source review only, no tests/runtime validation performed.
- Hardened migration schema-marker filesystem access: migration status now reads from a pinned no-follow regular-file descriptor, rejects non-integer schema-version lookalikes, and writes owner-only permissions with `fchmod()` before atomic replacement. Removed post-close pathname chmod operations; migration checkpoint and transaction behaviour are unchanged. WP A updated; static source review only, no tests/runtime validation performed.
- Hardened per-model inference metadata filesystem access: model-parameter and model-selection JSON are now read from pinned no-follow regular-file descriptors, the store schema version rejects non-integer lookalikes, and both atomic store writers set owner-only permissions with `fchmod()` before replacing the destination. Removed post-close pathname chmod operations. WP A updated; static source review only, no tests/runtime validation performed.
- Tightened configuration-import version validation: schema version must now be an actual integer matching the supported version; JSON booleans and floating-point values that compare equal to `1` are rejected before package settings are processed. WP H updated. Static source review only; no tests or runtime validation performed.
- Hardened scheduled-backup metadata I/O: schedule reads now use a no-follow regular-file descriptor, and atomic-write temporary permissions are applied with `fchmod()` while the file remains open. This removes pathname substitution windows around schedule reads and permission changes. Static source review only; no tests or runtime validation performed.
- Hardened backup destination directory handling: reject a symlinked application-data root, open the backups directory with no-follow directory flags, verify the pinned descriptor is a directory, and apply owner-only permissions through `fchmod()` on that descriptor. This closes the pathname substitution window around permission changes. Static source review only; no tests or runtime validation performed.
- Fixed restore rollback data-loss path: failed restores now remove only transaction-installed entries, restore only originals actually moved, and retain/report the rollback directory if any original entry cannot be put back. Final cleanup no longer deletes a non-empty recovery directory. Static source review only; no tests or runtime validation performed.\n- Fixed backup source stream lifetime: archive streaming now completes before the no-follow source descriptor is closed, preserving the verified read handle throughout hashing and tar creation.
- Backup listing and inspection now derive archive size with `fstat()` from the same no-follow file handle used to validate the archive, preventing mismatched metadata after pathname substitution.
- Restore preparation now removes a partially created staging directory and closes the pinned archive descriptor if checkpoint/staging setup fails; an already-created recovery checkpoint is retained.
- Hardened backup restore against archive-path substitution: restore validates and extracts through one pinned no-follow regular-file handle instead of reopening the archive pathname after verification. Preparation failures close the pinned descriptor. Static source review only; no tests or runtime validation performed.
- Hardened backup archive validation by opening archive paths without following symlinks where supported, verifying regular-file descriptors, and validating through the already-open stream. Listing, inspection and restore verification share this boundary. Static source review only; no tests or runtime validation performed.
- Hardened application-data backup creation against source-path substitution: each file is opened without following symlinks where supported, verified as a regular file, and archived using metadata from the opened stream. A size change during preparation now aborts the backup. Static source review only; no tests or runtime validation performed.
- Hardened saved-profile reads against symlink substitution: profile JSON is opened with `O_NOFOLLOW` where supported, checked as a regular file through its descriptor, and parsed from that opened file. Invalid or replaced profile paths fail closed. Static source review only; no tests or runtime validation performed.
- Strengthened saved-profile marker reads against symlink substitution: a shared reader opens with `O_NOFOLLOW` where supported, verifies the opened file is regular, and validates marker JSON before returning a profile ID. Inventory and deletion now share the same safe reader. Static source review only; no tests or runtime validation performed.
- Hardened saved-profile marker handling: profile listing and deletion now treat a symlinked `active-profile.json` as absent state rather than following it outside the application data directory. Static source review only; no tests or runtime validation performed.
- Clarified saved-profile marker semantics: the marker records the most recently applied saved profile, not a guarantee that current settings still match it after later manual edits. Added the explicit `last_applied` profile inventory field while retaining the legacy `active` alias for existing v1 clients; updated the selector label and uncertain-apply reconciliation messages, and documented the distinction. Static source review only; no runtime validation performed.
- Coordinated Advanced Settings category reset actions with inventory refresh: group-reset controls disable during refresh, handlers reject overlapping settings operations, and a confirmation opened against an older inventory generation is cancelled rather than staging resets against stale keys. Refresh start/finally now update the group-reset controls; individual setting drafts remain editable. Updated app.js cache key to `20261220-206`; WP D updated. Static source review only; no browser/runtime validation performed.
- Aligned the Advanced Settings shared control-state renderer with refresh ownership: Save and Refresh now remain disabled whenever `advancedSettingsRefreshInFlight` is active, regardless of a save-state rerender; Save also continues to require a known baseline. Updated app.js cache key to `20261220-205`; WP D updated. Static source review only; no browser/runtime validation performed.
- Corrected the placement of the Advanced Settings Save disable statement after static verification found it had been inserted into the unrelated Configuration Overview refresh. The Save control is now disabled only by Advanced Settings refresh and restored by that refresh's `finally`. Static source review only; no browser/runtime validation performed.
- Coordinated Advanced Settings inventory refresh with saving: Refresh now disables Save until its request settles, restores Save according to the current save/baseline state, and the save handler rejects concurrent submissions while refresh is active. Draft fields remain editable; the existing dispatch-snapshot comparison preserves edits made during refresh. Updated app.js cache key to `20261220-204`; WP D updated. Static source review only; no browser/runtime validation performed.
- Fixed an Advanced Settings refresh lock leak: the unsaved-edit early return previously occurred after acquiring `advancedSettingsRefreshInFlight` but before the `try/finally`, permanently blocking subsequent refreshes. The pending-draft check now runs before lock acquisition; accepted refreshes retain the existing single-flight and `finally` release behaviour. Updated app.js cache key to `20261220-203`; WP D updated. Static source review only; no browser/runtime validation performed.
- Fixed saved-profile Refresh control state during an active inventory refresh: the button now remains disabled for both `profileOperationBusy` and `profileRefreshBusy`, including the interval after draft-discard confirmation resolves but before the outer refresh completes. The handler's single-flight guard remains unchanged. Updated app.js cache key to `20261220-202`; WP D updated. Static source review only; no browser/runtime validation performed.
- Aligned setup preview controls with the complete shared operation state: both preview buttons now disable during preview, checklist refresh, and complete/reopen mutations, and are refreshed whenever the shared operation state changes. This removes enabled-looking no-op actions while retaining all existing concurrency guards. Updated app.js cache key to `20261220-201`; WP H updated. Static source review only; no browser/runtime validation performed.
- Extended setup operation coordination across previews, refresh and complete/reopen: previews now contribute to the panel's busy state, checklist refresh and setup-state mutations cannot overlap an active preview, and previews cannot start during refresh/mutation. Both preview completion paths restore the shared operation state. Updated app.js cache key to `20261220-200`; WP H updated. Static source review only; no browser/runtime validation performed.
- Coordinated setup's two local preview actions with one shared single-flight guard: duplicate clicks and overlapping inference/event previews are rejected, both controls remain disabled until the active request settles, and `finally` restores availability on success or failure. Preview behaviour and offline/no-public-output guarantees are unchanged. Updated app.js cache key to `20261220-199`; WP H updated. Static source review only; no browser/runtime validation performed.
- Hardened setup preflight input boundaries: persisted settings and runtime snapshots are normalized to empty dictionaries when malformed, preventing `.get()` failures from aborting the entire overview. Required readiness remains conservative (not ready) and optional settings use safe defaults. WP H updated; static source review only, no runtime validation.
- Corrected the setup character-readiness follow-up: `/api/v1/setup` passes `safe_settings()`, whose supported persisted/UI field is `custom_instructions`; `custom_character_instructions` is an internal `RuntimeSettings` attribute and is not exposed in that snapshot. The readiness check now reads `custom_instructions` again, with whitespace trimming and the existing preset fallback retained. Static source-flow review only; setup UI/runtime acceptance deferred.
- Fixed setup preflight Companion identity readiness to read the canonical `custom_character_instructions` settings key instead of the nonexistent `custom_instructions` alias. Owner-authored guidance is now recognised when the personality preset is empty; whitespace-only values do not count as configured guidance. The existing default preset behaviour is preserved. WP H updated; static source review only, setup UI/runtime acceptance deferred.
- Fixed primary workspace keyboard reachability: these controls are native buttons in a labelled group, but script-applied roving tabindex left only the selected workspace in the Tab sequence without implementing arrow-key navigation. Removed that unsupported tabindex restriction so all six workspace buttons are reachable through normal keyboard navigation; selected styling, `aria-pressed` state and workspace focus handling remain unchanged. Updated app.js cache key to `20261220-198`. WP G updated; keyboard-only/screen-reader acceptance deferred.
- Set the shared confirmation dialog's initial keyboard focus explicitly to Cancel. This makes the safe, non-destructive exit the deterministic first focus target before an operator confirms a destructive or disruptive action; native dialog focus containment and return-to-invoker behaviour remain subject to browser acceptance. WP G updated; no browser or screen-reader validation performed.
- Prevented failed GPU polls from making old samples appear fresh: the host monitor now passes an explicit per-cycle query-success flag into the CPU/DRAM collector. If the `nvidia-smi` query/publisher pipeline fails or the utility is missing, the merged telemetry envelope is forced to GPU-unavailable with no GPU samples, even while CPU/DRAM collection continues and refreshes the envelope timestamp. WP H updated; runtime fault injection and dashboard transition acceptance deferred.
- Hardened the host telemetry loop's GPU-unavailable fallback: failures while writing the fallback GPU status record no longer trigger shell `set -e` and terminate the monitor before CPU/DRAM collection. Both GPU-query failure and missing-`nvidia-smi` branches now tolerate that publication failure and continue to the independently guarded host metrics collector. WP H updated; no runtime fault injection/container validation performed.
- Tightened DRAM absolute-value validation: memory used/total MiB are now exposed as a pair only when freshness is live/stale, both numbers are finite and bounded, total capacity is positive, and used does not exceed total. Contradictory or incomplete pairs are suppressed together. WP H updated; static source review only, runtime/UI acceptance deferred.
- DRAM telemetry detail values now follow the canonical memory metric freshness state: used/total MiB are retained only for live or explicitly stale samples with valid finite values. Missing, invalid or future capture timestamps that downgrade memory telemetry to unavailable can no longer leave apparently current absolute memory figures visible. WP H updated; static source review only, with rendered/runtime acceptance deferred.
- Prevented a stalled `nvidia-smi` invocation from indefinitely starving CPU/DRAM telemetry: bound the GPU query to five seconds with a two-second kill grace, route timeout through the existing unavailable-GPU path, and explicitly install GNU coreutils in the monitor image. CPU/DRAM sampling can then proceed even when the GPU utility hangs. WP H updated; runtime confirmation and full timeout root-cause closure remain open.
- Setup preflight now gives state-specific llama.cpp recovery guidance: loading weights, reachable-but-no-loaded-model, health-check timeout and general service unavailability no longer all suggest selecting a GGUF model. Readiness criteria and inference lifecycle are unchanged; Work Package H updated. Static source review only; rendered setup and live-service acceptance remain deferred.
- Audited setup preflight navigation: all ten checklist steps resolve to valid primary workspace panels and all three secondary links resolve to valid panels. No broken owner mapping was found, so no navigation code changed; rendered navigation and unsaved-editor transition acceptance remain deferred.
- Setup preflight now consistently labels the required Streamer.bot connection as Needs attention until the authenticated runtime WebSocket/subscriptions are ready, and distinguishes TCP endpoint failure from an incomplete authenticated session. No connection behaviour changed; static source review only.
- Settings search live-region guidance now announces Up/Down navigation and Home/End first/last-result shortcuts, keeping the accessible instructions aligned with implemented keyboard behaviour. Advanced `settings-search.js` cache key to `20261220-81`. Static source review only; assistive-technology acceptance remains deferred.
- Settings search keyboard navigation: when a result is active, Home and End now move to the first and last match respectively; with no active result, native caret navigation remains untouched. Advanced `settings-search.js` cache key to `20261220-80`. Static source review only; keyboard/screen-reader browser acceptance remains deferred.
- Global settings search now indexes inactive workspace panels as intended; the previous root-panel visibility filter silently limited results to the currently visible workspace. Nested hidden/disabled controls, advanced-only controls outside Advanced mode and live field values remain excluded. Advanced `settings-search.js` cache key to `20261220-79`. Static source review only; cross-workspace keyboard/browser acceptance remains deferred.
- Shared confirmation-dialog concurrency: serialize independent workspace confirmation requests through a FIFO promise queue so the single native dialog cannot be opened concurrently or unexpectedly fall back to overlapping browser prompts. Each caller retains its own confirmation result; existing fallback behavior remains for unavailable/malformed dialog markup. Advanced `ui-core.js` cache key to `20261220-78`. Static source review only; keyboard/screen-reader and browser concurrency acceptance remain deferred.
- GPU chart missing-value handling: require both live aggregate/device freshness and a finite current GPU utilisation value before retaining chart history. A live snapshot with an unsupported or missing utilisation reading now clears the old trace instead of leaving it visible beside an N/A current value. Advanced `dashboard-live.js` cache key to `20261220-77`; Work Package H updated. Static source review only; no tests/builds/browser checks/runtime validation were run.
- Host CPU/DRAM chart freshness: clear retained 30-second history whenever the corresponding metric is not explicitly live, so stale, unavailable, warming-up or unknown samples cannot leave an old trace displayed as current. Advanced `dashboard-live.js` cache key to `20261220-76`; Work Package H updated. Static source review only; no tests/builds/browser checks/runtime validation were run.
- CPU/DRAM telemetry freshness enforcement: backend normalization no longer trusts a host collector `live` label by itself. A live per-metric reading now requires a timezone-aware capture timestamp; timestamps more than five seconds in the future become unavailable, and readings older than the configured telemetry freshness window become stale. Explicitly stale retained readings preserve their reported age/value. Work Package H updated. Static source review only; no tests/builds/browser checks/runtime validation were run.
- GPU chart freshness: dashboard GPU utilisation history now records samples only when both the overall telemetry snapshot and the individual GPU sample are explicitly live. Stale, unavailable or missing per-device samples clear the retained trace rather than displaying old points as current. Advanced `dashboard-live.js` cache key to `20261220-75`; Work Package H updated. Static source review only; no tests/builds/browser checks/runtime validation were run.
- Host CPU utilisation accuracy: exclude `/proc/stat` `guest` and `guest_nice` fields from the total because Linux already includes them in `user` and `nice`; double-counting them understated utilisation on virtualisation hosts. Idle accounting still includes idle plus iowait. Work Package H updated; collection cadence and freshness behavior unchanged. Static source review only; no tests/builds/runtime validation were run.
- Dashboard telemetry freshness: reject host GPU telemetry snapshots timestamped more than five seconds in the future instead of clamping their age to zero and presenting potentially clock-skewed data as live. The threshold matches the existing GPU inventory reader tolerance; CPU/DRAM metric freshness remains independent. Work Package H updated. Static source review only; no tests/builds/browser checks/runtime validation were run.
- Live dashboard activity feed: long event/chat summaries now wrap instead of forcing the card wider; timestamps wrap within a bounded desktop column and take full width below the summary on phones. Updated the stylesheet cache key and recorded the correction in Work Package F. Source-level review only; no browser/device validation was run.
- Responsive confirmation-dialog correction: constrain the shared confirmation surface to the viewport height, allow vertical scrolling within the dialog, and contain its scroll chain. This keeps long confirmation copy and consequential action buttons reachable on short screens. Updated the stylesheet cache key and recorded the correction in Work Package F. Source-level review only; no browser/device validation was run.
- Fixed character curiosity-card refresh when its discard-confirmation dialog rejects or throws: the error is captured, the confirmation lock is released, current edits are preserved, actionable retry guidance is shown, and refresh returns `false` without an unhandled rejection. Added the editor lifecycle review to the V1.2 canonical-editor ledger. Static source review only; tests, builds, browser checks and runtime validation were not run.
- Fixed active character profile refresh when its discard-confirmation dialog rejects or throws: the error is captured, the confirmation lock is released, current edits are preserved, actionable retry guidance is announced, and refresh returns `false` without an unhandled rejection. Added the active character profile lifecycle review to the V1.2 canonical-editor ledger. Static source review only; tests, builds, browser checks and runtime validation were not run.
- Fixed OBS settings refresh when its discard-confirmation dialog rejects or throws: the error is captured, the confirmation lock is released, current editor entries are preserved, actionable retry guidance is announced, and refresh returns `false` without an unhandled rejection. Static source review only; tests, builds, browser checks and runtime validation were not run.
- Fixed network allowlist refresh recovery when the discard-confirmation dialog rejects or throws: the error is captured, the confirmation lock is released, current entries are preserved, actionable retry guidance is announced, and refresh returns `false` without an unhandled rejection. Advanced dashboard app asset cache key to `20261220-194`. Static source review only; tests, builds, browser checks and runtime validation were not run.
- Fixed automatic backup schedule refresh recovery when the discard-confirmation dialog rejects or throws: the error is now handled, the confirmation lock is released, the unsaved draft is preserved, and an actionable status is announced instead of allowing an unhandled rejected refresh. Advanced dashboard app asset cache key to `20261220-193`. Static source review only; tests, builds, browser checks and runtime validation were not run.
- Fixed a hardware editor refresh race: hardware detection reads are now single-flight, desired-configuration controls remain locked for the full request lifetime, and save/recommendation actions reject while refresh is active. The refresh participates in shared pending-operation protection and always releases its lock in `finally`, preventing overlapping snapshots and late responses from overwriting newer edits. Advanced dashboard app asset cache key to `20261220-192`. Static source-flow review only; tests, builds, browser checks and runtime validation were not run.
- Audited the Streamer.bot connection settings editor lifecycle: three-field dirty tracking, presence-aware optimistic baseline, request-submission boundary, exact changed-key acknowledgement, submitted-snapshot advancement, subsequent-save expected-value advancement, 409/uncertain-outcome canonical read-back, draft preservation, failed-readback baseline invalidation, and shared navigation/import protection. No source defect found in this pass; functional failure-injection and browser acceptance remain deferred. Recorded the individually reviewed owner in Work Package D.
- Audited the OBS connection settings lifecycle and fixed a destructive-clear confirmation race. Clearing the saved WebSocket password previously awaited confirmation without acquiring an operation lock or snapshotting the credential revision; a concurrent refresh/change could therefore redirect the confirmed action at a newer credential. Added a dedicated confirmation lock, revision snapshot/revalidation, overlap guards for refresh/save/test/clear, and shared pending-operation tracking. Advanced the app asset cache key and recorded the owner in Work Package D. Static source review only; functional failure-injection/browser acceptance remains deferred.
- Audited the Model Identifier editor lifecycle: initial baseline, trimmed dirty-state tracking, input feedback, duplicate-save prevention, length bound, optimistic expected-value write, pre-await submission tracking, canonical response validation, submitted-snapshot handling, 409 and uncertain-outcome read-back, busy-state restoration, and shared pending-editor protection. All 14 source-level checks passed; no source defect found. Added the individually reviewed owner to the Work Package D audit ledger. Functional failure-injection/browser acceptance remains deferred.
- Audited the Inference Timeout editor and fixed a recovery defect: its catch handler overwrote the locally recorded request-submission flag with optional error metadata. A rejected request without that metadata could therefore be misreported as unsubmitted and skip canonical settings read-back. The handler now preserves prior submission evidence while still accepting explicit request metadata. Updated the app asset cache key and recorded the owner in the Work Package D audit ledger. Static source review only; functional failure-injection/browser acceptance remains deferred.
- Audited the Character Guidance editor lifecycle: initial value/presence baseline, dirty tracking, duplicate-save guard, optimistic expected-value payload, request-submission boundary, exact changed-key acknowledgement, submitted-snapshot baseline advancement, 409 draft preservation, uncertain-outcome canonical read-back, `finally` state restoration and shared pending-editor protection. No source defect found; recorded the individually reviewed owner in Work Package D's audit ledger. Static source review only; functional failure-injection/browser acceptance remains deferred.
- Audited the Viewer retention policy editor lifecycle: settings baseline/dirty detection, 0–3650 integer validation, optimistic expected-value write, exact changed-key acknowledgement, submission tracking before await, submitted-snapshot handling, 409 draft preservation, uncertain-outcome canonical read-back, busy-state restoration and shared pending-editor registration. No source defect found; recorded the individually reviewed owner in the Work Package D audit ledger without implying package-wide completion. Static source review only; failure-injection/browser acceptance remains deferred.
- Audited the Central Permissions editor lifecycle and clarified conflict/uncertain-save feedback: canonical read-back reconciles the six switches, but the broader permissions summary remains at its last refresh. Messages now state that limitation and direct operators to Refresh permissions before relying on summary counts/status. Existing draft preservation, optimistic concurrency and shared pending-editor tracking remain intact. Advanced dashboard app asset cache key to `20261220-189`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Kept the partial-download recovery Refresh control locked through cleanup's own canonical reconciliation read. The inventory refresh `finally` now preserves the busy state while the outer cleanup mutation remains active; cleanup `finally` releases it. This closes a transient re-enable window during deletion reconciliation. Advanced model-manager asset cache key to `20261220-139`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Coordinated stale partial-download cleanup with recovery-inventory reads. Added a dedicated cleanup-in-flight state, rejected ordinary refreshes and duplicate cleanup while deletion is active, and explicitly allowed the cleanup's own success/uncertain-outcome canonical read-back. Included cleanup state in shared pending-operation tracking. Advanced model-manager asset cache key to `20261220-138`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Coordinated model-override Refresh and destructive Reset confirmation phases: Refresh now rejects while Reset confirmation is pending, and both controls remain disabled during either confirmation. This prevents a refresh from invalidating the active reset confirmation generation. Preserved snapshot validation and mutation recovery. Advanced model-manager asset cache key to `20261220-137`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Hardened the destructive model-override Reset confirmation with a dedicated single-flight state. Duplicate reset and reset-vs-refresh confirmations are blocked; override fields and editor actions remain locked until the decision settles; confirmation failures explicitly preserve current values. Added the state to the shared pending-operation guard without changing reset payload, revision protection or submitted-request reconciliation. Advanced model-manager asset cache key to `20261220-136`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Hardened model-specific inference override refresh confirmation: a dedicated single-flight confirmation state now prevents overlapping dialogs and locks editor/save/reset/refresh controls until the decision settles. Confirmation errors preserve the draft with explicit feedback, and the confirmation phase participates in the shared pending-operation guard. Existing stale-snapshot checks remain. Advanced model-manager asset cache key to `20261220-135`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Added a single-flight check to the downloaded-model inventory refresh. Duplicate direct/programmatic reads now return without incrementing the active request generation. Existing refresh queuing during model-selection saves, mutation-triggered canonical read-back, response validation, failure handling and busy-state cleanup remain intact. Advanced model-manager asset cache key to `20261220-134`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Added single-flight protection to the Model Manager stale partial-download inventory refresh. Duplicate reads are skipped while a refresh is active, and the guard is always released in `finally`. Existing request-generation checks, previous-inventory preservation, cleanup coordination and post-cleanup refresh remain intact. Advanced model-manager asset cache key to `20261220-133`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Coordinated viewer-digest writes with inventory refresh: excerpt mutations now reject while a digest refresh is active, including programmatic calls that bypass disabled buttons. This prevents a read response from replacing the list during an active write. Ordinary refreshes remain blocked during mutations, while post-mutation and conflict/uncertain-outcome reconciliation reads remain supported. Advanced app.js cache key to `20261220-188`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Added single-flight protection to viewer-digest inventory refreshes. Duplicate manual or mutation-triggered reads no longer supersede an active request; the active refresh always releases its guard and clears `aria-busy` in `finally`. Existing mutation reconciliation and stale-item handling remain intact. Advanced app.js cache key to `20261220-187`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Protected OBS settings refresh from overlapping discard-confirmation dialogs. A dedicated confirmation flag rejects duplicate refreshes and locks OBS editor/actions until the prompt settles; the flag and controls are restored through `finally`. Existing stale-editor snapshot validation remains intact. Advanced app.js cache key to `20261220-186`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Prevented overlapping automatic-backup schedule discard confirmations by including `backupScheduleConfirmingRefresh` in the refresh entry guard. Duplicate calls now return before creating another dialog or invalidating the active refresh generation; existing draft snapshot checks remain intact. Advanced app.js cache key to `20261220-185`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Coordinated built-in profile-template inventory refresh with its editor controls: selector and creation action are disabled while loading, control state is rerendered on lock acquisition/release, and the creation handler rejects programmatic calls during profile refresh/operations. Prevents stale template selection from being used during inventory replacement. Advanced app.js cache key to `20261220-184`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Protected built-in saved-profile template inventory refresh from overlapping requests and races with profile mutations or saved-profile refresh. Conflicting refreshes are skipped and the single-flight guard is released in `finally`; existing list preservation and selection handling remain intact. Advanced app.js cache key to `20261220-183`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
## December 20, 2026
- Added single-flight protection to Saved Character Library inventory refresh. Concurrent reads are skipped while a refresh is active; the guard is released in `finally`. Existing post-mutation reconciliation, revision tracking, selection preservation and response validation remain intact. Advanced app.js cache key to `20261220-182`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Protected Prompt Laboratory saved-draft inventory refresh from overlapping refreshes and concurrent draft mutations. The refresh is skipped while the shared mutation lock is active and its single-flight guard is always released in `finally`. Advanced app.js cache key to `20261220-181`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Added single-flight protection to Advanced Settings inventory refresh. Concurrent programmatic calls are skipped while the canonical settings/compatibility read is active; the guard is released in `finally`. Existing draft-snapshot and response-validation protections remain intact. Advanced app.js cache key to `20261220-180`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Added single-flight protection to Configuration Overview refresh. Programmatic calls now respect the same in-flight guard as the disabled UI button; overlapping requests are skipped and the guard is always released in `finally`. Advanced app.js cache key to `20261220-179`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Added single-flight protection to saved-profile inventory refresh. Concurrent programmatic refresh requests are now rejected while the current refresh or its discard-confirmation phase is active, avoiding duplicate reads and stale-generation supersession. Advanced app.js cache key to `20261220-178`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Closed a saved-profile refresh interaction gap: profile name and JSON fields now disable for the entire asynchronous profile-list refresh, matching the existing disabled state of selection and action controls. This prevents edits racing inventory reconciliation. Existing draft-preservation and stale-response guards remain intact. Advanced app.js cache key to `20261220-177`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Hardened the shared saved-profile discard confirmation boundary. The editor is locked while confirmation is open; its draft and selected profile identity are rechecked before the caller proceeds. Changed state cancels the action and preserves current edits; confirmation errors and cancellation release the lock safely. Covers all workflows using the shared helper, including profile update/delete/duplicate/template/export and refresh/load/switch. Advanced app.js cache key to `20261220-176`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Protected saved-profile creation against stale discard confirmation and duplicate invocation. The editor is locked while confirmation is open; editor contents and selected profile identity are rechecked before creating. Changed drafts are preserved and creation is cancelled. Existing uncertain-create inventory reconciliation remains intact. Advanced app.js cache key to `20261220-175`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Prevented overlapping configuration-import preparation flows. A dedicated starting guard is acquired synchronously before pending-editor inspection, preview and confirmation, and released in `finally` after cancellation, failure or reconciliation. Existing draft checks, base fingerprint and uncertain-submission recovery remain intact. Advanced app.js cache key to `20261220-174`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026\n- Protected full backup restore against stale discard confirmation. The shared restore lock is now acquired before the unsaved-draft confirmation, preventing overlapping restore/create operations while the dialog is open. The editor-draft set is snapshotted and rechecked after confirmation; any change cancels restore and preserves current edits. Existing runtime checks, typed confirmation and uncertain-outcome recovery remain unchanged. Advanced the app.js cache key to `20261220-173`. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.\n\n## December 20, 2026
- Fixed a stale discard-confirmation race in saved-profile reload. The editor contents, current profile identity, selected profile and selection-generation are captured before confirmation; if any change while the dialog is open, reload is cancelled and the current draft is preserved. Existing request-generation and post-fetch selection checks remain intact. Advanced the app.js cache key to `20261220-172`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Fixed a stale discard-confirmation race in Prompt Laboratory draft loading. The editor contents, selected draft and load-generation are captured before the asynchronous confirmation dialog; if any change while the dialog is open, loading is cancelled and the newer edits remain intact. Existing post-fetch snapshot protection is preserved. Advanced the app.js cache key to `20261220-171`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Clarified the Hardware & Inference “Use recommended settings” action outcome. After loading hardware-aware values into the editor, the existing live status now announces that the values are unsaved and instructs the operator to save desired settings and separately apply them when required. Recommendation values, defaults and apply behaviour are unchanged. Advanced the app.js cache key to `20261220-170`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Improved accessibility and action clarity for dynamically generated inference-GPU assignment checkboxes. Each device-specific checkbox now references persistent help explaining that selection changes the desired assignment only and that saving and applying are separate operations. Existing device-specific accessible names and tooltips remain. Advanced the app.js cache key to `20261220-169`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Prevented overlapping live dashboard snapshot requests. The five-second timer and manual refresh now share a single-flight guard, and `finally` releases it after success or failure; slow requests are skipped rather than multiplied or queued. Source audit also confirmed that the dedicated GPU telemetry endpoint reads host-published telemetry/inventory files, while the separate GPU poll already has an overlap guard. The CPU/RAM timeout investigation remains open pending runtime measurements. Advanced the app.js cache key to `20261220-168`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Improved generated Streamer.bot event-category visibility controls with category-specific accessible names and contextual help. The description clarifies that visibility is a browser-local display preference that filters the subscription editor only, not a server-side subscription or reaction change. Accessible names track shown/hidden state and are restored if local-storage persistence fails. Updated the event-subscriptions.js cache key to `20261220-2`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Expanded generated per-event reaction cooldown help to explain the delay in seconds, its exact source/event scope, that zero adds no event-specific delay, and that 86400 seconds is 24 hours. It also clarifies that global stream safeguards and Safety → Permissions still apply. The cooldown input retains its persistent help association; no defaults or enforcement changed. Updated the event-subscriptions.js cache key to `20261220-1`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Improved the direct GGUF URL editor's contextual help. The URL input now references the same persistent help as its action button, and the guidance distinguishes a direct file URL from a repository/folder page, recommends trusted sources and licence/provenance review, clarifies persistent model-volume storage and states that downloading does not select or load a model. Static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Hardened direct-URL GGUF download outcome handling. The Model Manager now records submission before awaiting the download-url acknowledgement; uncertain/lost responses trigger canonical download-state read-back, update the visible worker state when available and warn operators to inspect status before retrying. Definite pre-submission failures remain clearly distinguished. Model Manager script cache key advanced to `20261220-132`. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Hardened Model Manager GGUF download start and cancellation outcomes. Both mutations now record submission immediately after dispatch and before awaiting acknowledgement. Lost or malformed acknowledgements trigger canonical download-state read-back; the UI updates from the server snapshot when available and explicitly warns operators not to blindly retry while an outcome remains uncertain. A confirmed cancellation also refreshes the worker snapshot. Model Manager script cache key advanced to `20261220-131`. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Hardened seven additional dashboard mutation boundaries: curiosity-card save, viewer-note save, event subscription/reaction settings save, stream safeguard/proactive settings save, Streamer.bot connection settings save, hardware desired-configuration save and inference-service apply now record submission before awaiting the response. Lost or malformed acknowledgements therefore reach their existing canonical read-back/reconciliation paths rather than being misreported as unsubmitted. Draft preservation and concurrency handling remain unchanged. Dashboard script cache key advanced to `20261220-167`. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Fixed viewer-digest excerpt mutation submission tracking. Pin, edit and delete operations now mark the request submitted before awaiting acknowledgement and preserve that fact through catch handling, so malformed/lost acknowledgements trigger canonical digest refresh and an uncertainty warning instead of falsely claiming no request was sent. Existing stale-item conflict handling remains separate. Dashboard script cache key advanced to `20261220-166`. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Improved Streamer.bot action execution outcome handling. The dashboard now records submission before awaiting acknowledgement and distinguishes a definite pre-submission failure from an uncertain submitted outcome. When acknowledgement is lost or invalid, operators are warned that the action may already have executed and to inspect Streamer.bot action history/state before retrying, reducing duplicate side-effect risk. Dashboard script cache key advanced to `20261220-165`. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Fixed mutation-submission tracking for analytics preference, model-identifier and guarded-action settings saves. Each now records submission immediately after creating the API request promise and before awaiting it, ensuring malformed acknowledgements enter canonical read-back/reconciliation instead of being misreported as unsubmitted. Dashboard script cache key advanced to `20261220-164`. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Fixed stale partial-download cleanup submission tracking. The request is now marked submitted before awaiting its response, and the catch path preserves that state through malformed acknowledgements so uncertain outcomes trigger canonical recovery-inventory read-back. Model-manager asset cache key advanced to `20261220-130`. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Fixed model-management mutation tracking for model-override save/reset, downloaded-model removal and model selection. Each flow now records submission immediately after creating the API promise, before awaiting its response, and preserves that state through malformed acknowledgements and reconciliation errors. Model-manager asset cache key advanced to `20261220-129`. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Fixed mutation-submission tracking in character-guidance, viewer-retention, Advanced settings, active character-profile, setup and central-permission saves, plus the active-profile follow-up library update. Each flow now records submission immediately after creating the API promise and before awaiting it, so lost/rejected acknowledgements cannot be misreported as definitely unsubmitted. Dashboard asset cache key advanced to `20261220-163`. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Audited all seven remaining deployment/migration scripts for retired inference naming. Five had no matches; retained the backend image/Compose project identity in `docker-deploy.sh` for deployment and rollback compatibility, and the legacy settings path in `migrate-desktop.sh` for migration discovery. Deployment/migration script text audit is now covered; non-text assets and historical compatibility reconciliation remain open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Audited `.gitignore`, both Dockerfiles, version metadata, backup script, GPU-monitor script, test-batch runner and Python requirements for retired inference naming. No retired Ollama naming or active runtime/client references were found in these eight files. Remaining deployment/migration scripts and historical compatibility reconciliation remain open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Audited asset documentation, CSS assets, license, test runner scripts and Docker environment/ignore files for retired inference naming. Found no matches in seven files; retained the established backend image identity in `scripts/run_tests.sh` because it is shared with deployment/rollback compatibility. Broader tracked-file and historical compatibility reconciliation remains open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Continued the V1.2 retired-inference naming audit across configuration profiles/transfer, diagnostics, event policy, hardware detection, host inference apply, llama runtime, migration, model management/parameters, network access, OBS configuration/status, test-batch tooling, evaluation tooling and webapp (16 Python modules). No retired Ollama naming or active Ollama runtime/client references were found in this batch. Repository-wide audit remains open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Completed case-insensitive content inspection of all 80 tracked files under `tests/`. No active Ollama runtime/client dependency was identified. Retained compatibility coverage in `test_runtime_settings.py` (legacy keys ignored), `test_streamerbot_validation.py` (legacy `ollama_url` input falls back safely), and `test_update_manager.py` (established backend image identity required for deployment/rollback). These are intentionally preserved pending coordinated migration/rollback. Broader tracked-repository source/docs/scripts/assets and historical compatibility audit remains open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Continued the V1.2 retired-inference naming audit across test environment setup, action audit/privacy, backup manager/scheduler, capability contracts/dashboard requests/manager and channel conversation memory (8 files). No retired Ollama naming or active Ollama runtime/client references were found; no fixture changes were warranted. Remaining tracked tests and repository compatibility reconciliation remain open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Continued the V1.2 retired-inference naming audit across event dispatch/policy/reaction/summary, GGUF inspection, hardware detection/GPU selection, and headless chat, connection, event, runtime and stream test modules (16 files). No retired Ollama naming or active Ollama runtime/client references were found; no fixture changes were warranted. Remaining tracked tests and repository compatibility reconciliation remain open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Continued the V1.2 retired-inference naming audit across character guide/library/profile, chat chunking, configuration transfer, diagnostics, discovery-response validation and emote-response validation tests. No retired Ollama naming or active Ollama runtime/client references were found; no test fixture changes were warranted. Remaining tracked test modules and full repository compatibility reconciliation remain open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Continued the V1.2 retired-inference naming audit across character guidance/profile, chat utilities/rhythm, headless runtime/payload/connection policy and event dispatch. No retired Ollama naming or active Ollama runtime/client references were found. No source changes were warranted. Full tracked-file audit and historical compatibility reconciliation remain open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Continued the V1.2 retired-inference naming audit across the web application, OBS integration, stream context/lifecycle, viewer conversation memory and chat routing modules. No retired Ollama naming or active Ollama runtime/client references were found. No source changes were warranted. Full tracked-file audit and historical compatibility reconciliation remain open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Audited Docker/deployment/migration configuration for retired Ollama naming. No active Ollama inference dependency found. Retained the backend image name, Compose project/deployment rollback identifiers, checkout identity and legacy settings migration path because changing them without a coordinated migration could disrupt existing deployments or strand user data. Full tracked-file compatibility audit remains open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Continued the case-insensitive retired-inference naming audit across eight root-level Streamer.bot, update and analytics modules. No retired Ollama naming or active runtime/client references were found. Deployment/configuration files, remaining tracked files and historical compatibility reconciliation remain open. Static text inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Continued the case-insensitive retired-inference naming audit across eight root-level Python/command modules (`personality.py`, `proactive_policy.py`, `prompt_lab.py`, `runtime_settings.py`, `safety_controls.py`, `setup_wizard.py`, `streamerbot-command.py` and `streamerbot_action_policy.py`). No retired Ollama naming or active runtime/client references were found. Full tracked-file and historical compatibility reconciliation remain open. Static text inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Added explicit pending-confirmation tracking to active Character Profile refresh. Profile fields and editor actions remain locked while the asynchronous discard prompt is open, and shared navigation/browser-exit/import protection recognises the pending confirmation. Dashboard app cache key advanced to `20261220-162`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Added explicit pending-confirmation tracking to Character Continuity refresh and reset. The editor and its operation controls remain locked during asynchronous discard/destructive prompts, duplicate operations are rejected, and shared navigation/browser-exit/import protection recognises the pending confirmation. Dashboard app cache key advanced to `20261220-161`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Added shared operation tracking for viewer-profile discard confirmations. Viewer selection changes and saved-list refreshes now lock the editor while asynchronous discard prompts are open, prevent overlapping refreshes, and participate in shared navigation/browser-exit/import protection. Dashboard app cache key advanced to `20261220-160`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Added explicit operation tracking for the network allowlist's asynchronous discard confirmation. The editor remains locked and exposes `aria-busy` while the prompt is pending; overlapping refreshes and shared navigation/browser-exit transitions are blocked until the prompt resolves. Dashboard app cache key advanced to `20261220-159`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Added the automatic-backup schedule's pending discard-confirmation state to the shared in-progress operation tracker. Navigation, browser-exit and shared configuration guards now recognise the asynchronous confirmation interval instead of treating it as idle. Dashboard app cache key advanced to `20261220-158`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Fixed backup-schedule save error handling to preserve the confirmed request-submission flag through later response-validation/read-back errors, ensuring uncertain submitted saves reconcile against canonical saved state instead of being reported as never submitted. Dashboard app cache key advanced to `20261220-157`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Continued the retired-inference naming audit across the dashboard HTML, stylesheet and all seven frontend JavaScript assets. No retired Ollama naming or active runtime/client dependency was found in the frontend presentation layer. Repository-wide tracked-file coverage remains open. Static text inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Continued the retired-inference naming audit across README, three roadmap documents, two developer references and the settings inventory. Found no active Ollama runtime/client dependency; retained only repository identity, legacy Compose volume and migration-input references that remain compatibility contracts. Full tracked-file audit remains open. Static text inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Restored `configurationImportBusy` to the shared in-progress operation tracker. Active configuration-import mutations now remain visible to navigation, browser-exit and other shared guards after the import phase begins, without affecting import preflight. Updated app.js cache key to `20261220-156`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Added single-flight tracking for chatbot runtime-status polling. Overlapping `/api/v1/runtime` refreshes are skipped while a request is active, and the active read is included in shared navigation, exit, import and configuration-mode operation protection. Updated app.js cache key to `20261220-155`. Runtime state interpretation and runtime controls are unchanged. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Corrected per-model inference override operation classification: loading/saving no longer masquerades as an unsaved draft in the shared pending-editor list, and both operations are explicitly included in the shared in-progress operation guard. Updated the model-manager asset cache key. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Audited the stream-safeguard/proactive editor lifecycle across all six controls, dirty-state tracking, shared operation protection, per-key concurrency baselines, exact save acknowledgement and uncertain-outcome canonical read-back. Confirmed saves advance the baseline from the submitted snapshot and newer edits remain unsaved; no additional source defect was identified. Interactive failure/concurrency acceptance and the broader canonical-editor audit remain open. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Associated all six Central Permissions checkboxes with the persistent master-gate guidance using `aria-describedby`, making each control's combined permission prerequisites available to assistive technology. Updated app.js cache key to `20261220-154`. Static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Added single-flight lifecycle tracking for installed-version and migration-status refreshes. Overlapping refresh requests are rejected, and the active refresh participates in shared workspace-navigation, import and Basic-mode operation protection. Updated app.js cache key to `20261220-153`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Added Character Continuity refresh/reset and data-migration apply flags to the shared pending-operation tracker. Workspace navigation, browser-exit warnings, configuration-import blocking and Basic-mode transitions now account for these active persistent-data operations. Updated the app.js cache key to `20261220-152`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Added `characterProfileRefreshInFlight` to the shared pending-operation tracker. Character Profile refreshes now participate in workspace navigation, browser-exit, configuration-import and Basic-mode operation protection, matching the editor's existing single-flight save/refresh lifecycle. Updated the app.js cache key to `20261220-151`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Clarified the primary workspace navigation busy message to match the shared pending-operation guard: active saves, refreshes, previews, imports and system operations must finish before changing pages. No navigation or operation behaviour changed. Updated the app.js cache key to `20261220-150`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Fixed a stale operation-label comparison in primary workspace navigation. The shared pending-editor tracker had been updated to report saves, refreshes, previews, imports and system operations under a new common label, but navigation still checked the retired exact string. Active operations could therefore trigger a discard-draft confirmation instead of blocking navigation. Navigation now matches the shared operation-label prefix, consistent with the Basic-mode guard. Updated the app.js cache key to `20261220-149`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
\n\n## December 20, 2026\n- Audited the generated Streamer.bot event subscription/React editor and canonical save lifecycle. All four JSON-backed values (subscriptions, React choices, per-event guidance and cooldowns) feed the shared dirty-state snapshot. The save path guards overlap, advances expected-value baselines after confirmed saves, preserves concurrent edits and reads canonical settings back after uncertain submitted outcomes. No additional source defect was identified. Interactive failure-path and navigation/unload acceptance remain deferred. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.\n

## December 20, 2026
- Audited the per-model inference override editor's save/refresh lifecycle. The editor maintains a canonical saved baseline, blocks overlapping operations, confirms before discarding drafts, preserves newer edits made during in-flight requests, and reconciles uncertain submitted saves through canonical read-back. No additional source defect was identified. Shared navigation/unload tracker coverage and interactive acceptance remain open. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Audited the remaining three Python test modules not previously represented in the retired-inference naming notes: Prompt Laboratory, pronoun context and request capabilities. No retired Ollama naming or active runtime/client references were found. This closes the identified unreviewed Python test-module batch only; repository-wide tracked-file coverage remains open. Static content inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Continued the case-insensitive retired-inference naming audit across eight additional test modules covering character prompt contracts, chat event payloads and triggers, configuration profiles, network access, partial-download cleanup, personality and proactive policy. No retired Ollama naming or active runtime/client references were found; no compatibility fixtures were changed. Repository-wide audit remains open. Static content inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Twitch bot login and Streamer.bot WebSocket address fields now programmatically reference persistent deployment/network guidance; the chat output platform references separate destination guidance clarifying that outgoing replies do not change incoming event sources. No connection values or runtime behaviour changed. Static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Guarded-action cooldown, action selection and typed-confirmation fields now expose persistent explanatory descriptions to assistive technology, including the supported cooldown range and exact-ID requirements. Existing safety gates and runtime behaviour are unchanged. Static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- OBS connection fields now programmatically reference their persistent help: host and port expose the deployment/reachability guidance, while the password exposes saved-versus-editor credential behaviour. This removes reliance on hover-only titles for these constraints; connection defaults and runtime behaviour are unchanged. Static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Setup preflight navigation buttons now include their specific step title in the accessible name, distinguishing repeated “Open relevant settings” and “Open workspace” controls while retaining each step description association. Navigation destinations and visible labels are unchanged. Bumped the app asset cache key to `20261220-148`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Dashboard GPU utilisation charts now include the owning GPU name (or UUID fallback) in each SVG accessible name, distinguishing multiple otherwise identically named charts for assistive-technology users. Chart rendering and telemetry behaviour are unchanged. Bumped the dashboard-live asset cache key to `20261220-74`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Generated stale-partial cleanup buttons now expose the exact partial-file path in their accessible names, distinguishing otherwise identical destructive controls. Visible labels, path-specific confirmation, and cleanup safeguards are unchanged. Bumped the model-manager asset cache key to `20261220-127`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Model download recovery no longer marks the complete dynamically rebuilt stale-partial inventory as a polite live region. Its dedicated recovery status continues to announce loading, result count/empty state and errors, while individual paths and delete actions remain normally navigable without verbose repeat announcements on refresh. Cleanup behaviour and safeguards are unchanged. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Diagnostics guidance no longer marks the complete dynamically generated issue-card collection as a polite live region. The dedicated diagnostics status remains responsible for announcing check progress and outcome, avoiding repeated verbose announcements of every issue and action on refresh. Diagnostic content and navigation are unchanged. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Dashboard attention no longer marks the complete dynamically replaced issue list as a polite live region. Its changing count/“All clear” summary is now the dedicated atomic status announcement, avoiding repeated verbose announcements of issue descriptions and action buttons on dashboard refresh. Issue content and actions are unchanged. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Configuration Overview no longer marks its entire dynamically replaced summary as a polite live region. Its dedicated refresh-status region continues to announce successful and failed refreshes, avoiding duplicate, potentially verbose announcements of every generated summary section. No overview data or refresh behaviour changed. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Reconciled two remaining active V1.2 roadmap statements that still described the Advanced inventory as covering 48 settings. The current canonical `SAFE_SETTINGS` contract and `SETTINGS_INVENTORY.md` both contain 49 keys, including `consent_prompts_enabled`; updated the active completion statements to 49. Historical December 18 audit notes retain their original 48-key wording as a record of what was true at that time. Static source/document review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Fixed primary workspace tabpanel accessibility associations across all 34 tabpanels. Added stable IDs to the six primary navigation buttons and aligned each tabpanel's `aria-labelledby` with its owning `data-tab-section`; this also removes stale references to a nonexistent Memory tab and incorrect cross-workspace references. Static source consistency only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Corrected the Hardware & inference tabpanel's accessible association from `tab-system` to `tab-models`, matching its Models navigation group and existing `data-tab-section="models"` ownership. No hardware settings or runtime behaviour changed. Static markup inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Expanded Hardware & inference guidance with an explanation of the actual hardware-aware recommendation algorithm and safe manual-tuning boundaries: CPU-only until explicit GPU assignment, container-quota-aware CPU threads, base context/parallel values, selected-GGUF context clamping and VRAM-reserved layer estimates. No recommendation values, saved settings or runtime behaviour changed. Static source/document review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Audited the previously reported Setup & recovery navigation mismatch against the current sidebar and panel markup: its sole destination is System → Monitoring & maintenance and the panel is owned by the System tab, so the stale `overview` assignment is no longer present. Corrected the canonical settings-owner checklist from 48 to 49 supported settings. Broader information-architecture review and functional acceptance remain open; static inspection only, with no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Continued the bounded retired-inference naming audit across eight test modules: action-audit privacy, backup manager/scheduler, capability contracts/dashboard requests/manager, channel conversation memory and character continuity. No retired Ollama naming or active Ollama runtime/client references were found. Repository-wide audit remains open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Continued the bounded retired-inference naming audit across `headless_stream_context.py`, `headless_stream_lifecycle.py`, `host_inference_apply.py`, `llama_runtime.py`, `migration_manager.py`, `model_manager.py`, `model_parameters.py` and `network_access.py`. No retired Ollama naming or active Ollama runtime/client references were found; no compatibility identifiers or current llama.cpp terminology changed. Repository-wide audit remains open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Configuration profile apply confirmation now repeats the validated effect boundary from the preview, and malformed previews without a non-empty effect description are rejected before confirmation. This makes per-model override timing visible at the explicit commit point; no runtime behaviour or restart policy changed.

- Corrected the per-model override profile effect wording after tracing the runtime application helper: changed overrides are consumed on subsequent inference requests for affected models, not only after a model load/reload. This supersedes the previous reload-boundary wording; no restart/reload is triggered.

- Corrected configuration-profile impact guidance for profiles that change only per-model inference overrides: the effect boundary now says affected models consume them when next loaded/reloaded instead of implying immediate use on generic subsequent operations. No restart is triggered and parameter storage is unchanged. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Expanded the settings inventory with the seven canonical per-model inference override fields, their exact validation bounds and effects, blank-field inheritance, and the GGUF context metadata limit. Added non-universal guidance to prefer global inheritance unless a model-specific need is observed. Cross-checked against `model_parameters.py`; documentation/source comparison only, no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Corrected `SETTINGS_INVENTORY.md`: the supported-setting count was stale (48 vs canonical 49), and the inventory omitted the existing `consent_prompts_enabled` control. Added its owner, behaviour, off-by-default status and safety/privacy boundary. Static source/document review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Continued the unsaved-editor tracker audit against model-manager draft/operation state; all reviewed draft surfaces were already tracked, so no speculative code change was made. Audited eight inference/migration-focused test modules for retired Ollama naming; no matches. Broader audits remain open. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Audited six backup/restore/migration/service/test scripts for retired inference naming. No active Ollama runtime dependency found. Preserved the legacy settings path in `migrate-desktop.sh` as a migration source and the isolated test image identity in `scripts/run_tests.sh` pending coordinated compatibility migration. Repository-wide audit and historical migration verification remain open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Audited eight packaging/deployment files for retired inference naming: no active Ollama runtime dependency found. Existing `ollama-streamerbot-interface` image, Compose project and checkout identifiers in `docker-compose.yml`/`docker-deploy.sh` are coupled to deployment-state validation and rollback, so they remain unchanged pending a coordinated migration and rollback plan. Repository-wide audit and migration verification remain open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Continued the bounded case-insensitive retired-inference naming audit across `scripts/run_test_batches.py`, `tools/evaluate_llama_cpp_models.py`, `streamerbot-command.py`, `web/assets/js/dashboard-live.js`, `web/assets/js/event-guidance.js`, `web/assets/js/event-subscriptions.js`, `web/assets/js/settings-search.js` and `web/assets/js/ui-core.js`. No obsolete Ollama references were found; runtime and compatibility identifiers remain unchanged. Repository-wide audit and historical migration verification remain open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Continued the bounded case-insensitive retired-inference naming audit across `event_dispatch_policy.py`, `event_policy.py`, `headless_chat_history.py`, `headless_chat_identity.py`, `headless_chat_payload.py`, `headless_connection_policy.py`, `headless_event_policy.py` and `headless_runtime_policy.py`. No obsolete Ollama references were found; runtime and compatibility identifiers remain unchanged. Repository-wide audit and historical migration verification remain open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Added contextual, non-universal starting examples to stream safeguard help: 30–60 seconds for event deduplication when stable IDs are present, 30 minutes for a quiet proactive period, 15 minutes or longer between proactive messages, and a conservative 1–2 message hourly ceiling (or 0 to disable). Clarified direct-reply/event-reaction boundaries and that the hourly value is a ceiling, not a target. No defaults or saved values changed. App asset cache key advanced to `20261219-144`. Static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Strengthened Configuration Overview response validation: restart-dependent settings and service mappings must have identical unique keys; pending runtime changes must be unique supported startup keys; and the startup comparison must contain exactly the expected connection settings when a running runtime has a valid startup snapshot, otherwise none. Invalid or partial metadata now produces an explicit refresh warning rather than misleading status. Dashboard app asset cache key advanced to `20261219-143`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Corrected the setting-help metadata guard so its recommendation mapping is validated after declaration, preventing a startup-time name-resolution failure. Added rejection of overlapping setting categories and assigned `send_platform` exclusively to output guidance. No recommendation wording or runtime behaviour changed. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Added a startup coverage guard for Advanced settings help metadata: all supported persisted settings must belong to an explicit impact/example/recommendation category, and every category must define all three text types. Future settings cannot silently inherit generic guidance. No current help text or runtime behaviour changed. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Corrected hardware workspace status messaging for an unknown applied baseline: null `restart_required` is no longer presented as “No” or as confirmed current. The UI now shows an explicit unknown state and directs the operator to refresh/review before assuming the saved inference settings are active; applying remains disabled unless a pending apply is confirmed. Dashboard asset cache key advanced to `20261219-142`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Corrected hardware apply-status reporting when no valid applied-settings marker exists: `restart_required` is now unknown instead of incorrectly reporting a pending apply merely because `None != desired`. Valid saved-versus-applied comparisons are unchanged. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Continued the bounded retired-inference naming audit across `backup.sh`, `hardware_detection.py`, `obs_connection_config.py`, `obs_stream_status.py`, `stream_context.py`, `stream_session_lifecycle.py`, `chat_routing.py` and `chat_trigger_policy.py`. No Ollama references were found; no compatibility identifiers or active llama.cpp terminology changed. Repository-wide audit remains open. Static inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Made Configuration Overview per-model override comparison schema-driven: it now iterates the canonical `PARAMETER_BOUNDS` from `model_parameters.py` instead of maintaining a separate field tuple. Newly supported model parameters will automatically appear in the global-versus-effective comparison, preventing another silent omission like the previously missing `inference_timeout`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Completed another Configuration Overview per-model comparison field: supported model-specific `inference_timeout` overrides are now included alongside sampling/context parameters, so the overview no longer omits an effective per-model runtime timeout. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Corrected Configuration Overview model-specific override reporting: an unreadable/invalid override store is now explicitly marked unavailable and shown with a refresh warning, rather than being represented as an empty map that falsely implied no overrides were configured. A successfully read empty store still reports that global inference settings apply. Frontend validates the new availability field; cache key advanced to `20261219-141`. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Added a fail-closed coverage guard for setting-consumption metadata: all 49 supported persisted settings must be explicitly classified, and removed/unknown keys cannot silently fall back to generic application-timing guidance. Existing classifications and runtime behaviour are unchanged. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Hardened Configuration Overview hardware apply-status reporting: missing or malformed `restart_required` metadata now remains unknown instead of being coerced to `false` and displayed as confirmed up to date. The existing UI distinguishes pending, confirmed-current and unavailable states. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 19, 2026 V1.2 personality-save submission recovery: the personality/response-default editor previously marked its save as submitted only after awaiting the API response, so a lost response could be misreported as a request that was never sent. It now records submission immediately after creating the request promise and preserves that state using the shared API error metadata in the catch path. Uncertain outcomes proceed to canonical settings read-back while preserving the editor draft; pre-request failures remain explicitly unsent. Dashboard asset cache key advanced to `20261219-140`. Static source-flow review only; failure-injection and browser acceptance remain deferred.

> December 19, 2026 V1.2 configuration-overview consumption-map integrity: the dashboard now verifies that grouped application-timing metadata contains exactly the reported number of saved settings, with no duplicate setting keys or group modes. An incomplete or duplicated map is rejected with a clear refresh warning instead of being displayed as a complete “every saved setting” map. This hardens the frontend/backend overview contract without changing setting consumption or runtime behaviour. Static source-flow review only; malformed-response and browser acceptance remain deferred. Dashboard asset cache key advanced to `20261219-139`.

- Continued the retired inference naming audit across the web interface and user/developer documentation. No active Ollama inference/client references were found in the dashboard HTML/CSS/JavaScript assets or code-audit/asset docs. Repository/clone naming and explicitly retained legacy Compose project/volume identifiers remain documented for compatibility and were not renamed. Repository-wide audit remains open; static inspection only.

- Corrected OBS connection-setting apply guidance: saving host/port does not trigger an immediate status query. The runtime reads the new endpoint during OBS reconciliation after a Streamer.bot connection/reconnection; an already-connected runtime continues with its existing reconciliation state until that lifecycle boundary. No runtime behaviour changed. Static source-flow review only; connection/reconnection acceptance remains deferred.

> December 19, 2026 V1.2 configuration overview and connection-editor contextual help: added action-specific tooltips to Refresh overview and Save Streamer.bot settings. The overview tooltip makes its read-only/no-apply/no-restart boundary explicit; the connection save tooltip identifies the three persisted values and explains that restart-bound changes are consumed after a chatbot runtime restart, not by saving alone. No application behaviour changed. Static markup review only; rendered tooltip, keyboard and assistive-technology acceptance remain deferred. Dashboard asset cache key advanced to `20261219-135`.

> December 19, 2026 V1.2 configuration-overview comparison completeness: the running-chatbot restart comparison now renders every pending restart-bound setting, even if a corresponding saved-versus-loaded value pair is missing from an otherwise shape-valid response. Missing pairs are labelled unavailable and direct the operator to refresh, rather than silently hiding a pending setting whenever at least one other comparison is present. This is display/reconciliation clarity only; backend comparison scope and restart behaviour are unchanged. Static source-flow review only; malformed-response and browser acceptance remain deferred. Dashboard asset cache key advanced to `20261219-134`.

> December 19, 2026 V1.2 retired inference naming audit — test-suite batches: inspected 32 additional tracked test modules with case-insensitive content search, covering llama.cpp/runtime/model management, inference apply, migration/settings, dashboard webapp, backup, configuration, diagnostics, hardware, character/memory, event policy, headless runtime, network access and Streamer.bot validation. No matches were found in the majority of these files. The remaining `ollama_url` and `ollama_gpu_selection` occurrences in `tests/test_runtime_settings.py` and `tests/test_streamerbot_validation.py` are intentional legacy-input migration fixtures/assertions; `tests/test_update_manager.py` asserts the retained Docker image identifier. These are compatibility contracts, not active runtime dependencies, and were left unchanged. This batch is not the complete repository-wide audit. Static content inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 19, 2026 V1.2 retired inference naming audit — Streamer.bot integration batch: inspected `streamerbot_ai.py`, `streamerbot_request_policy.py`, `streamerbot_action_policy.py`, `streamerbot_connection.py`, `streamerbot_data.py`, `streamerbot_diagnostics.py`, `streamerbot_protocol.py` and `streamerbot-command.py` using case-insensitive content search. No retired Ollama naming or active Ollama runtime/client references were found. The current Streamer.bot command client and integration modules are backend-neutral and remain unchanged. The repository-wide tracked-file audit remains open. Static content inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 19, 2026 V1.2 retired inference naming audit — documentation and deployment batch: inspected `ROADMAP.md`, `ROADMAP_UI.md`, `ROADMAP_V1.1.md`, `SETTINGS_INVENTORY.md`, `backup.sh`, `docker-apply-inference.sh`, `docker-compose.yml` and `docker-deploy.sh` using case-insensitive content search. The older roadmaps and inspected backup/apply scripts contain no retired inference naming. `SETTINGS_INVENTORY.md` explicitly documents the migration-only `ollama_url` and `ollama_gpu_selection` keys. Compose/deployment matches are retained Docker image, Compose project, state-validation and checkout identifiers; they are not active inference-service configuration. No compatibility or deployment identifiers were renamed. The repository-wide tracked-file audit remains open. Static content inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 19, 2026 V1.2 uncertain viewer-note save list reconciliation: separated canonical saved-record read-back from the subsequent viewer-list refresh. A failed or rejected list refresh now produces a stale-list warning without misclassifying the successful canonical read-back as a read-back failure. Static source-flow review only; failure-injection and browser acceptance remain deferred.

> December 19, 2026 V1.2 viewer-note save read-back visibility: confirmed viewer-note saves now inspect the viewer-list refresh result. If the follow-up list read fails or is superseded, the UI keeps the mutation marked as confirmed and explicitly warns that the list may be stale before further selection/editing. Static source-flow review only; failure-injection and browser acceptance remain deferred.

> December 19, 2026 V1.2 mutation recovery follow-up: inference-timeout and curiosity-card reset catch handlers now preserve their pre-await submission flags when merging shared API metadata. This prevents locally-created response-validation errors (which have no submission metadata) from overwriting a confirmed dispatch and bypassing canonical read-back. Static source-flow review only; failure-injection and browser acceptance remain deferred.

> December 19, 2026 V1.2 mutation acknowledgement recovery: inference-timeout saves and curiosity-card resets now retain an explicit submitted flag across response parsing and validation. If the server receives a mutation but returns an unusable acknowledgement, both flows reconcile canonical saved state rather than claiming no request was sent. Static source-flow review only; failure-injection and browser acceptance remain deferred.

> December 19, 2026 V1.2 viewer deletion reconciliation: distinguish confirmed profile-and-memory deletion from subsequent viewer-list refresh failure. Confirmed destructive operations remain confirmed even if read-back fails; uncertain acknowledgements still trigger canonical list reconciliation, with separate conversation and digest retention called out. Static source-flow review only; failure-injection and browser acceptance remain deferred.

> December 19, 2026 V1.2 mutation-submission recovery: analytics-history deletion now records submission before awaiting its request, and pre-update checkpoint error handling preserves the submitted flag already set before await. Both uncertain outcomes retain their canonical report/status and backup-inventory reconciliation paths. Static source-flow review only; failure-injection and browser acceptance remain deferred.

> December 19, 2026 V1.2 mutation-submission recovery: saved-profile deletion now retains its explicit submitted state when later response handling fails, and verified-backup creation now marks submission before awaiting the request. Both paths therefore reconcile canonical inventory after uncertain acknowledgements instead of incorrectly reporting that no request was sent. Static source-flow review only; failure-injection and browser acceptance remain deferred.

> December 19, 2026 V1.2 uncertain profile-apply partial-refresh recovery: when a submitted profile apply has an unconfirmed acknowledgement but canonical preview matches the selected profile, the dashboard now independently attempts global settings, all affected editors, configuration overview and runtime status. A failed global-settings read no longer short-circuits the remaining refreshes; every failed view is named in the aggregate warning. Profile equality, active-profile marker and transaction acknowledgement remain separate facts, and running services are not restarted. Static source-flow review only; failure-injection and browser acceptance remain deferred.

> December 19, 2026 V1.2 confirmed profile-apply read-back visibility: after the server confirms a saved-profile apply, the dashboard now independently refreshes the saved-profile inventory, configuration overview and runtime status. Each refresh must return an explicit success result; rejected or unsuccessful reads are named in the operator status instead of being silently ignored or logged only to the console. The applied desired configuration remains distinct from running-service state, and no restart is triggered. Static source-flow review only; failure-injection and browser acceptance remain deferred.

> December 19, 2026 V1.2 runtime refresh outcome contract: runtime refresh now returns an explicit boolean for the runtime-status read, allowing configuration-import reconciliation to distinguish a newly rendered snapshot from a retained stale one. Download-status polling remains independent and cannot turn a successful runtime read into a false failure. This corrects the import reconciler’s reliance on a success value that the prior refresh helper did not expose. Static source-flow review only; failure-injection acceptance remains deferred.

> December 19, 2026 V1.2 configuration-import runtime-state reconciliation: confirmed imports and imports whose acknowledgement is lost now refresh runtime status independently alongside saved settings and affected editor read-backs. A failed runtime refresh is included in the partial-reconciliation warning, preventing the dashboard from silently retaining pre-import runtime status; no runtime restart is triggered. Static source-flow review only; runtime freshness acceptance remains deferred.

> December 19, 2026 V1.2 configuration-import partial-refresh recovery: confirmed and uncertain imports now attempt all affected editor read-backs even if the global settings reload fails. The global-settings failure is retained in the aggregate failure list instead of returning early or skipping every other editor refresh; each independently refreshable workspace can still reconcile, and any remaining stale editor is named for manual recovery. Import state is not rolled back and manual apply/restart policy is unchanged. Static source-flow review only; failure-injection acceptance remains deferred.

> December 19, 2026 V1.2 saved-profile template creation recovery: built-in template creation now records the POST submission boundary before awaiting its acknowledgement. A lost or malformed acknowledgement triggers canonical saved-profile inventory refresh and tells the operator to inspect the inventory before retrying; confirmed creation followed by a failed list/editor refresh is reported as a successful creation with incomplete follow-up rather than as a failed create. Template profiles remain saved drafts and are not applied automatically. Static source-flow review only; response-loss and inventory-refresh failure acceptance remain deferred.

> December 19, 2026 V1.2 saved-profile mutation submission tracking: profile create, update, duplicate and delete now record request submission immediately after constructing each POST promise and before awaiting its response. If the browser request is dispatched but its acknowledgement is lost or malformed, the existing inventory reconciliation runs instead of incorrectly reporting that no request was sent. Revision checks, confirmations, draft preservation and the distinction between saved profiles and applied settings remain unchanged. Static source-flow review only; failure-injection and concurrent-operation acceptance remain deferred.

> December 19, 2026 V1.2 Character Library mutation submission tracking: create, update, activate, delete and import now record submission immediately after constructing the POST promise, before awaiting the response. Unacknowledged or malformed responses therefore trigger the existing library/profile reconciliation flow and cannot be misreported as operations that were never submitted. Local file parsing, revision validation and confirmation still occur before mutation submission. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

> December 19, 2026 V1.2 character-profile restore submission tracking: default-profile reset and previous-version restore now mark their POST mutations submitted immediately after creating the API request promise, before awaiting acknowledgement. If the response is lost or malformed after the server applies the change, existing active-profile/version-history reconciliation runs and the UI no longer incorrectly reports that no restore request was submitted. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Corrected OBS editor mutation tracking across the endpoint, credential-replacement and reconciliation steps. Each step now records submission immediately after creating its API request promise, before awaiting the response, so lost or malformed acknowledgements preserve accurate partial-save reporting and trigger canonical status reconciliation where possible. Existing separate-mutation boundaries and draft preservation remain intact. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Corrected automatic backup schedule save tracking. The dashboard now marks the schedule mutation submitted before awaiting the response and preserves that state through validation failures. Lost or malformed acknowledgements therefore trigger canonical schedule read-back and preserve the operator's draft instead of incorrectly reporting that the save was never submitted. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Corrected emergency-stop mutation tracking. Activation and clearing now mark the request submitted before awaiting its response, preserving that state through response-validation failures so uncertain outcomes always reconcile against the persisted emergency-stop state. This avoids falsely reporting that no change was requested when the server may already have blocked or re-enabled outbound effects. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Corrected submission tracking for additive data migrations and pre-update backup creation. Both operations now mark the mutation submitted as soon as the API request promise is created and retain that state if awaiting or validating the response fails. Uncertain migration outcomes refresh installed migration status; uncertain backup outcomes refresh update status and backup inventory. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Corrected dashboard token rotation submission tracking. The client now treats the rotation as submitted immediately after creating the API request promise, so a lost or malformed response warns that the previous token may already be invalid and directs recovery through deployment token configuration. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Corrected network allowlist save submission tracking. The client now marks the mutation submitted immediately after creating the API request promise and preserves that state if awaiting or validating the response fails, ensuring uncertain outcomes use canonical read-back rather than a false “not submitted” message. Existing stale-revision handling is unchanged. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Fixed configuration-import submission tracking: the request is now marked submitted immediately after the shared API promise is created, before awaiting it. Lost acknowledgements and subsequent errors therefore use canonical import reconciliation instead of being reported as a request that was never sent. Pre-submission validation and confirmation paths remain unchanged. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Corrected saved configuration-profile apply submission tracking. Once the shared API request promise is created, later refresh/read-back errors can no longer be misreported as proof that no apply request was sent; the existing canonical reconciliation path is used instead. Explicit pre-submission failures remain distinguishable. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Added contextual action guidance for chatbot runtime start/stop, setup completion/reopen, personality save/preview, destructive conversation-context clearing, model identifier and inference timeout saves, Advanced inventory bulk save, hardware refresh/save, profile reload, emergency stop, update/capability refresh and application-data backup operations. The descriptions clarify service scope, persistence and consumption timing, destructive boundaries, stale-baseline protection and backup exclusions. Behaviour is unchanged. Static markup review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Added contextual action guidance to stream event/reaction settings, stream safeguards, guarded Streamer.bot actions, GGUF download/library operations, viewer retention and notes, retained digest inspection, character-continuity interests and Offline Test Mode. Tooltips clarify persistence, execution, activation, deletion and history boundaries without changing workflow behaviour. Static markup review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Added contextual action guidance across Prompt Laboratory draft lifecycle, model repository discovery, model activation, partial-download recovery, hardware recommendations and pre-update backup. The descriptions distinguish editor/library changes from live application, read-only inspection from downloads, model selection from llama.cpp apply/restart, and backup creation from update/migration. Behaviour is unchanged. Static markup review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Added contextual action guidance to the saved-character library and Prompt Laboratory. Character tooltips distinguish loading/activation from creating, updating, exporting and importing library entries; prompt preview/comparison guidance clarifies local-only output and that comparison does not alter the active character. Behaviour is unchanged. Static markup review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Clarified Basic/Advanced view switching and dashboard refresh, and added contextual help for saved-profile template creation, creation from current settings, updating and duplication. Tooltips distinguish editing stored profiles from activating/applying runtime configuration; behaviour is unchanged. Static markup review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Added contextual help to setup wizard preflight, local inference preview, Offline Test Mode navigation and synthetic event-reaction preview. Tooltips explain which actions are read-only, which output stays local, and that synthetic event previews do not produce public output, Streamer.bot actions, viewer-history writes or live stream-state changes. Setup behaviour is unchanged. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Added contextual help to saved-profile export and JSON import actions. Export guidance clarifies that it transfers the selected saved profile without applying it; import guidance distinguishes validating/saving the profile from the separate Preview and apply activation workflow. Profile behaviour is unchanged. Static markup review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Added contextual help to configuration export, copy-export and import-preview actions. Tooltips explain excluded credentials/tokens/URLs/logs, distinguish copying the current editor JSON from generating a fresh export, and clarify that preview is non-mutating while apply remains a separate confirmed operation with a verified safety backup. Transfer behaviour is unchanged. Static markup review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Added contextual guidance to Streamer.bot capability discovery, safe integration connection checks, the diagnostics self-check and diagnostic report copying. The help distinguishes read-only inventory from action execution, connectivity checks from end-to-end workflow acceptance, and copying an existing sanitized report from running another check. No runtime or integration behaviour changed. Static markup review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Clarified analytics Refresh and Export CSV actions with contextual help: refresh reloads the selected aggregate reporting window without changing collection or retention, while export downloads the currently displayed aggregate report without modifying stored history. Existing destructive-history guidance and analytics behaviour are unchanged. Static markup review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Added contextual action guidance to the network allowlist, central permissions, automatic-backup schedule and active character-profile editors. Refresh/save tooltips explain discard confirmation, persistence boundaries, network lockout risk, emergency-stop independence, scheduled-run timing and next-chat character use without changing operation semantics. Static markup review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Continued the bounded retired-inference naming audit across eight runtime, model, migration, test-runner and command-client modules (`host_inference_apply.py`, `llama_runtime.py`, `migration_manager.py`, `model_manager.py`, `model_parameters.py`, `runtime_settings.py`, `scripts/run_test_batches.py` and `streamerbot-command.py`). No retired Ollama references or active Ollama runtime invocations were found in this batch. The repository-wide tracked-file audit remains open; no blanket rename was made. Static source inspection only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Protected Streamer.bot source-level Listen to all / Stop all actions against stale asynchronous confirmations. The bulk action now verifies that its request is still current, every captured event control remains connected, and all captured checked states are unchanged before applying; concurrent edits or catalog re-rendering cancel the bulk change with clear feedback. Cache key advanced to `20261219-5`. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

- Improved settings-search privacy by removing live control values from the indexed search corpus. Matching remains based on labels, accessible descriptions, help/search metadata, names and IDs, so populated credentials, tokens, private URLs and other configuration values are not examined. Cache key advanced to `20261219-03`. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

## December 19, 2026
### web/assets/js/app.js
- Corrected Offline Test Mode mutation tracking: the client now records submission immediately after creating the save request promise. Lost or malformed acknowledgements enter the existing unknown-state recovery path and do not leave the UI assuming the previous outbound-chat safety mode is still active. Static source-flow review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.
### web/assets/js/app.js
- Hardened the OBS dashboard-password clear flow: credential deletion and follow-up OBS reconciliation now have separate submitted/acknowledged boundaries. An uncertain reconciliation response is no longer conflated with a reconciliation request that was never sent; canonical credential-status read-back remains in place. Static source-flow review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.
- Tightened privacy-safe recent audit summaries: only bounded identifier-shaped event names and timezone-qualified ISO timestamps are exposed; free-form text and malformed timestamps are omitted. Source audit records are not modified. Static review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Hardened privacy-safe diagnostics against malformed top-level llama.cpp/Streamer.bot snapshots and credential-bearing connection URLs. Diagnostic target output now contains only a parsed host and optional port; credentials, paths, query strings and fragments are excluded, and capability status is allowlisted. Static review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Improved settings-search accessibility by removing live-region behaviour from the dynamically populated listbox and adding a dedicated polite, atomic status announcement for result counts and no-match outcomes. Clearing or closing search clears stale result announcements; keyboard active-descendant navigation and result selection are unchanged. Settings-search asset cache key advanced to `20261219-02`. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

## December 19, 2026
- Improved model-download progress accessibility with an explicit accessible name and descriptions linked to download guidance/status. Unknown file-size totals now render as indeterminate progress rather than a false 0%; known totals retain percentage progress. Model-manager asset cache key advanced to `20261219-126`. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

## December 19, 2026
- Added explicit atomic status semantics to llama.cpp readiness, model-download progress and hardware/dashboard GPU telemetry. These frequently refreshed observational values are exposed as status content without continuous live announcements, avoiding screen-reader interruption; action/result feedback continues to use polite live regions. Dashboard asset cache key advanced to `20261219-125`. Static markup/source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

## December 19, 2026
- Audited eight additional deployment, recovery, test-runner and model-evaluation scripts for retired Ollama naming. No active Ollama runtime invocation was found. Preserved the legacy Docker test-image identifier because it is coupled to existing Compose/deployment compatibility naming. Static text inspection only; no tests/builds/browser checks/runtime validation/deployments.

## December 19, 2026
- Continued the retired-inference naming audit across eight remaining test modules and eight documentation/deployment/configuration files. No active Ollama runtime invocation was found. Preserved legacy settings migration fixtures, repository identity, historical Compose image/project/volume names, the desktop settings fallback and the active GGUF model recovery input rather than performing unsafe blanket renames. Repository-wide tracked-file coverage is still not claimed. Static review only; no tests/builds/browser checks/runtime validation/deployments.

## December 19, 2026
- Continued the bounded retired-inference naming audit across 15 test modules covering typed request payloads, usage analytics, viewer memory/context, web model management, UI contracts, webapp and websocket requests, character-library audit, capability contracts and chat chunking. No obsolete Ollama naming was found. The repository-wide audit remains open. Static text inspection only; no tests/builds/browser checks/runtime validation/deployments.

## December 19, 2026
- Continued the bounded retired-inference naming audit across eight test modules. Renamed the misleading `_ollama_response` test helper in `tests/test_streamerbot_validation.py` to `_chat_completion_response`, matching the generic OpenAI-compatible chat-completion payload it supplies. Kept the `ollama_url` field in the migration-compatibility test because it deliberately verifies that legacy persisted settings fall back to defaults; removing that assertion would weaken migration coverage. No other obsolete naming was found in this batch. Static source review only; no tests/builds/browser checks/runtime validation/deployments.

> December 19, 2026 V1.2 prompt-contract terminology cleanup: made the prompt-contract test module description and model-size test name backend-neutral; assertions and coverage unchanged. Tests not run.

> December 19, 2026 V1.2 follow-up cleanup: corrected `tests/test_webapp.py` to load the renamed `streamerbot-command.py` client instead of the removed `ollama-example.py` path. No test logic or command contract changed; tests were not run.

> December 19, 2026 V1.2 retired inference naming audit (bounded batch): reviewed the primary docs, settings inventory, dashboard assets, core inference/migration/configuration modules, desktop migration helper, Compose/deployment scripts and migration/retirement tests. Clarified that persisted `ollama_url` / `ollama_gpu_selection` are migration-only, while `MODEL_FILE` and `LLAMA_MODEL` remain active GGUF deployment compatibility inputs. Docker image/project identifiers, historical settings paths and the repository slug remain compatibility identifiers; no blind renames or runtime changes were made. This is not yet a repository-wide content-search completion claim.

> December 19, 2026 V1.2 shared Offline Test Mode/runtime busy-state follow-up: runtime action controls now re-render as soon as a mode save starts and when it finishes, so their disabled state matches the existing handler-level mutual-exclusion guard throughout the request. This closes a UI-state gap without changing runtime or safety policy. Dashboard asset cache key advanced to `20261219-124`. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 Offline Test Mode/runtime operation serialization: prevented runtime lifecycle/context actions from overlapping an Offline Test Mode save, and prevented mode edits/saves while a runtime operation is active. Both workspaces now reflect the shared busy window in disabled controls and `aria-busy` state. This closes a safety-state race without changing backend policy or runtime semantics. Dashboard asset cache key advanced to `20261219-123`. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 backup-schedule confirmation serialization: opening the unsaved-change discard dialog now locks schedule fields and save/refresh actions, announces the pending confirmation through the status region's `aria-busy`, and prevents a save from starting behind the dialog. The lock is released for confirm, cancel and error outcomes; snapshot and latest-confirmation ownership checks remain active. Dashboard asset cache key advanced to `20261219-122`. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.\n\n> December 19, 2026 V1.2 backup-schedule refresh confirmation protection: the automatic-backup schedule refresh now binds its asynchronous discard confirmation to the exact editor draft and saved baseline, with latest-confirmation ownership. Edits or baseline changes while the dialog is open cancel the refresh and preserve current values. Dashboard asset cache key advanced to `20261219-121`. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.\n\n> December 19, 2026 V1.2 model override action guidance: added operation-specific accessible descriptions and tooltips to load and save controls, and associated the live feedback region with the shared explanation of model scope and next-inference application. Load is explicitly read-only; save does not imply a service restart. Existing clear-overrides guidance remains. Dashboard asset cache key advanced to `20261219-118`. Static markup review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 per-model override confirmation race protection: refresh discard and clear-overrides confirmations now capture the exact editor draft, saved baseline and active model. If the editor changes, another confirmation supersedes the pending one, or the saved model/baseline changes before the dialog resolves, the stale operation is cancelled and current values are preserved. No inference, persistence or reset semantics changed. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run. Dashboard asset cache key advanced to `20261219-117`.

> December 19, 2026 V1.2 viewer-history and fact-provenance guidance: explained that the timeline context preview is a bounded inspection, not a prediction or a live inference request. Added provenance guidance distinguishing confidence estimates from verified truth and clarifying safe-source display. Added descriptive tooltips and accessible descriptions for the load actions and result regions. No data, privacy, retention or inference behaviour changed. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run. Dashboard asset cache key advanced to `20261219-116`.

> December 19, 2026 V1.2 viewer-digest mutation recovery: restored still-visible excerpt action buttons after a failed mutation/read-back sequence. A failed refresh previously left the previous digest list on screen with every action permanently disabled. Buttons are now restored only when their original elements remain connected, while successful refreshes retain the newly rendered controls. Static source review only; no tests, builds, browser checks, runtime validation, deployments or GitHub Actions were run. Dashboard asset cache key advanced to `20261219-115`.

> December 19, 2026 V1.2 saved-profile selection confirmation race protection: profile switching now uses latest-selection ownership across asynchronous discard confirmation. A superseded dialog cannot revert a newer selector choice or launch a stale profile load, and the active confirmation verifies the exact editor draft and selection before proceeding. Dashboard asset cache key advanced to `20261219-112`. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 saved-profile refresh confirmation draft protection: refreshing saved profiles now binds the discard confirmation to the exact editor name/JSON values and selected profile identity. If the editor or selection changes while the asynchronous dialog is open, refresh is cancelled and the current draft is preserved. Dashboard asset cache key advanced to `20261219-111`. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 viewer-memory refresh confirmation snapshot protection: refreshing the saved viewer list now captures the complete viewer editor state and selected profile before the asynchronous discard confirmation. It rechecks both after confirmation and cancels refresh with an explicit preservation message if the operator edits any field or changes selection while the dialog is open. The existing latest-request ownership, in-flight save/delete exclusion and response-time draft preservation remain intact. Static source-flow review only; no tests, builds, browser checks, deployments or GitHub Actions were run. Dashboard asset cache key advanced to `20261219-110`.

> December 19, 2026 V1.2 OBS settings refresh confirmation snapshot protection: refreshing saved OBS connection settings now captures the exact host, port and password editor values together with the saved credential/configuration baseline before the asynchronous discard confirmation. It rechecks both snapshots after confirmation and cancels refresh with an explicit preservation message if either changed, rather than replacing newer connection edits. Existing operation locking, credential revision handling and endpoint/credential save reconciliation remain unchanged. Static source-flow review only; no tests, builds, browser checks, deployments or GitHub Actions were run. Dashboard asset cache key advanced to `20261219-109`.

> December 19, 2026 V1.2 network allowlist refresh draft protection: refresh now snapshots the exact editor text and saved allowlist baseline before the asynchronous discard confirmation. It rechecks both after confirmation and cancels if either changed, preventing a delayed refresh from discarding newer security configuration edits or reconciling against a superseded baseline. Existing current-client-IP protection and stale-revision handling are unchanged. Dashboard asset cache key advanced to `20261219-108`. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 central permissions refresh draft protection: refresh now snapshots all six permission switches before presenting the discard confirmation and verifies the same snapshot after the dialog closes. If an operator changes a switch while confirmation is open, the refresh is cancelled instead of discarding the newer draft. Existing save/refresh mutual exclusion and canonical uncertain-save read-back remain intact. Dashboard asset cache key advanced to `20261219-107`. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 Configuration Overview refresh concurrency: latest-request ownership now prevents stale overlapping overview responses or errors from replacing current data or clearing a newer request's busy state. Removed an unrelated save-submission-state assignment from the overview refresh catch path. Dashboard asset cache key advanced to `20261219-105`. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 Advanced settings refresh concurrency and draft protection: inventory and compatibility refreshes now reject stale overlapping responses and stale failures, and only the latest request may clear the loading state. The refresh snapshots pending setting edits before dispatch and preserves the current draft/reset staging if the editor changes before the response arrives. No settings are applied or saved by refresh. Dashboard asset cache key advanced to `20261219-104`. Static source-flow review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 single-setting uncertain-save baseline reconciliation: character-guidance and viewer-retention editors now mark the canonical key as explicitly persisted when a post-submit settings read-back confirms it. Previously the canonical value was refreshed but the `is_set` baseline flag remained at its pre-request value; if the original setting was absent, the next save could incorrectly submit an unset baseline and conflict with the editor's own confirmed save. Failed read-back still invalidates the baseline, and drafts remain preserved. Dashboard asset cache key advanced to `20261219-103`. Static source-flow review only; failure-injection and concurrent-save acceptance remain deferred.

> December 19, 2026 V1.2 documentation formatting repair: restored actual line breaks throughout historical changelog entries that had been stored as literal escaped newline text. Existing implementation details, commit history references and validation status are unchanged.

> December 19, 2026 V1.2 configuration-import reconciliation isolation: the three workflows that refresh all affected editors after configuration import or profile activation now defer each refresh invocation into its own promise. `Promise.allSettled` therefore captures both asynchronous rejections and synchronous exceptions thrown while a refresh starts, allowing the other editors to reconcile and the operator to receive a complete failure list. Dashboard asset cache key advanced to `20261219-102`. Static source-flow review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 backup-restore submission-boundary recovery: the restore catch path now honours the shared API helper's `requestSubmitted` metadata. A failure before browser submission is reported as not started and does not trigger a misleading inventory refresh or uncertain restore warning; submitted requests still refresh the backup inventory and require active-state inspection when acknowledgement is missing. Confirmed runtime rejection and successful restore handling are unchanged. Dashboard asset cache key advanced to `20261219-101`. Static source-flow review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 active Character Profile refresh concurrency protection: active-profile reloads now use a single-flight guard and disable conflicting save/restore actions while loading. Reload captures the editor snapshot before confirmation and cancels if the draft changes while the confirmation is open. If the editor changes during the network request, the refreshed canonical baseline and version inventory are accepted while the newer editor contents are preserved as unsaved work. No profile persistence, version-history or library semantics changed. Dashboard asset cache key advanced to `20261219-100`. Static source-flow review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 Prompt Laboratory preview snapshot protection: candidate A/B previews now capture the message, both candidate prompts and shared personality/response overrides before dispatch. Late responses are ignored if the editor changed or a newer preview for that candidate superseded them, and stale failures do not replace current status. Compare stops if its sequential A/B requests no longer represent one consistent editor snapshot. No live settings, active character or chat delivery behaviour changed. Dashboard asset cache key advanced to `20261219-99`. Static source-flow review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 Viewer Memory inspection request snapshots: timeline and fact-provenance panels now compare the current viewer ID and search text with the exact criteria captured at request start before rendering. If the operator changes either field while a request is pending, stale results are not presented under the new criteria; existing results remain visible and the status requests a fresh load. No server, history, fact or retention behaviour changed. Dashboard asset cache key advanced to `20261219-98`. Static source-flow review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 viewer-profile refresh concurrency protection: added latest-request-wins ownership to viewer-list refreshes so stale responses cannot overwrite newer inventory or clear a newer request's loading state. The refresh captures the editor snapshot and selected viewer before dispatch; edits made while data is loading are preserved, and an existing selection is retained when it remains in the returned inventory. No viewer data, retention, deletion or persistence semantics changed. Dashboard asset cache key advanced to `20261219-97`. Static source-flow review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

> December 19, 2026 V1.2 viewer-facts empty-state syntax correction: fixed a missing statement separator between the empty-state message assignment and its append operation. The malformed statement prevented the dashboard application script from parsing, so the viewer-facts panel could not be reached and the wider app script was at risk of failing to load. The empty-state wording and provenance behaviour are unchanged. Static source inspection only; no build or browser validation was run.

> December 19, 2026 V1.2 safety, viewer, continuity and inference mutation-submission alignment: action allowlist, Offline Test Mode, curiosity-card save, viewer-note save, hardware save and inference apply now distinguish a request that failed before browser submission from a dispatched request whose response was lost or invalid. Local submitted flags advance only after the shared API helper returns a fetch promise, while catch handlers also preserve `error.requestSubmitted` for network/await failures. Existing conflict handling, canonical read-back, draft preservation, emergency safeguards and manual inference-apply policy are unchanged. Static source-flow review only; failure-injection and live-service acceptance remain deferred.

> December 19, 2026 V1.2 configuration import submission-boundary correction: the import workflow now marks its local request as submitted only after the shared API helper returns a fetch promise, and its catch also preserves the helper’s `error.requestSubmitted` metadata. Failures before browser submission no longer trigger package/canonical read-back or imply that an import may have run; dispatched requests and response-validation failures continue through the existing fingerprint reconciliation and backup-history recovery guidance. Confirmation, pre-import safety checkpoint, package snapshot protection, import semantics and manual restart policy are unchanged. Static source-flow review only; failure-injection acceptance remains deferred.

> December 19, 2026 V1.2 canonical-editor mutation submission alignment: the event subscription/reaction editor, stream safeguards/proactive limits, Streamer.bot connection editor and personality/response editor now set their local submitted-state flags only after the shared API helper returns a request promise, and preserve the helper's `error.requestSubmitted` metadata on failure. A successful response followed by response-validation failure still counts as submitted; a synchronous/pre-submission failure does not. Existing stale-write conflict handling, canonical read-back, draft snapshots and runtime behaviour are unchanged. Static source review only; failure-injection acceptance remains deferred.

> December 19, 2026 V1.2 shared mutation request-submission boundary repair: corrected the central dashboard API helper so it marks a mutation submitted only after `fetch()` successfully returns its request promise. The helper previously initialized the submission flag but never advanced it, causing its error metadata and shared feedback to classify even genuinely dispatched requests as not submitted. Model-specific override save/reset, downloaded-GGUF removal/selection, and global model-identifier/inference-timeout saves now consume that confirmed boundary rather than setting local flags before calling the helper. Existing 409 conflict handling, canonical read-back, draft preservation, model selection and runtime restart semantics are unchanged. Static source review only; failure-injection acceptance remains deferred.

> December 19, 2026 V1.2 security, safety and backup mutation submission correction: dashboard-token rotation, emergency-stop changes and verified-backup creation now use the shared API helper's confirmed request-submission state when deciding whether an outcome may be uncertain. Viewer-digest mutations were also aligned with the same boundary. A failure before fetch submission is reported as not submitted; only a request that actually reached the browser fetch boundary enters the existing reconciliation or recovery path. Token invalidation warnings, emergency-stop read-back, backup inventory inspection, confirmations and backend semantics are unchanged. Static source review only; failure-injection acceptance remains deferred.

> December 19, 2026 V1.2 confirmed mutation-submission boundaries for security and recovery operations: network-allowlist saves, migration application, pre-update checkpoint creation, aggregate-analytics deletion, curiosity-card reset and viewer-record deletion now derive uncertain-outcome handling from the shared API helper's actual `fetch()` submission state. Failures before submission no longer trigger misleading canonical read-back or claim that a destructive/recovery request may have run; failures after submission retain their existing reconciliation paths. No backend semantics, confirmations, retention rules or safety boundaries changed. Static source review only; failure-injection acceptance remains deferred.

> December 19, 2026 V1.2 saved-profile mutation submission and draft protection: profile deletion now enters uncertain-outcome inventory reconciliation only when the shared API helper confirms that the browser request was submitted. Profile JSON import uses the same confirmed submission boundary, binds the request to the exact JSON text parsed, and preserves any newer draft typed while the import is in flight instead of replacing it with the imported profile. Confirmed imports still refresh the saved-profile inventory and remain unapplied to current settings. Static source review only; request failure/concurrency acceptance remains deferred.

> December 19, 2026 V1.2 saved-profile apply submission-boundary correction: profile application now enters uncertain-outcome reconciliation only when the shared API helper confirms that the browser request was actually submitted. A failure before `fetch()` returns a request promise is reported as not submitted and no misleading canonical read-back is performed; submitted failures retain the existing fingerprint-based reconciliation and service-refresh safeguards. Profile preview, confirmation, active-profile checks and restart behaviour are unchanged. Static source review only; failure-injection acceptance remains deferred.

> December 19, 2026 V1.2 configuration transfer snapshot protection: export now preserves any JSON draft edited while the export request is in flight instead of silently replacing it. Import preview binds its result to the exact source text it validated and rejects a response if that draft changes; the apply confirmation checks the same snapshot again immediately before submission. This prevents a stale preview from being mistaken for the currently visible package and prevents edits during confirmation from being silently ignored. Import fingerprinting, secret filtering, backups and backend apply semantics are unchanged. Static source review only; concurrency/failure-injection acceptance remains deferred.

> December 19, 2026 V1.2 analytics preference submission-boundary correction: the aggregate analytics opt-in editor now derives its uncertain-outcome path from the shared API helper’s confirmed browser request-submission state. Failures before `fetch()` successfully returns a request promise restore the previously verified checkbox value and retain the saved baseline; only submitted requests enter stale-conflict or uncertain-outcome canonical read-back. The expected-value concurrency check and report refresh/reconciliation remain unchanged. No analytics collection or retention policy changed. Static source review only; failure-injection acceptance remains deferred.

> December 19, 2026 V1.2 automatic-backup schedule submission-boundary correction: the schedule editor now distinguishes failures before the browser actually submits the request from failures after submission. It uses the shared API helper’s confirmed fetch-submission boundary, so pre-submission failures retain the loaded baseline and draft instead of unnecessarily locking the editor for read-back; post-submission failures still reconcile canonical saved values before retry. No schedule policy or backend behaviour changed. Static source review only; failure-injection acceptance remains deferred.

## December 19, 2026 — Queue and proactive safeguard guidance

- Associated the pending-reply queue limit with its existing backlog/freshness guidance. Added stable help IDs and `aria-describedby` associations for the proactive quiet period, cooldown and hourly cap, so each control exposes its own explanation directly to assistive technology. The copy preserves distinctions between proactive messages, ordinary replies and event reactions, including the zero-cap disable behaviour and separate master permission. No defaults, queue policy or proactive runtime behaviour changed. Dashboard asset cache key advanced to `20261219-79`. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — Event deduplication control guidance

- Associated the existing stable-event-ID and duplicate-window explanation with both the event deduplication checkbox and its time-window input using `aria-describedby`. This makes the qualification and warning about suppressing legitimate repeated events available directly to keyboard and assistive-technology users. No filtering behaviour, defaults or persistence changed. Dashboard asset cache key advanced to `20261219-78`. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 scheduled-backup retention guidance

- Added expandable guidance beside scheduled-backup retention. It explains the existing 14-generation default as a middle-ground starting point, when lower limits may fit constrained storage, and when larger limits may be appropriate for longer recovery histories. It reiterates that the choice depends on backup size, schedule frequency and recovery needs, and that manual backups are outside scheduled pruning. No saved defaults or pruning behaviour changed. Dashboard asset cache key advanced to `20261219-77`. The remaining nested Advanced-only action review was also recorded in the roadmap; profile reset/apply/delete and OBS credential clearing hide specialist actions without hiding their underlying editors or routine controls. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 Advanced viewer-deletion draft protection

- The Basic/Advanced mode transition guard now detects a populated Twitch user ID in the Advanced-only viewer-memory deletion control. Switching to Basic asks for confirmation that the destructive-operation target will be hidden while remaining in memory; an in-progress viewer deletion continues to block the transition. Routine viewer-profile note drafts do not trigger this specialist-control warning. No deletion scope, confirmation or persistence behaviour changed. Dashboard asset cache key advanced to `20261219-76`. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 context and queue starting guidance

- Added expandable, contextual guidance beside conversation context, maximum pending replies and temporary stream-topic memory. The existing defaults (20 messages, 25 queued replies and 12 topics) are explained as workload-dependent starting points, including the trade-offs they favour and when to adjust them. The copy explicitly avoids treating the values as universal and does not change saved defaults, validation or runtime behaviour. Dashboard asset cache key advanced to `20261219-75`. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 analytics deletion report invalidation

- After the analytics API confirms history deletion, the dashboard now immediately clears the previously loaded aggregate totals and daily detail and invalidates the report object used by CSV export before attempting the follow-up refresh. If the refresh fails, deleted data is no longer displayed or exportable as if it were current. When the deletion response is uncertain, the existing report remains available pending reconciliation rather than assuming deletion succeeded. No backend deletion semantics changed. Dashboard asset cache key advanced to `20261219-74`. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 analytics refresh failure clarity

- When an analytics period refresh fails after a prior successful load, the reporting-period selector now returns to the period represented by the still-visible report. The status message names that retained period and clarifies that CSV export uses the retained report, avoiding a misleading selector/report mismatch. The report data and export source remain unchanged; only failure-state presentation is corrected. Dashboard asset cache key advanced to `20261219-73`. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 analytics reporting-window guidance

- Added a concise, expandable explanation for choosing the aggregate analytics report period. The existing 14-day selection is described as a balanced routine-review starting point, with 7 days suggested for recent troubleshooting and 30 days for sparse activity or broader trends. The copy explicitly distinguishes the report window from collection and retention; no saved preference, collection policy or retention behaviour changed. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 model and inference-timeout stale-save recovery

- The model-identifier and inference-timeout editors now handle HTTP 409 as a definitive concurrent-edit rejection rather than an uncertain save. Each refreshes its canonical saved value while preserving the operator draft and asks the operator to review before deliberately reapplying. If the read-back fails, the baseline is invalidated so another save cannot proceed until settings are refreshed. Other submitted-request failures retain their existing uncertain-outcome reconciliation. No model selection, routing or inference behaviour changed. Bumped the dashboard app.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 network allowlist concurrent-save recovery

- Network allowlist saves now treat HTTP 409 as a definitive stale-revision rejection rather than an uncertain mutation outcome. The editor refreshes its canonical saved baseline, preserves the operator draft, and explains that the latest list and current client IP must be reviewed before deliberately reapplying. If the canonical read-back fails, saving remains locked until a successful refresh. Other failures retain the existing uncertain-outcome reconciliation path. No access-control policy or backend behaviour changed. Bumped the dashboard app.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 network allowlist field guidance

- Added persistent help associated with the application network allowlist textarea. It explains one-address-or-CIDR-per-line syntax, the empty-list allow-all behaviour, the requirement to retain the current direct TCP peer, reverse-proxy peer semantics, and the need for a second trusted recovery path before narrowing access. Existing policy guidance and save behaviour are unchanged. Bumped the dashboard app.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 guarded-action allowlist validation parity

- Aligned the guarded Streamer.bot action editor’s pre-submit allowlist checks with the server contract: at most 100 unique exact IDs, each non-empty and no longer than 128 characters, with a 4000-character serialized JSON limit. Invalid lists are rejected locally with actionable guidance rather than being sent to the API. Exact action IDs are preserved without trimming or rewriting. Bumped the dashboard app.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 guarded-action allowlist empty state

- Replaced the plain “No actions are allowlisted” message with a headed shared empty state that explains the safe setup sequence: refresh capability discovery, review an exact action ID, deliberately add it, and save the configuration.
- The guidance reinforces that the allowlist remains empty by default and does not replace the master Actions permission or typed confirmation. No action execution or permission behaviour changed. Bumped the dashboard app.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 dynamic Streamer.bot control-group semantics

- Replaced orphaned visible labels for the dynamically rendered Streamer.bot event-subscription controls and guarded-action allowlist with semantic headings. Their control containers now expose explicit group roles, accessible names and associated explanatory descriptions.
- The hidden JSON backing textareas remain internal state; no event subscription, action allowlist, permission or execution behaviour changed. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 llama.cpp model routing and timeout defaults

- Added practical starting guidance to the optional model-ID and inference-timeout controls. The normal single-model setup is directed to leave the model ID blank; explicit IDs are reserved for servers that expose multiple models or require routing. The existing 90-second timeout is presented as a starting point to retain unless observed workload behaviour justifies incremental tuning, with trade-offs and the 5–120 second bounds explained.
- No saved defaults, validation bounds, inference routing or runtime behaviour changed. Bumped the dashboard app.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 saved-profile conflict recovery

- Improved stale-revision handling for saved configuration profile updates and duplication. HTTP 409 conflicts now receive explicit conflict messaging, refresh the canonical profile inventory/revision, and preserve the editor draft. The UI distinguishes a rejected stale operation from a request whose outcome is genuinely uncertain. No profile contents or apply behaviour changed. Bumped the dashboard app.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 character profile/library concurrent-save protection

- Hardened the active character-profile save when a saved library entry is selected. The handler now captures the target entry ID and its `updated_at` revision before submitting the active profile, refuses to proceed if the selected entry has no known revision, and sends that revision with the follow-up library update.
- A concurrent library edit now produces a clear conflict, refreshes the selected entry list and avoids overwriting the newer library version. The captured ID prevents a selection change during the active-profile request from redirecting the follow-up write to a different character. Existing active-profile snapshot preservation remains intact. Bumped the dashboard app.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 event subscription control descriptions

- Connected dynamically rendered Streamer.bot event descriptions to the On and React checkboxes with unique `aria-describedby` targets. The React control additionally references its Listen dependency explanation only while Listen is off and React is disabled; the description relationship updates when the dependency changes.
- Preserved event subscription, reaction and filtering behaviour. Bumped the event-subscriptions.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 event reaction guidance accessibility

- Added unique IDs and explicit label associations to dynamically generated per-event reaction-guidance textareas. Connected each textarea to its event-specific editing instructions with `aria-describedby`, so the purpose and editing guidance are available programmatically as well as visually.
- Preserved suggested text, saved guidance, event reaction behaviour and limits. Bumped the event-subscriptions.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 event reaction cooldown accessibility

- Corrected the dynamically generated cooldown controls in the Streamer.bot event catalog: every numeric cooldown input now has a unique ID, an explicitly associated visible label and an `aria-describedby` link to its event-specific explanation.
- Preserved cooldown values, validation bounds, save behaviour and event-specific scope. Bumped the event-subscriptions.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 OBS partial-save concurrency

- Fixed the OBS connection editor's split host/port and credential save sequence. Once the host/port endpoint mutation is confirmed, its Advanced settings inventory `expected_values` baseline is advanced immediately, before the separate optional password write and OBS reconciliation.
- If credential storage or reconciliation subsequently fails, the already-confirmed endpoint values remain the canonical concurrency baseline. A later endpoint edit no longer risks a false HTTP 409 against the editor's own successful partial save. Bumped the dashboard app.js cache key.
- Broader canonical-editor submitted-snapshot/concurrency audit remains open. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 Streamer.bot connection repeated-save concurrency

- Fixed the Streamer.bot connection editor to advance its per-key `expected_values` baseline after the server confirms a save. A subsequent connection edit now compares against the exact preceding persisted values instead of reusing the stale page-load snapshot and triggering a self-inflicted HTTP 409 conflict.
- Drafts changed while the request is in flight remain unsaved. Bumped the dashboard app.js cache key.
- Broader canonical-editor submitted-snapshot/concurrency audit remains open. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026 — V1.2 stream editor repeated-save concurrency

- Fixed the event-subscription/reaction and stream-safeguard/proactive editors to advance their per-setting `expected_values` concurrency baseline after a confirmed save. Subsequent saves now compare against the values just persisted instead of incorrectly reusing the original page-load snapshot and receiving a self-inflicted HTTP 409 conflict.
- The baseline is built from the exact submitted snapshot and marks those keys as explicitly persisted; edits made while saving remain unsaved. Bumped the dashboard app.js cache key.
- Broader canonical-editor snapshot/concurrency audit remains open. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## December 19, 2026
- Clarified stream safeguard save feedback by separating event deduplication and temporary topic-limit changes (next matching event/queue operation) from proactive quiet-period, cooldown and hourly-cap changes (next proactive eligibility check). Mixed changes report both boundaries, and edits made while saving remain explicitly unsaved.

- Corrected event-settings save feedback to distinguish subscription changes, which take effect after the Streamer.bot runtime reconnects, from reaction choices, instructions and cooldowns, which take effect on the next matching event. Feedback is derived from the exact submitted snapshot and continues to identify edits made while saving as unsaved.

## 2026-12-19 — V1.2 maintenance information hierarchy

- Moved installed release notes out of the dense update-status report into a dedicated, headed section. The section is shown only when release-note content exists and renders the server-provided text without HTML interpretation.
- Preserved the separate no-release-notes empty state, migration status and eligibility safeguards, backup workflow, and update/deployment boundaries.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## 2026-12-19 — V1.2 maintenance status empty-state coverage

- Added dedicated shared empty-state panels for an installed schema with no pending data migrations and for builds without bundled release notes. Each panel is rendered only when its corresponding result is empty and is cleared/hidden when content is available.
- Kept the detailed update report, migration fail-closed eligibility, backup checkpoint flow and update/deployment boundaries unchanged. Bumped the dashboard app.js cache key.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## 2026-12-19 — V1.2 response-generation contextual help

- Added persistent descriptions associated with the six Advanced response-generation controls: temperature, Top P, Top K, repeat penalty, model-suitability context and maximum reply tokens.
- Clarified neutral/disabled values, sampling trade-offs, context-use implications and the distinction between model-suitability target and live llama.cpp context allocation. Bumped the dashboard app.js cache key.
- No setting values or generation behaviour changed. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## 2026-12-19 — V1.2 Streamer.bot and OBS connection guidance

- Added practical, deployment-aware starting guidance to the Streamer.bot connection editor: exact bot login versus display name, backend-container address reachability, common Docker host routing and the distinction between reply destination and incoming event source.
- Clarified the OBS WebSocket v5 port 4455 starting point, when to change it, the expectation to retain WebSocket authentication, and the limits of a successful connection test.
- Guidance only; no connection defaults, credentials, saved values or runtime behaviour changed. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## 2026-12-19 — V1.2 backup inventory recovery-point empty state

- Added a distinct heading to the empty verified-backup inventory and clarified that application settings, viewer memory and conversation continuity are protected while model files remain separate.
- Associated the create-backup action with the stable explanatory text rather than the transient live-status message. Existing backup creation, verification and status announcements are unchanged.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## 2026-12-19 — V1.2 analytics empty-state accuracy and accessibility

- Gave the no-aggregate-activity state a clear heading and explanatory paragraph, and kept its enable action outside ARIA live-status semantics; the existing analytics status announcement remains the feedback channel.
- The technical daily breakdown now checks actual activity/sample counters before rendering daily rows. A zero-filled reporting window is presented as empty with guidance instead of appearing to contain meaningful activity. The dashboard script cache key is refreshed so clients receive the updated logic.
- Analytics collection, retention, privacy scope, export and mutation behaviour are unchanged. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## 2026-12-19 — V1.2 maintenance recovery empty-state clarity

- Reworked the no-verified-backup state into a headed shared empty-state presentation with explicit application-data scope and a directly associated create-backup action.
- Removed the interactive action from the container's ARIA status region; the existing update-status live region now announces whether a verified recovery point exists and gives the safe next step. Backup verification, migration safeguards and operation handlers are unchanged.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## 2026-12-19 — V1.2 diagnostics no-findings empty state

- Replaced the plain muted paragraph shown when diagnostics returns no actionable items with the shared empty-state presentation and a clear no-findings heading.
- Clarified the scope: the result reflects point-in-time local checks and is not proof that every external integration or live-stream workflow works. Existing diagnostic issue cards and technical report remain unchanged.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## 2026-12-19 — V1.2 viewer-profile list empty state

- Replaced the plain empty viewer-record message with the shared empty-state presentation and a direct action that focuses the stable Twitch user ID field to begin creating the first owner-managed profile.
- Clarified that viewer notes should be useful and non-sensitive. Populated viewer records remain available in the existing read-only JSON inspection; no persistence, retention or deletion behaviour changed.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## 2026-12-19 — V1.2 legacy inference naming audit and command-bridge docs

- Audited the complete current `develop` Git tree (188 tracked paths): no tracked filename or directory contains the retired inference name. This is a path-level result, not a repository-wide content-search claim.
- Corrected the development guide's stale `ollama-example.py` references to the supported `streamerbot-command.py` client. The guide now documents the `%rawInput%` viewer-name expansion contract and uses the neutral `localcast-ai` checkout directory, consistent with the README clone example.
- Kept the old Compose image/project/volume identifiers, repository slug and documented one-time legacy settings migration intact. These are compatibility surfaces and were not mechanically renamed. The guide now labels the historical volume names accordingly.
- No tests, builds, browser checks, deployments or GitHub Actions were run; full content search, migration validation and runtime acceptance remain open.

## 2026-12-19 — V1.2 nested Advanced-mode draft protection

- Extended the Basic-mode transition guard beyond workspaces hidden in their entirety. Personality, character identity, stream safeguards, hardware tuning and backup-retention editors now warn when their Advanced-only controls would be hidden with unsaved changes. The warning is scoped to the affected editor and distinguishes hiding an entire Advanced workspace from hiding only Advanced controls in a shared workspace.
- Corrected the in-flight operation check to match the actual shared pending-editor status label, so an active save/refresh/preview/import/system operation is blocked rather than merely prompting. No draft is discarded and no saved/runtime setting is changed by the guard.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 exact saved-versus-running connection values

- The configuration overview API now returns the saved and startup-loaded values for the chatbot's restart-bound Streamer.bot login, event subscriptions and effective WebSocket endpoint. The dashboard displays both sides for each differing setting instead of only listing the setting name, while retaining the existing environment-aware endpoint comparison and runtime-source note.
- The comparison is read-only and does not expose passwords or change runtime state. Inference-model applied state remains a separate hardware/inference concern. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 Advanced-mode draft-loss protection

- Switching from an Advanced-only workspace to Basic mode now checks the same pending-editor snapshot used by workspace navigation. An in-flight save or configuration import blocks the mode change; unsaved drafts require explicit confirmation before the Advanced workspace is hidden, and the warning clarifies that drafts remain in memory but are not saved.
- Initial mode restoration remains non-interactive, and the guard does not change configuration values, persistence, editor ownership or runtime behaviour. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 viewer-history empty-state consistency

- Standardised empty results in the viewer digest, recent conversation timeline and fact-provenance panels with the shared `empty-state` presentation.
- Preserved distinct explanations for the digest creation threshold and retention behaviour, timeline search misses/no retained turns, and legacy facts without provenance. No data, retention, search or mutation behaviour changed. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 profile and analytics empty-state consistency

- Saved configuration profiles and aggregate analytics now use the shared `empty-state` presentation, matching the actionable empty states already used by the character library, prompt drafts and verified backup inventory.
- Existing explanatory copy, analytics opt-in action, profile creation/import actions, status announcements and operation behaviour are unchanged. Remaining maintenance-list empty-state gaps stay open. Static markup/source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 destructive stream-history control curation

- Moved the clear-conversation/stream-context operation out of Basic mode and into Advanced mode. Basic now explains that the operation removes the persisted channel transcript and digest, clears temporary context and invalidates queued replies.
- The existing clear handler, confirmation, cleanup reporting and runtime-state behaviour are unchanged. Static source review only; mode-switch and history-recovery acceptance remain deferred. No tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 narrow-screen metadata wrapping

- Event-catalog enable labels, event-source metadata and live-dashboard audit timestamps now wrap within their available width on screens up to 640px instead of retaining desktop `nowrap` behaviour.
- Desktop layout remains unchanged; checkbox alignment is preserved. This is a targeted responsive source correction, not viewport acceptance. No tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 targeted text contrast improvements

- Input and textarea placeholder text now uses the shared muted-text token instead of a darker hard-coded blue that fell below 4.5:1 against the input surface.
- Small system-navigation group labels now use the shared subtle-text token instead of a decorative blue that fell below 4.5:1 against the navigation surface.
- Refreshed the stylesheet cache key. This is a targeted source-level correction, not a complete contrast audit; browser, measured-colour and forced-colors acceptance remain deferred. No tests, builds, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 profile-operation accessibility descriptions

- Default character-profile restoration now programmatically references its overwrite, unsaved-edit and version-history explanation.
- Saved-profile apply and delete controls now reference their shared impact guidance, distinguishing configuration replacement from irreversible profile deletion and clarifying that deleting a profile does not change active settings.
- No backend operation, confirmation flow, persistence scope or runtime behaviour changed. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 destructive-control guidance associations

- Saved character-library deletion, OBS password clearing, imported-configuration apply, dashboard-token rotation and inactive GGUF removal now reference their existing scope and recovery guidance through accessible descriptions.
- Guidance makes irreversible scope, credential fallback, verified import backup/no automatic restart, token invalidation/one-time display and inactive-model/exact-path safeguards available directly from the relevant controls.
- No backend operation, confirmation flow, persistence scope or runtime behaviour changed. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 destructive-control description coverage

- Analytics-history deletion now references its scope warning, including that older copies in backups remain.
- Prompt-draft deletion and version restore expose their distinct effects; restore creates a draft version and does not apply changes to live chat.
- Per-model override clearing references the inheritance/apply explanation; curiosity-card reset references the saved-data and unsaved-edit confirmation guidance.
- No backend operation, confirmation flow, persistence scope or runtime behaviour changed. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 destructive-control descriptions

- Character-profile version restore now exposes its replacement and recovery guidance through the control's accessible description and title.
- Advanced viewer-memory deletion now associates both the Twitch user ID field and delete button with the explicit privacy-scope warning, including separately retained timeline/digest history.
- No control visibility, confirmation, deletion scope or persistence behaviour changed. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 mobile technical-output readability

- Long diagnostic and log lines now wrap within the viewport on phone-width screens while retaining original line breaks.
- Desktop technical-output scrolling is unchanged; no diagnostic content or runtime behaviour changed.
- Static CSS/markup review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 analytics information hierarchy

- Kept aggregate summary cards as the primary analytics view and moved the raw daily metrics breakdown into a labelled, collapsed-by-default technical disclosure.
- Preserved the existing `analytics-daily` element and all refresh/export data handling; no collection, retention or privacy behaviour changed.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 backup-centre information hierarchy

- Moved the detailed restore verification, safety-checkpoint, stopped-runtime and manual-restart explanation into a labelled disclosure, keeping the backup workspace easier to scan while preserving the full recovery guidance on demand.
- Removed a repeated schedule interval/retention paragraph already covered by the adjacent controls and help text.
- No backup, restore, scheduler or retention behaviour changed.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 cross-workspace contrast and focus foundation

- Increased shared muted and subtle text contrast and strengthened shared surface-boundary tokens.
- Increased keyboard focus indicator thickness and offset across interactive controls.
- Introduced explicit disabled-control text, surface and border tokens instead of hard-coded low-contrast greys.
- Moved the sidebar version label onto the shared muted-text token.
- Static source review only; contrast measurement and browser/high-contrast acceptance remain deferred. No tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 Prompt Laboratory action-state clarity

- Disabled load, update and delete until a saved draft with a known canonical revision is selected.
- Disabled historical-version restore until both a valid draft and previous version are selected.
- Recalculate action availability after selection changes and completed single-flight mutations.
- Clarified that deleting affects only the saved draft library, while restore creates a new draft version and does not apply to live chat or restart the runtime.
- Preserved existing typed confirmations, stale-revision conflict protection and mutation serialization.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 character-version restore state clarity

- Disabled previous-version restore until a valid version is selected and the active saved-profile baseline is available.
- Kept the restore action disabled during active profile saves and version restores, and re-evaluate availability after each operation.
- Added contextual guidance for replacement scope, retained version history, next-inference timing and no runtime restart.
- Preserved existing typed confirmation, unsaved-draft warning, stale-profile conflict checks and uncertain-outcome reconciliation.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 viewer-memory retention guidance

- Added an expandable recommendation to the canonical viewer-memory retention editor.
- Explained the privacy/continuity trade-off and described 30–90 days only as a practical example for an active channel, not a universal recommendation.
- Clarified that zero means indefinite retention and that viewer-profile/context expiry does not remove separately retained conversation timeline/digests, Twitch chat history or aggregate analytics.
- No saved defaults, retention values or backend expiry behaviour changed.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 nested backup-restore curation

- Kept backup creation, inventory and verified inspection in Basic mode.
- Moved dynamically rendered restore actions into Advanced mode because restoring replaces current application settings, viewer memory and conversation continuity data.
- Added Basic-mode guidance describing the destructive scope, stopped-runtime requirement and verified safety-checkpoint workflow.
- Dynamic restore controls initialize from the current mode and continue to follow later Basic/Advanced switches; restore backend behaviour and existing safeguards are unchanged.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 stream-context clearing safety and outcome reporting

- Kept the temporary-context clear control in Basic mode as an operational recovery action, but added explicit confirmation because its actual scope includes permanent removal of the persisted channel transcript and channel digest and invalidation of queued/in-flight replies using the old context.
- Clarified that owner-managed viewer profiles/facts, saved configuration and runtime running/stopped state are not changed.
- The backend now constructs the stopped runtime when necessary, so channel-history cleanup is available while the companion is stopped as well as running.
- The clear endpoint reports ephemeral-context, queued-reply and persistent-history outcomes separately. The UI distinguishes complete cleanup from a partial/failed persistent-history removal rather than claiming success unconditionally.
- Static source review only; stopped/running cleanup and partial-filesystem-failure acceptance remain deferred.

## 2026-12-19 — V1.2 OBS credential safety curation

- Kept routine OBS host/port editing, password replacement and connection testing in Basic mode.
- Moved clearing the dashboard-managed saved OBS WebSocket password into Advanced mode because removing the credential can interrupt authentication.
- Added Basic-mode impact guidance and Advanced guidance distinguishing the dashboard-managed credential from any environment-provided password fallback.
- Preserved the existing credential-revision conflict check, explicit confirmation, uncertain-outcome reconciliation and OBS reconciliation workflow; only control visibility and explanatory text changed.
- Static source review only; mode-switch and OBS authentication recovery acceptance remain deferred.

## 2026-12-19 — V1.2 model-storage deletion curation

- Kept model discovery, downloads, inspection, activation, stale-partial inventory and disk-space visibility in Basic mode.
- Moved permanent removal of inactive completed GGUF files and stale partial-download bytes into Advanced mode.
- Added Basic-mode guidance explaining that cleanup permanently deletes model bytes from the shared models volume.
- Preserved exact-path confirmation and server-side protection of the active model, directories and volumes; partial cleanup still targets only individually listed stale files.
- Dynamically rendered partial-delete controls now respect the current Basic/Advanced mode, including when inventory is refreshed after page initialization.
- Static source review only; mode-switch and filesystem recovery acceptance remain deferred.

## 2026-12-19 — V1.2 saved-character deletion curation

- Kept saved-character creation, editing, loading, import/export and routine library browsing in Basic mode.
- Moved permanent deletion of a saved character library entry into Advanced mode.
- Explained in Basic mode that deletion is irreversible but does not change the active character profile or its separate version history; Advanced repeats the deletion scope.
- Preserved the existing confirmation, expected-revision conflict protection, audit event and uncertain-outcome reconciliation. No character data was changed by this UI curation.
- Static source review only; mode-switch and deletion-recovery acceptance remain deferred.

## 2026-12-19 — V1.2 viewer-memory deletion curation

- Kept viewer profile editing and read-only fact/provenance inspection in Basic mode.
- Moved the owner profile/memory deletion ID field and action into Advanced mode as a destructive privacy operation.
- Added Basic and Advanced explanations clarifying that separately retained conversation timeline and digest history are not necessarily removed by this action.
- Preserved the existing deletion handler, backend deletion scope, confirmation and privacy safeguards; no viewer data was changed by mode switching.
- Static source review only; deletion-scope and multi-viewer acceptance remain deferred.

## 2026-12-19 — V1.2 saved-profile deletion curation

- Kept saved-profile creation, editing, duplication, import/export and browsing available in Basic mode.
- Moved permanent saved-profile deletion into Advanced mode and explained its irreversible impact in Basic mode.
- Clarified that deleting a saved profile does not change the currently active settings.
- Preserved typed confirmation, exact profile-revision checking, stale-write rejection and post-delete inventory reconciliation; deletion handler and API contract unchanged.
- Static source review only; browser mode-switch and deletion-recovery acceptance remain deferred.

## 2026-12-19 — V1.2 character reset curation

- Moved the destructive Restore default profile action into Advanced mode; routine character editing, save/refresh, saved-character loading and previous-version recovery remain in Basic.
- Added Basic-mode impact guidance: reset replaces the active character identity and discards unsaved edits, while retaining the previous saved profile in version history.
- Preserved explicit confirmation, expected-profile stale-write protection and post-operation reconciliation. No reset logic or saved data was changed by mode switching.
- Static source review only; browser mode-switch and character-reset recovery acceptance remain deferred.

## 2026-12-19 — V1.2 saved-profile apply curation

- Kept routine saved-profile creation, editing, duplication, deletion, export and import in Basic mode.
- Moved the combined preview-and-apply operation into Advanced mode because applying a profile replaces included saved configuration and changes the active-profile marker.
- Added Basic-mode impact guidance and an Advanced control description reinforcing preview review, explicit confirmation and no automatic service restarts.
- Preserved the existing fingerprint checks, typed confirmation, transactional apply/rollback and recovery reconciliation; no profile data or settings change when switching modes.
- Static source review only; browser mode-switch and profile-apply recovery acceptance remain deferred.

## 2026-12-19 — V1.2 nested configuration-import curation

- Kept configuration export and import preview in Basic mode while moving the operation that applies an imported package into Advanced mode; applying a package replaces included saved settings and profile data.
- Added Basic-mode impact guidance and Advanced-mode instructions to review the complete preview and rely on the existing verified safety-backup workflow before applying.
- Preserved package validation, preview/conflict handling, backup-before-mutation and no-automatic-service-restart behaviour. Mode switching does not alter saved settings or profile data.
- Updated `ROADMAP_V1.2.md`; broader nested-control and safe-default review remains open.
- Static source review only; browser mode-switch and import-recovery acceptance remain deferred. No tests, builds, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 nested maintenance-control curation

- Moved the pending data-migration apply action into Advanced mode because it is an administrator-level schema operation, while keeping update status, refresh and verified pre-update backup creation available in Basic mode.
- Added Basic-mode guidance explaining the impact and Advanced location; strengthened the Advanced help to require a refreshed pending-migration status and a verified pre-update recovery point.
- Preserved the existing disabled-until-confirmed-pending state, fail-closed status handling, migration endpoint and transactional safety/locking behaviour. No schema or application data was changed by mode switching.
- Updated `ROADMAP_V1.2.md`; broader nested-control and safe-default review remains open.
- Static source review only; browser mode-switch and migration recovery acceptance remain deferred. No tests, builds, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 nested backup-retention curation

- Moved the scheduled-backup retention limit into Advanced mode because lowering it can prune older verified scheduled archives.
- Kept scheduled-backup enablement and frequency in Basic mode so routine backup protection remains straightforward.
- Added Basic-mode guidance that the existing retention limit remains unchanged and that manual backups are excluded from scheduled pruning.
- Clarified the Advanced help text that lowering the limit can prune older scheduled copies. No saved schedule values, backup archives or scheduler behaviour were changed by mode switching.
- Static source review only; browser mode-switch and scheduled-retention acceptance remain deferred. No tests, builds, deployments or GitHub Actions used.

## 2026-12-19 — V1.2 nested security-control curation

- Moved dashboard token rotation into the Advanced configuration view because it immediately invalidates the current credential and forces other token-authenticated sessions to reconnect.
- Added Basic-mode guidance explaining the security impact and where the operation lives; current access-mode visibility and network allowlist controls remain available in Basic.
- Added administrator-focused guidance covering planned rotation, one-time token handling, other-session reauthentication and environment-managed `WEB_UI_TOKEN` deployments.
- Preserved the existing typed confirmation, token validation, browser-storage update, and one-time display behaviour. No credentials or access policy were changed by switching modes.
- Static source review only; browser mode-switch and token-rotation acceptance remain deferred. No tests, builds, deployments or GitHub Actions used.

## Unreleased — v1.2 nested viewer-memory curation

- Moved the durable character-wide curiosity/open-interest editor into Advanced mode. It is a persistent cross-conversation context-tuning control rather than an everyday viewer-profile task.
- Basic mode retains viewer profile editing, retention policy and per-viewer fact inspection, with an explanation that existing curiosity notes remain saved and unchanged.
- The change is presentation-only; no stored notes, retention values or runtime behaviour are altered by mode switching.
- Updated the V1.2 roadmap; broader nested-control and safe-default review remains open.
- No tests, builds, browser checks, deployments or GitHub Actions were run.

## Unreleased — v1.2 nested hardware-control curation

- Moved the inference backend override (Automatic, CPU-only or CUDA) into Advanced mode. It is a specialist execution-policy choice; Basic mode retains hardware detection, read-only GPU telemetry and GPU assignment for routine setup.
- Added a Basic-mode explanation that the saved backend choice is left untouched and can be inspected or changed in Advanced. Switching modes remains presentation-only and does not rewrite the saved selection.
- Updated the V1.2 roadmap; other nested-control and safe-default review remains open.
- No tests, builds, browser checks, deployments or GitHub Actions were run.

## Unreleased — v1.2 saved-profile empty-state action

- Added a direct action to the no-saved-profiles state that moves focus to the existing profile-name field for saving the current configuration.
- The action is non-destructive: it does not create, save or apply a profile automatically, and it preserves the existing template-inventory and JSON-import actions.
- Updated the dashboard script cache key and V1.2 roadmap.
- No tests, builds, browser checks, deployments or GitHub Actions were run.

## Unreleased — v1.2 maintenance recovery-point empty state

- Added an actionable first-run state to Updates & migrations when a successful status read confirms that no verified application-data backup is recorded.
- The action delegates to the existing confirmed pre-update checkpoint control, preserving its validation, mutation lifecycle, uncertainty reconciliation and backup refresh; no alternate backup request path was introduced.
- The state is hidden when a verified backup is present and is not changed by failed status reads, which retain the previous report.
- Updated the dashboard script cache key and V1.2 maintenance empty-state roadmap.
- No tests, builds, browser checks, deployments or GitHub Actions were run.

## Unreleased — v1.2 explicit settings-domain classification

- Replaced broad keyword-derived settings categories and the vague “Other” bucket with explicit operator-facing domain assignments for all 49 supported settings. Connections, OBS, chat delivery, safety/permissions, event handling/stream context, character/consent, model selection, inference generation, model suitability/context, runtime queue, proactive behaviour, viewer privacy/memory and analytics now have distinct inventory groups.
- Added a visible “Unclassified” fallback for future or newly introduced keys so category coverage gaps cannot silently blend into an unrelated group.
- Updated the V1.2 roadmap classification item. This is inventory organisation only; it does not change setting values, validation, apply timing or runtime behaviour.
- No tests, builds, browser checks, deployments or GitHub Actions were run.

## Unreleased — v1.2 mode-aware workspace search

- Workspace-level settings search now excludes nested Advanced-only content while Basic mode is active. This prevents a panel result matched only by specialist content from appearing as a Basic result without a mode-change disclosure.
- Individual Advanced-only controls remain searchable in Basic mode and retain the explicit Advanced-view indicator and canonical navigation behaviour. Updated the settings-search asset cache key.
- Updated the V1.2 Basic/Advanced curation roadmap. Nested-control safe-default review and wider editor curation remain open.
- No tests, builds, browser checks, deployments or GitHub Actions were run.

## Unreleased — v1.2 Advanced-only search result disclosure

- Global settings search now labels results owned by Advanced-only panels or nested Advanced-only groups before selection, explicitly warning that opening the result switches the presentation to Advanced. The existing canonical navigation, focus, and control-reveal path is unchanged; Basic/Advanced mode remains presentation-only and no setting values are modified.
- Recorded the search-disclosure item under the Basic/Advanced roadmap. Nested-control curation and safe-default review remain open.
- No tests, builds, browser checks, deployments or GitHub Actions were run.

## Unreleased — v1.2 migration maintenance guard

- The Apply pending data migrations control now remains disabled until a successful update-status response confirms at least one pending migration. Unknown or failed status reads fail closed, and the control re-evaluates after the migration attempt and its canonical status refresh.
- Added an associated helper explanation for unknown, empty, pending and in-progress states. This prevents a no-op maintenance action from being offered when there is nothing to apply.
- No tests, builds, browser checks, deployments or GitHub Actions were run.

## Unreleased — v1.2 retired settings-contract cleanup

- Moved the shared settings module default directory to `~/.config/localcast-ai` and removed unused legacy inference URL and GPU-selection fields from the active `Settings` dataclass. Unknown fields from old JSON files remain ignored, while supported values continue to load.
- Preserved the one-time desktop migration helper's fallback to `~/.config/ollama-streamerbot-interface/settings.json`; it imports only explicitly supported non-secret preferences and does not restore legacy inference settings.
- Added regression coverage for the canonical settings directory and safe ignoring of retired JSON fields. Corrected the roadmap's Basic-mode first-visit description to match the shipped default.
- Tests/builds/browser checks/deployments were not run; GitHub Actions were not used.

## Unreleased — v1.2 legacy inference naming documentation cleanup

- Removed the remaining retired inference-product terminology from the V1.2 roadmap summary and historical cleanup note. The supported runtime remains llama.cpp/llama-server with GGUF.
- Kept the GitHub repository slug, deployed Docker identifiers and one-time desktop settings-directory migration fallback unchanged because they are compatibility-sensitive; the repository-wide source/runtime audit and acceptance checks remain open.
- No tests, builds, browser checks, deployments or GitHub Actions were run.

## Unreleased — v1.2 simplified first-visit configuration view

- New browser profiles now open in Basic mode rather than Advanced mode, keeping specialist tuning and dense technical workspaces out of the initial operator view. An existing explicit Basic or Advanced preference in local storage is preserved; operators can switch modes at any time, and settings search can still reveal an Advanced-only result on demand.
- Added an initial document-level mode marker and matching CSS so Advanced-only panels are hidden before dashboard JavaScript finishes initialising. The mode buttons now expose the correct initial `aria-pressed` state. This changes presentation only; it does not alter saved settings, permissions or runtime configuration.
- Bumped the app and stylesheet cache keys. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

## Unreleased — v1.2 final canonical action-row coverage

- Completed the markup audit of canonical save/apply and related mutation action groups. Prompt-version restore and saved-profile JSON import now use the shared action-row layout, matching the other editor save, reset, import, restore and apply controls. Existing operation labels, action order, disabled semantics and live status regions are unchanged.
- Static source review only; visual/browser and assistive-technology acceptance remain deferred. No tests, builds, deployments or GitHub Actions were run.

### December 19, 2026
- Unified aggregate-analytics refresh, preference-save and history-delete control locking. Overlapping refreshes are rejected, and an unknown saved preference keeps its checkbox disabled until a successful canonical read-back restores a trusted baseline. — V1.2 runtime refresh and in-flight control lock

- Closed the remaining runtime-control race: rendering a fresh runtime snapshot previously assigned Start/Stop disabled states directly, which could override the shared busy lock during the post-operation status refresh. Runtime rendering now delegates availability to the single busy-aware control-state renderer, preserving both the validated running/stopped state and the in-flight lock.
- Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 19, 2026 — V1.2 runtime control readiness

- Fixed a shared busy-state regression that could re-enable both Start and Stop after a runtime operation, overriding the actual running/stopped state. The controls now preserve the last validated runtime state when the operation busy flag clears.
- Both controls start disabled until a valid runtime snapshot is received; if the initial status read fails, the UI fails closed. Start remains unavailable while running and Stop remains unavailable while stopped.
- Bumped the app.js cache key. Static source review only; no tests, builds, browser checks, deployments or GitHub Actions were run.

### December 19, 2026 — V1.2 form semantics and credential-field handling

- Audited the dashboard's 121 form controls and 158 buttons. Every form control has a stable ID and an accessible-name source; all 66 user-facing form controls have explicit associated labels, while five hidden JSON textareas are internal state only. All buttons declare an explicit type.
- Added URL autocomplete semantics to the Streamer.bot WebSocket address field. Disabled autocomplete for the one-time generated dashboard token and associated it with the live token-status announcement so assistive technology can discover the rotation/copy status.
- This is static source evidence only. Disabled-state consistency and per-editor feedback remain open; no tests, builds, browser checks, deployments or GitHub Actions were run.

## Unreleased — v1.2 editor action-row consistency

- Applied a shared `editor-action-row` layout hook to canonical save/apply control groups across the dashboard. Existing action order, primary/secondary button semantics and operation-specific labels remain unchanged; status feedback now has a consistent flexible region, with full-width stacked controls on narrow screens. Bumped the dashboard stylesheet cache key.

## Unreleased — v1.2 profile and permission submission boundaries

- Moved saved-profile update and duplicate revision checks, and all six central-permission baseline checks, ahead of mutation-submitted tracking. Local missing-baseline failures no longer enter uncertain-outcome recovery; actual submitted requests retain existing conflict/read-back handling.

## Unreleased — v1.2 mutation submission-boundary audit

- Corrected three more editors so analytics and character-continuity baseline checks, plus viewer-note conflict-snapshot construction, complete before a save is marked as submitted. Local preparation failures no longer trigger misleading server-outcome reconciliation. Actual submitted requests retain their existing conflict and uncertain-outcome recovery paths.

## Unreleased — v1.2 editor submission-boundary correction

- Character-guidance and viewer-retention saves now check for a valid saved baseline before marking their mutation as submitted. If the baseline is missing, the UI reports that no save request was sent and does not perform misleading uncertain-outcome reconciliation. Pending editor values remain intact.

## Unreleased — v1.2 dashboard mutation transport audit

- Audited every JavaScript asset loaded by the dashboard for direct network requests. All mutation requests route through the shared `api()` helper; the only raw `fetch()` calls are the read-only runtime event stream and access-mode bootstrap. This closes the separate-mutation-transport discovery pass, not the remaining per-editor feedback and recovery audit.

## Unreleased — Network allowlist guidance

- Add practical, safety-conscious starting guidance for the application network allowlist, including current-client access, narrowly scoped trusted ranges, recovery access and reverse-proxy peer identity. No saved network configuration is changed.

## Unreleased — Model discovery feedback boundary

- Treat the Hugging Face repository-details POST as a read-only lookup in shared mutation feedback. Repository browsing no longer announces a configuration change or competes with genuine saves; actual download and model-management operations retain mutation lifecycle feedback.
- Refresh the model-manager asset version to `20261219-03`.

## Unreleased — v1.2 safety configuration starting points

- Added contextual, non-universal starting-point guidance for stream deduplication, temporary topic memory and proactive rate limits; guarded Streamer.bot action allowlisting and cooldowns; and central outbound permissions. The guidance recommends conservative, incremental opt-in and explains the relevant safety dependencies without changing configuration defaults.

## Unreleased — v1.2 read-only request feedback isolation follow-up

- Applied the explicit feedback opt-out consistently to both successful and failed read-only POST requests. Local preview/test/export errors remain owned by their workspace instead of producing global save-failure wording.

## Unreleased — v1.2 read-only request feedback isolation

- Added an explicit opt-out from shared mutation lifecycle announcements for read-only POST workflows, including inference previews, setup event preview, OBS connection test, configuration/profile previews and exports. These operations keep their local workspace feedback and no longer appear as saved changes or supersede genuine mutation feedback.

## Unreleased — v1.2 shared mutation lifecycle feedback

- The persistent accessible cross-workspace status now announces mutation submission, confirms completion for operations without setting-apply metadata, and ignores stale responses from older overlapping requests. Detailed setting-consumption and restart guidance remains unchanged for apply-aware saves.

## Unreleased — v1.2 restart metadata consistency

- Shared save/apply feedback now cross-checks every declared restart-required setting against its affected-service mapping. Missing, partial, unexpected or contradictory mappings produce an explicit consistency warning and preserve the known details; the dashboard no longer presents an incomplete service map as complete guidance.

## Unreleased — v1.2 restart-feedback accuracy

- Shared save/apply feedback now checks explicit `restart_required` keys separately from the affected-service map. If restart is required but the service mapping is missing, the dashboard warns that the mapping is incomplete instead of incorrectly saying no restart is declared. A no-restart assurance is shown only when the response explicitly includes an empty restart requirement list.

## Unreleased — v1.2 canonical-editor restart guidance

- Closed the service-identification guidance item: every canonical settings workspace now receives the shared inventory-backed reference, which names the affected service for restart-dependent settings. This is guidance only; it does not restart services. Shared save/apply feedback coverage and operator acceptance remain open.

## Unreleased — v1.2 workspace selector semantics

- Primary workspace controls now expose selected state through `aria-pressed`, matching their labelled toggle-group semantics. The selected state remains synchronised when navigating between workspaces.

## Unreleased — v1.2 workspace navigation focus management

- Successful workspace navigation now moves focus to the destination heading, including the shared System heading, improving keyboard and settings-search context after panels change. Initial page restoration does not steal focus. Screen-reader and browser acceptance remain deferred.

## Unreleased — v1.2 touch-target ergonomics

- Added coarse-pointer-specific 44px minimum targets for buttons, tabs, disclosure summaries and form controls, plus larger checkbox/radio controls and aligned labels. Desktop pointer sizing is unchanged; device/browser acceptance remains deferred.

## Unreleased — v1.2 forced-colors accessibility support

- Added a forced-colors/high-contrast stylesheet treatment for workspace and guidance-card boundaries, form controls, disabled controls, keyboard focus, active navigation and semantic status badges. Status badges gain textual symbols in addition to colour. OS/browser acceptance remains deferred.

## Unreleased — v1.2 canonical-editor setting guidance

- Added a shared, collapsible settings-guidance reference to canonical settings workspaces, generated from the validated settings inventory. It surfaces purpose, impact, when-to-change examples, suggested starting points, runtime defaults and apply timing; restart-dependent settings also identify the affected service. The reference is read-only and does not create duplicate editors or mutate configuration.

## Unreleased — v1.2 hardware telemetry refresh lifecycle

- Included in-flight GPU telemetry reads in the shared workspace navigation guard so a started hardware telemetry snapshot settles before workspace navigation completes. The read remains non-persistent and does not affect inference hardware save/apply behaviour.

## Unreleased — v1.2 backup-inventory refresh lifecycle

- Added explicit in-flight tracking and duplicate-refresh suppression for backup inventory reads. The shared navigation guard now waits for backup inventory refreshes to settle; `finally` clears the state on success or failure. Existing restore/create/inspect locking and after-mutation reconciliation are preserved.

## Unreleased — v1.2 refresh/navigation lifecycle coverage

- Extended the shared in-progress operation guard to cover network allowlist, central permissions, emergency stop, setup preflight, capability inventory, diagnostics, Streamer.bot capability and downloaded-model status refreshes. Navigation now recognises these in-flight reads alongside saves and previews, while keeping them separate from unsaved drafts and leaving mutation/apply semantics unchanged.

## Unreleased — v1.2 personality-preview navigation protection

- Included personality preview generation in the shared in-progress editor-operation guard. Navigation now waits for an active preview request to finish, consistent with the personality editor’s existing save lock. The preview remains non-persistent and is not reported as an unsaved configuration draft.

## Unreleased — v1.2 configuration-profile refresh navigation protection

- The shared pending-editor/navigation guard now includes the saved-profile inventory refresh lifecycle. Operators are prevented from leaving the profile workspace while its selector and canonical profile state are being refreshed, avoiding a navigation race during profile-state reconciliation. Ordinary profile browsing remains non-dirty and no save/apply behaviour changes.

## Unreleased — v1.2 mutation submission-boundary accuracy

- Corrected shared mutation outcome tracking so a request is classified as submitted only after `fetch()` successfully returns its promise. Synchronous request-construction failures now accurately state that no request was submitted, while asynchronous transport failures retain the uncertain-outcome warning and canonical read-back guidance.

## Unreleased — v1.2 explicit no-restart save feedback

- Shared mutation success feedback now explicitly states when the returned apply metadata declares no service restart/recreation, rather than leaving an empty affected-service list ambiguous. Consumption timing remains authoritative; no service action is triggered.

## Unreleased — v1.2 backup schedule apply feedback

- Automatic backup schedule saves now return shared apply metadata describing when the scheduler consumes enablement, interval and retention changes. Feedback clarifies that an in-progress backup is unaffected and no backup is triggered immediately; no service restart is required.

## Unreleased — v1.2 backup restore apply feedback

- Successful application-data restores now return the shared apply metadata contract for all supported settings in the restored snapshot. Persistent dashboard feedback can identify next-consumption timing and exact services requiring manual restart/reload, without implying that restore automatically restarts services. Existing restore locking, safety checkpoint and rollback behaviour are preserved.

## Unreleased — v1.2 saved profile apply feedback

- Applying a saved configuration profile now returns the shared apply metadata contract. Persistent dashboard feedback identifies the saved profile activation, summarizes changed configuration domains, distinguishes normal consumption from manual apply/restart requirements, and names affected services. The preview fingerprints, atomic snapshot apply and no-automatic-restart behaviour are preserved.

## Unreleased — v1.2 configuration import apply feedback

- Successful configuration imports now return the shared apply metadata contract. The dashboard's persistent cross-workspace feedback identifies the import, distinguishes ordinary next-consumption changes from changes requiring explicit manual apply/restart, and names the exact affected services. The existing safety checkpoint, preview fingerprint and no-automatic-restart behaviour are preserved.

## Unreleased — v1.2 mutation save outcome clarity

- Shared mutation feedback now distinguishes requests not submitted, explicit server rejections, stale-editor conflicts and submitted requests with unconfirmed outcomes. Uncertain outcomes warn that canonical saved values may have changed while the prior applied runtime state must not be assumed to have changed; operators are directed to read back saved state before retrying. This applies to POST, PUT, PATCH and DELETE requests routed through the shared dashboard API helper.

## Unreleased — v1.2 readable save/apply setting labels

- Shared save feedback now displays operator-facing setting names instead of raw snake_case keys. Common integration and hardware acronyms are rendered consistently, and unlisted canonical setting keys receive a readable fallback label. Full editor coverage and operator acceptance remain open.

## Unreleased — v1.2 inference hardware apply feedback

- Saving the inference hardware profile now returns the shared apply-feedback contract. The dashboard distinguishes desired settings already matching the applied profile from saved changes awaiting explicit application, and identifies only the llama.cpp inference service when recreation is pending. The save operation itself does not restart services.

## Unreleased — v1.2 cross-method mutation feedback

- The shared dashboard request layer now handles apply metadata and persistent mutation-failure feedback for POST, PUT, PATCH and DELETE requests. Successful non-POST mutations can surface their declared consumption boundary, while stale-editor conflicts, explicit rejections and unconfirmed outcomes receive the same recovery guidance across all mutation methods. The shared script cache key was advanced.

## Unreleased — v1.2 network allowlist apply feedback

- Network allowlist updates now return the shared apply-feedback contract. The dashboard identifies the next dashboard request as the enforcement boundary and warns that excluded clients may lose access on their next request; no service restart is implied.

## Unreleased — v1.2 shared mutation failure feedback

- The shared dashboard request layer now reports POST failures through the persistent accessible status region. It distinguishes HTTP 409 stale-editor conflicts, other explicit client rejections and server/network outcomes that cannot be confirmed, and directs operators to refresh canonical saved state before retrying when the outcome is uncertain. Existing page-specific recovery and draft-preservation flows remain in place.

## Unreleased — v1.2 viewer profile deletion apply feedback

- Deleting an owner-managed viewer profile now returns shared apply metadata. The dashboard explains that the deleted notes are excluded from the next inference context for that viewer, without affecting an inference already in progress or requiring a chatbot restart.

## Unreleased — v1.2 viewer digest apply feedback

- Viewer-digest pin, unpin, edit and delete operations now return shared apply metadata. The dashboard explains that curated excerpts affect the next inference context built for that viewer, without implying an in-progress inference changes or the chatbot restarts.

- V1.2: Owner-pinned viewer conversation digest excerpts are now prioritized when building that viewer's next inference context, while retaining the existing bounded summary budget and chronological presentation.

- V1.2: Owner-edited viewer-memory saves now return next-inference apply guidance. Shared feedback labels the setting Viewer memory and clarifies that notes are available when building the next inference for that viewer, without implying a chatbot restart.

- V1.2: Loading a saved character-library entry now returns the shared next-inference apply metadata, matching direct character-profile edits and version restores. Non-activating library create/update/import/export operations remain separate from runtime apply feedback.

- V1.2: Character-continuity curiosity-card saves and resets now return next-inference apply guidance. Shared feedback labels this as Character continuity and clarifies that these changes do not restart the chatbot runtime.

- V1.2: Active character-profile saves and version restores now return explicit next-inference apply guidance without implying a chatbot restart. Shared save feedback uses readable labels for character profiles and model-specific inference overrides.

- V1.2: Model-specific inference-parameter saves now return the shared apply-feedback shape. The dashboard identifies the next inference as the consumption boundary and clarifies that saving overrides does not restart or reload the active llama.cpp service.

- V1.2: Next-startup GGUF model selection now returns the shared apply metadata, so dashboard feedback identifies the llama.cpp inference service and clarifies that selection is a saved next-startup preference rather than an immediate live model load.

- V1.2: OBS credential replacement and clear responses now include the shared per-setting apply metadata, so the accessible dashboard feedback explains that the saved credential is consumed by the next OBS reconciliation or connection. This remains distinct from a successful live connection test.

- V1.2: Settings-save responses carrying the shared apply metadata contract now produce a persistent accessible dashboard status with per-setting consumption timing and exact affected restart services. Editors using separate mutation APIs and full per-page failure-feedback consistency remain open.

- V1.2: Model-specific inference override saves now return HTTP 409 when the active GGUF changed after the editor loaded. The stale model-target write is rejected before mutation and the client invalidates the no-longer-applicable baseline.

- V1.2: All settings-save paths now return a shared apply-metadata contract: per-setting consumption timing, restart-required keys and the exact affected service. This covers ordinary saves, Offline Test Mode, central permissions, Advanced bulk saves and runtime-default resets.

- V1.2: Next-startup GGUF selection now uses an expected-selection baseline. Concurrent stale model-picker writes are rejected with HTTP 409, and the dashboard preserves the operator's draft while refreshing the canonical selection.

- V1.2: Streamer.bot connection settings (bot login, WebSocket URL and outbound platform) now submit expected-value snapshots, reject stale concurrent saves with HTTP 409 and refresh canonical state without discarding editor drafts.

- V1.2: Personality, response-default, conversation-context and pending-reply saves now compare all 20 loaded setting values atomically, reject stale concurrent edits with HTTP 409, and refresh canonical state without discarding editor drafts.

- V1.2: Guarded Actions allowlist/cooldown saves now compare both loaded setting values atomically, reject stale concurrent edits with HTTP 409, and refresh the canonical baseline without discarding the editor draft.

- V1.2: Aggregate analytics opt-in saves now submit an expected-value baseline, reject stale concurrent edits with HTTP 409, and refresh the canonical preference before retrying.

- V1.2: Saved Character Library loads now compare the active character profile against the editor's expected snapshot under lock, rejecting stale replacements with HTTP 409 and preserving the editor draft during conflict refresh.

- V1.2: Aggregate analytics deletion now participates in the shared application-data snapshot lock, aligning its lock order with backup, scheduled backup and restore.

- V1.2: Pre-update safety checkpoints now hold the application-data snapshot lock through creation and verification, matching manual backup/import/restore coordination and preventing mixed-generation recovery points.

- V1.2: Migration and update status reads now use the shared application-data snapshot lock, preventing maintenance views from observing an intermediate migration state or mixing migration and backup generations.

- V1.2: Data migration application now holds the shared application-data snapshot lock across preflight, safety-checkpoint creation, schema changes and verification. This aligns migration with backup/restore lock ordering and prevents mixed-generation checkpoints.

- V1.2: OBS dashboard password replacement and clear now use a non-secret revision token captured with saved credential status. The backend compares it under `SETTINGS_LOCK` and rejects stale credential mutations with HTTP 409; no password or password-derived hash is exposed.

- V1.2: Character guidance and viewer-memory retention editors now submit exact saved-value baselines, including explicit-versus-default persistence state. Concurrent changes are rejected with HTTP 409; the dashboard refreshes canonical state while preserving pending edits.

- V1.2: Inference hardware profile saves now submit the exact desired configuration loaded by the editor. The backend compares it with canonical desired state under `SETTINGS_LOCK` and rejects stale writes with HTTP 409; the dashboard refreshes the saved baseline while preserving the operator's draft.

- V1.2: Per-model inference override saves and resets now compare the exact saved parameter map and write atomically under the model-parameter store lock. Stale editors receive HTTP 409; the dashboard refreshes the saved baseline without discarding current editor values.

- V1.2: Per-model inference override saves and resets now include the exact saved parameter map loaded by the editor. The backend compares it with canonical overrides under `SETTINGS_LOCK` and rejects stale writes with HTTP 409; the dashboard refreshes the saved baseline without discarding current editor values.

- V1.2: Legacy Model Identifier and Inference Timeout saves now include their exact loaded saved-value baselines. The shared settings endpoint compares each baseline under `SETTINGS_LOCK` and rejects stale writes with HTTP 409; the editors retain canonical read-back and draft-preservation behaviour.

- V1.2: Viewer-digest pin, unpin, edit and delete actions now include the exact excerpt loaded by the dashboard. The store compares the excerpt under its lock and rejects stale or shifted targets with HTTP 409; the dashboard refreshes the latest digest and asks the operator to review before retrying.

- V1.2: Prompt Laboratory saved-draft update, version restore and deletion now require the exact draft version loaded by the editor. The store compares the revision under its shared lock and rejects stale mutations with HTTP 409; the dashboard refreshes revision metadata while preserving current laboratory edits for explicit review.

- V1.2: Capability Manager empty-state guidance now distinguishes successful Streamer.bot name discovery from the absence of registered capability manifests. Discovered names are shown with a targeted manifest/compatibility next step; an actually empty discovery result retains safe connection-check guidance.

- V1.2: Saved-profile empty states now offer the built-in-template route only when templates are actually available. The explanation and actions refresh with the template inventory, while save-current-settings and JSON import remain usable when no templates are installed.

## 2026-12-19 — Configuration transfer draft tracking

- V1.2: Setup completion now performs persisted readiness checks and writes the completed marker within one application-data snapshot lock. Live runtime, inference and Streamer.bot connectivity probes are sampled before acquiring the store lock, so slow external checks cannot block application-data writers. This closes the gap where a concurrent configuration change could invalidate setup readiness between preflight and commit. Setup reopen uses the same coordinated lock.

- V1.2: Removed the unconditional unlocked saved-profile pre-read from the profile action dispatcher. Every supported operation now obtains its canonical profile inside its own lock-protected branch, avoiding a redundant check-then-read race before export/update/duplicate/preview/apply/delete.

- V1.2: Configuration overview now reads saved settings, active profile metadata, hardware desired/applied state and effective model overrides under the shared application-data snapshot lock, preventing mixed-generation dashboard summaries during profile apply/import and backup/restore.

- V1.2: Saved-profile application now holds the shared application-data snapshot lock for the complete fingerprint validation, multi-domain write, active-marker update and rollback transaction. Backup/restore cannot capture or replace data midway through a profile apply, and the established application-store lock order is preserved.

- V1.2: Saved-profile inventory and individual profile reads now share `SETTINGS_LOCK` with profile mutations. The inventory's profile metadata and active marker are read as one consistent generation, and profile detail reads cannot race with edits or deletion.

- V1.2: Configuration JSON export now holds the shared application-data snapshot lock while reading all four exported domains (settings, hardware, character profile and per-model parameters). Concurrent configuration writes/imports can no longer yield a mixed-generation export; secret filtering and read-only behaviour are unchanged.

- V1.2: Saved configuration-profile export and preview now take a stable canonical read under `SETTINGS_LOCK`. Export copies one profile revision; preview captures the profile and all current configuration domains from one serialized generation, avoiding mixed/stale snapshots during concurrent profile edits or settings saves.

- V1.2: Configuration import now holds the shared application-data snapshot lock across canonical snapshot capture, validation, fingerprint comparison, safety-checkpoint creation and multi-domain commit/rollback. This prevents backups from observing a partially imported configuration and coordinates import with other application-store writers using the established lock order.

- V1.2: Coordinated backup readers with retention pruning. Backup listing and inspection now validate/read archive metadata under the archive lock, and scheduled pruning holds that lock across inventory and deletion. This prevents archive inspection/listing from racing with retention removal while preserving the global lock order.

- V1.2: Corrected backup/restore lock ordering. Restore now freezes application stores and scheduler metadata before taking the archive lock, matching scheduled backup and eliminating the archive-lock/store-lock inversion that could deadlock concurrent restore and scheduled backup operations. The pre-restore safety checkpoint remains protected by the same snapshot.

## 2026-12-19

- V1.2: Made manual and scheduled application-data backups consistent snapshots. Both paths now acquire the same ordered store locks used by restore before reading files into an archive. Scheduled backup lock acquisition was reordered to match restore, avoiding a schedule-lock/store-lock inversion while preserving the due check, archive creation, schedule update and retention pruning in one protected operation.


## 2026-12-19

- V1.2: Coordinated aggregate analytics deletion with the analytics read/write lock. The delete endpoint now holds `USAGE_ANALYTICS_LOCK` through file removal, so concurrent metric updates cannot race the deletion, recreate the file unexpectedly or be silently discarded.


## 2026-12-19

- V1.2: Increased saved configuration-profile creation, update and active-marker `updated_at` timestamp precision to microseconds. This strengthens the revision tokens used by stale profile update, deletion and duplication checks, avoiding collisions between rapid changes within one second. Existing profile files remain compatible because their timestamps are retained until the next mutation.


## 2026-12-19

- V1.2: Made saved configuration-profile creation, built-in template creation and import capture their complete current-configuration fallback snapshot under `SETTINGS_LOCK`. Concurrent setting writes can no longer produce a profile assembled from mismatched snapshots across settings, hardware, character profile and model parameters.


## 2026-12-19

- V1.2: Added stale-source protection to saved configuration-profile duplication. The dashboard submits the source profile's `updated_at` inventory revision; the backend compares it against a fresh read under `SETTINGS_LOCK` before copying the source. Stale duplication requests return HTTP 409 without creating a duplicate. The client blocks duplication when the revision is unavailable and retains its existing inventory-based uncertain-outcome reconciliation.


## 2026-12-19

- V1.2: Added stale-editor protection to saved configuration-profile updates. The dashboard submits the selected profile's `updated_at` inventory revision; the backend re-reads and compares it under `SETTINGS_LOCK` before replacing the saved snapshot. Stale requests return HTTP 409 without updating the profile. The client blocks updates when the revision is unavailable and retains its existing draft-preserving reconciliation path.


## 2026-12-19

- V1.2: Closed a stale-preview gap in saved configuration-profile apply. Preview now returns a SHA-256 fingerprint of the complete canonical saved profile as well as the existing live-configuration fingerprint. Apply requires both fingerprints and compares the saved-profile fingerprint after re-reading under `SETTINGS_LOCK`, before any configuration mutation. If another editor changes the profile after preview, apply returns HTTP 409 and requires a new preview and confirmation.


## 2026-12-19

- V1.2: Added stale-target protection to saved configuration-profile deletion. The profile list now validates and retains each profile's `updated_at` revision; delete requests submit that exact revision, and the backend compares it under `SETTINGS_LOCK` before deleting. A stale target is rejected with HTTP 409 without deleting the profile. The client requires a known revision before allowing deletion.


## 2026-12-19

- V1.2: Corrected the default active-character reset workflow to use the protected profile-save contract. It now submits `{profile, expected_profile}` using the exact saved baseline, blocks when that baseline is unavailable, and therefore receives the backend's stale-editor HTTP 409 protection. This also fixes the previous bare-profile request shape, which no longer matched the endpoint schema after stale-save protection was introduced.


## 2026-12-19

- V1.2: Protected active character-profile version restores against stale dashboards. Restore requests now include the exact active profile baseline loaded by the editor; the backend compares it under `SETTINGS_LOCK` before restoring and rejects stale requests with HTTP 409 before changing the active profile or version history. The dashboard blocks restores when its saved baseline is unavailable. Static source review only; concurrent restore/save races and operator acceptance remain deferred.


## 2026-12-19

- V1.2: Routed Saved Character Library JSON imports through the shared mutation lifecycle. Import processing now participates in the global unsaved-change/navigation guard, disables the file input while the operation is active, and clears the selected file on completion or failure. This prevents navigation from silently abandoning an in-flight import and prevents duplicate file submissions.


- Added the configuration import/export JSON editor to the shared pending-editor tracker so pasted or edited import packages trigger the same navigation and page-exit warning as other unsaved drafts.
- Generated exports establish a clean editor baseline; confirmed imports and imports reconciled by canonical read-back also establish a clean baseline.
- The import workflow excludes its own source package from the unrelated-editor guard, so a valid import is not blocked by the package it is intended to apply.
- Advanced the dashboard app cache key to `20261218-227`.
- Static source review only; remaining editor coverage and browser/operator acceptance remain open.

## 2026-12-19 — Cross-workspace responsive layout pass

- Added shared intrinsic-width containment so grids, forms, cards, code and status text cannot force the dashboard wider than its viewport.
- Refined tablet navigation into a horizontally scrollable primary workspace strip with a full-width submenu region and touch-sized targets.
- Added compact tablet, phone and narrow-phone layouts for dashboard shell, headers, forms, overview cards, live status grids and action rows.
- Made technical/data regions safe to inspect with bounded horizontal scrolling rather than overflowing the page.
- Advanced the application stylesheet cache key to `20261219-01`.
- Roadmap records the implemented responsive foundation; viewport, keyboard and screen-reader acceptance remains deferred.

## 2026-12-19 — Complete saved-setting consumption map

- Extended the read-only configuration overview with a server-generated map of every saved setting grouped by its declared next-consumption boundary.
- Distinguishes chatbot restart, model reload, next inference, matching event, outbound message, proactive check, memory operation, action, OBS reconciliation, analytics sample and generic next-runtime-operation timing.
- The UI explicitly says these are consumption boundaries, not proof that a future operation has already used the value. Existing exact chatbot startup comparison and hardware desired/applied comparison remain separate.
- Dashboard app cache key advanced to `20261218-226`.
- Static source review only; runtime consumption, browser rendering and operator acceptance remain deferred.

## 2026-12-18 — Saved Character Library stale-mutation protection

- Saved Character Library updates and deletions now require the exact `updated_at` revision captured when the library loaded. The backend compares the revision under `SETTINGS_LOCK` and rejects stale operations with HTTP 409 before overwriting or deleting the entry. Revision timestamps now use microsecond precision for new writes. The client preserves active character editor drafts and refreshes the library after a known conflict. Cache key `20261218-225`. Static source review only; simultaneous library/runtime interactions and operator acceptance remain deferred.

## 2026-12-18 — OBS endpoint stale-editor protection

- OBS host/port saves now submit the exact per-key saved baseline from the Advanced settings inventory (`is_set` plus value) to the shared bulk-settings endpoint. The backend's existing compare-and-write guard rejects stale endpoint edits with HTTP 409 before mutation. The client distinguishes this conflict, invalidates the inventory baseline and requires an explicit inventory refresh before another save, preserving current host/port/password and unrelated Advanced-editor drafts. Password storage remains a separate operation and is not included in the endpoint baseline. Cache key `20261218-224`. Static source review only; simultaneous endpoint/credential changes and operator acceptance remain deferred.

## 2026-12-18 — Active Character Profile stale-editor protection

- Active character profile saves now submit both the desired profile and the exact saved profile loaded by the editor. The backend compares the baseline with canonical active-profile state under `SETTINGS_LOCK` and rejects stale dashboards with HTTP 409 before creating a version or changing the active profile. The client preserves its current draft and requires an explicit reload/review before reapplying after conflict; uncertain non-409 outcomes retain the existing reconciliation warning. Cache key `20261218-223`. Static source review only; profile-library interaction, concurrent runtime writes and operator acceptance remain deferred.

## 2026-12-18 — Advanced settings stale-editor protection

- Advanced settings bulk saves now include the exact saved state of each changed/reset key (`is_set` and value). The backend compares these touched keys under `SETTINGS_LOCK` and rejects stale saves with HTTP 409 before mutation. Unrelated setting changes do not cause unnecessary conflicts, and dedicated editors using the existing bulk endpoint remain compatible. The client refreshes canonical inventory after a conflict while retaining pending values/resets. Cache key `20261218-222`. Static source review only; overlapping writes, reset edge cases and operator acceptance remain deferred.

## 2026-12-18 — Emergency Stop stale-editor protection

- Emergency Stop changes now carry the exact persisted boolean state loaded by the dashboard. The backend compares it and writes the new state under `OUTBOUND_EFFECT_LOCK`, preventing an older dashboard from clearing or reactivating a newer operator decision; stale requests receive HTTP 409 before mutation.
- If the status read fails, the client invalidates its baseline and disables the mutation control until a successful refresh. Conflict handling reloads the canonical state. Cache key advanced to `20261218-221`. Static source review only; mixed-version clients, concurrent outbound-effect stress and operator acceptance remain deferred.

## 2026-12-18 — Offline Test Mode stale-editor protection

- Offline Test Mode now saves through a dedicated compare-and-write endpoint carrying the boolean value originally loaded by the editor. The backend compares that baseline under `SETTINGS_LOCK` and holds the lock through validation and atomic persistence; stale tabs receive HTTP 409 before changing the safety mode.
- On a conflict, the dashboard refreshes the saved baseline while preserving the operator's pending choice for review. Bumped the app asset cache key to `20261218-220`. Static source review only; mixed-version clients, concurrent safety-mode transitions and operator acceptance remain deferred.

## 2026-12-18 — Viewer deletion stale-target protection

- Destructive viewer-profile deletion now submits the six owner-editable fields displayed by the saved profile when the operator confirms deletion. The backend validates and compares that snapshot under `VIEWER_MEMORY_LOCK`, holding the lock through deletion of the profile and associated viewer-memory record. A changed profile receives HTTP 409 before deletion.
- The dashboard reloads the latest list and distinguishes a confirmed stale-target rejection from an uncertain deletion response. Runtime-generated measurement history and server-owned provenance are excluded from the target comparison. Cache key advanced to `20261218-219`. Static source review only; response-loss, retention interactions, concurrent runtime owner-field writes and operator acceptance remain deferred.

## 2026-12-18 — Viewer-note stale-editor protection

- Owner-curated viewer-note saves now carry the six-field saved baseline loaded by the editor. The backend validates and compares it with canonical owner-editable fields under `VIEWER_MEMORY_LOCK`, holding the lock through the write and returning HTTP 409 before mutation when another editor has changed the profile.
- Runtime-generated measurement history and server-owned provenance are intentionally excluded from the comparison. The dashboard reloads the canonical record after a conflict while preserving the in-progress draft. Cache key advanced to `20261218-218`. Static source review only; runtime writes to owner-curated fields, retention, legacy-client compatibility and operator acceptance remain deferred.

## 2026-12-18 — Character continuity stale-editor protection

- Curiosity-card save and reset now carry the exact saved card list originally loaded by the editor. The backend validates the baseline and compares it with canonical continuity under `CHARACTER_CONTINUITY_LOCK`, holding the lock through the save/reset. A stale save or destructive reset receives HTTP 409 before mutation.
- The dashboard reloads canonical cards after a conflict without discarding the current draft and distinguishes a rejected stale reset from an uncertain submitted reset. Cache key advanced to `20261218-217`. Static source review only; simultaneous editor/runtime writes, legacy-client compatibility, response-loss and operator acceptance remain deferred.

## 2026-12-18 — Central permissions stale-editor conflict protection

- Moved the six central permission switches to a dedicated compare-and-write endpoint. It validates the exact desired and expected six-boolean maps, compares the expected saved baseline under `SETTINGS_LOCK`, and atomically merges only those permission settings. Stale editors receive HTTP 409 before any write.
- The dashboard reloads the latest canonical permission baseline after a conflict while preserving the in-progress draft. Cache key advanced to `20261218-216`. Static source review only; simultaneous permission changes, mixed-version clients, safety-mode combinations and operator acceptance remain deferred.

## 2026-12-18 — Automatic-backup schedule stale-editor conflict protection

- The schedule editor now submits the saved enabled/interval/retention values it originally loaded. The backend compares this baseline with the current canonical schedule under `BACKUP_SCHEDULE_LOCK` and holds that lock through the write, rejecting stale edits with HTTP 409 before they can overwrite a newer schedule.
- On conflict, the client reads the latest saved baseline and preserves the operator's in-progress draft for review. Bumped the dashboard asset cache key to `20261218-215`. Static source review only; simultaneous dashboard/scheduler changes, response-loss, schedule timing and operator acceptance remain deferred.

## 2026-12-18 — Network allowlist stale-editor conflict protection

- The allowlist editor now submits the canonical saved list it originally loaded as an expected baseline. The backend compares it with the current saved list under `SETTINGS_LOCK` before writing; a concurrent change is rejected with HTTP 409 and cannot be overwritten by a stale editor.
- The existing uncertain-save reconciliation remains in place. Stale editors are directed to refresh and review current-client inclusion before reapplying. Bumped the app asset cache key to `20261218-214`. Static source review only; simultaneous administrators, lockout recovery and live CIDR/operator acceptance remain deferred.

## 2026-12-18 — Network allowlist uncertain-save reconciliation

- When an allowlist save has been submitted but its acknowledgement is missing or invalid, the editor now reads the canonical server allowlist and compares it with the exact submitted network list without overwriting the current editor draft.
- Matching and differing saved states are reported separately. If canonical read-back fails, the saved baseline is invalidated and saving stays locked until a successful refresh; refresh asks before discarding an unverified draft.
- Existing server-side current-client protection remains authoritative. Bumped the app asset cache key to `20261218-213`. Static source review only; lost-response, concurrent allowlist changes, CIDR edge cases, lockout recovery and browser/operator acceptance remain deferred.

## 2026-12-18 — Per-model override target-conflict protection

- Per-model override saves and resets now include the model identity captured when the editor was loaded. The backend compares that expected identity with the currently selected model while holding `SETTINGS_LOCK`, before validating or persisting any override values.
- If model selection changed in the meantime, the mutation is rejected before writing and the operator is directed to refresh the editor. This prevents a stale editor from accidentally changing overrides for a newly selected model.
- Bumped the model-manager asset cache key to `20261218-16`. Static source review only; simultaneous model-selection/override requests and live inference acceptance remain deferred.

## 2026-12-18 — Downloaded-model mutation outcome reconciliation

- Model selection now tracks submission separately from acknowledgement and reads back the canonical downloaded-model inventory after an uncertain response. Matching, differing and unavailable saved-selection states are reported distinctly; a failed read-back blocks another selection until a successful refresh.
- Model removal now reconciles uncertain outcomes against the canonical inventory for the exact path, distinguishing a still-present model from one that is no longer listed. Confirmed mutations remain distinct from later refresh failures.
- The UI continues to state that selecting a GGUF changes the next-startup choice only; it does not claim that the currently running model was restarted. Bumped the model-manager asset cache key to `20261218-15`. Static source review only; filesystem races, model-in-use protection and startup/operator acceptance remain deferred.

## 2026-12-18 — Inference apply outcome reconciliation

- The llama.cpp apply workflow now tracks request submission separately from acknowledgement, validates the returned desired/applied snapshots and always reads back canonical hardware state after a submitted operation.
- Distinguishes acknowledged and canonically applied, acknowledged but still pending, unacknowledged but canonically applied, still pending/uncertain, and unavailable read-back. A successful response alone is no longer presented as proof of current service health, and a lost response is not treated as definite failure.
- Bumped the dashboard asset cache key to `20261218-212`. Static source review only; host recreation failures, long-running operations, concurrent desired-setting changes and operator acceptance remain deferred.

## 2026-12-18 — Per-model inference override mutation recovery

- Model-specific override saves and resets now track request submission separately from acknowledgement. Uncertain submitted outcomes read back the canonical active-model snapshot and validate both model identity and the complete supported numeric override set.
- Matching read-back reconciles a lost acknowledgement; differing canonical values update the saved baseline while preserving the editor draft. Failed read-back invalidates the baseline and blocks another save/reset until refresh. Reset recovery no longer silently clears the editor draft.
- Bumped the model-manager asset cache key to `20261218-14`. Static source review only; response-loss, concurrent model selection and live inference acceptance remain deferred.

## 2026-12-18 — OBS password-clear outcome reconciliation

- Track password-clear submission and acknowledgement separately, including failures during the subsequent OBS reconciliation step.
- On an uncertain submitted clear, read canonical OBS status and distinguish a remaining dashboard credential from a cleared dashboard credential with an environment fallback, or no configured password.
- Unknown password sources and failed read-back remain explicitly uncertain; environment fallback is never misreported as a failed dashboard-password clear. Cache key advanced to `20261218-211`. Static source review only; lost responses, credential-source changes and OBS operator acceptance remain deferred.

## 2026-12-18 — OBS endpoint and credential partial-save recovery

- Track host/port and password submission independently from successful acknowledgements, so a lost response is not reported as proof that no changes were saved.
- On uncertain submitted outcomes, read back canonical OBS status, update the saved baseline without replacing current editor values, and compare the endpoint against the submitted host/port.
- Explicitly avoid claiming that a password matches the newly submitted secret: the status API exposes only whether a credential is configured. Failed read-back remains unknown and blocks blind retry guidance.
- Cache key advanced to `20261218-210`. Static source review only; lost responses, partial multi-request saves, credential rotation and OBS operator acceptance remain deferred.

## 2026-12-18 — Dashboard inference GPU health attention

- Compare configured llama.cpp GPU assignments with the live host inventory and surface selected devices that are no longer detected.
- Surface stale, unavailable and error GPU telemetry; selected inference devices receive warning-level attention while monitor-only devices remain informational. Existing CPU/memory health attention is unchanged. Cache key advanced to `20261218-209`. Static source review only; device hot-plug, telemetry-provider failure modes and operator acceptance remain deferred.

## 2026-12-18 — Live dashboard freshness and response ordering

- Require a valid server capture timestamp before rendering a dashboard snapshot; missing timestamps are no longer disguised as a fresh browser-time update.
- Sequence overlapping refreshes and ignore out-of-order/older snapshots so a slower request cannot roll dashboard state backwards.
- Show snapshot age, mark snapshots older than 60 seconds stale, and retain the last successful capture time when refresh fails. Cache key advanced to `20261218-208`. Static source review only; clock skew, overlapping requests, stale-snapshot presentation and operator acceptance remain deferred.

## 2026-12-18 — Backup restore conflict feedback

- Dashboard API errors now retain their HTTP status and structured error response for callers that need to distinguish a server-side rejection from an uncertain transport outcome.
- Backup restore now recognises the backend's explicit HTTP 409 response when the companion runtime is running as a confirmed rejection before application-data replacement. It no longer warns that this known-rejected restore may have completed.
- Transport failures and other submitted restore errors still use conservative unknown-outcome guidance. Backend lifecycle locking and restore safety checks are unchanged. Cache key advanced to `20261218-207`. Static source review only; lifecycle race, transport-loss and restore/operator acceptance remain deferred.

## 2026-12-18 — Aggregate analytics preference recovery

- Analytics report refresh now requires the server's canonical `enabled` flag to be a boolean; malformed or incomplete responses cannot silently reset the saved preference to disabled.
- If a submitted preference save receives an uncertain acknowledgement, the dashboard automatically refreshes analytics and compares the canonical saved value with the submitted choice. It reports a match, mismatch or unresolved outcome, and keeps the saved baseline unknown when read-back fails.
- Existing analytics history deletion and its separate confirmation flow are unchanged. Cache key advanced to `20261218-206`. Static source review only; response-loss, malformed responses, concurrent settings changes and privacy/operator acceptance remain deferred.

## 2026-12-18 — Automatic-backup schedule reconciliation preserves drafts

- Uncertain submitted schedule saves now compare canonical read-back with the submitted enabled/interval/retention values while preserving the operator's current editor contents.
- The canonical response becomes the saved baseline, so edits made during the request remain visible as unsaved changes. Failed read-back continues to invalidate the baseline and lock further saves until refresh.
- Saved schedule state is not presented as evidence that an automatic backup has run. Cache key advanced to `20261218-205`. Static source review only; response-loss, concurrent edits and scheduled execution/operator acceptance remain deferred.

## 2026-12-18 — Central permissions save reconciliation

- Central permission saves now distinguish pre-submission failures from uncertain outcomes after submission.
- Uncertain outcomes read back and validate the canonical permission snapshot, compare all six submitted switches, and update the saved baseline without overwriting current editor values.
- Failed read-back invalidates the baseline and keeps further saves disabled until a successful permissions refresh. Offline Test Mode and Emergency Stop remain separate safety gates.
- Cache key advanced to `20261218-204`. Static source review only; response-loss, concurrent permission changes and operator acceptance remain deferred.

## 2026-12-18 — Effective Streamer.bot endpoint runtime comparison

- Runtime startup snapshot now records the effective WebSocket URL actually passed to the Streamer.bot connection, not merely the raw saved URL, and records whether it came from a saved custom URL or Docker host/port environment overrides.
- Configuration overview resolves the current expected endpoint using the same precedence rules and reports a restart-required difference when the effective endpoint changes. This prevents a false up-to-date status when environment overrides differ from the shipped placeholder.
- Cache key advanced to `20261218-203`. Static source review only; runtime environment transitions and operator acceptance remain deferred.

## 2026-12-18 — Saved-profile active-marker read-back

- Uncertain profile apply reconciliation now separately reads the saved-profile inventory after matching canonical configuration domains.
- The UI distinguishes the selected profile being marked active, no active profile, another profile being active, inconsistent multiple-active markers, and unavailable marker read-back. Matching configuration is not presented as proof of activation or transaction identity.
- Cache key advanced to `20261218-202`. Static source review only; concurrency and operator acceptance remain deferred.

## 2026-12-18 — Saved-profile uncertain-outcome reconciliation

- Profile apply now distinguishes pre-submit failures from uncertain responses after submission. An uncertain result triggers a fresh preview against canonical configuration across settings, hardware, character profile and per-model parameters.
- If all four domains match, affected editors are refreshed and the UI reports desired-state reconciliation without claiming transaction acknowledgement or active-profile marker confirmation. Differences/read-back failures remain explicitly unknown and warn against blind retries.
- Running services are not represented as restarted. Cache key advanced to `20261218-201`. Static source review only; concurrency and operator acceptance remain deferred.

## 2026-12-18 — Saved-profile preview conflict protection

- Profile previews now bind operator review to an opaque SHA-256 fingerprint of the current settings, hardware, character profile and per-model parameter snapshot.
- Applying a profile checks the fingerprint again under the configuration lock before changing any domain. A stale preview is rejected with HTTP 409 and actionable re-preview guidance.
- Existing exact typed confirmation, rollback handling and manual service apply/restart semantics are preserved. Cache key advanced to `20261218-200`. Static source review only; concurrency and operator acceptance remain deferred.

## 2026-12-18 — Configuration import uncertain-outcome reconciliation

- Import UI now distinguishes failures before submission from uncertain responses after the apply request was sent.
- An uncertain outcome triggers a canonical re-preview of the same package across settings, hardware, character profile and per-model parameters. Matching state is reported as reconciled without claiming a transaction acknowledgement or inventing the safety-checkpoint filename; affected editors are refreshed and backup history still requires inspection.
- Remaining differences or failed read-back leave the outcome explicitly unknown and warn against blind retries. Cache key advanced to `20261218-199`. Static source review only; lost-response and operator acceptance remain deferred.

## 2026-12-18 — Configuration import preview conflict protection

- Import previews now bind review and confirmation to an opaque SHA-256 fingerprint of the saved settings, hardware, character profile and per-model parameter snapshot.
- Apply checks the fingerprint under the configuration lock before creating a safety checkpoint or writing configuration. A stale preview is rejected with HTTP 409 and actionable re-preview guidance; no import is applied.
- The fingerprint is a digest only and does not expose configuration values or secrets. Static source review only; concurrent-write and operator acceptance remain deferred.

## 2026-12-18 — Setup live-readiness preflight

- Separated required setup completion from permission to enable live outbound effects.
- The setup overview now exposes `go_live_ready` and actionable blockers for incomplete required services, Offline Test Mode, and Emergency Stop.
- Server-side setup completion preflight uses the same safety-state inputs; protective modes do not prevent marking configuration complete. Static source review only; live-mode and operator acceptance remain deferred.

## 2026-12-18 — Personality and response-default save reconciliation

- Combined personality, generation-tuning, conversation-context and reply-queue saves now track submission and reconcile uncertain responses against canonical settings.
- Canonical read-back validates all editor fields and updates the saved baseline without overwriting newer draft edits; failed read-back invalidates the baseline until refresh.
- Per-model overrides remain separate. Static source review only; live response-loss and concurrent-edit acceptance remain deferred.

## 2026-12-18 — Setup completion and reopen reconciliation

- Setup completion/reopen now distinguish pre-submit failures from uncertain submitted mutations.
- Uncertain outcomes refresh the canonical setup overview and compare the persisted completion state with the requested action; failed refresh leaves the outcome explicitly unknown.
- Confirmed mutation and follow-up refresh failures are reported separately. Static source review only; live setup acceptance remains deferred.

## 2026-12-18 — Guarded-action save reconciliation

- Reconciled uncertain allowlist/cooldown saves against canonical settings and preserved in-progress editor drafts.
- Disabled save and execution when canonical saved state cannot be verified; action execution now checks the saved allowlist rather than pending editor changes.
- Kept the global permission gate and explicit action confirmation unchanged. Static source review only; live acceptance remains deferred.

- V1.2: Advanced settings bulk saves now distinguish pre-submit failures from uncertain submitted outcomes, require exact changed/reset acknowledgements, and reconcile against the canonical settings inventory. Read-back validates changed values and unset runtime-default resets, updates the saved baseline without overwriting editor drafts, and blocks further saves when the baseline cannot be verified. Cache key advanced to `20261218-193`. Static source review only; no tests, builds or browser checks run.
- V1.2: Hardware/inference settings saves now validate the server acknowledgement, reconcile uncertain submitted outcomes against canonical desired/applied hardware state, compare the complete submitted configuration, and block further save/apply actions when read-back cannot establish a trusted baseline. The separate confirmed llama.cpp apply/restart step remains unchanged. Cache key advanced to `20261218-192`. Static source review only; no tests, builds or browser checks run.
- V1.2: Character-guidance and viewer-memory-retention editors now reconcile uncertain submitted saves by reading back canonical settings, preserving editor drafts and keeping saved-state baselines unknown when read-back fails.

- V1.2: Configuration overview now compares the currently running chatbot's captured startup values for Streamer.bot login, WebSocket URL and event subscriptions against saved settings, identifies exact restart-pending keys, and distinguishes stopped or unavailable runtime snapshots. No automatic restart is triggered. Broader applied-state coverage remains open.

- V1.2: Added accessible guidance to the temporary conversation/stream-context clear action, clarifying its immediate runtime scope and distinguishing it from saved configuration and runtime lifecycle controls. No endpoint or runtime behaviour changed.

## December 18, 2026
- Viewer-note saves now require explicit server acknowledgement and reconcile uncertain submitted outcomes against the canonical record for the selected Twitch user ID. Read-back validates editable fields, preserves the current editor draft, compares normalized snapshots and leaves the saved baseline unknown and disables another save until a fresh inventory load succeeds if reconciliation fails. Cache key advanced to `20261218-191`. Static source review only; no tests, builds or browser checks run.
- Added canonical read-back reconciliation for owner-curated character-continuity saves and resets. Uncertain outcomes now validate saved cards, preserve the editor draft, distinguish confirmed clearing from cards that remain, and leave the baseline unknown if read-back fails. Dashboard script cache key advanced to `20261218-190`. Static source review only; no tests, builds or browser checks run.
- Added canonical read-back reconciliation for uncertain event-subscription/reaction and stream-safeguard/proactive-settings saves. Both editors preserve drafts, validate the full saved setting group, and distinguish confirmed, differing and unknown outcomes. Dashboard script cache key advanced to `20261218-189`. Static source review only; no tests, builds or browser checks run.
- Reconciled uncertain saves for the legacy model identifier and inference-timeout editors through canonical settings read-back. Saved baselines now reflect the server's value independently of newer editor drafts; failed read-back keeps the outcome unknown. Dashboard script cache key advanced to `20261218-188`. Static source review only; no tests, builds or browser checks run.
- V1.2: Added accessible, field-linked guidance for the temporary stream-memory topic limit. Clarifies that it caps short-lived anonymous topic summaries rather than chat messages, viewer profiles or transcripts, and explains the continuity-versus-memory trade-off. No defaults or runtime behaviour changed.

## December 18, 2026
- V1.2: Added validation and recovery feedback when reading browser-local event-category visibility preferences. Invalid data or unavailable storage now announces the issue and safely falls back to showing categories by default. Existing event subscription settings are untouched.

## December 18, 2026
- V1.2: Made event-category visibility preference writes failure-aware. A rejected browser-storage write restores the previous checkbox state and announces recovery guidance; successful changes announce the local selector effect. No server subscription behaviour changed.

## December 18, 2026
- V1.2: Added accessible Offline Test Mode guidance distinguishing a pending checkbox edit from the confirmed saved/active mode. Clarifies dry-run output capture, blocked Streamer.bot actions and reload requirements after uncertain saves. No runtime or save behaviour changed.

## December 18, 2026
- V1.2: Added accessible inline help to scheduled-backup controls, distinguishing manual backups from scheduling, interval timing from immediate creation, and scheduled retention/pruning from manual archive management. No backup runtime behaviour changed.

## December 18, 2026
- V1.2: Added accessible help to aggregate analytics controls. Separates collection preference from deletion of existing history and report look-back period from collection frequency/retention. Existing analytics and backup behaviour unchanged.

## December 18, 2026
- V1.2: Added accessible inline help for viewer-memory inactivity retention. Clarifies the zero-value behaviour, what expires under a positive period, and which separate data stores are not governed by this control. No retention defaults or runtime behaviour changed.

## December 18, 2026
- V1.2: Added field-linked guidance to the viewer-memory editor for interests, community jokes, preferences, confirmed relationship context and shared moments. Guidance reinforces concise, owner-confirmed, non-sensitive and public-community-appropriate notes. No memory schema or runtime behaviour changed.

## December 18, 2026
- V1.2: Added visible help to the viewer-profile identity fields. The numeric Twitch user ID is the stable account key; preferred name is a readability-only label and does not change profile identity. No storage or matching behaviour changed.

## December 18, 2026
- V1.2: Added inline guidance for Conversation context messages, including the zero-value behaviour, separation from persistent viewer memory, and the token/time trade-off of larger context windows. No defaults or runtime behaviour changed.

- **V1.2 pending-reply queue guidance:** clarify that the queue limit is a backlog ceiling rather than a throughput target, with the trade-off between burst absorption and stale replies. No queue defaults or processing behaviour changed. Static source review only; burst and queue-freshness validation remains deferred.

- **V1.2 per-event reaction cooldown guidance:** distinguish the per-event reaction spacing control from event intake, React selection and proactive-message cooldowns; clarify the zero value and absence of a separate hourly reaction cap. No defaults or runtime behaviour changed. Static source review only; event-timing validation remains deferred.

- **V1.2 event-deduplication guidance:** explain the stable-event-ID requirement, matching-ID window and trade-off when IDs are reused. No filtering logic or defaults changed. Static source review only; event-source compatibility and timing validation remain deferred.

- **V1.2 central-permissions guidance:** documented the master-gate relationships for chat replies, event reactions, proactive messages and guarded actions, distinguished viewer-memory permission, and reiterated the emergency-stop override and refresh-to-verify workflow. No permission defaults or enforcement changed. Static source review only; rendered guidance and permission-combination validation remain deferred.

## December 18, 2026

- **V1.2 personality-editor guidance:** clarified how preset, mood/intensity, humour frequency/style and response-length/token limit interact, and recommended using previews while changing one control at a time. No defaults or runtime behaviour changed.

- **V1.2 hardware-tuning guidance:** expanded the hardware and inference settings help to recommend Automatic as the baseline, incremental manual tuning, monitoring RAM/VRAM pressure, and returning to recommended settings when needed. No runtime or default changes.

## December 18, 2026 — V1.2 proactive safeguard setting guidance

- Clarified that the proactive quiet period suppresses unsolicited messages but does not silence direct chat replies or event reactions.
- Clarified that proactive cooldown sets minimum spacing between proactive messages and is distinct from per-event reaction cooldowns.
- No timing or delivery behaviour changed. Static source review only; rendered guidance and runtime timing validation remain deferred.

## December 18, 2026 — V1.2 automatic-backup default guidance

- Explained daily backups with 14 scheduled copies retained as a practical starting point for many small, regularly changing setups, with trade-offs for more frequent changes and limited storage.
- Clarified that the recommendation is not universal and manual backups remain separate from scheduled retention.
- No scheduler or retention behaviour changed. Static source review only; rendered guidance and storage/retention behaviour validation remain deferred.

## December 18, 2026 — V1.2 proactive-message limit guidance

- Clarified that setting the proactive hourly cap to `0` disables proactive messages; positive values are upper limits, not targets, and remain subject to context, quiet-period, cooldown and permission requirements.
- No runtime setting semantics changed. Static source review only; UI and runtime behaviour validation remain deferred.

## December 18, 2026 — V1.2 event-reaction permission clarity

- Added contextual guidance to each event's React configuration: the per-event choice does not bypass the global event-reaction and outbound-chat permissions in Safety → Permissions.
- Preserved existing subscription dependencies, saved values and permission enforcement.
- Advanced the dashboard script cache key to `20261218-183`.
- Static source review only; rendered help and permission-combination validation remain deferred.

## 2026-12-18
- Improved Streamer.bot connection settings save reconciliation. Pre-submit failures explicitly state that no save was sent; uncertain post-submit outcomes read back the three canonical connection fields without overwriting the editor draft, compare the saved values with the current editor and mark the baseline unknown if reconciliation fails. Successful saves retain next-connection/reconnect apply guidance. Dashboard asset cache key: `20261218-182`.

- Reconciled data-migration apply outcomes. Pre-submission failures now state that no migration was requested; uncertain post-submit outcomes refresh installed migration status and require inspection of pending migrations and the last verified backup before retrying. Confirmed migrations remain confirmed if the follow-up status refresh fails. Dashboard asset cache key: `20261218-181`.

- Clarified aggregate analytics deletion acknowledgement. Confirmed server-side deletion remains confirmed even if the follow-up report refresh fails; uncertain deletion responses separately report whether the report could be refreshed and continue to require inspection before retrying. Dashboard asset cache key: `20261218-180`.

- Improved backup creation and restore acknowledgements. Backup inventory refresh now returns an explicit success result, so confirmed server-side operations remain confirmed when a follow-up refresh fails. Uncertain post-submit outcomes report whether inventory reconciliation succeeded; restore acknowledgement validates the restored file count and safety-checkpoint filename. Dashboard asset cache key: `20261218-179`.

- Fixed viewer-digest mutation reconciliation: the digest list can now refresh from within a locked mutation workflow, and refresh reports success/failure explicitly. Confirmed mutations are distinguished from refresh failures; pre-submit failures and uncertain post-submit outcomes receive separate guidance, with uncertain outcomes reconciled against the refreshed digest list. Dashboard asset cache key: `20261218-178`.

## 2026-12-18
- Improved viewer-profile deletion failure handling. Pre-submission failures explicitly state that no DELETE request was sent; uncertain post-submission outcomes refresh the viewer list without discarding editor drafts and distinguish profile-list absence from continued presence. List absence is not presented as proof that associated viewer-memory deletion or separate conversation/digest retention was completed. Dashboard asset cache key: `20261218-177`.

## 2026-12-18
- Improved character-profile reset and previous-version restore failure handling. Both workflows distinguish pre-submission failures from uncertain post-submission outcomes, refresh the active profile/version history after uncertain responses, and separate confirmed mutations from follow-up refresh failures. Existing destructive-action confirmations remain intact. Dashboard asset cache key: `20261218-176`.

## 2026-12-18
- Improved active character-profile save reconciliation. Pre-submission failures explicitly state that no save request was sent; uncertain post-submission outcomes preserve the editor draft, invalidate the saved baseline and require an active-profile reload before retrying. Successful saves validate version-history acknowledgement, and follow-up saved-library update failures are reported separately from the confirmed active-profile save. Dashboard asset cache key: `20261218-175`.

## 2026-12-18
- Reconciled saved-character library create, import, update, load and delete outcomes when mutation responses fail or are malformed. Inventory refreshes no longer turn confirmed mutations into generic failures; uncertain creates/imports report new entries only as candidates, updates distinguish list presence from confirmed content, delete checks refreshed presence, and load refreshes the active profile/version history. Validation failures before submission explicitly state that no mutation request was sent. Dashboard asset cache key: `20261218-174`.

December 18, 2026 V1.2 saved-profile update outcome reconciliation: distinguish failures before the update POST from uncertain outcomes after submission. After an unconfirmed response, release the profile-operation lock, refresh the saved-profile inventory without discarding the editor draft, and explain that list presence cannot prove whether the selected profile's name/content changed; require inspection/reload before retrying. Confirmed updates are reported separately from follow-up inventory and profile-load failures. Updating a saved profile remains distinct from applying it to running settings. Cache key advanced to `20261218-173`. Static source review only; response-loss, concurrent edits and persistence validation remain deferred.

December 18, 2026 V1.2 profile create/duplicate outcome reconciliation: both saved-profile creation paths now distinguish failures before POST submission from uncertain outcomes after submission. On an unconfirmed response they refresh the profile inventory and compare it with the pre-request ID set, preserving the editor draft and describing newly visible entries only as candidates—not proof of authorship by this request. Confirmed IDs are reported separately from follow-up list/load failures. Creating or duplicating a saved profile still does not apply it to active settings. Cache key advanced to `20261218-172`. Static source review only; response-loss, concurrent external profile creation and inventory consistency validation remain deferred.

December 18, 2026 V1.2 profile-import outcome reconciliation: distinguish JSON validation failures before submission from uncertain outcomes after the import POST. If submission occurs but no profile ID is confirmed, refresh the saved-profile inventory while preserving the JSON draft and explicitly require inspection before retrying. When the server confirms an ID, report import separately from subsequent inventory refresh/profile reload failures; never label a confirmed import as failed merely because follow-up loading failed. Import remains separate from applying settings. Cache key advanced to `20261218-171`. Static source review only; import response-loss, malformed-response and inventory consistency validation remain deferred.

December 18, 2026 V1.2 saved-profile deletion reconciliation: profile deletion now distinguishes pre-submission failures from uncertain outcomes after the delete POST. After submission, the editor lock is released and the saved-profile inventory is refreshed; feedback is based on whether the selected ID remains in the refreshed list, while a failed refresh leaves the outcome explicitly unknown. Even an acknowledged deletion is followed by a list refresh before reporting the profile absent. Existing exact typed confirmation and no-current-settings-change semantics remain. Cache key advanced to `20261218-170`. Static source review only; delete failure injection and profile-list consistency validation remain deferred.

December 18, 2026 V1.2 analytics deletion outcome reconciliation: aggregate-history deletion now requires an explicit `deleted: true` acknowledgement. Failures after POST submission are treated as uncertain rather than definite non-deletion; after releasing the deletion lock, the dashboard refreshes analytics and directs the operator to inspect current totals and enabled state before retrying. If that read also fails, the outcome remains explicitly unknown. Pre-submission failures state that no deletion request was sent. Cache key advanced to `20261218-169`. Static source review only; deletion response-loss, privacy and persisted-history validation remain deferred.

December 18, 2026 V1.2 backup-creation outcome reconciliation: ordinary application backup and pre-update checkpoint actions now distinguish failures before POST submission from uncertain outcomes after submission. Post-submission failures refresh the verified-backup inventory (and update status for pre-update checkpoints) and explicitly warn that refreshed inventory must be inspected before relying on a candidate backup or retrying; pre-submission failures state that no backup request was sent. Successful responses now require a non-empty verified checkpoint filename before success is announced. Cache key advanced to `20261218-168`. Static source review only; response-loss, backup integrity and restore-recovery validation remain deferred.

December 18, 2026 V1.2 legacy model-setting save reconciliation: model identifier and inference timeout saves now distinguish failures before POST submission from uncertain outcomes after submission. Post-submission failures invalidate the local saved baseline and preserve the editor value while requiring a fresh settings load before another save; pre-submission failures retain the verified baseline. Successful submitted-snapshot and newer-edit handling is unchanged. Cache key advanced to `20261218-167`. Static source review only; response-loss and reload interaction validation remain deferred.

December 18, 2026 V1.2 dashboard-token rotation failure clarity: track whether the rotation POST was submitted. Pre-submission failures now state that this dashboard request did not change the existing token; post-submission failures warn that the previous token may already be invalidated and that no replacement was received, directing recovery through deployment token configuration before retrying. Successful rotation and one-time token display/storage behaviour are unchanged. Cache key advanced to `20261218-166`. Static source review only; token-rotation failure injection and recovery validation remain deferred.

December 18, 2026 V1.2 emergency-stop mutation reconciliation: distinguish confirmation/validation failures before POST submission from uncertain outcomes after submission. Post-submission errors now trigger an immediate persisted-state read and report ACTIVE/INACTIVE only when that read succeeds; if it also fails, the UI explicitly marks the state unknown and requires Refresh status before another mutation. Existing typed confirmation and queued-message semantics are unchanged. Cache key advanced to `20261218-165`. Static source review only; failure injection and emergency-stop operational validation remain deferred.

December 18, 2026 V1.2 automatic-backup schedule save reconciliation: distinguish failures before and after the schedule POST. After submission, mark the saved baseline unknown and perform a focused schedule read; restore the canonical enabled/frequency/retention values when confirmed, otherwise keep editing locked until a successful refresh. Pre-submission failures retain the verified editor state. Cache key advanced to `20261218-164`. Static source review only; response-loss and scheduler behaviour validation remain deferred.

December 18, 2026 V1.2 Offline Test Mode save reconciliation: distinguish failures before and after the settings POST. After submission, mark the saved baseline unknown and perform a focused settings read to reconcile only `offline_mode`; if that read fails, lock the editor until the saved setting is reloaded. Pre-submission failures retain the verified baseline and selection. Cache key advanced to `20261218-163`. Static source review only; response-loss and reconciliation validation remain deferred.

## December 18, 2026

- V1.2: Aggregate analytics preference save handling now distinguishes pre-submission failures from uncertain post-submission responses. A lost response no longer reverts the checkbox while claiming the old value is saved; the submitted value is marked provisional until analytics refresh reconciles persisted state. Cache key: `20261218-162`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: Network allowlist save errors now distinguish pre-submission failures from uncertain responses after submission. The editor remains intact; post-submission guidance highlights possible server-side application and verifying the current client IP before retrying. Cache key: `20261218-161`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: Viewer-note save failures now distinguish pre-submission errors from uncertain responses after the save request is sent. The editor is retained in both cases; refresh-before-retry guidance is specific to uncertain post-submission outcomes. Cache key: `20261218-160`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: Profile apply errors now distinguish failures before submission from uncertain responses after submission. The uncertainty warning and refresh-before-retry guidance appear only when the apply request was sent. Cache key: `20261218-159`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: Create from template is now disabled when no built-in templates are available, and its title explains that saving current settings or importing JSON remain available alternatives. State follows template refresh results and preserves prior catalogue state on refresh failure. Cache key: `20261218-158`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: maintenance/update report now uses explicit empty-state wording for missing verified backups, no pending migrations and absent bundled release notes. This avoids ambiguous "none" values and blank report sections without inferring system health. Cache key: `20261218-157`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: configuration-profile template selector now explicitly identifies an empty built-in template catalogue while leaving the separate save-current-profile workflow available. Cache key: `20261218-156`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: diagnostic reports now explicitly label empty actionable-issue, recent-error, safe-event and warning sections as having no entries in the report. Wording avoids treating an empty section as a system-health guarantee. Cache key: `20261218-155`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: improved the saved-character library empty state with explicit create/import next steps and a clarification that creating a reusable library entry does not replace the active character until it is explicitly loaded. Reused the existing create/import controls. Cache key: `20261218-154`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: added an actionable empty state to the Prompt Laboratory when no saved drafts exist. It explains how to create a reusable draft, clarifies that saving does not apply live personality settings or send chat, and provides a shortcut to the draft-name field. Cache key: `20261218-153`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: personality/response settings save feedback now compares the live editor against the submitted snapshot and explicitly identifies newer edits as unsaved rather than showing an unqualified saved message. Cache key: `20261218-152`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: locked all guarded-action allowlist and cooldown mutation controls during saves, including generated per-entry Remove buttons; add/remove callbacks also guard against mutation while busy. This closes a submitted-snapshot race in the action safety editor. Cache key: `20261218-151`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: corrected permission-save reconciliation after static review confirmed all permission controls are locked during save. A successful save again performs the canonical permissions read, refreshing the full summary and editor state; exact submitted-setting response checks remain in place. Cache key: `20261218-150`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: protected concurrent edits in the permissions editor. A successful save now accepts the submitted snapshot as baseline and preserves any newer toggle edits instead of refreshing with discard semantics. Cache key: `20261218-149`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: tightened save acknowledgement for character guidance and viewer retention. Both editors now require an exact `changed_keys` match for their single submitted setting before accepting the save as confirmed; unexpected changed-key responses are reported as unconfirmed. Cache key: `20261218-148`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: improved Streamer.bot connection save feedback for edits made during an in-flight request. Confirmed submitted values are accepted as the saved baseline, while newer editor changes remain dirty and are explicitly called out in the success announcement. Cache key: `20261218-147`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: clarified OBS saved-versus-running state. Loading or saving OBS connection settings no longer reads as proof of a live connection; status feedback points to the existing Test OBS connection action, which performs the actual WebSocket check without changing stream state. Updated the app.js cache key to `20261218-146`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: improved the empty saved-viewer-profile state with a clear first-record workflow, including the numeric Twitch user ID requirement and the existing save action. Existing record selection and editing remain unchanged. Updated the app.js cache key to `20261218-145`. Static source review only; validation remains deferred.

## December 18, 2026

- V1.2: clarified the saved-character library empty state with direct, accurate next-step guidance for creating a new saved character or importing a JSON profile. Reused the existing create/import actions; no alternate write path added. Updated the app.js cache key to `20261218-144`. Static source review only; validation remains deferred.

## 2026-12-18 — Character version-history empty state
- Clarify in the previous-version selector when no snapshots are available.
- Explain that saving profile changes preserves the current saved profile in version history, consistent with backend snapshot-before-replacement behavior.
- Dashboard app cache key advanced to `20261218-143`.
- Static source review only; no tests, builds or browser checks.

## 2026-12-18 — Backup restore outcome clarity
- Distinguish failures before the restore request from uncertain outcomes after submission.
- On a lost/failed restore response, refresh the backup inventory and warn that the inventory cannot establish which application data is active; inspect active settings and runtime state before retrying.
- Advanced the dashboard app cache key to `20261218-142`.
- Static source review only; no tests, builds, browser checks or runtime restore validation.

## Unreleased — V1.2 character recovery confirmation

- Character reset and version restore now make unsaved-edit discard consequences explicit. Restore failures trigger a best-effort refresh of the active profile and version history and retain uncertain-outcome wording.
- Dashboard app asset cache key: `20261218-141`.

## Unreleased — V1.2 character-profile recovery safeguards

- Previous-version restore now explicitly confirms when unsaved active-editor changes will be discarded; default-profile reset confirmation also names that consequence.
- If a previous-version restore response fails, refresh the active profile and version list and report the result as unconfirmed instead of assuming no change occurred.
- Dashboard app asset cache key: `20261218-141`.

## Unreleased — V1.2 migration status detail

- Pending migrations in Updates & Migrations now show their schema version, title and operator-facing description. Validate these fields before rendering the report.
- Dashboard app asset cache key: `20261218-140`.

## Unreleased — V1.2 migration apply outcome clarity

- Migration apply failures now report an unconfirmed outcome rather than asserting no changes occurred. Operators are directed to refresh update status and inspect pending migrations and the last verified backup before retrying.
- Dashboard app asset cache key: `20261218-139`.

## Unreleased — V1.2 profile apply outcome clarity

- When a profile apply request fails or its response cannot be confirmed, explain that desired settings may already have been saved, running services are not restarted automatically, and the operator should refresh the configuration overview and profile list before retrying.
- Dashboard app asset cache key: `20261218-138`.

## Unreleased — V1.2 viewer digest empty-state guidance

- Explain that long-term viewer digests are created only after saved conversation history exceeds 100 turns, point operators to the recent viewer timeline before that threshold, and disclose that configured retention can expire both recent history and digests.
- Dashboard app asset cache key: `20261218-137`.

## Unreleased — V1.2 raid reaction direction

- Raid event reactions now distinguish outgoing raids from incoming raids using from/to broadcaster metadata and the configured channel login. Outgoing raids no longer produce an incoming-raid welcome; unknown direction fails neutral instead of guessing.
- Added regression coverage for outgoing, incoming and direction-unknown raid events. Tests were added but not executed.

## Unreleased — V1.2 profile and prompt mutation navigation guards

- The shared in-progress operation guard now includes viewer-digest, character-library and Prompt Laboratory draft mutations, preventing workspace navigation while their state-changing requests are active.
- Dashboard script cache key: `20261218-136`.
- Static source review only; mutation/navigation race acceptance remains deferred.

## Unreleased — V1.2 analytics deletion/navigation coordination

- The shared unsaved-change/in-progress operation guard now includes the analytics history deletion lock, preventing workspace navigation while destructive deletion and its cleanup are active.
- Dashboard script cache key: `20261218-135`.
- Static source review only; deletion/navigation race acceptance remains deferred.

## Unreleased — V1.2 backup inspection lifecycle hardening

- Backup inspection now shares the backup single-flight lifecycle with create/restore/refresh, disables conflicting controls and rejects overlapping invocations. Inspection payloads are validated before the UI reports verified contents.
- Static source review only; backup API/concurrency validation remains deferred.

## Unreleased — V1.2 recursive configuration-transfer secret filtering

- Configuration export now recursively redacts sensitive keys from every structured section, including nested character-profile and model-parameter data. Import rejects secret-bearing keys anywhere in the package, not only in settings.
- Static source review only; configuration import/export and compatibility validation remain deferred.

### Changed

December 18, 2026 V1.2 shared workspace typography and status treatment: aligned workspace heading/body/label rhythm and introduced shared compact semantic status pills for existing healthy, unavailable and in-progress runtime/connection states. Status wording remains visible, so state is not conveyed by colour alone. Static source review only; contrast, responsive and screen-reader acceptance remains deferred.


December 18, 2026 V1.2 configuration-import/backup-inspection coordination: the shared import preflight now treats an in-flight backup inspection as an active system operation. Import therefore cannot begin its safety-checkpoint/create sequence while an inspection holds the backup single-flight lock. This closes a gap where import was serialized against backup create/restore but not inspection. Frontend cache key advanced to `20261218-134`. Static source review only; import/backup concurrency acceptance remains deferred.



### December 18, 2026 — V1.2 settings-search keyboard shortcut roadmap reconciliation

- Recorded completion of the discoverable `/` shortcut for global settings search. The hint is visible beside the search label and associated with the input; the handler avoids stealing keystrokes from editable controls, modified shortcuts and IME composition.
- This closes the implementation checkbox only. Keyboard, browser and screen-reader acceptance remains deferred under the development-only phase.

- V1.2: Curiosity-card editor saves now preserve edits made during an in-flight request and prevent overlapping save, refresh and reset operations.

### Changed
- V1.2: Hardened viewer-note saves against in-flight edits and refresh races. The editor now preserves newer changes, tracks only the submitted snapshot as saved, and prevents overlapping saves from being mistaken for completion.

## Unreleased — V1.2 development

- Added contextual guidance to character identity/guidance fields and viewer interest/preference fields, clarifying durable profile data versus temporary instructions and application safety permissions.
- Declared explicit `type="button"` on all 105 dashboard controls that previously relied on implicit button behaviour, preventing accidental form submission if markup is later wrapped or extended.
- Improved empty states for saved profiles, verified backups and aggregate analytics with clear next steps and backup-scope guidance.
- Added contextual purpose/impact tooltips to 28 complex canonical-editor controls spanning event handling, proactive limits, inference, OBS, hardware, profiles, analytics, backups and network access.
- Moved Prompt Laboratory, Usage & analytics and Offline Test Mode into Advanced mode in both navigation and workspace visibility; Basic mode retains core setup, safety and recovery workflows.
- Profile and import response handling now validates service dependency metadata before showing restart guidance in previews, confirmations and applied summaries.
- Profile and configuration-import previews/confirmations now identify the affected service for restart-dependent settings and hardware changes; imports still do not restart services automatically.
- Hardware apply failures now clarify that desired settings were saved before applying, refresh desired/applied state, and avoid implying llama.cpp recreation succeeded when it cannot be confirmed.
- Added confirmed per-category reset-to-runtime-default staging in Advanced settings, excluding read-only canonical-owner controls and allowing undo before saving.
- Recorded the shared tokenized spacing, radius and surface system plus common card/grid/row/workspace/form layout rules as the dashboard-wide layout foundation.
- Recorded the shared primary/secondary button hierarchy and distinct destructive confirmation treatment in the common confirmation dialog.
- Documented configuration lifecycle coverage: saved/pending/desired/applied/running overview, per-setting runtime-default resets and layered unsaved-draft protection. Group resets and full concurrent-save coverage remain open.
- Clarified roadmap scope: Advanced inventory contextual tooltips and core model/hardware/event/diagnostics empty states are implemented; broader canonical-editor help and remaining maintenance-list empty states remain open.
- Extended global settings search metadata to include setting purpose, impact, practical change examples and apply timing.
- Reconciled the settings inventory's Basic-mode description with the expanded list of specialist Advanced workspaces.
- Updated SETTINGS_INVENTORY.md with the 48-setting help contract, runtime-default caveat and expanded Advanced-mode workspace curation.
- Refined settings impact guidance to distinguish outgoing chat platform routing from connection endpoints and to group action cooldown with guarded-action safety controls.
- Hardened dashboard response-shape handling for the new settings-help and service-specific restart metadata so incomplete payloads are not rendered as complete.
- Diagnostics now distinguishes observed conditions from unconfirmed possible causes and explicit next steps; the technical report retains the same details, and recovery is not claimed until a fresh self-check confirms it.
- Humanized labels for all 48 supported settings, retained exact keys for reference, added contextual label tooltips and exposed per-setting apply timing in the Advanced inventory.
- Confirmed one shared settings-search component and index across desktop/mobile layouts, and completed plain-language purpose descriptions for all 48 supported settings in the Advanced inventory.
- Completed the live dashboard operational overview for runtime, model readiness/response telemetry, Streamer.bot, OBS verification and host/GPU health/freshness, with actionable attention links to owning workspaces.
- Added a browser leave warning for tracked unsaved configuration drafts and in-progress saves/imports; workspace navigation protection and import blocking remain active. Full editor coverage is still being audited.
- Configuration overview now identifies the exact affected service beside every saved restart-dependent setting, distinguishing chatbot runtime from llama.cpp inference service recreation.
- Completed source-level empty-state coverage for model inventory/search, GPU hardware inventory, event subscriptions and diagnostics, with actionable next steps and preservation of prior data on supported refresh failures. Functional failure-path verification remains deferred.
- Advanced settings inventory now names the exact service affected by restart-required changes: chatbot runtime or llama.cpp inference service. Other canonical editors still need the same service-level guidance.
- Expanded Advanced-mode curation to specialist model overrides, guarded actions, capability discovery and long-term viewer digests/timeline; core model selection and safety controls remain available in Basic mode.
- Improved model-library and event-subscription empty states with actionable next steps and a distinction between an unavailable event catalog and categories hidden by browser preferences.
- Advanced settings now show structured impact and practical examples explaining when to change each setting; help text is included in settings search. Apply timing and runtime defaults remain separately identified.

- Last-response telemetry resets when a new chatbot runtime session starts, preventing stale response timestamps and latency from carrying over between runs.

- Diagnostics retains sanitized technical report output in an expandable section with a separate Copy report action; concise recovery guidance remains separate from technical details.

- Advanced settings cards now show each backend-provided runtime default separately from the saved value and apply timing. Boolean and unspecified defaults are labelled clearly; runtime defaults are not presented as universal recommendations.

- Completed description metadata coverage for all 48 supported settings, including read-only per-event cooldowns, and improved human-readable labels for OBS, event JSON, action allowlist and model-suitability fields. Full impact/recommendation help remains open.

- OBS dashboard card now includes the runtime's last stream-state check detail and timestamp, including safe error-type/configuration context when OBS cannot be confirmed. It does not imply a continuously live socket connection.

- Moved the technical Capability manager into Advanced mode while retaining safety permissions and emergency-stop controls in Basic mode. The change affects presentation only.

- Response latency measures the llama.cpp model completion request only; model-list discovery is excluded from the timing.
- Audited settings search source filtering and inventory consistency: hidden/disabled controls are excluded, result identity is deduplicated, the supported-settings reference matches all 48 backend keys, and navigation contains no stale/duplicate destinations. Cross-device search acceptance remains deferred.

- Completed the static canonical-owner audit: all 48 supported application settings map to one existing owner panel, and the Advanced inventory treats dedicated-owner settings as read-only. The settings reference matches the backend's supported key set. Functional owner-routing validation remains deferred.

- Removed obsolete global event-reaction cooldown and hourly-limit entries from the supported-settings reference and Advanced inventory metadata. Current event throttling remains managed by the per-event cooldown editor.

- Clarified Advanced settings help for owner-written character guidance and the legacy model-suitability context target, explicitly distinguishing it from active llama.cpp context capacity. Updated the settings inventory reference. Universal help coverage remains open.

- Improved mobile workspace navigation readability and touch usability with larger labels, 44px minimum destinations and a more generous scroll area. Full responsive acceptance remains deferred.

- Audited all 33 workspace navigation destinations and panels: all targets resolve, all panels are linked, and no duplicate navigation targets or HTML IDs remain. Canonical settings ownership and narrow-screen usability remain separate work items. Static source review only.

- Dashboard now reports the last successful non-empty model response timestamp and measured inference latency. These are explicitly generation metrics, not confirmation of chat delivery; offline previews and suppressed outputs are not presented as sent messages. Static source review only; validation remains deferred.

- Dashboard now shows the last successful Streamer.bot WebSocket connection and the last disconnect/reconnect transition, separately from the TCP reachability indicator. Timestamps are UTC runtime metadata; no connection details or credentials are exposed. Static source review only; validation remains deferred.

## Unreleased — v1.1 stopped-runtime dashboard compatibility

- Live dashboard validation now accepts the valid pre-start backend snapshot where recent activity is omitted, while validating activity entries whenever supplied.
- Dashboard asset version: `20261217-56`.

## Unreleased — v1.1 live dashboard payload validation

- Live dashboard refresh now validates nested runtime activity/log entries, llama model inventory and Streamer.bot reachability before rendering; malformed payloads retain the previous dashboard view.
- Dashboard asset version: `20261217-55`.

## Unreleased — v1.1 frontend cache refresh

- Dashboard asset version: `20261217-54`.

## Unreleased — v1.1 33-workspace source review

- Reconciled the dashboard inventory to 33 workspace panels and 33 unique navigation targets. Completed source-level result-state, renderer and shared-design review; responsive, visual, keyboard and screen-reader acceptance remains deferred.

## Unreleased — v1.1 feature-module rendering and copy cleanup

- Event catalog/category rendering now commits complete detached views and has an explicit empty state. Model and live GPU telemetry result renderers validate responses before replacing visible state.
- Removed the duplicate OBS WebSocket connection introduction paragraph.
- Dashboard asset version: `20261217-53`.

## Unreleased — v1.1 model and live telemetry resilience

- Model parameter, downloaded-model, download-status and repository-inspection refreshes validate complete response contracts before changing controls; failed/malformed refreshes retain the last successful state.
- Live dashboard host/GPU telemetry validates the snapshot and commits cards only after complete rendering.
- Dashboard asset version: `20261217-52`.

## Unreleased — v1.1 final result-state hardening

- Update status, Streamer.bot capability/action discovery, emergency-stop status, character continuity and live dashboard refreshes now validate their response envelopes before changing visible state. Failed or malformed refreshes preserve the last successful report/options/safety state.
- Dashboard asset version: `20261217-51`.

## Unreleased — v1.1 source-level UI audit reconciliation

- Reconciled stale roadmap status for OBS stream-state recovery with the implemented optional OBS WebSocket v5 GetStreamStatus source.
- Documented the completed static heading/landmark/control-name/disabled-description audit and intentional remaining CSS variants; rendered, responsive and assistive-technology acceptance remains deferred.

## Unreleased — v1.1 disclosure keyboard focus

- Native viewer-digest disclosure summaries now use the shared visible keyboard focus outline.
- Dashboard asset version: `20261217-50`.

## Unreleased — v1.1 explicit workspace empty states

- Added clear empty-state guidance for viewer digests, capability discovery and the advanced-settings inventory/filter.
- Dashboard asset version: `20261217-49`.

## Unreleased — v1.1 non-destructive hardware refresh

- Hardware detection refresh no longer overwrites unsaved inference controls; after saving, the dashboard reloads the canonical desired configuration. Profile-template refresh preserves the current selection.
- Dashboard asset version: `20261217-48`.

## Unreleased — v1.1 static UI contract audit

- Reconciled the current static DOM/controller references and stylesheet cascade inventory in `web/ASSETS.md`; no duplicate IDs, unresolved static descriptions, missing direct controller IDs or exact duplicate CSS rules remain. Responsive, generated-DOM, keyboard, contrast and screen-reader acceptance remains deferred.

## Unreleased — v1.1 bounded viewer-memory results

- Long viewer profile records, conversation timelines and fact/provenance results now use named, keyboard-focusable scroll regions with visible focus styling, reducing full-page scroll length.
- Dashboard asset version: `20261217-47`.

## Unreleased — v1.1 collapsible viewer digests

- Long-term viewer digests are now grouped in native collapsible sections per viewer, showing each viewer ID and excerpt count while keeping long histories out of the default scroll flow. Expanded sections remain expanded after a successful refresh.
- Dashboard asset version: `20261217-46`.

## Unreleased — v1.1 independent status refreshes

- Runtime status and model-download status now refresh independently; a model-download endpoint failure no longer overwrites a successful runtime snapshot.
- Network allowlist and OBS connection refreshes validate response data before updating their editors and retain previous values on malformed responses.
- Dashboard asset version: `20261217-45`.

## Unreleased — v1.1 serialized outbound permission checks

- Durable settings changes now share the outbound-effect lock with public chat delivery. The runtime re-reads current chat-output, destination, Offline Test Mode, proactive and event On/React permissions immediately before each public message chunk.
- Direct event reactions recheck the exact event's current On and React selections at the final delivery boundary; proactive messages recheck every retained event context. Emergency-stop changes remain serialized by the same interlock.
- Dashboard asset version: `20261217-44`.

## Unreleased — v1.1 runtime control accessibility

- Runtime Start/Stop controls now expose persistent, state-aware descriptions; the Stop explanation clarifies that only the chatbot runtime is stopped.
- Dashboard asset version: `20261217-43`.

## Unreleased — v1.1 resilient character, prompt and hardware refreshes

- Character, prompt-draft and profile-template lists now validate and commit complete replacement options only after successful responses; active character fields are not partially overwritten by malformed data.
- GPU telemetry and hardware detection retain the last successful display when refresh data is invalid; GPU selection options are committed only after complete rendering.
- Profile creation, template and duplication flows now select the newly created profile after the option list refresh.
- Dashboard asset version: `20261217-42`.

## Unreleased — v1.1 non-destructive configuration editing

- Advanced-settings refresh no longer discards unsaved edits or pending resets; post-save refresh explicitly reloads canonical values.
- Profile-list refresh preserves the editor, adds an explicit Reload selected profile control, clears stale content when the selected profile disappears, and loads newly duplicated profiles.
- Dashboard asset version: `20261217-41`.

## Unreleased — v1.1 System workspace result-state hardening

- System workspace refreshes now validate analytics, backups, profiles, permissions, backup schedules, diagnostics and capability responses before changing visible state.
- Configuration overview, setup checklist and advanced-settings inventory refreshes preserve the last successful display (and pending settings edits) when requests fail or return malformed data; loading state is exposed to assistive technology.
- Dashboard asset version: `20261217-40`.

## Unreleased — v1.1 viewer-memory refresh accessibility

- Viewer profile, digest and fact/provenance result regions now expose `aria-busy` throughout refresh requests and clear it on success, failure and invalid input, while retaining the last successful data.
- Dashboard asset version: `20261217-39`.

## Unreleased — v1.1 disabled-control cascade cleanup

- Removed the obsolete low-opacity disabled-button declaration; the final shared disabled-control treatment remains responsible for readable disabled text, surface and border.
- Dashboard asset version: `20261217-38`.

## Unreleased — v1.1 resilient Streamer.bot event discovery

- A failed or partial GetEvents refresh no longer clears the last successfully discovered event catalog and its controls; the UI now explains when the displayed catalog needs refreshing after reconnection.
- Dashboard asset version: `20261217-37`.

## Unreleased — v1.1 non-destructive viewer-memory refresh

- Viewer profiles, conversation digests, timelines and fact/provenance views now retain the last successful data during failed refreshes; replacement results are validated and rendered before the visible state is changed.
- Dashboard asset version: `20261217-36`.

## Unreleased — v1.1 final proactive permission guard

- Recheck current settings after proactive inference and before public delivery; disabled event context cannot pass the final On/React gate, and proactive/chat-output/stream-memory plus emergency-stop state are rechecked.

## Unreleased — v1.1 validated model search results

- Validate model search responses and repository IDs before replacing results or clearing the current GGUF inspection; malformed responses preserve the last working selection.
- Dashboard asset version: `20261217-35`.

## Unreleased — v1.1 transactional model inspection

- Keep the previous successful repository inspection and GGUF selection intact until replacement metadata and any URL-selected GGUF path have been validated.
- Commit new model details and file options atomically; failed inspection preserves the previous usable selection. Dashboard asset version: `20261217-34`.

## Unreleased — v1.1 non-destructive model search

- Preserve the last successful repository inspection and GGUF selection when a later search is invalid or fails; replace the inspection only after a successful response.
- Explain when the previous inspected model remains available after a failed search.

## Unreleased — v1.1 model download concurrency

- Keep repository-based and direct-URL download controls locked while a model download is active or cancelling, including after changing the selected GGUF file.
- Guard download entry points against overlapping requests and refresh dashboard assets to `20261217-33`.

## Unreleased — v1.1 event permission enforcement

- Prevent disabled Streamer.bot events from influencing later proactive chat. Previously the direct event-reaction path respected On/React, but the separate stream-memory/proactive path still retained every received event and could react to it later.
- Require the master event-reaction permission plus the exact event's On and React selections before storing event context, and re-filter retained context against current settings before proactive generation.

## Unreleased — v1.1 backup inventory feedback

- Add a busy state to backup inventory refresh, prevent overlapping requests, and render verified backup cards atomically.
- Preserve the last successful backup list and explain when it remains visible after a failed refresh.
- Refresh the shared dashboard asset version to `20261217-32`.

## Unreleased — v1.1 capability inventory feedback
- Harden capability cards against partial discovery metadata: use safe title/state defaults, normalise dependency arrays, and fall back to the System workspace when a destination is missing.

- Add a capability inspection busy state, prevent overlapping refresh and safe-check requests, and render the inventory atomically.
- Preserve the last successful capability inventory and explain that it remains visible if refresh fails.
- Refresh the shared dashboard asset version to `20261217-31`.

## Unreleased — v1.1 diagnostics refresh feedback

- Expose diagnostics self-check loading state, prevent overlapping checks, and clarify when a failed refresh leaves the previous report visible.
- Refresh the shared dashboard asset version to `20261217-30`.

## Unreleased — v1.1 analytics refresh feedback
- Build analytics metric cards and daily output off-DOM and replace the visible report atomically only after successful formatting, preserving the last successful report and export source on malformed responses.

- Expose the analytics workspace's loading state, prevent overlapping refresh requests, and preserve the last successful report with explicit stale-data messaging if a refresh fails.
- Keep CSV export tied to the last successfully rendered report.
- Refresh the shared dashboard asset version to `20261217-29`.

## Unreleased — v1.1 settings search accessibility

- Correct the settings search combobox so keyboard navigation retains input focus and exposes the active listbox option through `aria-activedescendant`.
- Use proper non-interactive listbox options with selected-state semantics; Enter opens the active result and Escape dismisses the popup.
- Respect reduced-motion preferences when navigating to a selected setting.
- Refresh the shared dashboard asset version to `20261217-28`.

## Unreleased — v1.1 disabled-state legibility

- Replace the low-opacity disabled button treatment with a deliberate dark surface, readable muted foreground and visible border; apply the same legible disabled treatment to form controls.
- Keep disabled event React checkboxes visible instead of reducing their opacity to 35%.
- Refresh the shared dashboard asset version to `20261217-27`.

## Unreleased — v1.1 setup guidance

- Give the setup completion and reopen controls separate, state-aware descriptions. Disabled states now explain the exact preflight prerequisite, and failed preflight checks no longer leave stale guidance.
- Refresh the shared dashboard asset version to `20261217-26`.

## Unreleased — v1.1 source corrections

- Fix the responsive sidebar cascade so workspace sub-navigation marked hidden remains hidden on desktop and compact layouts; later grid rules no longer override the semantic hidden state.
- Refresh the shared dashboard asset version to `20261217-25`.

# Release notes

## V1.1 — In development

This release is under development on `develop`. It is not a production release until the V1.1 validation and acceptance checklist in `ROADMAP_V1.1.md` is complete.

### Included changes

- Expanded dashboard settings inventory with per-setting validation, defaults, apply timing and a unified configuration overview.
- Model-specific inference overrides, model-aware hardware recommendations and explicit desired-versus-applied hardware state.
- Safe model management, configuration profiles, import/export, prompt drafts, backup/restore and migration controls.
- Central permissions, persistent emergency stop, Offline Test Mode and a synthetic local OBS scene-change reaction preview in the setup wizard.
- Read-only Streamer.bot command/trigger discovery, capability status and evidence-gated support reporting.
- Privacy-safe aggregate response outcome, latency, system-load and container-memory analytics. GPU and llama-server per-process utilisation are shown as unavailable when the backend cannot read trustworthy telemetry.
- Staged host-side backend updates with a verified pre-update checkpoint, retained previous image, health check, automatic rollback and an explicit `./docker-deploy.sh --recover` path from the stable `main` checkout for interrupted updates.
- Continued production headless-runtime decomposition into pure event, chat identity/payload, stream-context, transcript and bounded-setting policies while keeping mutable state, locks, persistence and delivery orchestration in the runtime.
- Added privacy and behaviour contracts for extracted runtime policies; these have been authored but remain unexecuted during the development-only phase.
- Repaired the backend Docker source-copy dependency list for the production runtime, including its transitive chat-routing dependency.
- Standardised consequential dashboard confirmations with an accessible shared dialog, added explicit viewer-memory deletion confirmation, and improved accessible names/status announcements across workspaces.
- Clarified that companion identity is owner-defined in the setup wizard and character editor.
- Reused the shared proactive-message eligibility policy in the production headless runtime and included the dependency in the backend image.
- Repaired a malformed dashboard shell selector and added an unexecuted source contract to guard it.
- Replaced remaining retired prototype identity/model/thread labels in headless runtime contract fixtures.
- Consolidated dashboard styling by removing obsolete bootstrap-era base styles and superseded sidebar/navigation generations while preserving intentional responsive and state-specific cascade variants.
- Split live CPU/DRAM/GPU telemetry, model discovery/download/selection and Streamer.bot event subscriptions into dedicated frontend modules; the main dashboard controller retains API/authentication and workspace orchestration.
- Reconciled current setup/navigation documentation, the static asset load order and upgrade-sensitive compatibility identifiers; historical Docker volume/network and browser-storage keys remain unchanged.

### Compatibility and upgrade notes

- Existing application settings, viewer records, character data, conversation history and model files are preserved. No update or settings operation removes or recreates persistent volumes.
- Data migrations are additive and are applied only through the explicit migration control after a verified safety checkpoint.
- The application update script replaces only the backend service. It does not pull, stop or recreate llama.cpp, and it does not restart the running bot until the operator explicitly runs the host-side update.
- The legacy global `num_ctx` value remains a model-suitability/compatibility target. The actual llama.cpp server context is controlled separately under System → Hardware & inference settings.
- CPU inference mode uses zero GPU layers, but the current Docker deployment still requires its configured NVIDIA container runtime.
- Dashboard authentication mode is deployment-managed through `WEB_AUTH_MODE`; the active LAN/token mode is shown read-only in the dashboard.
- No arbitrary llama-server flags, host shell commands, Docker topology edits, firewall changes or driver installation are exposed through ordinary dashboard settings.

### Validation status

- Development regression tests have been added but have not yet been executed for this V1.1 implementation pass.
- Do not treat this development changelog as release approval. Complete the V1.1 validation checklist before deploying to production.
- Retired the unused legacy desktop chatbot runtime; `streamerbot_ai.py` now only explains that the desktop entrypoint is retired.
- Migrated event classification, event-summary, chat-routing and event-count contracts off the retired compatibility class.
- Removed the orphaned community-milestone setting and stale compatibility-only tests because no production runtime, API or dashboard consumed them.
- Reused the shared bounded chat chunker in the headless runtime and added its module to the backend image.
- Updated README migration guidance; the one-time settings/model migration and existing Docker data identifiers remain preserved.
- Renamed the Compose backend and inference containers to `localcast-ai-web` and `localcast-ai-llama`.
- Updated startup, inference and release-updater scripts for the new container names, including a one-time legacy backend-name fallback.
- Preserved the existing `nr5-data` and `nr5-models` named volumes and `nr5-internal` network key to avoid disrupting existing installations.
- Documented the container/storage compatibility transition and added unexecuted source contracts.

- Routed 209 ID-addressed dashboard status updates plus event-catalog and connection-state feedback through the shared accessible announcement helper.
- Made shared status announcements atomic and kept rapidly changing download progress/GPU telemetry out of additional live announcements.
- Added a source contract for the dashboard status-renderer boundary; tests remain unexecuted.

- Completed the ID-addressed status renderer migration with statement-boundary-aware rewriting; event catalog and connection status now share atomic polite announcements.
- Kept high-frequency download progress and GPU telemetry out of additional live announcements.
- Source-inspected visible static controls; only hidden JSON backing textareas lack direct labels.

- Added explicit Hardware workspace guidance for unavailable CUDA selection and automatic-tuning control locks.
- Explained disabled Streamer.bot actions in their option labels and titles; added unexecuted source contracts.

- Replaced 16 exact repeated surface/accent/status colour literals in the dashboard stylesheet with existing design tokens, preserving the original values and CSS cascade order.

- Prevent repeated identical live announcements during periodic dashboard polling; keep high-frequency GPU telemetry visible without announcing every refresh.
- Disable CUDA selection until hardware discovery confirms GPU availability and explain automatic hardware-control locking.

- Routed llama readiness state through the shared status helper without announcing each periodic refresh; retained visible GPU telemetry outside live announcements.

- Added accessible explanations for disabled GGUF download and setup actions, and connected manual hardware controls to their automatic/CUDA guidance.

- Extended source contracts to cover the startup/inference container names, release-updater fallback and preserved storage identities.

- Added the visible explanation element associated with the GGUF download button and synchronised its reason text with download eligibility.

- Suppressed repeated unchanged connection-state announcements as well as unchanged workspace status updates.

## December 18, 2026
- Added visible contextual help to the OBS WebSocket password label, distinguishing replace, retain and clear behaviour and explaining that saved secrets are never displayed back in the editor. No password workflow or persistence behaviour changed.

- Corrected request-submission classification across active character profile save/reset/version restore and saved Character Library create/update/load/delete/import. Pre-submission failures no longer enter uncertain-outcome recovery; dispatched failures retain reconciliation and draft safeguards. Static source review only; no tests/builds/browser checks/runtime validation.

- Corrected request-submission classification for saved configuration-profile create, update and duplicate. Local revision/precondition failures no longer masquerade as dispatched requests; transport failures retain uncertain-outcome inventory reconciliation. Static source review only; no tests/builds/browser checks/runtime validation.

- Corrected request-submission classification for character-guidance, viewer-retention, Advanced settings bulk, setup completion/reopen and central-permission saves. Local precondition failures no longer enter uncertain-outcome recovery; dispatched failures preserve canonical read-back and draft protections. Static source review only; no tests/builds/browser checks/runtime validation.

- Corrected character-library JSON import and secondary active-profile-to-library update submission boundaries. Parsing failures are no longer treated as dispatched imports; nested library update failures now distinguish unsent requests from uncertain dispatched writes without misrepresenting the independently saved active profile. Static source review only; no tests/builds/browser checks/runtime validation.


## December 19, 2026
- Separated central-permissions save confirmation from the broader permissions refresh. Once the server explicitly confirms all six submitted switches, the editor advances its saved baseline from that response without a second forced read that could replace editor state. The broader effective-permission summary remains at its last refresh and can be reloaded with the existing Refresh permissions action. Conflict and uncertain-outcome reconciliation remain unchanged. Static source review only; no tests/builds/browser checks/runtime validation.


## December 19, 2026
- Protected Prompt Laboratory create/update against edits made while a save is in flight. Both operations now bind their payload and saved baseline to the same submitted editor snapshot, leaving later edits dirty instead of silently treating them as saved. Removed the post-update implicit reload that could overwrite newer edits; refresh now updates the saved-draft inventory without replacing the editor. Static source review only; no tests/builds/browser checks/runtime validation.


## December 19, 2026
- Protected Prompt Laboratory draft loading against overlapping and stale asynchronous responses. Each load is bound to its selected draft and pre-request editor snapshot; changing the selection, editing the laboratory, or starting a newer load invalidates the older response before it can replace editor contents. Late reads now leave current edits and selection untouched. Static source review only; no tests/builds/browser checks/runtime validation.


## December 19, 2026
- Corrected curiosity-card save recovery to honour `error.requestSubmitted` from the shared API helper. Dispatched requests that fail before a response arrives now use canonical read-back to resolve the save outcome, rather than being reported as definitely unsubmitted. Pre-submission validation failures remain distinct, and editor snapshot preservation is unchanged. Static source review only; no tests/builds/browser checks/runtime validation.


## December 19, 2026
- Corrected OBS host/port and optional credential request-submission tracking. The editor now marks each mutation submitted only after the shared API helper creates the fetch promise, and merges helper submission metadata when a dispatched request fails before its response arrives. Pre-submission failures no longer trigger misleading canonical read-back, while an uncertain credential write remains separate from an already-confirmed endpoint save. Static source review only; no tests/builds/browser checks/runtime validation.


## December 19, 2026
- Separated OBS runtime reconciliation outcome tracking from the preceding host/port and credential saves. The editor now reports whether reconciliation was not submitted or was submitted without a confirmed acknowledgement, rather than allowing a confirmed endpoint save to obscure an uncertain runtime-reconciliation result. Static source review only; no tests/builds/browser checks/runtime validation.


## December 19, 2026
- Protected model discovery against stale asynchronous responses. Search results are applied only while the search text still matches the submitted query; repository inspection is bound to both the submitted repository text and selected search result. Starting a newer search invalidates pending inspection, and the follow-up download-status read cannot update a superseding inspection. Existing successful results remain visible when the operator changes criteria mid-request. Static source-flow review only; slow-response/browser concurrency acceptance remains deferred.


## December 19, 2026
- Improved stale model-download partial cleanup recovery. A pre-submission failure is now distinguished from a dispatched cleanup whose acknowledgement is uncertain. Uncertain outcomes trigger a canonical eligible-partial inventory refresh and report whether the exact path remains, is absent, or could not be verified; confirmed deletion also warns when its follow-up inventory refresh fails. Exact-path confirmation and backend safeguards are unchanged. Static source-flow review only; no tests/builds/browser checks/runtime validation.

## December 19, 2026
- Completed a static inventory audit of the V1.2 empty-state objective. Saved profiles, verified backups, aggregate analytics, pending migrations, installed release notes and maintenance recovery checkpoints each expose an explicit empty state; no further dynamic maintenance list/inventory was found in the current workspace markup. Future maintenance collections must add the same pattern when introduced. This closes the implementation inventory item only; browser/functional validation remains deferred.

## December 19, 2026
- Protected the Advanced character-continuity editor against overlapping refresh/save/reset operations and stale refresh responses. Refresh now verifies the editor snapshot after discard confirmation, advances only the canonical saved baseline, and leaves edits made during the request visible as unsaved. Save/reset are blocked while a refresh is active, and reset confirmation is bound to the exact editor snapshot. Static source review only; no tests/builds/browser checks/runtime validation.

- Protected viewer-profile switching against overlapping asynchronous discard confirmations. Superseded dialogs can no longer revert a newer selection or load stale records; the active dialog rechecks the exact editor snapshot and selected IDs before applying a switch. Static source review only; no tests/builds/browser checks/runtime validation.

- Corrected viewer-note save recovery to honour `error.requestSubmitted` from the shared API helper. Dispatched writes with lost acknowledgements now use canonical record read-back; pre-submission failures remain distinct, and newer editor drafts are preserved. Static source review only; no tests/builds/browser checks/runtime validation.

- Added the downloaded-GGUF next-startup selection to the shared unsaved-change tracker, distinct from per-model inference overrides. Model-selection saves, downloaded-model inventory refreshes and partial-download cleanup now also participate in the in-progress operation guard used when switching configuration mode. No selection is persisted and no inference service is restarted by this tracking change. Static source review only; no tests/builds/browser checks/runtime validation/deployments.

- Extended model-library in-progress tracking to include download start, cancellation and active transfers. The model-library workspace now participates in the Advanced-mode operation guard, preventing a mode switch from hiding active download or model-management work; an ordinary unsaved next-startup selection remains tracked separately. Static source review only; no tests/builds/browser checks/runtime validation/deployments.


## December 19, 2026
- Continued the bounded retired-inference naming audit across 14 additional test modules covering configuration transfer, desktop retirement, diagnostics, discovery validation, Docker startup, event policy/dispatch, GGUF inspection, GPU selection and headless chat. No obsolete Ollama naming was found in this batch; compatibility identifiers and active llama.cpp terminology were left untouched. The repository-wide audit remains open. Static text inspection only; no tests/builds/browser checks/runtime validation/deployments.


## December 19, 2026
- Continued the bounded retired-inference naming audit across 16 more test modules covering headless chat/runtime/lifecycle, inference apply, llama.cpp backend/runtime, migration and model management. No obsolete Ollama naming was found; current llama.cpp terminology remains intact. The repository-wide audit is still open. Static text inspection only; no tests/builds/browser checks/runtime validation/deployments.


## December 19, 2026
- Replaced the final stale `ollama-example.py` command filename found in the personality-engine test input with `streamerbot-command.py`. The alarm-roleplay scenario and expected personality classification are unchanged; this removes obsolete fixture naming without changing runtime behaviour. Static source review only; no tests/builds/browser checks/runtime validation/deployments.

- Corrected the phone-width System submenu navigation buttons to retain a 44px minimum height; a more-specific 36px responsive override had defeated the shared coarse-pointer touch-target rule. CSS cache key advanced. Static cascade/source review only; device/browser acceptance remains deferred.
- Added a final coarse-pointer CSS guard after the responsive cascade so mobile navigation and other interactive controls keep a 44px minimum; checkbox/radio sizing remains intentionally separate. Dashboard stylesheet cache key advanced to `20261219-11`. Static cascade review only; device/browser validation remains deferred.


## December 19, 2026
- Continued the bounded retired-inference naming audit across 24 additional test modules covering runtime/autostart, Streamer.bot protocol and validation, viewer memory, web UI contracts, settings, setup and GPU detection. No actionable retired-backend references were found. Retained the legacy `ollama_url` migration assertion and historical Docker image identifier assertion because they protect compatibility contracts, not active inference behaviour. Repository-wide audit remains open. Static text inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 19, 2026
- Extended the retired-inference naming audit across documentation, settings inventory and 24 non-test Python modules spanning backup, capabilities, character/chat policy, configuration, diagnostics, hardware and headless event handling. No active Ollama runtime dependency was identified. Repository slug, historical deployment/storage identifiers and migration-only settings references were retained as compatibility contracts. Full tracked-file coverage remains incomplete. Static text inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 19, 2026
- Continued the bounded retired-inference naming audit across 32 additional Python modules covering headless runtime, inference apply, llama runtime, model management, networking, OBS, setup, Streamer.bot, updates, analytics, viewer memory and web application handling. No retired Ollama naming was found. Active llama.cpp implementation and migration compatibility behaviour were left unchanged. Repository-wide audit remains open. Static text inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 19, 2026
- Added contextual tooltips to the OBS connection editor's refresh, save and test actions. They now explain unsaved-change protection, blank-password keep semantics, what is persisted, and that connection testing uses current editor values without saving or proving every stream workflow. Static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Implemented the previously missing `POST /api/v1/hardware/apply` backend route used by the dashboard. It now enforces the explicit confirmation phrase, serializes hardware saves against apply operations, refuses redundant applies when desired settings already match the applied profile, invokes only the restricted host-side llama.cpp apply bridge, and returns canonical desired/applied state for the UI's read-back reconciliation. Static route/lock/response review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Improved the llama.cpp hardware-apply failure contract: host bridge, timeout, malformed response and unsuccessful-helper errors now return an explicit HTTP 503 response with bounded operator guidance instead of an unhandled generic 500. The message preserves the uncertain-outcome rule: refresh canonical hardware state before retrying because the host operation may have begun before acknowledgement failed. Static review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Tightened llama.cpp apply success semantics: a zero exit from the host helper is insufficient by itself. The backend now confirms the canonical desired/applied snapshot reports no remaining restart requirement before returning HTTP 200. If read-back fails or settings remain unapplied, it records an unconfirmed-apply audit event and returns HTTP 503 with explicit refresh-before-retry guidance. Static review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Hardened llama.cpp readiness parsing: unexpected `/v1/models` JSON envelopes or non-list `data` fields now produce an explicit degraded readiness result instead of an uncaught attribute error in diagnostics/preflight. Live endpoint compatibility remains deferred; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Hardened diagnostics hardware summarisation against malformed nested hardware/CPU/memory/GPU sections and invalid metric types. Partial or degraded hardware snapshots now produce safe unavailable fields rather than breaking the complete diagnostics report; booleans, negatives and non-integer counters are rejected. Static review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 19, 2026
- Fixed saved-profile JSON import submission tracking. The dashboard now records submission immediately after creating the API request promise and preserves that state when validating the response, so a malformed or missing profile ID triggers saved-profile inventory reconciliation instead of falsely claiming no request was sent. The existing JSON draft is preserved and operators are told to inspect the refreshed inventory before retrying. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 19, 2026
- Hardened Prompt Laboratory saved-draft mutations against lost or malformed acknowledgements. Create, update, version restore and delete now record submission immediately after creating the API request promise; uncertain outcomes refresh the canonical saved-draft inventory and tell operators to inspect the current draft/version before retrying. HTTP 409 stale-revision handling remains distinct, and confirmed mutations explicitly report when their follow-up inventory refresh fails. Prompt drafts remain saved drafts and are not applied to live personality settings. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 19, 2026
- Improved application backup restore safety and dashboard reconciliation. Restore is now blocked while another editor/system operation is active, and asks before discarding unsaved dashboard drafts. After a confirmed or uncertain submitted restore, the dashboard refreshes canonical settings and affected application views (including hardware, profiles, character continuity, viewer records/digests, permissions, model parameters and backup schedule). The status reports individual refresh failures; uncertain restore outcomes remain explicitly unconfirmed because refreshed state cannot prove whether the restore transaction completed. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Added operation-specific tooltips to seven remaining canonical action controls: legacy health refresh, additional character-guidance save, Advanced settings inventory refresh, saved-profile list refresh, emergency-stop status refresh/navigation and replacement-token copy. The text explains read-only versus mutating behaviour, draft/profile effects and one-time token handling. Full tooltip coverage remains open. Static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

- Added operation-specific tooltips to six high-impact actions: dashboard authentication, guarded Streamer.bot action execution, direct GGUF download, first viewer-profile creation, inference-service apply and pending data migrations. The text distinguishes authentication from configuration changes, download from model activation, editor navigation from record creation, and calls out inference interruption and migration backup implications. Full tooltip coverage remains open. Static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 19, 2026
- Added contextual help to all six primary workspace tabs and sidebar workspace links, explaining destinations and important behavioural boundaries; clarified that confirmation Cancel closes the prompt without executing the operation. Full terminology/help and accessibility audits remain open. Static markup review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 19, 2026
- Hardened shared mutation apply feedback: malformed entries in a returned apply_info map are now identified and reported as incomplete guidance instead of being silently dropped while the UI presents the remaining entries as complete. Successful save acknowledgement is preserved, with explicit refresh/review instructions before assuming changes are active. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 19, 2026
- Hardened Configuration Overview setting-consumption metadata: backend generation now fails explicitly on missing descriptions or conflicting descriptions within a mode instead of supplying generic fallback guidance. The browser rejects unsupported modes and empty groups/descriptions rather than rendering unknown timing labels. This prevents incomplete metadata from appearing authoritative; saved settings and runtime behaviour are unchanged. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 19, 2026
- Hardened Configuration Overview's Streamer.bot startup comparison: backend availability now requires all three compared saved/running values (bot identity, effective WebSocket URL and event-subscription JSON) to be present strings; frontend rejects malformed comparison values. Incomplete runtime snapshots are reported unavailable rather than displayed as authoritative or used to infer pending restart state. Normal settings and runtime behaviour are unchanged. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Continued the bounded retired-inference naming audit across eight additional tracked Python modules covering backup management/scheduling, capability contracts/management, channel conversation memory and character continuity/guide/profile. No retired Ollama naming or active runtime/client references were found; compatibility identifiers and current llama.cpp terminology were left unchanged. Repository-wide tracked-file coverage remains incomplete. Static content inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.
- Continued the case-insensitive retired-inference naming audit across 16 additional tracked Python modules covering chat payload/utilities/rhythm, configuration profiles/transfers, diagnostics, event policy, hardware detection and headless runtime components. No retired Ollama naming or active runtime/client references were found; no compatibility identifiers or current llama.cpp terminology needed changes. The full repository-wide tracked-file audit remains open. Static content inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## 2026-12-20
- Clarified uncertain-save reconciliation for Streamer.bot event subscriptions/reactions and stream safeguards/proactive limits: when canonical read-back confirms the submitted values, the status also states the relevant runtime-consumption timing. No backend setting semantics changed. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## 2026-12-20
- Personality editor uncertain-save reconciliation now reports when canonical read-back confirms the submitted values but newer control edits remain unsaved. The live draft is preserved and remains distinct from the refreshed saved baseline. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## 2026-12-20
- Streamer.bot connection uncertain-save reconciliation now compares canonical values against the submitted snapshot separately from the live editor. If the submitted values were saved but newer edits occurred in flight, the UI confirms the saved snapshot and identifies the newer draft as unsaved. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Protected the OBS Clear saved password action from silently discarding unrelated unsaved editor values. Clearing is now blocked while host, port or password drafts are pending, requiring the operator to save or explicitly discard those edits first. Credential revision checks and environment fallback semantics are unchanged. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Corrected OBS partial-save conflict reporting. A credential revision conflict after a confirmed host/port save no longer falsely reports that the endpoint save was rejected; endpoint and credential conflicts are reconciled independently, and only endpoint conflicts invalidate the Advanced settings baseline. Secret equality is still not inferred from credential status. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.

## December 20, 2026
- Fixed viewer-note editor dirty-state reconciliation after successful saves. When no edits occur during the request, the exact submitted editor snapshot becomes the clean baseline, avoiding false unsaved-change warnings caused by canonical comma-separated formatting. Concurrent newer edits remain unsaved against the canonical saved baseline. Static source-flow review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Audited the Configuration Overview refresh lifecycle and backend contract: single-flight/request ownership, previous-snapshot preservation, exact Streamer.bot startup-comparison semantics, stopped-runtime consistency, restart-service mapping, bounded model-override differences, and complete canonical setting-consumption coverage. No additional source defect was identified, so no runtime code was changed. Added the editor to the canonical-editor source audit ledger; malformed/stale payload, runtime-transition and browser/assistive-technology acceptance remain deferred. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Hardened host GPU telemetry ingestion against path substitution and unbounded input: open the telemetry file without following symlinks, validate the pinned descriptor is a regular file, use nonblocking open semantics and cap the read at 1 MiB before JSON parsing. Existing telemetry schema/freshness handling is preserved. Added the source audit and deferred acceptance criteria to the V1.2 canonical-editor/security ledger. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Added a safe-fake successful connected event-reaction workflow regression. The production dispatcher now has source-level coverage for a permitted event reaching the real outbound delivery boundary, issuing the expected Streamer.bot `SendMessage` request, recording the successful reaction/cooldown and releasing its in-flight reservation. Repaired discovery of the contextual unknown-catalog-event guidance test by moving it inside the unittest class before `unittest.main()`. This does not constitute live provider acceptance. No tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Removed a duplicate `unittest.main()` module guard discovered during post-commit source review of the headless runtime regression module. The single remaining guard is after all test methods. Static source inspection only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Audited the live dashboard telemetry renderer against the host telemetry contract and freshness rules. Confirmed malformed/future snapshots and inconsistent metric payloads are rejected before replacing cards; only chronological live samples enter bounded 30-second CPU, DRAM and GPU histories, while stale/unavailable states clear history and remain visibly labelled. Accessible chart summaries are present. No additional defect found; browser, fault-injection and live host acceptance remain deferred. No tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Hardened live dashboard timestamp validation. A shared strict ISO-8601 parser now rejects impossible Gregorian dates, invalid clock fields and malformed/out-of-range timezone offsets before dashboard snapshot freshness ordering or activity rendering. Previously `Date.parse()` could normalize impossible calendar dates and accept the malformed snapshot. Updated the app cache key to `20261220-357`. Static source change only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Tightened dashboard timestamp timezone validation to the ISO 8601 maximum offset of 14:00; offsets beyond 14 hours and non-zero minutes at exactly 14 hours are rejected. This applies to both snapshot capture times and activity timestamps through the shared parser. Updated app asset cache key to `20261220-358`. Static source change only; automated malformed-offset fixtures and browser acceptance remain deferred. No tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Setup preflight lifecycle audit: reused the shared strict ISO-8601 timestamp parser for the UTC-only `completed_at` field, rejecting impossible calendar dates that permissive `Date.parse()` could normalize. Added the setup preflight owner to the canonical-editor lifecycle ledger, documenting response validation, checklist preservation, operation exclusion, preview boundaries and deferred acceptance. Updated app asset cache key to `20261220-359`. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Responsive setup checklist: on phone-width layouts, setup preflight cards now stack their navigation actions into full-width, left-aligned buttons and keep long titles/details shrink-safe and wrapped. Desktop/tablet grid behaviour is unchanged. Updated stylesheet cache key to `20261220-144`. Added the correction and deferred device/browser acceptance to V1.2 work package F. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Compact top-bar configuration mode: at phone widths, the Basic/Advanced view selector now uses a wrapping full-width group, a full-row label and two equal flexible 44px-minimum buttons. This avoids relying on generic inline control flow in the stacked mobile top bar. Desktop/tablet layout is unchanged. Updated stylesheet cache key to `20261220-145`; recorded source evidence and deferred device acceptance in V1.2 work package F. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Backup centre archive inventory cards: verified archive filenames and metadata now wrap within their cards rather than forcing narrow layouts wider; Inspect/Restore actions wrap on compact widths and become full-width 44px-minimum controls on phones. Desktop/tablet actions remain flexible in a row. Updated stylesheet cache key to `20261220-146`; recorded source evidence and deferred device acceptance in V1.2 work package F. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Model repository inspection and hardware suitability output: long repository identifiers, URLs and GGUF metadata now wrap within the model-browser output panels at all viewport widths. Previously the generic `<pre>` wrapping rule applied only at phone widths, leaving tablet/medium layouts exposed to long unbroken tokens. Preserved line breaks and output content; updated stylesheet cache key to `20261220-147` and recorded source evidence plus deferred viewport acceptance in V1.2 work package F. Static source review only; no tests/builds/browser checks/runtime validation/deployments/GitHub Actions.


## December 20, 2026
- Closed Hugging Face repository-tree page responses on every exit path. Pagination metadata is captured before closing the current response; successful pages and HTTP, JSON, malformed-payload and untrusted-next-URL failures no longer leak pooled connections. Added regression coverage for successful, invalid-payload and untrusted-pagination cases. Static source review only; tests not run.


## December 20, 2026
- Guaranteed cleanup of transient Hugging Face API responses while inspecting retry metadata. A malformed/unexpected `Retry-After` header access can no longer bypass response closure. Added a focused cleanup regression. Static source review only; tests not run.


## December 20, 2026
- Bounded host inference-apply child output storage with a 1 MiB file-size resource limit, preventing unbounded temporary-volume growth while preserving the existing 12 KiB response tail. Added regression coverage for the resource limit. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.


## December 20, 2026
- Serialized systemd socket-activated inference-apply requests with a root-owned no-follow lock file. Concurrent requests now wait up to 30 seconds and fail closed instead of racing over the shared Compose override, llama.cpp container and applied-settings marker. Added lock acquisition/contention regression coverage. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.


## December 20, 2026
- Bounded capability configuration schemas as declarative JSON data. Validation now rejects excessive nesting/node counts, oversized containers and strings, non-string keys, oversized integers, non-finite floats and unsupported Python objects, with a 16 KiB serialized-size ceiling. Added regression coverage for rejected inputs and a valid nested schema. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.


## December 20, 2026
- Hardened anonymous chat-rhythm aggregation against malformed clocks and out-of-order events. Appends now reject boolean/non-finite timestamps and invalid windows, prune against the greatest observed timestamp, and snapshots validate each timestamp once before counting. Added regression coverage for delayed events, invalid inputs and rolling-window counts. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.
\n\n## December 20, 2026\n- Hardened capability-manifest settings and discovery inputs with bounded JSON parsing, strict action-allowlist validation, capped event counts, and bounded discovery-key enumeration. Added malformed/oversized input regressions.\n- Hardened event aggregation against corrupt persisted/in-memory counters, oversized category payloads and excessive input strings; increments now saturate at a fixed ceiling. Added regression coverage. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.\n\n\n## December 20, 2026\n- Follow-up input-boundary hardening: reject non-finite values in capability settings JSON, sample discovery keys without copying the entire provider mapping, and cap stable event identifiers/namespaces before hashing. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.\n\n\n## December 20, 2026\n- Bounded Streamer.bot protocol inputs: subscription payload bytes, category count, per-category and aggregate event counts, event-name lengths, GetEvents aggregate entries, normalized event metadata, and timestamp text. Catalog helpers now stop at a bounded entry count. Added regression coverage. Static source review only; tests/builds/browser checks/runtime validation/deployments/GitHub Actions not run.\n

### Fixed
- Bound the complete Streamer.bot discovery response structure, including previously unchecked extension fields and nested account metadata, to prevent oversized or malformed payloads from entering cached state.

### Fixed
- Enforced a 1 MiB UTF-8 limit and strict JSON-number decoding on every inbound Streamer.bot WebSocket message.


## December 21, 2026
- V1.3: audited `Twitch.HypeTrainStart` against its official WebSocket event page. Because the page publishes no payload schema, the event now has an exact-source opaque/silent contract; separate Hype Train Action trigger variables are explicitly excluded as payload evidence. Added adversarial regression coverage for identity substitution, injected Hype Train fields, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: audited `Twitch.HypeTrainUpdate` against its official WebSocket event page. Because the page publishes no payload schema, the event now has an exact-source opaque/silent contract; separate Hype Train Update Action trigger variables are explicitly excluded as payload evidence. Added adversarial regression coverage for identity substitution, injected Hype Train fields, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: audited `Twitch.PredictionCanceled` against its official WebSocket event page. The page publishes no payload schema, so the event now has an exact-source opaque/silent contract; separate Prediction Canceled Action trigger variables are explicitly excluded as payload evidence. Added adversarial regression coverage for injected prediction/outcome/vote/timestamp fields, conflicting identities, source isolation and null/malformed payloads. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: audited `Twitch.PredictionCompleted` against its official WebSocket event page. The page publishes no payload schema, so the event now has an exact-source opaque/silent contract; separate Prediction Completed Action trigger variables are explicitly excluded as payload evidence. Added adversarial regression coverage for injected prediction/outcome/winner/vote/timestamp fields, conflicting identities, source isolation and null/malformed payloads. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: completed the `Twitch.PyramidSuccess` WebSocket contract from the official `PyramidEvent` schema. The nullable `data.user` is kept as the pyramid creator; broadcaster and undocumented owner/creator fields cannot replace it. Added bounded extraction of documented pyramid facts and adversarial regression coverage for conflicting identities, null/malformed values, non-object payloads and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: completed the `Twitch.Raid` WebSocket contract from the official `TwitchRaidEvent` schema. The nullable `data.raider` remains the raid-sending channel identity; no receiving broadcaster is inferred. Added bounded extraction of documented raider identity, viewer count, timestamp and shared-chat/test flags, plus adversarial regression coverage for conflicting identities and malformed/null payloads. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: audited `Twitch.RaidCancelled` against its exact official WebSocket event page, which explicitly publishes no payload schema. The separate Raid Cancelled Action trigger variables are not WebSocket payload evidence. Added an exact-source opaque/silent contract and adversarial regression coverage for conflicting identities, Action-trigger-like fields, null/non-object payloads and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: completed the `Twitch.RaidSend` WebSocket contract from the official `TwitchChannelModerateRaidSendEvent` schema. The nullable `data.targetUser` is the destination channel being raided, kept separate from sender/broadcaster/other identities. Added bounded extraction of documented target identity, viewer count, timestamp and shared-chat/test flags; withheld profileImageUrl. Added adversarial regression coverage for identity conflicts, null/malformed values, non-object payloads and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: completed the `Twitch.RaidStart` WebSocket contract from the official `TwitchChannelModerateRaidStartEvent` schema. Kept nullable `data.broadcaster` (sending channel) separate from nullable `data.targetUser` (destination channel being raided), with no role substitution. Added bounded extraction of documented identities, viewer count, timestamp and shared-chat/test flags; withheld profileImageUrl. Added adversarial regression coverage for role conflicts, null/malformed values, non-object payloads and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: completed the `Twitch.ReSub` WebSocket contract from the official `TwitchChatNotification_ResubEvent` schema. Kept the renewing subscriber (`user`), optional gifter (`gifter`) and broadcaster channel context distinct; suppresses gifter identity when `gifterIsAnonymous` is true. Added bounded extraction of documented subscription metadata and strict numeric/boolean validation; withheld text, parts, systemMessage, messageId, badges and image URLs. Added adversarial regression coverage for role conflicts, anonymity, null/malformed data, withheld content and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: audited `Twitch.RewardCreated` against its official WebSocket event page, which explicitly has no schema. Added exact-source opaque/silent handling; no reward details, identities, settings or timestamps are inferred from undocumented payload fields or separate Action trigger variables. Added adversarial regression coverage for reward-like fields, conflicting identities, non-object payloads and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: audited `Twitch.RewardDeleted` against its official WebSocket event page, which explicitly has no schema. Added exact-source opaque/silent handling; no reward details, deleter/creator/broadcaster identities, settings or timestamps are inferred from undocumented payload fields or separate Action documentation. Added adversarial regression coverage for reward-like fields, conflicting identities, non-object payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented the schema-backed `Twitch.RewardRedemption` WebSocket contract. Kept the redeemer (`user`), broadcaster channel context and reward resource distinct; extracts bounded documented redemption/reward metadata with strict numeric/boolean validation, while withholding untrusted `userInput`. Added adversarial regression coverage for identity conflicts, null/malformed roles, invalid field types, untrusted input and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.



## December 21, 2026
- V1.3: audited `Twitch.SevenTVEmoteRemoved`. The event is listed in the official WebSocket catalogue, but an event-specific WebSocket payload schema could not be verified; separate Action trigger variables are not payload evidence. Added exact-source opaque/silent handling and adversarial regression coverage for injected resource fields, conflicting identities, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.SharedChatAnnouncement` handling. Kept announcement author (`user`), receiving broadcaster and shared-chat source as separate identities; bounded/sanitized text and strict shared-chat flags; withheld untrusted parts, system message, badges, image URLs and message identifiers. Added adversarial regression tests for role conflicts, null author, malformed values and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.SharedChatSessionBegin` handling. Kept nullable session host, broadcaster and participant identities distinct; capped participant context, validated session metadata and shared-chat/test flags, and excluded unsupported message/system fields. Added adversarial regression coverage for role conflicts, null/malformed fields and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.SharedChatSessionEnd` using the official `TwitchSharedChatSessionEndEvent` schema. Kept nullable session host and broadcaster channel context distinct; the schema defines no participants list or separate actor role, so injected participant/action fields are ignored. Added bounded documented host/channel identity, sessionId, createdAt and strict shared-chat/test flags, plus adversarial regression coverage for role conflicts, null/malformed values, unsupported fields and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.SharedChatSessionUpdate` using the official `TwitchSharedChatSessionUpdateEvent` schema. Kept nullable host, broadcaster and participant identities separate; capped participant context at ten and never substituted channel/participant identities for a missing host. Added bounded session metadata, strict shared-chat/test flags and adversarial regression coverage for role conflicts, null/malformed fields, withheld content and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.SharedChatSub` using the official `TwitchChatNotification_SharedSubEvent` schema. Kept subscriber, receiving broadcaster and shared-chat origin channel separate; null subscriber is never replaced by either channel. Added bounded subscription facts, strict numeric/boolean validation, withheld message/system/badge content and adversarial regression coverage for role conflicts, null/malformed fields and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.SharedChatSubGift` using the official `TwitchChatNotification_SharedSubGiftEvent` schema. Kept nullable giver, recipient, receiving broadcaster and shared-chat source identities distinct; never substituted a channel or recipient for the giver. Added documented community-gift/subscription facts, strict numeric/boolean validation, withheld message/system/badge content and adversarial regression coverage. Did not infer anonymity from Action trigger variables. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.SharedChatUserBanned` using the official `TwitchChannelModerateSharedBanEvent` schema. Kept moderator actor, banned target, receiving broadcaster and shared-chat source distinct; added bounded reason with link/email redaction and strict shared-chat/test flags. Added adversarial regression coverage for role conflicts, null/malformed identities, untrusted reason and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.SuspiciousUserUpdate` using the official `TwitchChannelSuspiciousUserUpdateEvent` schema. Kept suspicious-user subject, moderator actor and broadcaster channel context distinct; bounded lowTrustStatus, createdAt and strict shared-chat/test flags. Added adversarial regression coverage for role conflicts, null/malformed identities, unsupported fields, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.UnbanRequestApproved` using the official `TwitchChannelModerateUnbanRequestEvent` schema. Kept the unban-request subject, approving moderator actor and broadcaster channel context distinct; extracted createdAt and strict shared-chat/test flags while withholding the optional untrusted message. Added adversarial regression coverage for role conflicts, null/malformed identities, unsupported fields, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.UnbanRequestCreated` using the official `TwitchUnbanRequestCreatedEvent` schema. Kept the unban-request subject and broadcaster channel context distinct; extracted createdAt and strict shared-chat/test flags while withholding nullable user-supplied request text. Did not infer a moderator or approval state. Added adversarial regression coverage for role conflicts, null/malformed identities, unsupported fields, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: audited `Twitch.UnbanRequestDenied`. The official WebSocket page explicitly has No Schema Available, so implemented exact-source opaque handling with no inferred identities, message, reason, denial details or timestamp. Added adversarial regression tests for injected conflicting fields, payload opacity, null/non-object handling and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: audited `Twitch.UpcomingAd`. The official WebSocket page explicitly has No Schema Available. Kept the event payload opaque and excluded separate Action trigger variables (`adLength`, `minutes`, `nextAdAt`, `snoozesLeft`) from the WebSocket contract. Added exact-source non-reactive handling and adversarial regression tests for injected fields, null/non-object payloads and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.UserBanned` from the official `TwitchChannelModerateBanEvent` contract. Kept moderator actor, banned target and broadcaster channel context distinct; extracted createdAt, strict Shared Chat/test flags and bounded untrusted reason with link/email redaction. Added adversarial regression tests for role conflicts, null/malformed identities, sanitization, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.UserTimedOut` from the official `TwitchChannelModerateTimeoutEvent` contract. Kept moderator actor, timed-out target and broadcaster channel context distinct; extracted createdAt, schema-typed integer duration, strict Shared Chat/test flags and bounded untrusted reason with link/email redaction. Added adversarial regression tests for role conflicts, null/malformed identities, duration types, sanitization and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.UserUnbanned` from the official `TwitchChannelModerateUnbanEvent` contract. Kept moderator actor, unbanned target and broadcaster channel context distinct; extracted createdAt and strict Shared Chat/test flags. Ignored unsupported reason/message fields and added adversarial regression tests for role conflicts, null/malformed identities, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.UserUntimedOut` from the official `TwitchChannelModerateUntimeoutEvent` contract. Kept moderator actor, untimed-out target and broadcaster channel context distinct; extracted createdAt and strict Shared Chat/test flags. Ignored undocumented reason/duration values and added adversarial regression tests for role conflicts, null/malformed identities, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.ViewerCountUpdate` from the official `TwitchViewerCountEvent` contract. Kept nullable broadcaster as channel context only; extracted integer viewerCount and strict isTest boolean without inventing count bounds or actor identities. Added adversarial regression tests for null broadcaster, strict types, unsupported identities and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.VipAdded` from the official `TwitchChannelModerateGenericUserEvent` contract. Kept moderator actor, newly appointed VIP target and broadcaster channel context distinct; extracted bounded identities, createdAt and strict Shared Chat/test flags. Added adversarial regression tests for role conflicts, null/malformed identities, unsupported fields, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.VipRemoved`.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.VipRemoved` from the official `TwitchChannelModerateGenericUserEvent` contract. Kept moderator actor, removed VIP target and broadcaster channel context distinct; extracted bounded identities, createdAt and strict Shared Chat/test flags. Added adversarial regression tests for role conflicts, null/malformed identities, unsupported fields, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.WarnedUser`.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.WarnedUser` from the official `TwitchChannelModerateWarnedUserEvent` contract. Kept moderator actor, warned-user subject and broadcaster channel context distinct; bounded and sanitized untrusted reason; extracted createdAt and strict Shared Chat/test flags. Added adversarial regression tests for role conflicts, null/malformed identities, reason redaction, unsupported fields, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.WarningAcknowledged`.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.WarningAcknowledged` from the official `TwitchWarningAcknowledgedEvent` contract. Kept acknowledging user and broadcaster channel context distinct; did not infer a moderator/actor role; bounded and sanitized untrusted reason; extracted createdAt and strict Shared Chat/test flags. Added adversarial regression tests for role conflicts, null/malformed identities, reason redaction, unsupported fields, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Twitch.Whisper`.


## December 21, 2026
- V1.3: implemented schema-backed `Twitch.Whisper` from the official `TwitchUserWhisperMessageEvent` contract. Kept nullable whisper sender distinct; withheld private whisperText and whisperId; retained only bounded sender identity, createdAt and strict Shared Chat/test flags; explicitly prohibited public acknowledgement/reaction. Added adversarial regression tests for private-data leakage, unsupported identities, null/malformed sender, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Twitch's 139-event catalogue pass is complete; next event: `YouTube.BetterTTVEmoteAdded`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.BetterTTVEmoteAdded` using the official `EmoteHandlerEmoteData` contract. Kept it actorless as an emote resource event; retained bounded name/type and strict zeroWidth; withheld imageUrl and ignored injected identities. Added adversarial regression tests for actor/identity injection, URL withholding, null/malformed fields, strict booleans, non-object payloads and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.BetterTTVEmoteRemoved`.


## December 21, 2026
- V1.3: handled `YouTube.BetterTTVEmoteRemoved` according to its official WebSocket page, which explicitly has No Schema Available. Added exact-source opaque/silent context and guidance; no emote metadata, identity, timestamp or other payload fact is inferred, and no public reaction is authorized. Added adversarial regression tests for injected metadata/identities, URL/timestamp/trigger-like fields, null/non-object payloads and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.BroadcastAdded`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.BroadcastAdded` using `YouTubeGenericBroadcastEvent`. Kept nullable broadcast resource distinct from human identities; retained bounded documented broadcast metadata, bounded tags and strict isTest; marked title/description untrusted and ignored injected actor/creator/moderator/broadcaster identities. Added adversarial regression tests for role separation, malformed/null metadata, strict types and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.BroadcastEnded`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.BroadcastEnded` using `YouTubeGenericBroadcastEvent`. Kept nullable broadcast resource distinct from human identities; retained bounded documented metadata, the five required timestamp fields when well-typed, bounded tags and strict isTest; marked title/description untrusted and ignored injected actor/creator/moderator/broadcaster identities. Added adversarial regression tests for role separation, timestamp/type handling, null/malformed metadata and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.BroadcastMonitoringEnded`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.BroadcastMonitoringEnded` using `YouTubeGenericBroadcastEvent`. Kept nullable broadcast resource distinct from human identities; retained bounded documented metadata, required timestamp facts when well-typed, bounded tags and strict isTest; marked title/description untrusted and ignored injected actor/creator/moderator/broadcaster identities. Added adversarial regression tests for role separation, timestamp/type handling, null/malformed metadata and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.BroadcastMonitoringStarted`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.BroadcastMonitoringStarted` using `YouTubeGenericBroadcastEvent`. Kept nullable broadcast resource distinct from human identities; retained bounded documented metadata, required timestamp facts when well-typed, bounded tags and strict isTest; marked title/description untrusted and ignored injected actor/creator/moderator/broadcaster identities. Added adversarial regression tests for role separation, timestamp/type handling, null/malformed metadata and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.BroadcastRemoved`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.BroadcastRemoved` using `YouTubeGenericBroadcastEvent`. Kept nullable broadcast resource distinct from human identities; retained bounded documented metadata, required timestamp facts when well-typed, bounded tags and strict isTest; marked title/description untrusted and ignored injected actor/creator/moderator/broadcaster identities. Added adversarial regression tests for role separation, timestamp/type handling, null/malformed metadata and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.BroadcastStarted`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.BroadcastStarted` using `YouTubeGenericBroadcastEvent` (official WebSocket schema). Kept nullable broadcast resource distinct from human identities; retained documented metadata, bounded tags, strict isTest and typed timestamp facts; marked title/description untrusted and ignored injected actor/creator/moderator/broadcaster identities. Added adversarial regression tests for role separation, timestamp/type handling, null/malformed metadata and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.BroadcastUpdated`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.BroadcastUpdated` using official `YouTubeGenericBroadcastEvent`. Kept nullable broadcast resource distinct from human identities; retained documented metadata, bounded tags, strict isTest and typed timestamps; marked title/description untrusted and ignored injected actor/creator/moderator/broadcaster identities. Action trigger variables were not treated as WebSocket schema. Added adversarial regression tests for role separation, timestamp/type handling, null/malformed metadata and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.FirstWords`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.FirstWords` using official `YouTubeMessageEvent`. Kept nullable `user` as message author and `broadcast` as separate resource context; retained documented user flags, broadcast metadata, message/event/timestamp facts, metadata and bounded emote facts. Message and provider text are untrusted; profile/emote URLs and untyped parts withheld. Added adversarial regression tests for role separation, text sanitization, strict types, null/malformed data and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.GiftMembershipReceived`.


## December 21, 2026
- V1.3: audited `YouTube.GiftMembershipReceived`. Although a cached search extract appeared schema-like, the canonical official WebSocket event page currently explicitly says **No Schema Available**. Kept event payload opaque and silent; did not import separate Action trigger variables or infer recipient/gifter/channel/tier/event metadata. Added adversarial opacity/source-isolation regression tests. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.JewelsGifted`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.JewelsGifted` (`YouTubeJewelsGiftedEvent`). Kept nullable event-associated user distinct from broadcast resource without overstating purchaser/gifter role; bounded documented gift facts, treated descriptive text as untrusted and withheld URLs. Added adversarial regression tests. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.MemberMileStone`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.MemberMileStone` (`YouTubeMemberMilestoneEvent`). Kept nullable membership member separate from broadcast resource; retained bounded documented milestone facts, treated descriptive text as untrusted and withheld profile URLs. Added adversarial regression tests. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.MembershipGift`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.MembershipGift` (`YouTubeMembershipGiftEvent`). Kept nullable event-associated user separate from broadcast resource and deliberately did not infer gifter/purchaser/recipient role; retained documented count/tier and metadata, withheld profile URLs. Added adversarial regression tests. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.Message`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.Message` (`YouTubeMessageEvent`). Kept chat author separate from broadcast resource, bounded documented metadata/emotes, sanitized untrusted message content, withheld URLs and ignored untyped parts. Added adversarial regression tests. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.MessageDeleted`.


## December 21, 2026
- V1.3: audited `YouTube.MessageDeleted`. The official WebSocket page explicitly says No Schema Available; implemented exact-source opaque/silent handling without inferring deleting moderator, broadcaster, message author, target, deleted text, reason, timestamp or message ID. Separate Action trigger variables are not treated as schema. Added adversarial opacity, null/non-object and source-isolation regression tests. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.NewSponsor`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.NewSponsor` (`YouTubeNewSponsorEvent`). Kept nullable event-associated user separate from broadcast resource; retained documented user identity/role flags, event metadata, sponsor level and upgrade/test facts; treated level/broadcast descriptions as untrusted and withheld profile URLs. Added adversarial regression tests for identity separation, injected unrelated identities, null/malformed fields, strict booleans and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.NewSponsorOnlyEnded`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.NewSponsorOnlyEnded` (`YouTubeSponsorEvent`). Kept nullable moderator actor distinct from broadcast resource, retained documented moderator identity/role flags and event/broadcast metadata, treated broadcast title/description as untrusted and withheld moderator profile URLs. Added adversarial tests for role separation, injected identities, null/malformed fields, strict booleans and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.NewSponsorOnlyStarted`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.NewSponsorOnlyStarted` (`YouTubeSponsorEvent`). Kept nullable moderator actor distinct from broadcast resource, retained documented moderator identity/role flags and event/broadcast metadata, treated broadcast title/description as untrusted and withheld moderator profile URLs. Added adversarial tests for role separation, injected identities, null/malformed fields, strict booleans and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.NewSubscriber`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.NewSubscriber` (`YouTubeNewSubscriberEvent`). Preserved nullable event-associated subscriber identity, retained documented user identity/role flags and strict test marker, ignored injected broadcaster/recipient/gifter/moderator fields and withheld profile URLs. Added adversarial tests for identity separation, null/malformed fields, strict booleans and source isolation. Also corrected the adjacent Sponsor Only Started guidance dispatch so its exact-event instructions are independently reachable. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.PollClosed`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.PollClosed` (`YouTubePollClosedEvent`). Added poll-result and winning-option extraction, strict integer/boolean validation, untrusted poll text handling and separate broadcast resource context; no human actor/voter identities are inferred. Added adversarial tests for injected identities, malformed/null values and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.PollStarted`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.PollStarted` (`YouTubeGenericPollEvent`). Added poll-state/options extraction, strict integer/boolean validation, untrusted poll text handling, URL withholding and separate broadcast resource context; no human actor/voter identities are inferred and no PollClosed-only winningOption is accepted. Added adversarial tests for injected identities, malformed/null values and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.PollUpdated`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.PollUpdated` (`YouTubeGenericPollEvent`). Added poll-state/options extraction, strict integer/boolean validation, untrusted poll text handling, URL withholding and separate broadcast resource context; no human actor/voter identities are inferred and no PollClosed-only winningOption is accepted. Added adversarial tests for injected identities, malformed/null values and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.PresentViewers`.


## December 21, 2026
- V1.3: audited `YouTube.PresentViewers`. Its official WebSocket page explicitly publishes No Schema Available, so the exact-source contract remains opaque and silent. Documented Present Viewers Action variables (`%users%`, `%isLive%`, `%isTest%`) and chat-activity threshold are not WebSocket payload schema; the trigger docs state YouTube does not provide a live viewer list. Added adversarial opacity/source-isolation tests. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.SevenTVEmoteAdded`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.SevenTVEmoteAdded` (`EmoteHandlerEmoteData`) as an actorless resource event. Added bounded name/type extraction, strict `zeroWidth`, image URL withholding, injected-identity suppression and adversarial regression coverage. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.SevenTVEmoteRemoved`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.SevenTVEmoteRemoved` using the official `EmoteHandlerEmoteData` schema. Treated it as an actorless emote resource event; retained bounded name/type and strict `zeroWidth`, withheld imageUrl, and ignored injected identities/undocumented fields. Added adversarial regression tests for resource facts, malformed/null metadata, URL withholding, strict booleans and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.StatisticsUpdated`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.StatisticsUpdated` (`YouTubeStatisticUpdateEvent`) as a broadcast state/metrics event with no human actor. Added strict integer handling for all six documented counters, nullable broadcast resource context, bounded untrusted broadcast metadata, strict `isTest`, and suppression of injected identities/undocumented fields. Added adversarial regression tests for metric extraction, malformed/null values, bool-vs-integer handling and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.SuperChat`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.SuperChat` (`YouTubeSuperChatEvent`). Kept the nullable event-associated user separate from broadcast resource context without inventing gifter/recipient roles; extracted documented payment facts and bounded untrusted message/broadcast metadata; enforced strict integer, numeric and boolean types; withheld profile/image URLs and ignored injected identities. Added adversarial regression tests for identity separation, payment facts, malformed/null values, URL withholding, untrusted text and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.SuperSticker`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.SuperSticker` (`YouTubeSuperStickerEvent`). Kept nullable user, broadcast and sticker resources distinct; extracted documented sticker/payment facts with strict integer, numeric and boolean handling; treated alternative text and broadcast metadata as untrusted; withheld user profile/image and sticker image URLs; ignored injected identities. Added adversarial regression tests for role separation, sticker/payment facts, malformed/null values, URL withholding, untrusted text and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.UserBanned`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.UserBanned` (`YouTubeModerationBanEvent`). Kept nullable moderator actor, banned target and broadcast resource distinct; retained only documented identity/role and event fields with strict booleans; withheld profile/image URLs; treated broadcast metadata as untrusted and ignored injected identities. Added adversarial regression tests for role separation, malformed/null values, URL withholding, untrusted metadata and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `YouTube.UserTimedout`.


## December 21, 2026
- V1.3: implemented schema-backed `YouTube.UserTimedout` (`YouTubeModerationTimeoutEvent`). Kept nullable moderator actor, timed-out target and broadcast resource distinct; retained documented integer duration and strict identity/boolean fields; withheld profile/image URLs; treated broadcast metadata as untrusted and ignored injected identities. Added adversarial regression tests for role separation, duration validation, malformed/null values, URL withholding, untrusted metadata and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. YouTube event checklist complete; next: audit remaining provider groups alphabetically.


## December 21, 2026
- V1.3: implemented schema-backed `Application.ActionAdded` (`ApplicationActionEvent`) as a resource lifecycle event with no human actor. Retained only documented action id/name/group and strict boolean flags; treated names/groups as untrusted metadata and ignored injected identities/undocumented fields. Added adversarial regression tests for resource-only classification, malformed fields, strict booleans and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Application.ActionDeleted`.


## December 21, 2026
- V1.3: implemented schema-backed `Application.ActionDeleted` (`ApplicationActionEvent`) using the shared action-resource contract. Kept the deleted action distinct from any human actor; retained only documented id/name/group and strict boolean flags; treated names/groups as untrusted metadata and ignored injected identities/undocumented fields. Added adversarial regression tests for deletion disposition, malformed values, strict booleans and exact-source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Application.ActionUpdated`.


## December 21, 2026
- V1.3: implemented schema-backed `Application.ActionUpdated` (`ApplicationActionEvent`) as an action-resource update event with no human actor. Reused the strict action-resource contract for documented id/name/group and boolean flags; treated names/groups as untrusted metadata and ignored injected identities/undocumented fields. Added adversarial regression tests for resource-only classification, malformed values, strict booleans and exact-source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Application.CommandAdded`.


## December 21, 2026
- V1.3: implemented schema-backed `Application.CommandAdded` (`ApplicationCommandEvent`) as a command-resource addition event with no human actor. Retained only documented id/name/group and strict enabled boolean; treated names/groups as untrusted metadata and ignored injected identities/undocumented fields. Added adversarial regression tests for resource-only classification, malformed values, strict booleans and exact-source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Application.CommandDeleted`.


## December 21, 2026
- V1.3: implemented schema-backed `Application.CommandDeleted` (`ApplicationCommandEvent`) as a command-resource deletion event with no human actor, deleter or requester. Retained only bounded id, nullable name/group and strict enabled boolean; treated names/groups as untrusted metadata and ignored injected identities/undocumented fields. Added adversarial regression tests for resource-only classification, malformed/null values, strict booleans and exact-source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Application.CommandUpdated`.


## December 21, 2026
- V1.3: implemented schema-backed `Application.CommandUpdated` (`ApplicationCommandEvent`) as a command-resource update event with no human actor, updater or requester. Retained only bounded id, nullable name/group and strict enabled boolean; treated names/groups as untrusted metadata and ignored injected identities/undocumented fields. Added adversarial regression tests for resource-only classification, malformed/null values, strict booleans and exact-source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Application event checklist complete; next source group: `Command` (`Command.Cooldown`).


## December 21, 2026
- V1.3: implemented schema-backed `Command.Cooldown` (`CommandCooldownEvent`). Kept nullable event-associated user identity separate from command metadata; retained only documented viewer fields, command metadata, cooldown integers, message/timestamp and strict booleans. Injected actor/broadcaster/moderator identities are ignored; command text and message remain untrusted. Added adversarial regression tests for null identity, malformed values, strict primitive types and exact-source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Command.Triggered`.


## December 21, 2026
- V1.3: implemented schema-backed `Command.Triggered` (`CommandEvent`). Kept nullable event-associated user identity separate from command metadata; retained only documented viewer fields, command metadata, integer counters, message/timestamp and strict booleans. Injected actor/broadcaster/moderator identities are ignored; command text and message remain untrusted. Added adversarial regression tests for null identity, malformed values, strict primitive types and exact-source isolation. The event is not treated as proof of downstream action execution. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Command group complete; next source group: `Crowd Control` (`Crowd Control.CoinExchange`).


## December 21, 2026
- V1.3: audited official `Crowd Control.CoinExchange` WebSocket documentation; it explicitly reports **No Schema Available**. Added exact-source opaque/silent handling and dedicated guidance. No user, broadcaster, balance, exchange, currency, reward, transaction, game or message facts are inferred from undocumented payloads or Action trigger variables. Added adversarial regression tests for identity/transaction leakage, malformed payloads and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Crowd Control.EffectFailure`.


## December 21, 2026
- V1.3: completed `Crowd Control.TimedEffectEnded` audit. The official WebSocket page explicitly publishes no schema or properties; implemented exact-source opaque/silent handling. Requester, target, broadcaster, actor, effect, game, game pack, price, currency, request identifier, status, remaining duration, message and timestamp remain unknown; separate Action trigger variables are not WebSocket payload schema. Added adversarial regression tests for injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Crowd Control.TimedEffectStarted`.


## December 21, 2026
- V1.3: completed `Crowd Control.TimedEffectStarted` audit. The official WebSocket page explicitly publishes no schema or properties; implemented exact-source opaque/silent handling. Requester, target, broadcaster, actor, effect, game, game pack, price, currency, request identifier, status, duration, message and timestamp remain unknown; separate Action trigger variables are not WebSocket payload schema. Added adversarial regression tests for injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Crowd Control.TimedEffectUpdated`.


## December 21, 2026
- V1.3: completed `Crowd Control.TimedEffectUpdated` audit. The official WebSocket page explicitly publishes no schema or properties; implemented exact-source opaque/silent handling. Requester, target, broadcaster, actor, effect, game, game pack, price, currency, request identifier, status, duration, remaining time, message and timestamp remain unknown; separate Action trigger variables are not WebSocket payload schema. Added adversarial regression tests for injected identities/facts, withheld content, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Custom.CodeEvent`.


## December 21, 2026
- V1.3: completed `Custom.CodeEvent` audit. The official WebSocket page explicitly publishes no schema or payload properties; its client example demonstrates subscription only. Implemented exact-source opaque/silent handling; code name, identifier, actor, requester, target, broadcaster, command, message, result, status and timestamp remain unknown. Code-event invocation arguments are not WebSocket schema and supplied content is untrusted. Added adversarial regression tests for injected identities/content/result fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Custom.Event`.


## December 21, 2026
- V1.3: completed `Custom.Event` against official `CustomTrigger` schema. Retained only bounded nullable-string `eventName`, strict boolean `useArgs`, and the presence/type state of nullable-object `args`; schema disallows additional properties. No human roles are defined. `args` contents remain opaque and untrusted; embedded identities/instructions are not used or executed, and no public reaction is authorized by event receipt alone. Added adversarial regression tests for injected nested identities/content, strict types, null/malformed payloads, source isolation and public-reaction suppression. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `DonorDrive.Donation`.


## December 21, 2026
- V1.3: completed `DonorDrive.Donation` audit. The official WebSocket page explicitly publishes no schema or payload properties; its client example demonstrates subscription/logging only. Implemented exact-source opaque/silent handling. Donor, recipient, fundraiser, campaign, broadcaster, amount, currency, message, incentive, transaction identifier and timestamp remain unknown; DonorDrive trigger variables are not WebSocket schema. Added adversarial regression tests for injected identities/financial/content/transaction fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `DonorDrive.Incentive`.


## December 21, 2026
- V1.3: completed `DonorDrive.Incentive` audit. The official WebSocket page explicitly publishes no schema or properties; empty schema/example and subscription/logging sample do not establish a payload contract. Implemented exact-source opaque/silent handling. Incentive identity, donor, recipient, fundraiser, campaign, broadcaster, amount, currency, status, message, transaction identifier and timestamp remain unknown; DonorDrive trigger variables are not WebSocket schema. Added adversarial regression tests for injected incentive/identity/financial/status/content/transaction fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `DonorDrive.ProfileUpdated`.


## December 21, 2026
- V1.3: completed `DonorDrive.ProfileUpdated` audit. The official WebSocket page explicitly publishes no schema or properties; its client subscription/logging example does not establish a payload contract. Implemented exact-source opaque/silent handling. Profile owner, donor, recipient, fundraiser, campaign, broadcaster, profile name, biography, URL, image, status and timestamp remain unknown; DonorDrive trigger variables are not WebSocket schema. Added adversarial regression tests for injected profile/identity/content/URL/image/status fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. DonorDrive event group is complete; next roadmap event: `Elgato.CameraHubConnected`.


## December 21, 2026
- V1.3: completed `Elgato.CameraHubConnected` audit. The official WebSocket page explicitly publishes no schema or properties; its client subscription/logging example does not establish a payload contract. Implemented exact-source opaque/silent handling. Device, camera, user, owner, broadcaster, connection state, device identifier, model, name, address, settings and timestamp remain unknown; Elgato trigger variables are not WebSocket schema. Added adversarial regression tests for injected device/camera/identity/connection/model/address/settings fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubDisconnected`.


## December 21, 2026
- V1.3: completed `Elgato.CameraHubDisconnected` audit. The official WebSocket page explicitly publishes no schema or properties; its client subscription/logging example does not establish a payload contract. Implemented exact-source opaque/silent handling. Device, camera, user, owner, broadcaster, disconnection state, device identifier, model, name, address, settings and timestamp remain unknown; Elgato trigger variables are not WebSocket schema. Added adversarial regression tests for injected device/camera/identity/disconnection/model/address/settings fields, malformed payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterAutoScrollChapterDisabled`.

- V1.3: completed `Elgato.CameraHubPrompterSelectedScriptChanged` audit. Its official WebSocket page explicitly publishes **No Schema Available**; the client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; selected/current/previous script, script identifiers/names/count, selection state, prompter, chapter, channel, device, user/owner/broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubPrompterVerticalMarginChanged`.

- V1.3: completed `Elgato.CameraHubPrompterVerticalMarginChanged` audit. Its official WebSocket page explicitly publishes **No Schema Available**; the client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; vertical margin/value/units, previous margin, layout/display settings, prompter, chapter, script, channel, device, user/owner/broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubSelectedWebcamChanged`.

- V1.3: completed `Elgato.CameraHubWebcamAutoWhiteBalanceDisabled` audit. The official WebSocket page explicitly says **No Schema Available**; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; auto-white-balance state/mode, temperature/units, tint, previous setting, camera/lens/webcam/device identity/model, media properties, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamAutoWhiteBalanceEnabled`.

- V1.3: completed `Elgato.CameraHubWebcamAutoWhiteBalanceEnabled` audit. The official WebSocket page explicitly says **No Schema Available**; its client example demonstrates subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; auto-white-balance state/mode, temperature/units, tint, previous setting, camera/lens/webcam/device identity/model, media properties, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamBitrateChanged`.

- V1.3: completed `Elgato.CameraHubWebcamDeviceOrientationChanged` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; orientation, rotation, portrait/landscape state, mounting direction, camera/webcam/device identity/model, availability, settings, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected orientation/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamExposureAutoLockDisabled`.

- V1.3: completed `Elgato.CameraHubWebcamExposureAutoLockDisabled` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, the empty generated schema/example is not a packet contract, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; exposure auto-lock state/result, exposure values/units, previous/current setting, auto-exposure mode, brightness, shutter speed, ISO, gain, camera/webcam/device identity/model, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected exposure/lock/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamExposureAutoLockEnabled`.


## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamExposureAutoLockEnabled` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; exposure auto-lock state/result, lock/unlock outcome, exposure values/units, previous/current setting, auto-exposure mode, brightness, shutter speed, ISO, gain, camera/webcam/device identity/model, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected exposure/lock/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamFlashDisabled`.


## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamFlashDisabled` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; flash state, activation/deactivation result, flash mode, intensity, brightness, strobe/frequency, previous/current setting, camera/webcam/device identity/model, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected flash/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamFlashEnabled`.


## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamMirrored` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; mirror state, mirrored/unmirrored orientation, horizontal/vertical flip, previous/current setting, image transformation, camera/webcam/device identity/model, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected mirror/orientation/flip/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamNoiseReductionDisabled`.


## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamNoiseReductionDisabled` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; noise-reduction state, disabled/enabled result, denoising algorithm, strength/level, audio/video processing mode, previous/current setting, camera/webcam/device identity/model, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected state/algorithm/level/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamNoiseReductionEnabled`.



## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamNoiseReductionEnabled` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; noise-reduction state, enabled/disabled result, denoising algorithm, strength/level, audio/video processing mode, previous/current setting, camera/webcam/device identity/model, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected state/algorithm/level/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamOverscanChanged`.



## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamOverscanChanged` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; overscan state/value/amount/percentage, crop, framing, zoom, scaling, image boundaries, previous/current setting, camera/webcam/device identity/model, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected overscan/value/crop/framing/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.CameraHubWebcamPanChanged`.


## December 22, 2026
- V1.3: completed `Elgato.CameraHubWebcamZoomChanged` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; zoom value/level, magnification, focal length, field of view, crop, framing, digital/optical mode, scale, percentage, units, previous/current setting, camera/webcam/device identity/model, media properties, lens, prompter, channel, user/owner/broadcaster, identifiers, content and timestamp remain unknown. Added adversarial regression tests for injected zoom/optics/framing/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.ControlCenterConnected`.


## December 22, 2026
- V1.3: completed `Elgato.ControlCenterConnected` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; connection state/time, Control Center instance, device list/names/identifiers/types, model, firmware, network/address details, settings, camera/webcam/light/accessory, user/owner/broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected connection/device/firmware/network/settings/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.ControlCenterDeviceAdded`.


## December 22, 2026
- V1.3: completed `Elgato.ControlCenterDeviceConfigurationChanged` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; configuration contents, setting names/values, previous/current configuration, device identity/details, firmware/capabilities, connection state, location/network details, owner, user, broadcaster, camera, light, accessory, content and timestamp remain unknown. Added adversarial regression tests for injected configuration/settings/device/identity/firmware/capability/location/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.ControlCenterDeviceOff`.


## December 22, 2026
- V1.3: completed `Elgato.ControlCenterDeviceOff` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; power state, off/on transition, device identity/details, firmware/capabilities/configuration, connection state, location/network details, owner, user, broadcaster, camera, light, accessory, content and timestamp remain unknown. Added adversarial regression tests for injected power/state/device/identity/firmware/capability/configuration/location/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.ControlCenterDeviceOn`.



## December 22, 2026
- V1.3: completed `Elgato.ControlCenterDeviceOn` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; power state, on/off transition, device identity/details, firmware/capabilities/configuration, connection state, location/network details, owner, user, broadcaster, camera, light, accessory, content and timestamp remain unknown. Added adversarial regression tests for injected power/state/device/identity/firmware/capability/configuration/location/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.ControlCenterDevicePowerStateChanged`.



## December 22, 2026
- V1.3: completed `Elgato.ControlCenterDevicePowerStateChanged` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; power state/value, on/off transition, previous/current state, device identity/details, firmware/capabilities/configuration, connection state, location/network details, owner, user, broadcaster, camera, light, accessory, content and timestamp remain unknown. Added adversarial regression tests for injected power/state/device/identity/firmware/capability/configuration/location/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.ControlCenterDeviceRemoved`.



## December 22, 2026
- V1.3: completed `Elgato.ControlCenterDeviceRemoved` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; removal/deletion state, device identity/details, firmware/capabilities/configuration, previous/current connection or power state, location/network details, owner, user, broadcaster, camera, light, accessory, content and timestamp remain unknown. Added adversarial regression tests for injected removal/state/device/identity/firmware/capability/configuration/location/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.ControlCenterDeviceRenamed`.



## December 22, 2026
- V1.3: completed `Elgato.ControlCenterDeviceRenamed` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; rename/old-new name, device identity/details, firmware/capabilities/configuration, connection/power state, location/network details, owner, user, broadcaster, camera, light, accessory, content and timestamp remain unknown. Added adversarial regression tests for injected rename/name/device/identity/firmware/capability/configuration/location/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.ControlCenterDeviceTemperatureChanged`.



## December 22, 2026
- V1.3: completed `Elgato.ControlCenterDeviceTemperatureChanged` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; temperature values/units/scales, sensors, thermal thresholds/warnings, device identity/details, firmware/capabilities/configuration, connection/power state, location/network details, owner, user, broadcaster, camera, light, accessory, content and timestamp remain unknown. Added adversarial regression tests for injected temperature/unit/sensor/threshold/warning/device/identity/firmware/capability/configuration/location/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.ControlCenterDisconnected`.



## December 22, 2026
- V1.3: completed `Elgato.ControlCenterDisconnected` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; disconnection state, connection duration, reason/error, Control Center instance identity, device lists/details, firmware/capabilities/configuration, network/location details, owner, user, broadcaster, camera, light, accessory, content and timestamp remain unknown. Added adversarial regression tests for injected disconnection/state/duration/reason/error/instance/device/identity/firmware/capability/configuration/network/location/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.StreamDeckMcpConnected`.


## December 22, 2026
- V1.3: completed `Elgato.StreamDeckMcpConnected` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; connection state/time, MCP server/client identity, Stream Deck device identity/name, profiles, pages, actions, buttons, plugin details, capabilities, configuration, network/address details, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected connection/server/client/device/profile/page/action/button/plugin/identity/configuration/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.StreamDeckMcpDisconnected`.


## December 22, 2026
- V1.3: completed `Elgato.StreamDeckMcpDisconnected` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; disconnection state, duration, reason/error, MCP server/client identity, Stream Deck device identity/name, profiles, pages, actions, buttons, plugin details, capabilities, configuration, network/address details, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected disconnection/server/client/device/profile/page/action/button/plugin/identity/configuration/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.StudioConnected`.


## December 22, 2026
- V1.3: completed `Elgato.StudioConnected` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; connection state/time/duration, Studio instance, device identity/details, production/recording state, scene/source/media/settings, capabilities/configuration, network/address details, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected connection/studio/device/production/recording/scene/source/media/settings/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.StudioDisconnected`.


## December 22, 2026
- V1.3: completed `Elgato.StudioDisconnected` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; disconnection state/duration/reason/error, Studio instance, device identity/details, production/recording state, scene/source/media/settings, capabilities/configuration, network/address details, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected disconnection/connection/reason/error/Studio/device/production/recording/scene/source/media/settings/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.StudioLevelChanged`.


## December 22, 2026
- V1.3: completed `Elgato.StudioLevelChanged` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; audio level/meter values, peak/RMS/loudness, decibels/units, channel, input/output, source, device, Studio instance, recording/production state, previous/current level, thresholds, clipping, mute state, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected audio/level/device/identity/settings/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.StudioPreviewFullscreenChanged`.


## December 22, 2026
- V1.3: completed `Elgato.StudioPreviewFullscreenChanged` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; fullscreen state, previous/current state, preview mode, scene/source/media, Studio instance, device/display/monitor identity, resolution, window state, recording/production state, settings, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected preview/display/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.StudioPreviewVolumeChanged`.


## December 22, 2026
- V1.3: completed `Elgato.StudioPreviewVolumeChanged` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; volume values/levels/percentages/scales/units/decibels, mute state, channel, input/output, source, media, Studio instance, device identity/details, previous/current volume, limits, audio routing, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected volume/audio/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.StudioPreviewVolumeMuteChanged`.


## December 22, 2026
- V1.3: completed `Elgato.StudioPreviewVolumeMuteChanged` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; mute state, muted/unmuted status, previous/current state, volume values/levels/percentages, channel, input/output, source, media, Studio instance, device identity/details, audio routing, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected mute/volume/audio/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.StudioRecordingChanged`.


## December 22, 2026
- V1.3: completed `Elgato.StudioRecordingChanged` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; recording state, started/stopped status, previous/current state, duration, file/path/name, format, quality, destination, storage, Studio instance, device identity/details, scene, source, media, production state, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected recording/file/device/scene/source/media/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.StudioRecordingFinished`.


## December 22, 2026
- V1.3: completed `Elgato.StudioRecordingFinished` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; recording completion state, duration, file/path/name, format, quality, destination, storage, file size, media, Studio instance, device identity/details, scene, source, production state, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected completion/file/media/device/scene/source/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.StudioSnapshotTaken`.


## December 22, 2026
- V1.3: completed `Elgato.StudioSnapshotTaken` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; snapshot/capture completion, image/file contents, file/path/name, format, dimensions, resolution, quality, destination, storage, media, Studio/device identity, scene/source, production/recording state, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected snapshot/image/file/dimensions/device/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.WaveLinkConnected`.


## December 22, 2026
- V1.3: completed `Elgato.WaveLinkConnected` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; connection state/time/duration, Wave Link instance identity/version, device/input/output identity, audio routing, channel, mix, profile, filter, effect, level, volume, mute state, settings, network/address details, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected connection/instance/device/audio/routing/settings/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.WaveLinkDisconnected`.


## December 22, 2026
- V1.3: completed `Elgato.WaveLinkDisconnected` audit. The official WebSocket page explicitly says **No Schema Available**; its client example is subscription/logging only, and Elgato Action trigger variables are not WebSocket schema. Added exact-source opaque/silent handling; disconnection state/time/duration, reason, error, Wave Link instance identity/version, device/input/output identity, audio routing, channel, mix, profile, filter, effect, level, volume, mute state, settings, network/address details, owner, user, broadcaster, content and timestamp remain unknown. Added adversarial regression tests for injected disconnection/reason/error/instance/device/audio/routing/settings/identity/content fields, malformed/null payloads, public-reaction suppression and source isolation. Tests not run; no builds, browser checks, runtime validation, deployments or GitHub Actions. Next event: `Elgato.WaveLinkFilterAdded`.
