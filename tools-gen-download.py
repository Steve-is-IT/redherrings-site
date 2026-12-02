#!/usr/bin/env python3
"""Generate download.html: an official download page with the current version,
per-OS downloads with sizes and SHA-256 checksums, system requirements, a trust
strip, and release notes from the product's RELEASE-NOTES.md.

Sources of truth:
  * RELEASE-NOTES.md in the product repo (version headings `## vX.Y.Z - YYYY-MM-DD`,
    dash of any kind). It holds only what users can see or do. Never point this
    at CHANGELOG.md: that's the internal engineering log and is never published.
  * the public GitHub releases on the site repo (dates, asset sizes)
  * the latest release's SHA256SUMS.txt (checksums)

Rerun after every release (it is on the release checklist in
docs/CODE_SIGNING.md), then run tools-apply-nav.py / tools-apply-footer.py and
commit. Download links name the release tag (/releases/download/vX.Y.Z/), so
the file, size and SHA-256 on the page always match. A /latest/ link to a
version-named installer 404s as soon as a newer release is published, and a
/latest/ link to a fixed-name zip would serve a file whose checksum isn't the
one printed here.
"""
import datetime as dt
import html
import json
import os
import re
import sys
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))
# RH_RELEASE_NOTES overrides the path (RH_CHANGELOG is still read as an old alias).
NOTES_MD = (os.environ.get("RH_RELEASE_NOTES") or os.environ.get("RH_CHANGELOG")
            or os.path.join(ROOT, "..", "redherrings", "RELEASE-NOTES.md"))
REPO = "Steve-is-IT/redherrings-site"
RELEASES_PAGE = f"https://github.com/{REPO}/releases"
PUBLISHER = "The Competence Collective, LLC"

# The first release tag whose Windows build is Authenticode-signed with the
# Certum certificate. None = no signed build published yet, so the page makes
# no signing claim. Set this (e.g. "v1.7.0") when the first signed release
# ships via packaging/scripts/release_windows_signed.ps1.
SIGNED_SINCE = "v1.7.0"
# First release tag whose macOS zips were notarized in CI (see docs/CODE_SIGNING.md). None = not yet.
MAC_NOTARIZED_SINCE = None
# The last release with macOS builds. Later releases are Windows and Linux only;
# the page keeps this release's Mac zips in a card marked as the last for macOS.
MAC_LAST = "v1.17.1"

E = lambda s: html.escape(str(s or ""), quote=True)


def vt(tag):
    return tuple(int(x) for x in re.findall(r"\d+", str(tag))[:3]) or (0,)


