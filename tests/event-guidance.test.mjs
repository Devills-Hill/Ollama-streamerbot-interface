import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { runInNewContext } from "node:vm";

const source = readFileSync(new URL("../web/assets/js/event-guidance.js", import.meta.url), "utf8");
const sandbox = { window: {} };
runInNewContext(source, sandbox);
const guidance = sandbox.window.LocalCastEventGuidance;

test("AutoMod hold guidance protects held message content", () => {
  const description = guidance.describeStreamerBotEvent("AutoModMessageHold");
  const reaction = guidance.describeEventReaction("Twitch", "AutoModMessageHold");
  assert.match(description, /untrusted/i);
  assert.match(description, /never repeat/i);
  assert.match(reaction, /do not repeat or quote/i);
  assert.match(reaction, /decision has been made/i);
});

test("AutoMod decision guidance is neutral and does not expose held text", () => {
  const description = guidance.describeStreamerBotEvent("AutoModMessageUpdate");
  const reaction = guidance.describeEventReaction("Twitch", "AutoModMessageUpdate");
  assert.match(description, /neutrally/i);
  assert.match(reaction, /approved\/denied outcome/i);
  assert.match(reaction, /never repeat held message text/i);
  assert.match(reaction, /do not shame/i);
});
