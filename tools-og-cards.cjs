#!/usr/bin/env node
/* Render the Open Graph link-preview cards with Playwright (Node) and point
   the pages at them. Node port of tools-og-cards.py (Python Playwright is not
   available in every environment; Node's is). Three link-preview cards: home
   (default), cases, download. Each saved as img/og/<name>-<hash>.png, with the
   hash of the PNG bytes forcing social scrapers to refetch. A fourth, the
   press-kit social card, is saved as img/press/social-card-1200x630.png. */
const fs = require("fs");
const path = require("path");
const crypto = require("crypto");
const { chromium } = require("playwright");

const ROOT = __dirname;
const OUT = path.join(ROOT, "img", "og");
const FONTS = "https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@100..125,500..900&family=Public+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600;800&display=swap";

// Brand mark (mosaic), sized for the card brand row.
let MARK = fs.readFileSync(path.join(ROOT, "img", "brand", "mark.svg"), "utf8")
  .replace('width="200" height="112"', 'width="96" height="54"')
  .replace(/\n/g, " ").trim();

const BASE_CSS = `
*{box-sizing:border-box;margin:0}html,body{width:1200px;height:630px;overflow:hidden}
body{font-family:"Public Sans",-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;color:#111a26;background:#f3f6fa;position:relative;-webkit-font-smoothing:antialiased}
.wash{position:absolute;inset:0;background:radial-gradient(900px 420px at 85% -10%,rgba(31,95,191,.14),transparent 60%),radial-gradient(700px 380px at -5% 110%,rgba(212,42,42,.10),transparent 60%)}
.card{position:absolute;inset:0;padding:40px 0 0 68px;display:grid;grid-template-columns:560px 1fr;gap:36px}
.brand{display:flex;align-items:center;gap:16px;font-family:"JetBrains Mono",monospace;font-weight:800;font-size:27px;letter-spacing:.02em}
.kick{margin-top:28px;font-family:"JetBrains Mono",Menlo,Consolas,monospace;font-size:15px;letter-spacing:.14em;text-transform:uppercase;color:#d42a2a;font-weight:600}
h1{margin-top:10px;font-family:"Archivo",sans-serif;font-stretch:112%;font-weight:800;font-size:46px;line-height:1.08;letter-spacing:-.02em}
h1 em{font-style:normal;color:#d42a2a}
.lede{margin-top:16px;font-size:22px;line-height:1.4;color:#3e4a5a;max-width:510px}
.url{position:absolute;left:68px;bottom:34px;font-family:"Archivo",sans-serif;font-weight:700;font-size:20px}
.shot{position:relative;align-self:center;border-radius:14px 0 0 14px;overflow:hidden;border:1px solid #cfd8e4;border-right:0;box-shadow:0 24px 60px -20px rgba(17,26,38,.35);background:#fff}
.shot .bar{height:30px;background:#eef2f7;border-bottom:1px solid #e3e9f1;display:flex;align-items:center;gap:7px;padding-left:14px}
.shot .bar i{width:10px;height:10px;border-radius:50%;display:block}
.shot img{display:block;width:100%;height:auto}
.badges{margin-top:22px;display:flex;gap:10px;flex-wrap:wrap;max-width:520px}
.badge{font-size:16px;font-weight:600;padding:9px 15px;border-radius:999px;background:#fff;border:1px solid #cfd8e4;box-shadow:0 1px 2px rgba(17,26,38,.06)}
.badge.red{background:#d42a2a;border-color:#d42a2a;color:#fff}
.gold{color:#8a6508}
.bottom{position:absolute;left:0;right:0;bottom:0;height:8px;background:#d42a2a}
`;

const shot = (img) =>
  `<div class="shot"><div class="bar"><i style="background:#ff5f57"></i><i style="background:#febc2e"></i>` +
  `<i style="background:#28c840"></i></div><img src="file://${ROOT}/img/${img}"></div>`;

const CARDS = {
  home: [
    `<div class="kick">Digital forensics and incident response labs</div>` +
    `<h1>Teach and train on real evidence. <em>Not screenshots of it.</em></h1>` +
    `<p class="lede">Disk and memory images, packet captures, phone extractions, cloud logs and EDR exports that open in Autopsy, Volatility and Wireshark.</p>` +
    `<div class="badges"><span class="badge">Forensics &amp; incident response</span>` +
    `<span class="badge red">GIAC &amp; MITRE pathways</span></div>`,
    shot("og-home-cases.jpg"),
    null,
  ],
  cases: [
    `<div class="kick gold">Case library</div>` +
    `<h1>Dozens of cases, one per student.</h1>` +
    `<p class="lede">First Look triage to Marquee capstone, in forensics and incident response, with cert-prep tracks and MITRE ATT&amp;CK mapping.</p>` +
    `<div class="badges"><span class="badge">First Look cases free</span>` +
    `<span class="badge">Windows &middot; Linux</span></div>`,
    shot("slides/slide-case.jpg"),
    ["cases.html", "tools-gen-cases.py"],
  ],
  download: [
    `<div class="kick">Offline &amp; air-gapped</div>` +
    `<h1>Runs air-gapped, in a SOC or a secure facility.</h1>` +
    `<p class="lede">Generated and graded entirely on your own machines, with no account, cloud or network connection, so nothing ever leaves your environment.</p>` +
    `<div class="badges"><span class="badge red">No internet required</span>` +
    `<span class="badge">Windows &middot; Linux</span></div>`,
    shot("slides/slide-generate.jpg"),
    ["download.html", "tools-gen-download.py"],
  ],
  // Press-kit social card. Saved under a fixed name (no hash) and not wired
  // into any page's og:image; press.html and the press-kit zip use it.
  press: [
    `<div class="kick">Real Evidence. Real Skills. Real Fast.</div>` +
    `<h1>Real DFIR evidence. <em>Labs graded for you.</em></h1>` +
    `<p class="lede">Every student gets a different case.</p>`,
    shot("slides/slide-results.jpg"),
    [],
    "press/social-card-1200x630.png",
  ],
};

