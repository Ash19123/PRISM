// Records the app served from a Linux container (port 8010), real command output from inside it,
// and the public GitHub Actions run that executed the whole factory on Ubuntu.
const { chromium } = require("playwright-core");
const { execSync } = require("child_process");
const fs = require("fs");
const B = "http://localhost:8010";
const RUN = "https://github.com/Ash19123/PRISM/actions/runs/48036791522";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
const sh = (c) => execSync(c, { encoding: "utf8" }).trim();

const CMDS = [
  ["cat /etc/os-release | head -2; uname -sr", "cat /etc/os-release | head -2; uname -sr"],
  ["ls artifacts/tasks", "ls artifacts/tasks"],
  ["python scripts/verify_certificate.py | cut -c1-62", "python scripts/verify_certificate.py"],
  ["cat artifacts/evidence/partial_credit.json", "cat artifacts/evidence/partial_credit.json"],
];
const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;");
let term = "";
for (const [cmd, shown] of CMDS) {
  const out = sh(`docker exec -w /app prism-linux-demo sh -c "${cmd}"`);
  term += `<span class="p">prism@linux:/app$</span> ${esc(shown)}\n${esc(out)}\n\n`;
}

(async () => {
  const browser = await chromium.launch({ executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe", headless: true });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1 });
  const page = await ctx.newPage();
  fs.rmSync("frames", { recursive: true, force: true }); fs.mkdirSync("frames");
  const cdp = await ctx.newCDPSession(page); const frames = []; let n = 0;
  cdp.on("Page.screencastFrame", async (f) => { const name = `frames/f${String(n++).padStart(6, "0")}.jpg`; fs.writeFileSync(name, Buffer.from(f.data, "base64")); frames.push({ name, t: f.metadata.timestamp }); try { await cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }); } catch {} });
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 80, maxWidth: 1440, maxHeight: 900, everyNthFrame: 1 });
  const caption = (t) => page.evaluate((t) => {
    let d = document.getElementById("__cap");
    if (!d) { d = document.createElement("div"); d.id = "__cap";
      d.style.cssText = "position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:99999;background:rgba(10,12,28,.94);color:#fff;font:600 19px system-ui,sans-serif;padding:13px 24px;border-radius:12px;border:1px solid #38bdf8;max-width:1150px;text-align:center";
      document.body.appendChild(d); }
    d.textContent = t; }, t);
  const go = async (path, cap, wait = 1800) => { await page.goto(B + path, { waitUntil: "load" }); await sleep(wait); await caption(cap); };
  const scroll = async (y, ms = 2500) => { await page.evaluate((y) => { const m = document.querySelector("main"); if (m && m.scrollHeight > m.clientHeight) m.scrollTo({ top: y, behavior: "smooth" }); else window.scrollTo({ top: y, behavior: "smooth" }); }, y); await sleep(ms); };
  const click = async (sel, ms = 2200) => { try { const l = page.locator(sel).first(); if (await l.count()) { await l.click({ timeout: 4000 }); await sleep(ms); } } catch (e) { console.log("skip", sel); } };

  await page.setContent(`<body style="margin:0;background:#0b1020;color:#d7e3ff;font:16px/1.5 Consolas,monospace;padding:26px"><style>.p{color:#38bdf8}</style><pre id="t" style="white-space:pre-wrap;margin:0 0 90px"></pre></body>`);
  await caption("PRISM running on Linux: real command output from inside the Linux container");
  await page.evaluate((h) => { document.getElementById("t").innerHTML = h; }, term);
  await sleep(5000);
  await page.evaluate(() => window.scrollTo({ top: document.body.scrollHeight, behavior: "smooth" })); await sleep(4500);

  try {
    await page.goto(RUN, { waitUntil: "load", timeout: 30000 }); await sleep(3000);
    await caption("Clean Ubuntu machine on GitHub: setup, tests, full factory run and certificate checks all succeeded"); await sleep(6000);
  } catch (e) { console.log("github page skipped", e.message); }

  await go("/", "The dashboard, served from Linux: results of the recorded seed-7 run", 3000); await sleep(2000);
  await page.screenshot({ path: "shot_command.png" });
  await scroll(520, 3000); await scroll(1100, 3000);
  await go("/pipeline", "16-stage pipeline, from persisted execution events", 2500);
  await click("text=Mutation testing"); await scroll(500);
  await go("/tasks", "Tasks generated at run time, plus two planted bad candidates that were rejected", 2500);
  await click("text=option-at-most", 2500); await scroll(500); await scroll(0, 800);
  await click("text=choice-ignore-case", 2500); await caption("Rejected: Click already documents this capability");  await sleep(2000);
  await go("/proof", "Proof Laboratory: seven checks for each of the five tasks", 3500);
  await page.screenshot({ path: "shot_proof.png" });
  await click("text=PRISM-004"); await scroll(700, 3000); await scroll(1400, 3000);
  await go("/diversity", "Diversity: structural comparison between candidates", 2500); await scroll(600);
  await go("/exports", "Harbor 0.25 packages: 0.0 without the solution, 1.0 with it", 3000); await scroll(500, 3000);
  await caption("PRISM · Generate. Challenge. Verify."); await sleep(2500);
  await cdp.send("Page.stopScreencast"); await ctx.close();
  const c2 = await browser.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 1.5 });
  const p2 = await c2.newPage();
  for (const [path, file] of [["/", "shot_command.png"], ["/proof", "shot_proof.png"]]) {
    await p2.goto(B + path, { waitUntil: "load" }); await sleep(3000); await p2.screenshot({ path: file });
  }
  await browser.close();
  let list = ""; for (let i = 0; i < frames.length; i++) { const d = i + 1 < frames.length ? Math.max(0.01, frames[i + 1].t - frames[i].t) : 1; list += `file '${frames[i].name}'\nduration ${d.toFixed(3)}\n`; }
  list += `file '${frames[frames.length - 1].name}'\n`; fs.writeFileSync("frames.txt", list); console.log("frames", frames.length);
})().catch((e) => { console.error(e); process.exit(1); });
