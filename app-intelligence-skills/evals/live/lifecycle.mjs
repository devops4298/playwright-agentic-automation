// Live lifecycle eval. Drives the REAL Playwright MCP server and the REAL aik CLI the way the skills instruct.
// It stands in for the LLM agent's decisions (which element, what text), so the memory-first machinery
// (lookup -> selector target -> record -> recover -> dream -> apply) is tested deterministically.
// Usage: node lifecycle.mjs <path-to-npx> <repo-root>
import { Client } from "@modelcontextprotocol/sdk/client/index.js";
import { StdioClientTransport } from "@modelcontextprotocol/sdk/client/stdio.js";
import { execFileSync } from "child_process";
import fs from "fs";

const [NPX, ROOT] = process.argv.slice(2);
const DB = `${ROOT}/knowledge/lifecycle.db`, K = `${ROOT}/knowledge/claims-portal`;
const BASE = "http://127.0.0.1:8765/app/index.html";
const APP = ["--app", "claims-portal"];
fs.rmSync(DB, { force: true }); fs.rmSync(K, { recursive: true, force: true });
for (const d of ["snapshots", "evidence"]) fs.mkdirSync(`${K}/${d}`, { recursive: true });

let failures = 0;
const check = (ok, msg) => { console.log(`${ok ? "  PASS" : "  FAIL"}  ${msg}`); if (!ok) failures++; };
const aik = (...a) => JSON.parse(execFileSync(`${ROOT}/bin/aik`, ["--db", DB, ...a], { encoding: "utf8" }));
const aikRaw = (...a) => { try { return { rc: 0, out: JSON.parse(execFileSync(`${ROOT}/bin/aik`, ["--db", DB, ...a], { encoding: "utf8" })) }; } catch (e) { return { rc: e.status, out: null }; } };

const transport = new StdioClientTransport({ command: NPX, cwd: ROOT, args: ["@playwright/mcp@latest", "--headless", "--isolated",
  "--snapshot-mode", "none", "--timeout-action", "2500", "--allowed-origins", "http://127.0.0.1:8765"] });
const mcp = new Client({ name: "lifecycle-eval", version: "0" }); await mcp.connect(transport);
let snapshots = 0;
const call = async (name, args) => { if (name === "browser_snapshot") snapshots++;
  const r = await mcp.callTool({ name, arguments: args }); return { err: !!r.isError, text: r.content.map(x => x.text ?? "").join("\n") }; };