def gh(url):
    req = urllib.request.Request(url, headers={"User-Agent": "redherrings-site-gen",
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read()


def fetch_releases():
    data = json.loads(gh(f"https://api.github.com/repos/{REPO}/releases?per_page=50"))
    out = {}
    for rel in data:
        if rel.get("draft"):
            continue
        tag = rel["tag_name"]
        out[vt(tag)] = {
            "tag": tag,
            "date": (rel.get("published_at") or "")[:10],
            "assets": {a["name"]: a["size"] for a in rel.get("assets", [])},
            "url": rel.get("html_url"),
        }
    return out


MAC_ZIPS = ("RedHerrings-macos-arm64.zip", "RedHerrings-macos-intel.zip")


def mac_release(latest, releases):
    """The release whose Mac zips the page offers: the latest if it has them,
    else MAC_LAST (the last release built for macOS)."""
    if any(a in latest["assets"] for a in MAC_ZIPS) or not MAC_LAST:
        return latest
    return releases.get(vt(MAC_LAST)) or {"tag": MAC_LAST, "assets": {}}


def fetch_sums(tag):
    try:
        txt = gh(f"https://github.com/{REPO}/releases/download/{tag}/SHA256SUMS.txt").decode()
    except Exception:
        return {}
    sums = {}
    for line in txt.splitlines():
        parts = line.split()
        if len(parts) == 2:
            sums[parts[1].lstrip("*")] = parts[0].lower()
    return sums


def parse_release_notes(path):
    """-> [(version_tuple, tag, date, body_md)] newest first."""
    text = open(path, encoding="utf-8").read()
    entries = []
    for m in re.finditer(r"^## (v?\d+\.\d+\.\d+)\s*[, –-]+\s*(\d{4}-\d{2}-\d{2})\s*$", text, re.M):
        entries.append((m, m.group(1), m.group(2)))
    for i, (m, tag, date) in enumerate(entries):
        end = entries[i + 1][0].start() if i + 1 < len(entries) else len(text)
        yield vt(tag), tag if tag.startswith("v") else "v" + tag, date, text[m.end():end].strip()


def inline(s):
    s = E(s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r'<a href="\2">\1</a>', s)
    return s


def md_to_html(md):
    """A deliberately small Markdown subset: ### headings, - bullets (with
    indented continuation lines), paragraphs, inline bold/code/links."""
    out, para, bullets = [], [], []

    def flush_para():
        if para:
            out.append(f"<p>{inline(' '.join(para))}</p>")
            para.clear()

    def flush_bullets():
        if bullets:
            out.append("<ul>" + "".join(f"<li>{inline(b)}</li>" for b in bullets) + "</ul>")
            bullets.clear()

    for line in md.splitlines():
        if not line.strip():
            flush_para(); flush_bullets(); continue
        if line.startswith("### "):
            flush_para(); flush_bullets()
            out.append(f"<h4>{inline(line[4:].strip())}</h4>")
        elif re.match(r"^\s*[-*] ", line):
            flush_para()
            bullets.append(re.sub(r"^\s*[-*] ", "", line).strip())
        elif bullets and re.match(r"^\s{2,}\S", line):
            bullets[-1] += " " + line.strip()
        else:
            flush_bullets()
            para.append(line.strip())
    flush_para(); flush_bullets()
    return "\n".join(out)


def mb(n):
    return f"{n / 1_000_000:.0f} MB" if n else ""


def page(latest, releases, notes, sums, mac_sums=None):
    tag, date = latest["tag"], latest["date"]
    DL = f"https://github.com/{REPO}/releases/download/{tag}"
    nice_date = dt.date.fromisoformat(date).strftime("%B %-d, %Y") if date else ""
    signed = bool(SIGNED_SINCE) and vt(tag) >= vt(SIGNED_SINCE) and "RedHerrings-windows.zip" in latest["assets"]
    win_size = mb(latest["assets"].get("RedHerrings-windows.zip"))
    lin_size = mb(latest["assets"].get("RedHerrings-linux.zip"))
    win_sha = sums.get("RedHerrings-windows.zip", "")
    lin_sha = sums.get("RedHerrings-linux.zip", "")
    has_win = "RedHerrings-windows.zip" in latest["assets"]
    # Installer (RedHerrings-Setup-<ver>.exe) ships from v1.8.0 on; when the
    # release carries one it is the primary Windows download and the zip
    # becomes the portable option.
    setup_name = next((a for a in latest["assets"] if a.startswith("RedHerrings-Setup-") and a.endswith(".exe")), None)
    setup_size = mb(latest["assets"].get(setup_name)) if setup_name else ""
    setup_sha = sums.get(setup_name, "") if setup_name else ""
    mac_rel = mac_release(latest, releases)
    mac_assets = [a for a in MAC_ZIPS if a in mac_rel["assets"]]
    mac_sums = sums if mac_rel is latest else (mac_sums or {})
    mac_DL = f"https://github.com/{REPO}/releases/download/{mac_rel['tag']}"
    mac_notarized = bool(MAC_NOTARIZED_SINCE) and vt(mac_rel["tag"]) >= vt(MAC_NOTARIZED_SINCE)

    def sha_block(sha, label):
        if not sha:
            return f'<p class="dl-muted">Checksum not published yet for {E(label)}.</p>'
        return f'<div class="dl-sha"><span class="dl-shalabel">SHA-256</span><code>{E(sha)}</code></div>'

    win_card = f'''
      <div class="dl-card">
        <div class="dl-os">Windows</div>
        <p class="dl-req">Windows 10 or 11, 64-bit. Run the installer; it adds a Start menu entry, needs no admin rights, and upgrades in place. The app opens in your browser.</p>
        <a class="btn primary" href="{DL}/{setup_name}" data-goatcounter-click="download-windows-setup">Download the installer{(" · " + setup_size) if setup_size else ""}</a>
        {sha_block(setup_sha, "the installer")}
        <p class="dl-muted">Prefer no install? <a href="{DL}/RedHerrings-windows.zip" data-goatcounter-click="download-windows">Portable zip{(" · " + win_size) if win_size else ""}</a>: unzip anywhere and run <code>RedHerrings.exe</code> in the <code>RedHerrings</code> folder.</p>
        <details class="dl-verify"><summary>Verify the download</summary>
          <p>In PowerShell, in the folder you downloaded to:</p>
          <pre><code>(Get-FileHash .\\{setup_name} -Algorithm SHA256).Hash</code></pre>
          <p>The output must match the SHA-256 above (letter case doesn't matter). The portable zip's checksum is {('<code class="dl-hash">' + E(win_sha) + '</code>') if win_sha else "in SHA256SUMS.txt on the release"}.</p>
        </details>
        {('<p class="dl-signed">&#10003; Installer and app are Authenticode-signed by ' + E(PUBLISHER) + '. Windows shows the publisher name on the run prompt.</p>') if signed else ''}
        <p class="dl-muted">Blocked with "Error 4551" or "Part of this app has been blocked"? That's Windows 11 Smart App Control, which blocks newer publishers even when signed. <a href="/help.html#smart-app-control">How to get past it</a>.</p>
      </div>''' if (has_win and setup_name) else f'''
      <div class="dl-card">
        <div class="dl-os">Windows</div>
        <p class="dl-req">Windows 10 or 11, 64-bit. No installer: unzip and run <code>RedHerrings.exe</code> in the <code>RedHerrings</code> folder; it opens in your browser.</p>
        <a class="btn primary" href="{DL}/RedHerrings-windows.zip" data-goatcounter-click="download-windows">Download for Windows{(" · " + win_size) if win_size else ""}</a>
        {sha_block(win_sha, "Windows")}
        <details class="dl-verify"><summary>Verify the download</summary>
          <p>In PowerShell, in the folder you downloaded to:</p>
          <pre><code>(Get-FileHash .\\RedHerrings-windows.zip -Algorithm SHA256).Hash</code></pre>
          <p>The output must match the SHA-256 above (letter case doesn't matter).</p>
        </details>
        {('<p class="dl-signed">&#10003; Authenticode-signed by ' + E(PUBLISHER) + '. Windows shows the publisher name on the run prompt.</p>') if signed else ''}
      </div>''' if has_win else f'''
      <div class="dl-card">
        <div class="dl-os">Windows</div>
        <p class="dl-req">The signed Windows build for {E(tag)} is being published. Check back shortly, or grab the <a href="{RELEASES_PAGE}">previous release</a>.</p>
      </div>'''

    lin_card = f'''
      <div class="dl-card">
        <div class="dl-os">Linux</div>
        <p class="dl-req">64-bit Linux with glibc 2.35 or newer (Ubuntu 22.04 and SIFT, Debian 12, Fedora 36 or newer). Unzip, then run <code>./RedHerrings/RedHerrings</code>.</p>
        <a class="btn primary" href="{DL}/RedHerrings-linux.zip" data-goatcounter-click="download-linux">Download for Linux{(" · " + lin_size) if lin_size else ""}</a>
        {sha_block(lin_sha, "Linux")}
        <details class="dl-verify"><summary>Verify the download</summary>
          <p>In the folder you downloaded to:</p>
          <pre><code>curl -LO {DL}/SHA256SUMS.txt
sha256sum -c SHA256SUMS.txt --ignore-missing</code></pre>
          <p>It should print <code>RedHerrings-linux.zip: OK</code>.</p>
        </details>
      </div>'''

    mac_card = ""
    if mac_assets:
        links = "".join(
            f'<a class="btn" href="{mac_DL}/{a}" data-goatcounter-click="download-{a[len("RedHerrings-"):-4]}">'
            f'Download {E(mac_rel["tag"])} for {"Apple silicon" if "arm64" in a else "Intel Mac"}{(" · " + mb(mac_rel["assets"].get(a))) if mac_rel["assets"].get(a) else ""}</a>'
            for a in mac_assets)
        shas = "".join(sha_block(mac_sums.get(a, ""), a) for a in mac_assets)
        later = "Later versions are"        # every release after the last Mac one, whichever is current
        gate = ('<p class="dl-signed">&#10003; Signed with a Developer ID certificate and notarized by Apple.</p>' if mac_notarized else
                '<p class="dl-muted">Not yet notarized, so macOS warns on first launch. Control-click <code>RedHerrings</code> inside the folder and choose <strong>Open</strong>, then <strong>Open</strong> again. <a href="/help.html#gatekeeper">Still blocked on a newer Mac?</a></p>')
        mac_card = f'''
      <div class="dl-card">
        <div class="dl-os">macOS</div>
        <p class="dl-req"><strong>{E(mac_rel["tag"])} is the last version for macOS.</strong> {later} for Windows and Linux; this one keeps working.</p>
        <p class="dl-req">macOS 12 or newer. Pick the build for your Mac (Apple menu &rarr; About This Mac shows the chip). Unzip, open the <code>RedHerrings</code> folder and double-click <code>RedHerrings</code> inside it; it opens Terminal and your browser.</p>
        <div class="dl-row">{links}</div>
        {shas}
        <details class="dl-verify"><summary>Verify the download</summary>
          <p>In Terminal, in the folder you downloaded to:</p>
          <pre><code>shasum -a 256 RedHerrings-macos-*.zip</code></pre>
          <p>The output must match the SHA-256 above.</p>
        </details>
        {gate}
      </div>'''

    it_signed = (f'allow it by <strong>publisher</strong> (an AppLocker, WDAC or Intune publisher rule for '
                 f'<em>{E(PUBLISHER)}</em> covers every release) or by the SHA-256 above.'
                 if signed else
                 'allow it by the SHA-256 above (a per-release hash rule), or ask us about publisher-signed builds.')

    # Release notes: latest open, older collapsed.
    notes_html = []
    for i, (v, ntag, ndate, body) in enumerate(notes):
        rel = releases.get(v, {})
        link = f' <span class="dl-muted">&middot; <a href="{E(rel["url"])}">release</a></span>' if rel.get("url") else ""
        notes_html.append(
            f'<details class="dl-notes"{" open" if i == 0 else ""}>'
            f'<summary><strong>{E(ntag)}</strong>{link}</summary>'
            f'<div class="dl-notesbody">{md_to_html(body)}</div></details>')

    return f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Download Red Herrings {E(tag)} for Windows and Linux</title>
<meta name="description" content="Download Red Herrings {E(tag)} for Windows or Linux. First Look cases free with no key, and a 30-day trial key by email. No card. Checksums and system requirements.">
<link rel="canonical" href="https://redherrings.app/download.html">
<meta name="robots" content="index,follow">
<meta name="theme-color" content="#D42A2A">
<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 viewBox=%270 0 64 64%27%3E%3Cpath fill=%27%23E5382F%27 d=%27M6 32c9-11 20-16 30-16 4 0 8 3 12 9 3-3 8.5-9.5 14.25-13.25C58.38 18.12 55.69 25.81 54.44 32c1.25 6.19 3.94 13.87 7.81 20.25C56.5 48.5 51 42 48 39c-4 6-8 9-12 9-10 0-21-5-30-16z%27/%3E%3C/svg%3E">
<link rel="icon" type="image/png" sizes="32x32" href="/img/favicon-32.png">
<link rel="apple-touch-icon" sizes="180x180" href="/img/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<meta property="og:title" content="Download Red Herrings {E(tag)}">
<meta property="og:description" content="Windows and Linux. Runs on your machine, nothing leaves it. First Look cases free; a 30-day trial key by email.">
<meta property="og:url" content="https://redherrings.app/download.html">
<meta property="og:image" content="https://redherrings.app/img/og/download-832a6d07.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Download Red Herrings for Windows and Linux. Runs on your machine, nothing leaves it.">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:image" content="https://redherrings.app/img/og/download-832a6d07.png">
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Archivo:wdth,wght@100..125,500..900&family=Public+Sans:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600;800&display=swap">
<link rel="stylesheet" href="site.css">
<script type="application/ld+json">
{{"@context":"https://schema.org","@type":"SoftwareApplication","name":"Red Herrings","softwareVersion":"{E(tag.lstrip('v'))}","datePublished":"{E(date)}","operatingSystem":"Windows 10, Windows 11, Linux","applicationCategory":"EducationalApplication","offers":{{"@type":"Offer","price":"0","priceCurrency":"USD","description":"30-day free trial"}},"downloadUrl":"{DL}/{setup_name or 'RedHerrings-windows.zip'}","publisher":{{"@type":"Organization","name":"{E(PUBLISHER)}"}}}}
</script>
<style>
  .dl-head{{margin:8px 0 22px;text-align:center}}
  .dl-head h1{{font-size:clamp(30px,5vw,46px);letter-spacing:-.03em;line-height:1.1;margin:.2em 0 .3em;font-weight:800}}
  .dl-head .sub{{margin-bottom:18px}}
  .dl-ver{{display:inline-flex;align-items:center;justify-content:center;gap:10px;flex-wrap:wrap;font-size:15px;color:var(--muted)}}
  .dl-ver .dl-sep{{white-space:nowrap}}
  .dl-ver .chip{{font-weight:700}}
  .dl-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px;margin:18px 0 10px}}
  .dl-card{{border:1px solid var(--line,#e7e9ee);border-radius:16px;padding:22px 22px 18px;background:var(--panel,#fff)}}
  .dl-os{{font-size:22px;font-weight:800;letter-spacing:-.01em;margin-bottom:6px}}
  .dl-req{{color:var(--ink-2,#5b6472);font-size:14px;margin:0 0 14px}}
  .dl-card .btn{{display:inline-block;margin-bottom:14px}}
  .dl-sha{{display:flex;flex-direction:column;gap:4px;margin:0 0 10px}}
  .dl-shalabel{{font-size:11px;font-weight:700;letter-spacing:.06em;color:var(--faint)}}
  .dl-sha code{{font-size:12px;word-break:break-all;padding:8px 10px;border-radius:8px;background:var(--panel2,rgba(127,127,127,.08));display:block}}
  .dl-verify summary{{cursor:pointer;font-weight:600;font-size:14px}}
  .dl-verify pre{{margin:8px 0;padding:10px 12px;border-radius:8px;background:var(--panel2,rgba(127,127,127,.08));overflow:auto;font-size:12.5px}}
  .dl-verify p{{font-size:14px;color:var(--ink-2,#5b6472);margin:6px 0}}
  .dl-verify p{{overflow-wrap:anywhere}}
  .dl-hash{{font-size:12px;word-break:break-all}}
  .dl-signed{{font-size:14px;font-weight:600;color:#1c7a43;margin:10px 0 0}}
  .dl-lead{{margin:26px 0 0;padding:20px 22px;border:1px solid var(--line);border-radius:14px;background:var(--card);box-shadow:var(--shadow-sm)}}
  .dl-leadtext{{display:flex;flex-direction:column;gap:3px;margin-bottom:12px}}.dl-leadtext span{{color:var(--muted);font-size:14px;line-height:1.5}}
  .dl-leadrow{{display:flex;gap:10px;flex-wrap:wrap}}.dl-leadrow input[type=email]{{flex:1;min-width:220px;padding:11px 12px;border:1px solid var(--line);border-radius:10px;font:inherit;background:var(--card);color:var(--ink)}}
  .dl-kits{{display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin:0 0 14px}}
  .dl-kit{{text-align:left;display:flex;flex-direction:column;gap:5px;padding:13px 14px;border:1px solid var(--line);border-radius:12px;background:var(--paper);cursor:pointer;font:inherit;transition:border-color .15s ease,box-shadow .15s ease}}
  .dl-kit b{{font-size:14px;color:var(--ink)}}
  .dl-kit span{{font-size:12.5px;color:var(--muted);line-height:1.45}}
  .dl-kit:hover{{border-color:color-mix(in srgb,var(--accent) 40%,var(--line))}}
  .dl-kit.is-on{{border-color:var(--accent);box-shadow:inset 0 0 0 1px var(--accent),var(--shadow-sm)}}
  @media(max-width:640px){{.dl-kits{{grid-template-columns:1fr}}}}
  .dl-hp{{position:absolute;left:-9999px;top:-9999px;height:0}}
  .dl-leadout{{display:none;margin-top:10px;font-weight:600;font-size:14px}}.dl-leadout.ok{{display:block;color:var(--ok)}}.dl-leadout.bad{{display:block;color:var(--bad)}}
  .dl-row{{display:flex;gap:10px;flex-wrap:wrap}}
  .dl-trust{{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:14px;margin:26px 0}}
  .dl-trust div{{border-left:3px solid var(--accent,#E5382F);padding:4px 0 4px 14px;font-size:14px;color:var(--ink-2,#5b6472)}}
  .dl-trust strong{{display:block;color:var(--ink,#12151c);margin-bottom:2px}}
  .dl-notes{{border-top:1px solid var(--line,#e7e9ee);padding:14px 0}}
  .dl-notes summary{{cursor:pointer;font-size:17px}}
  .dl-notesbody{{padding:8px 0 4px 2px;font-size:15px;max-width:75ch}}
  .dl-notesbody h4{{margin:16px 0 6px;font-size:14px;letter-spacing:.04em;text-transform:uppercase;color:var(--faint)}}
  .dl-notesbody ul{{padding-left:20px}} .dl-notesbody li{{margin:6px 0}}
  .dl-muted{{color:var(--faint);font-weight:400;font-size:14px}}
  .dl-it{{margin:30px 0 10px;padding:18px 20px;border:1px solid var(--line,#e7e9ee);border-radius:14px;font-size:15px}}
</style>
</head>
<body>
<header></header>
<main class="wrap" id="main">
  <section>
    <div class="dl-head">
      <h1>Download Red Herrings</h1>
      <p class="sub">The desktop app runs entirely on your machine. Every <strong>First Look case runs free</strong> with no key or account, with the student portal and grading for up to five students per lab. A <strong>30-day trial key</strong> by email adds a medium and a hard case in each discipline.</p>
      <div class="dl-ver"><span class="chip">{E(tag)}</span></div>
    </div>

    <div class="dl-grid">{win_card}{lin_card}{mac_card}
    </div>

    <div class="dl-lead" id="dl-lead">
      <div class="dl-leadtext"><strong>Start your 30-day trial</strong><span>First Look is free for everyone, with the student portal, timed exams and analytics for up to five students per lab. The trial key adds a medium and a hard case in both forensics and incident response for 30 days. Enter your email and we'll send a key, no card. Tell us how you'll use it and we'll tailor the guide that comes with it. We'll also email you a week in and three days before the trial ends, each with an unsubscribe link.</span></div>
      <div class="dl-kits" role="radiogroup" aria-label="How you will use it, optional">
        <button type="button" class="dl-kit" data-kit="educator" role="radio" aria-checked="false"><b>I teach a class</b><span>A 14-week term plan with each case's cert topic (GCFE, GCFA and more), a grading walkthrough, and the import steps for Canvas, Blackboard, Moodle and D2L.</span></button>
        <button type="button" class="dl-kit" data-kit="team" role="radio" aria-checked="false"><b>I run a security team</b><span>A drill plan from First Look triage to a full intrusion, the MITRE ATT&amp;CK coverage map, and how to run scored exercises with integrity logging.</span></button>
        <button type="button" class="dl-kit" data-kit="learner" role="radio" aria-checked="false"><b>I'm learning on my own</b><span>A study pathway from First Look to a capstone, which tools to install and why, and a weekly cadence that fits around a job.</span></button>
      </div>
      <form class="dl-leadrow" id="dl-lead-form" novalidate>
        <input type="email" name="email" placeholder="you@work.email" autocomplete="email" aria-label="Email address" required>
        <input class="dl-hp" name="website" tabindex="-1" autocomplete="off" aria-hidden="true">
        <button class="btn" type="submit">Email me a trial key</button>
      </form>
      <div class="dl-leadout" role="status" aria-live="polite"></div>
    </div>

    <div class="dl-trust">
      <div><strong>Runs locally</strong>Generation and grading never leave your machine. The only network calls are license activation, an update check you opt into, and a trial-key request if you make one in the app. <a href="trust.html">Trust &amp; security</a></div>
      <div><strong>Verifiable</strong>Every release ships <a href="{DL}/SHA256SUMS.txt">SHA256SUMS.txt</a>. Certificates students earn can be checked at <a href="verify.html">verify</a>.</div>
      <div><strong>Then activate</strong>Buy a plan and paste the emailed key under <em>Settings &rarr; Licensing</em>. Air-gapped machines activate offline. <a href="/#pricing">See plans</a></div>
    </div>

    <div class="dl-it">
      <strong>Installing on a managed machine?</strong> Your IT team can {it_signed} The app needs no admin rights (the installer is per-user, and the portable zip unzips to a folder) and listens only on this computer unless you start it for a class with <code>RedHerrings run --host 0.0.0.0</code>; then other computers reach the student portal and nothing else. Full details on the <a href="trust.html">Trust &amp; security</a> page.
    </div>
  </section>
</main>
<script>
(function(){{
  var box=document.getElementById('dl-lead');if(!box)return;
  var f=document.getElementById('dl-lead-form');
  var out=box.querySelector('.dl-leadout'),btn=f.querySelector('button');
  var kits=box.querySelectorAll('.dl-kit'),sel=null;
  var plat=/Windows/i.test(navigator.userAgent)?'windows':/Linux/i.test(navigator.userAgent)?'linux':'';
  kits.forEach(function(k){{k.addEventListener('click',function(){{
    sel=k.getAttribute('data-kit');
    kits.forEach(function(x){{var on=x===k;x.classList.toggle('is-on',on);x.setAttribute('aria-checked',on?'true':'false');}});
    if(out.textContent){{out.className='dl-leadout';out.textContent='';}}
  }});}});
  f.addEventListener('submit',function(e){{
    e.preventDefault();
    var email=f.email.value.trim();
    if(!/^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$/.test(email)){{out.className='dl-leadout bad';out.textContent='Enter a valid email so we can send your key.';return;}}
    btn.disabled=true;
    fetch('https://account.redherrings.app/api/v1/trial',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{email:email,segment:sel||'',platform:plat,website:f.website.value}})}})
    .then(function(r){{if(!r.ok)throw 0;out.className='dl-leadout ok';out.textContent='Done. Your trial key is on its way to your inbox. Paste it in Settings, Licensing.';f.email.value='';var gd={{educator:'guide-educators.html',team:'guide-security-teams.html',learner:'guide-self-study.html'}}[sel];if(gd){{var a=document.createElement('a');a.href='/'+gd;a.textContent='Read your guide now';a.style.marginLeft='6px';out.appendChild(document.createTextNode(' '));out.appendChild(a);}}
      if(window.goatcounter&&goatcounter.count)goatcounter.count({{path:'trial-request'+(sel?'-'+sel:''),event:true}});}})
    .catch(function(){{out.className='dl-leadout bad';out.textContent='Could not send right now. Email sales@redherrings.app and we\\'ll set you up.';}})
    .finally(function(){{btn.disabled=false;}});
  }});
}})();
</script>
<footer></footer>
<script data-goatcounter="https://redherrings.goatcounter.com/count" async src="https://gc.zgo.at/count.v5.js" crossorigin="anonymous" integrity="sha384-atnOLvQb9t+jTSipvd75X2yginT4PjVbqDdlJAmxMm+wYElFmeR6EmLP5bYeoRVQ"></script>
<script src="nav.js" defer></script>
</body>
</html>
'''


def main():
    if os.path.basename(NOTES_MD).lower().startswith("changelog"):
        sys.exit(f"{NOTES_MD} is the internal engineering log; point RH_RELEASE_NOTES at RELEASE-NOTES.md")
    if not os.path.exists(NOTES_MD):
        sys.exit(f"RELEASE-NOTES.md not found at {NOTES_MD} (set RH_RELEASE_NOTES)")
    releases = fetch_releases()
    if not releases:
        sys.exit("no releases found")
    latest = releases[max(releases)]
    # Only versions that have actually shipped: a notes section for the next
    # release is committed before the release is cut and must not show.
    notes = sorted((e for e in parse_release_notes(NOTES_MD) if e[0] <= max(releases)),
                   key=lambda e: e[0], reverse=True)
    sums = fetch_sums(latest["tag"])
    mac_rel = mac_release(latest, releases)
    mac_sums = fetch_sums(mac_rel["tag"]) if mac_rel is not latest and mac_rel["assets"] else None
    out = os.path.join(ROOT, "download.html")
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(page(latest, releases, notes, sums, mac_sums))
    print(f"wrote download.html: {latest['tag']} ({latest['date']}), {len(notes)} release-notes entries, sums={'yes' if sums else 'no'}, signed={bool(SIGNED_SINCE) and max(releases) >= vt(SIGNED_SINCE)}")
    # Keep the homepage's version mention in sync.
    idx = os.path.join(ROOT, "index.html")
    s = open(idx, encoding="utf-8").read()
    s2 = re.sub(r'(<strong data-dl-version>)[^<]*(</strong>)', rf'\g<1>{E(latest["tag"])}\g<2>', s)
    # Keep the SoftwareApplication structured data on the home page in step.
    s2 = re.sub(r'("softwareVersion": ")[^"]*(")', rf'\g<1>{E(latest["tag"].lstrip("v"))}\g<2>', s2)
    # Keep the homepage "Download for Windows" button pointed at the current
    # installer (the <a> marked data-dl-winsetup), so it never rots to a stale
    # version. If no installer shipped this release, fall back to the zip.
    setup_name = next((a for a in latest["assets"] if a.startswith("RedHerrings-Setup-") and a.endswith(".exe")), None)
    win_href = (f"https://github.com/{REPO}/releases/download/{latest['tag']}/{setup_name}"
                if setup_name
                else f"https://github.com/{REPO}/releases/download/{latest['tag']}/RedHerrings-windows.zip")
    s2 = re.sub(r'(<a class="btn" href=")[^"]*(" data-dl-winsetup)', rf'\g<1>{E(win_href)}\g<2>', s2)
    if s2 != s:
        open(idx, "w", encoding="utf-8").write(s2); print("index.html version updated")


if __name__ == "__main__":
    main()
