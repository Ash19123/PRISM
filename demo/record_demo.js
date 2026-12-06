const { chromium } = require("playwright-core");
const B = "http://localhost:5181";
const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const browser = await chromium.launch({ executablePath: "C:/Program Files/Google/Chrome/Application/chrome.exe", headless: true });
  const ctx = await browser.newContext({ viewport: { width: 1440, height: 900 } });
  const page = await ctx.newPage();
  const fs = require("fs"); fs.rmSync("frames", { recursive: true, force: true }); fs.mkdirSync("frames");
  const cdp = await ctx.newCDPSession(page); const frames = []; let n = 0;
  cdp.on("Page.screencastFrame", async (f) => { const name = `frames/f${String(n++).padStart(6, "0")}.jpg`; fs.writeFileSync(name, Buffer.from(f.data, "base64")); frames.push({ name, t: f.metadata.timestamp }); try { await cdp.send("Page.screencastFrameAck", { sessionId: f.sessionId }); } catch {} });
  await cdp.send("Page.startScreencast", { format: "jpeg", quality: 80, maxWidth: 1440, maxHeight: 900, everyNthFrame: 1 });
  const caption = async (t) => page.evaluate((t) => {
    let d = document.getElementById("__cap");
    if (!d) { d = document.createElement("div"); d.id = "__cap";
      d.style.cssText = "position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:99999;background:rgba(10,12,28,.92);color:#fff;font:600 20px Inter,system-ui,sans-serif;padding:14px 26px;border-radius:12px;border:1px solid #6366f1;box-shadow:0 8px 30px rgba(0,0,0,.5);max-width:1100px;text-align:center";
      document.body.appendChild(d); }
    d.textContent = t; d.style.display = t ? "block" : "none"; }, t);
  const go = async (path, cap, wait = 1800) => { await page.goto(B + path, { waitUntil: "load" }); await sleep(wait); await caption(cap); };
  const scroll = async (y, ms = 1500) => { await page.evaluate((y) => document.querySelector("main")?.scrollTo({ top: y, behavior: "smooth" }) || window.scrollTo({ top: y, behavior: "smooth" }), y); await sleep(ms); };
  const click = async (sel, ms = 1800) => { const l = page.locator(sel).first(); if (await l.count()) { await l.click(); await sleep(ms); } };

  await go("/", "PRISM — Proof-Carrying Coding Task Factory · pallets/click @ cf19179e (pinned)", 3500);
  await caption("Proof Score 97/100 · Mutation, Regression and Harbor indexes · Proof Health radar"); await scroll(520, 4500); await caption("Mutation score by task · 9 candidates → 5 accepted, 4 rejected · 5/5 certified"); await scroll(1100, 4000);
  await go("/pipeline", "Pipeline Observatory — 16 stages, streamed from persisted execution events", 3000);
  await click("text=Mutation testing", 2500); await caption("Stage 12 · mutation testing in Docker, survivors reported"); await scroll(500, 3000);
  await go("/repository", "Repository Intelligence — AST facts: 17 modules, 81 classes, 588 test functions", 3000);
  await click("text=Symbol explorer", 2500); await click("text=Extension points", 2500);
  await go("/tasks", "Feature Task Studio — 5 accepted, 4 rejected with the evidence that removed them", 3000);
  await click("text=choice-ignore-case", 3500); await caption("Rejected at novelty: Click already documents token_normalize_func"); await sleep(2500);
  await click("text=option-mutually-exclusive", 3500); await caption("Rejected at diversity: 75% shared symbols with option-conflicts-with"); await sleep(2500);
  await click("text=PRISM-005", 3000);
  await go("/proof", "Proof Laboratory — 7 checks × 5 tasks, all passed; nothing is 'certified' unless every check ran", 3500);
  await click("text=PRISM-005", 2500); await caption("PRISM-005 · first attempt 73% mutation → tests strengthened → 26/30, survivors listed"); await scroll(700, 3500); await scroll(1400, 3500);
  await go("/diversity", "Diversity Engine — structural overlap, not just text similarity", 3000);
  const cells = page.locator("table button:not([disabled])"); if (await cells.count()) { await cells.nth(Math.min(30, (await cells.count()) - 1)).click(); await sleep(2500); }
  await scroll(700, 3000);
  await go("/exports", "Harbor Export Center — real Harbor 0.25.0 nop & oracle runs", 3500);
  await scroll(500, 3000);
  await click("text=solution/solve.sh", 3000);
  await caption("PRISM · Generate. Challenge. Verify."); await sleep(3000);
  await cdp.send("Page.stopScreencast"); await ctx.close(); await browser.close();
  let list = ""; for (let i = 0; i < frames.length; i++) { const d = i + 1 < frames.length ? Math.max(0.01, frames[i + 1].t - frames[i].t) : 1; list += `file '${frames[i].name}'
duration ${d.toFixed(3)}
`; }
  list += `file '${frames[frames.length - 1].name}'
`; fs.writeFileSync("frames.txt", list); console.log("frames", frames.length);
})().catch((e) => { console.error(e); process.exit(1); });