const urlNow = async () => (await call("browser_evaluate", { function: "() => location.href" })).text.match(/https?:[^\s"]+/)[0];

// ---------------------------------------------------------------- 1. DISCOVERY (v1)
console.log("\n== 1. Discovery of Claims Portal v1 (approved journeys, read-only + client-side validation) ==");
aik("init-app", ...APP, "--name", "Claims Portal", "--env", "local", "--base-url", "http://127.0.0.1:8765/app/");
fs.writeFileSync(`${K}/overrides.json`, JSON.stringify({
  "button|Submit Claim": "claim.submit-button", "combobox|Claim type": "claim.type-select", "link|New Claim": "claim.new-claim-link",
  "textbox|Claim amount": "claim.amount-input" }));
async function discover(page, state, kind, file) {
  const snap = `${K}/snapshots/${file}`;
  await call("browser_snapshot", { filename: snap });
  const res = aik("ingest", ...APP, "--env", "local", "--page", page, "--state", state, "--state-kind", kind, "--url", await urlNow(),
    "--id-prefix", "claim", "--snapshot", snap, "--overrides", `${K}/overrides.json`);
  let ok = 0, bad = 0;
  for (const e of res.elements) {
    if (e.repeating || e.locator_status === "validated") continue;
    const r = await call("browser_hover", { element: e.element_id, target: e.selector });
    const ambiguous = r.err && /resolved to (\d+) elements/.test(r.text);
    const status = !r.err ? "validated" : ambiguous ? "ambiguous" : "failed";
    aik("mark-locator", ...APP, "--element-id", e.element_id, "--version", String(e.locator_version), "--status", status,
      "--match-count", status === "validated" ? "1" : ambiguous ? r.text.match(/resolved to (\d+)/)[1] : "0", ...(status === "validated" ? ["--visible", "--enabled"] : []));
    status === "validated" ? ok++ : bad++;
  }
  console.log(`  [${state}] ${res.elements.length} elements, ${ok} validated, ${bad} not validated, review=${JSON.stringify(res.needs_review)}`);
  return res;
}
await call("browser_navigate", { url: `${BASE}#/claims` });
await discover("claims-list", "claims-list-default", "default", "claims-list.yml");
const sel = (id) => aik("lookup", ...APP, "--element-id", id);
await call("browser_click", { element: "New Claim", target: sel("claim.new-claim-link").selector });
await discover("claim-details", "claim-details-default", "default", "claim-details.yml");
await call("browser_click", { element: "Documents tab", target: aik("search", ...APP, "--query", "documents tab", "--role", "tab")[0] && sel(aik("search", ...APP, "--query", "documents", "--role", "tab")[0].element_id).selector });
await discover("claim-details", "claim-details-documents", "tab", "claim-details-docs.yml");
await call("browser_click", { element: "Details tab", target: sel(aik("search", ...APP, "--query", "details", "--role", "tab")[0].element_id).selector });
await call("browser_click", { element: "Submit empty form (client-side validation only)", target: sel("claim.submit-button").selector });
await discover("claim-details", "claim-details-validation", "validation", "claim-details-validation.yml");
const page = aik("lookup", ...APP, "--element-id", "claim.submit-button");
check(page.found && page.locator.status === "validated", "claim.submit-button discovered with a validated locator");
const states = JSON.parse(execFileSync(`${ROOT}/bin/aik`, ["--db", DB, "state-info", ...APP, "--page", "claim-details"], { encoding: "utf8" })).states.map(s => s.state_id).sort();
check(JSON.stringify(states) === JSON.stringify(["claim-details-default", "claim-details-documents", "claim-details-validation"]), `3 UI states recorded for claim-details: ${states}`);
check(!JSON.stringify(aik("list-elements", ...APP)).match(/"e\d+"/), "no snapshot refs leaked into element knowledge");

// ---------------------------------------------------------------- test executor (memory-first, snapshot-on-failure)
let runNo = 0;
async function runTest(label, url) {
  const run = `run-${++runNo}`, snapsBefore = snapshots;
  console.log(`\n   -- ${label} (${run}) --`);
  const R = (step, outcome, extra = []) => aik("record-result", ...APP, "--env", "local", "--run-id", run, "--step", String(step), "--outcome", outcome, ...extra);
  await call("browser_navigate", { url });
  R(1, "success", ["--step-text", "Open the Claims Portal"]);
  const steps = [
    { n: 2, text: "Navigate to Claim Details", id: "claim.new-claim-link", tool: "browser_click" },
    { n: 3, text: "Enter claimant name", id: "claim.claimant-name-input", tool: "browser_type", extra: { text: "Jane Doe" } },
    { n: 4, text: "Enter claim amount", id: "claim.amount-input", tool: "browser_type", extra: { text: "1500.00" } },
    { n: 5, text: "Select claim type", id: "claim.type-select", tool: "browser_select_option", extra: { values: ["Auto"] } },
    { n: 6, text: "Click Submit Claim", id: "claim.submit-button", tool: "browser_click", expects: true },
  ];
  for (const s of steps) {
    const info = aik("lookup", ...APP, "--element-id", s.id);                           // 1. memory first
    if (!info.found) { R(s.n, "not-found", ["--failure-reason", "knowledge-missing"]); break; }
    const meta = ["--step-text", s.text, "--element-id", s.id, ...(s.expects ? ["--expects"] : [])];
    let r = await call(s.tool, { element: s.text, target: info.selector, ...s.extra });  // 2. saved locator as selector target
    if (!r.err) { R(s.n, "success", [...meta, "--locator-version", String(info.locator.version)]); continue; }
    const why = /resolved to \d+ elements/.test(r.text) ? "ambiguous" : "not-found";
    R(s.n, why, [...meta, "--locator-version", String(info.locator.version), "--failure-reason", why]);
    if (why === "ambiguous") break;                                                       // never guess
    const snap = `${K}/snapshots/${run}-step${s.n}.yml`;                                  // 3. snapshot ONLY now
    await call("browser_snapshot", { filename: snap });
    const rec = aik("recover", ...APP, "--env", "local", "--element-id", s.id, "--snapshot", snap, "--run-id", run, "--save");
    if (rec.verdict !== "unique") { R(s.n, rec.verdict === "ambiguous" ? "ambiguous" : "not-found", [...meta, "--snapshot-required", "--source", "recovery", "--failure-reason", `recovery-${rec.verdict}`]); break; }
    r = await call(s.tool, { element: s.text, target: rec.selector, ...s.extra });         // 4. retry with the fresh locator
    R(s.n, r.err ? "failure" : "success", [...meta, "--locator-version", String(rec.locator_version), "--snapshot-required", "--source", "recovery"]);
    if (r.err) break;
  }
  // verify the outcome: a successful click is not a pass
  const shot = `${K}/evidence/${run}-confirmation.png`;
  const w = await call("browser_wait_for", { text: "Claim submitted successfully" });
  await call("browser_take_screenshot", { filename: shot });
  R(6, w.err ? "failure" : "success", ["--kind", "assertion-result", "--expects", "--expected", "confirmation message 'Claim submitted successfully'",
    "--actual", w.err ? "message not shown" : "message shown", "--evidence", shot]);
  const rep = aik("report", ...APP, "--run-id", run, "--test-name", "Submit a claim");
  rep.snapshotCalls = snapshots - snapsBefore;
  console.log(`   status=${rep.status} memory_hit_rate=${rep.metrics.memory_hit_rate} snapshot_calls=${rep.snapshotCalls} recoveries=${rep.metrics.recoveries} assertions_passed=${rep.metrics.assertions_passed}/${rep.metrics.assertions}`);
  return rep;
}

// ---------------------------------------------------------------- 2. EXECUTION, unchanged app
console.log("\n== 2. Execute 'Submit a claim' on v1 using ONLY saved knowledge ==");
const r1 = await runTest("v1, memory-first", `${BASE}#/claims`);
check(r1.status === "passed", "test passed (outcome verified by assertion)");
check(r1.snapshotCalls === 0, "ZERO browser_snapshot calls (memory-first)");
check(r1.metrics.memory_hit_rate === 1, "every action used a saved locator on the first try");

// ---------------------------------------------------------------- 3. EXECUTION, drifted app
console.log("\n== 3. Execute the same test on v2 (renamed label + renamed button) ==");
const r2 = await runTest("v2, drift -> snapshot-on-failure", `${BASE}?v=2#/claims`);
check(r2.status === "passed", "test still passed after UI drift");
check(r2.metrics.recoveries === 2, `recovered exactly the 2 drifted elements (got ${r2.metrics.recoveries})`);
check(r2.snapshotCalls === 2, `snapshots only on failure: 1 per failed element (got ${r2.snapshotCalls})`);
check(r2.steps.filter(s => !s.recovered && s.element_id).every(s => !s.snapshot_required), "unaffected steps used no snapshot");
check(aik("lookup", ...APP, "--element-id", "claim.submit-button").selector.includes("Send Claim"), "submit button locator now targets 'Send Claim'");
check(aik("history", ...APP, "--kind", "locator", "--key", "claim.submit-button").length === 2, "old locator version preserved (history)");

// ---------------------------------------------------------------- 4. KNOWLEDGE MANAGEMENT + DREAMING
console.log("\n== 4. Compare, Dream, approve ==");
const snapV2 = `${K}/snapshots/v2-claim-details.yml`;
await call("browser_navigate", { url: `${BASE}?v=2#/claim/new` });
await call("browser_snapshot", { filename: snapV2 });
const cmp = (n) => aik("compare", ...APP, "--env", "local", "--page", "claim-details", "--state", "claim-details-default", "--url", `${BASE}?v=2#/claim/new`, "--snapshot", snapV2);
const c1 = cmp();
check(c1.drift_detected && c1.new.some(n => n.name === "Attach Document"), "compare found the new 'Attach Document' button");
check(c1.missing.includes("claim.cancel-link"), "compare found the removed 'Cancel' link");
const d1 = aik("dream", ...APP);
const types = d1.new_proposals.map(p => `${p.type}:${p.element_id}`).sort();
console.log("   proposals:", types.join(", "));
check(types.includes("alias-update:claim.submit-button") && types.includes("alias-update:claim.claimant-name-input"), "Dreaming proposes alias updates for both recovered renames");
check(!d1.new_proposals.some(p => p.type === "locator-update"), "no duplicate locator-update (recovery already switched locators)");
check(!d1.new_proposals.some(p => p.type === "mark-missing"), "one missing observation is not enough to mark 'Cancel' missing");
check(aik("lookup", ...APP, "--element-id", "claim.submit-button").element.name === "Submit Claim", "nothing applied before approval");
for (const p of d1.new_proposals.filter(p => p.type === "alias-update")) aik("apply", "--proposal", p.proposal_id, "--approved-by", "lifecycle-eval", "--reason", "validated live in run-2");
const el = aik("lookup", ...APP, "--element-id", "claim.submit-button").element;
check(el.name === "Send Claim" && el.aliases.includes("Submit Claim"), "after approval: name updated, old name kept as alias");
const c2 = cmp();
check(!c2.missing.includes("claim.submit-button") && !c2.missing.includes("claim.claimant-name-input"), "re-compare: renamed elements no longer reported as drift");
const d2 = aik("dream", ...APP);
const mm = d2.new_proposals.filter(p => p.type === "mark-missing");
check(mm.length === 1 && mm[0].element_id === "claim.cancel-link", "after 2 consecutive misses Dreaming proposes mark-missing for 'Cancel'");
aik("apply", "--proposal", mm[0].proposal_id, "--approved-by", "lifecycle-eval");
check(aik("lookup", ...APP, "--element-id", "claim.cancel-link").element.status === "missing", "cancel link marked missing (history kept)");

// ---------------------------------------------------------------- 5. EXECUTION again, consolidated knowledge
console.log("\n== 5. Execute again on v2 with consolidated knowledge ==");
const r3 = await runTest("v2, consolidated", `${BASE}?v=2#/claims`);
check(r3.status === "passed" && r3.snapshotCalls === 0 && r3.metrics.memory_hit_rate === 1, "passes with zero snapshots: learned once, reused");

fs.writeFileSync(`${K}/lifecycle-summary.json`, JSON.stringify({ runs: [r1, r2, r3].map(r => ({ status: r.status, snapshot_calls: r.snapshotCalls, metrics: r.metrics })) }, null, 1));
console.log(`\nobservations: ${aik("export", ...APP, "--out", `${K}/export`) && fs.readdirSync(`${K}/export`).join(",")}`);
await mcp.close();
console.log(failures ? `\nLIFECYCLE EVAL FAILED (${failures} checks)` : "\nLIFECYCLE EVAL PASSED");
process.exit(failures ? 1 : 0);