const pageHtml = (left, right) =>
  `<!doctype html><html><head><meta charset="utf-8"><link rel="stylesheet" href="${FONTS}">` +
  `<style>${BASE_CSS}</style></head><body><div class="wash"></div><div class="card">` +
  `<div><div class="brand">${MARK}<span>RED HERRINGS</span></div>${left}</div>${right}</div>` +
  `<div class="url">redherrings.app</div><div class="bottom"></div></body></html>`;

// A page's link-preview card. Blog cards (img/og/blog/) are tools-gen-blog-og.py's: leave them.
const REF = /https:\/\/redherrings\.app\/img\/og(?!\/blog\/)[^"\s]*\.png/g;

function walk(dir, out) {
  for (const e of fs.readdirSync(dir, { withFileTypes: true })) {
    if (e.name === "node_modules" || e.name === ".git") continue;
    const p = path.join(dir, e.name);
    if (e.isDirectory()) walk(p, out);
    else if (e.name.endsWith(".html") || /^tools-gen-.*\.py$/.test(e.name)) out.push(p);
  }
  return out;
}

function downscale(buf, w, h) {
  const { execFileSync } = require("child_process");
  const code = "import sys,io;from PIL import Image;im=Image.open(io.BytesIO(sys.stdin.buffer.read())).convert('RGB');" +
    `im=im.resize((${w},${h}),Image.LANCZOS);o=io.BytesIO();im.save(o,'PNG',optimize=True);sys.stdout.buffer.write(o.getvalue())`;
  for (const py of [process.env.PYTHON, "python3.13", "python3", "python"].filter(Boolean)) {
    try { return execFileSync(py, ["-c", code], { input: buf, maxBuffer: 64 * 1024 * 1024 }); } catch (e) { /* try the next one */ }
  }
  throw new Error("downscale needs Python with Pillow (pip install pillow)");
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const tmp = path.join(OUT, "_render.html");
  const names = {};
  const b = await chromium.launch();
  const pg = await b.newPage({ viewport: { width: 1200, height: 630 }, deviceScaleFactor: 2 });
  for (const [name, [left, right, , fixed]] of Object.entries(CARDS)) {
    fs.writeFileSync(tmp, pageHtml(left, right), "utf8");
    await pg.goto("file://" + tmp, { waitUntil: "networkidle" });
    await pg.waitForTimeout(600);
    // Render at 2x so the embedded app screenshot is sharp, then downscale
    // with Lanczos to exactly the 1200x630 the og:image:width/height tags
    // declare. LinkedIn shrinks an oversized image itself and its result is
    // visibly soft; serving the declared size avoids that step.
    const big = await pg.screenshot();
    const png = downscale(big, 1200, 630);
    if (fixed) { fs.writeFileSync(path.join(ROOT, "img", fixed), png); console.log(`${name}: img/${fixed}`); continue; }
    const h = crypto.createHash("sha256").update(png).digest("hex").slice(0, 8);
    const fn = `${name}-${h}.png`;
    fs.writeFileSync(path.join(OUT, fn), png);
    names[name] = fn;
    for (const f of fs.readdirSync(OUT)) {
      if (f.startsWith(`${name}-`) && f.endsWith(".png") && f !== fn) fs.unlinkSync(path.join(OUT, f));
    }
  }
  await b.close();
  fs.existsSync(tmp) && fs.unlinkSync(tmp);

  const claimed = {};
  for (const [name, [, , owners]] of Object.entries(CARDS))
    for (const o of owners || []) claimed[path.join(ROOT, o)] = name;

  let changed = 0;
  for (const f of walk(ROOT, [])) {
    const name = claimed[f] || "home";
    const url = `https://redherrings.app/img/og/${names[name]}`;
    const s = fs.readFileSync(f, "utf8");
    const t = s.replace(REF, url);
    if (t !== s) { fs.writeFileSync(f, t, "utf8"); changed++; }
  }
  for (const [n, fn] of Object.entries(names)) console.log(`${n}: img/og/${fn}`);
  console.log(`updated ${changed} files`);
})();
