#!/usr/bin/env python3
"""Rebuild the blog: magazine index + transform the 8 article pages.

Index: featured (newest) + image-left media cards (cover, category pill, title,
dek, date / reading time).
Articles: strong H1, lede, then a wide branded cover band, refined body typography,
related posts. No author, date, category label, or comments on the article
itself (owner's instruction); the index carries category/date/reading-time.
"""
import os
import re

ROOT = os.path.dirname(os.path.abspath(__file__))
BLOG = os.path.join(ROOT, "blog")

# newest -> oldest
POSTS = [
    dict(slug="tls-certificates-in-a-packet-capture", cls="c-network", cat="Network forensics",
         date="November 28, 2026", read="7 min read",
         title="Read TLS certificates from a packet capture with Wireshark and tshark",
         dek="TLS 1.2 sends the server's certificate chain in the clear and TLS 1.3 encrypts it. Pull the fields with tshark and learn which ones say anything about a C2 server."),
    dict(slug="volatility-windows-dlls-drivers-dlllist-modules", cls="c-tool", cat="Tool guide",
         date="November 28, 2026", read="7 min read",
         title="Loaded DLLs and drivers in Volatility 3: dlllist, modules and ldrmodules",
         dek="List a memory image's DLLs and drivers with Volatility 3, then check each one's folder, SizeOfImage and TimeDateStamp against the build it claims to be."),
    dict(slug="windows-defender-operational-log-forensics", cls="c-windows", cat="Windows forensics",
         date="November 28, 2026", read="7 min read",
         title="Windows Defender's Operational log: detections, updates and protection off",
         dek="Defender's own event log records what it caught, which signatures it had, when it scanned and when someone turned it off. Where it lives and how to read it."),
    dict(slug="android-contacts2-db-forensics", cls="c-mobile", cat="Mobile forensics",
         date="November 28, 2026", read="7 min read",
         title="Android contacts2.db forensics: building a contact list from raw_contacts",
         dek="Where Android keeps the address book, how raw_contacts, data and mimetypes join into a contact list, what the deleted flag and timestamps mean, and Google's groups."),
    dict(slug="linux-login-forensics-last-lastb-lastlog-utmpdump", cls="c-tool", cat="Tool guide",
         date="November 28, 2026", read="7 min read",
         title="Linux login forensics: last, lastb, lastlog and utmpdump",
         dek="Read wtmp, btmp and lastlog with the tools already on the box: sessions and their ends, failed SSH logins, each account's last login, and the records that don't match auth.log."),
    dict(slug="group-policy-operational-log-forensics", cls="c-windows", cat="Windows forensics",
         date="November 28, 2026", read="6 min read",
         title="The Group Policy Operational log: a domain member's heartbeat",
         dek="Every boot, sign-in and background refresh, with the domain controller it reached and the GPOs it applied. Read it for uptime, network location and policy changes."),
    dict(slug="ios-photos-sqlite-knowledgec-ileapp", cls="c-mobile", cat="Mobile forensics",
         date="November 28, 2026", read="5 min read",
         title="iOS 17 Photos.sqlite and knowledgeC.db: photos, places and app usage",
         dek="Query the photo library for when, where and whether it was deleted, read /app/usage for which app was on screen, decode Cocoa seconds correctly, and confirm it in iLEAPP."),
    dict(slug="soc-analyst-onboarding-hands-on-labs", cls="c-secops", cat="Security operations",
         date="November 7, 2026", read="6 min read",
         title="How to run a SOC analyst onboarding program with hands-on labs",
         dek="New analysts learn the queue by working it. Give each hire their own graded EDR and SIEM incidents, ramp from a first alert to a scoped intrusion, and measure readiness instead of guessing it."),
    dict(slug="blue-team-ctf-analysts-cant-google", cls="c-secops", cat="Security operations",
         date="November 7, 2026", read="5 min read",
         title="Build a blue-team CTF your analysts can't Google the answers to",
         dek="A shared CTF leaks the moment the first team solves it. Per-seed cases give every analyst their own flags, computed from their own evidence, so the only path to an answer is through the work."),
    dict(slug="white-label-dfir-training-resell-cases", cls="c-buying", cat="Buying guide",
         date="November 7, 2026", read="6 min read",
         title="White-label DFIR training: author and resell your own cases",
         dek="Run the whole platform under your own brand, write cases in the visual editor, and resell them as packs. One Pro license, unlimited participants, nothing to host."),
    dict(slug="air-gapped-forensics-training-no-cloud", cls="c-secops", cat="Security operations",
         date="November 7, 2026", read="6 min read",
         title="Hands-on forensics training in an air-gapped facility: no cloud, no account, no egress",
         dek="A cyber range needs the internet. Red Herrings generates every case on the analyst's own machine, activates offline, and never sends student work anywhere, so training runs inside a secure facility."),
    dict(slug="cyber-range-vs-generated-cases-cost", cls="c-buying", cat="Buying guide",
         date="November 7, 2026", read="6 min read",
         title="Cyber range vs generated cases: what actually fits a training budget",
         dek="A cyber range rents you one shared cloud lab by the seat. Generated cases give every learner their own, run on hardware you already have, and cost the same for ten learners or a hundred."),
    dict(slug="digital-forensics-lab-platform-buyers-guide", cls="c-buying", cat="Buying guide",
         date="November 7, 2026", read="7 min read",
         title="What to look for in a digital forensics lab platform: a buyer's guide",
         dek="Seven questions to ask before you buy a DFIR training platform: realistic evidence, a trustworthy answer key, anti-cheating, LMS grading, offline operation, cert alignment, and total cost at your size."),
    dict(slug="how-to-grade-a-digital-forensics-lab", cls="c-course", cat="Course design",
         date="October 17, 2026", read="5 min read",
         title="How to grade a digital forensics lab fairly",
         dek="Tolerate hash case, time zones and whitespace, give parts credit for parts, keep a human on the prose, show the reason on every score, and make a copied answer a wrong one."),
    dict(slug="prefetch-forensics-pecmd-walkthrough", cls="c-tool", cat="Tool guide",
         date="October 17, 2026", read="5 min read",
         title="Windows Prefetch forensics: a PECmd walkthrough",
         dek="What a Prefetch file records, how to parse the folder to CSV with PECmd, and the misreads that cost marks: first run vs file creation, disabled Prefetch, the hash in the filename."),
    dict(slug="build-a-digital-forensics-course-syllabus", cls="c-course", cat="Course design",
         date="October 17, 2026", read="5 min read",
         title="How to build a digital forensics course syllabus",
         dek="The week-by-week logic from a single-artifact First Look to a multi-artifact capstone, why memory and network come late, the assessment mix, and what to do in week one."),
    dict(slug="chain-of-custody-in-the-classroom", cls="c-course", cat="Course design",
         date="October 17, 2026", read="5 min read",
         title="Teaching chain of custody in the forensics classroom",
         dek="Make custody a habit from the first lab: the fields that matter, hashing on receipt as the first row, how to grade the form, and the mistakes students make every term."),
    dict(slug="incident-response-tabletop-vs-hands-on-exercise", cls="c-ir", cat="Incident response",
         date="October 17, 2026", read="5 min read",
         title="Incident response tabletop vs. hands-on exercise: what each measures",
         dek="A tabletop measures decisions and communication; a hands-on exercise on EDR and SIEM evidence measures analysis and the containment call. How to run both in a term and score each."),
    dict(slug="wireshark-for-beginners-packet-capture-basics", cls="c-tool", cat="Tool guide",
         date="October 17, 2026", read="5 min read",
         title="Wireshark for beginners: packet capture basics",
         dek="Fix the clock, write display filters, read Conversations before packets, follow the stream, export objects, learn the DNS and HTTP columns, and save a filtered subset."),
    dict(slug="whats-new-student-portal-certificates", cls="c-course", cat="Product update",
         date="October 5, 2026", read="4 min read",
         title="What's new: an account portal, certificates, and dozens more cases",
         dek="A self-serve account portal, printable certificates and badges, student and veteran pricing, and a library now dozens of cases strong across digital forensics and incident response."),
    dict(slug="autopsy-disk-image-analysis-walkthrough", cls="c-tool", cat="Tool guide", nodate=True,
         date="October 3, 2026", read="6 min read",
         title="Analyze a disk image in Autopsy: a beginner's walkthrough",
         dek="Open a disk image in Autopsy, run the right ingest modules, and find the artifacts that answer the question. A walkthrough for students new to DFIR."),
    dict(slug="registry-explorer-windows-registry-forensics", cls="c-tool", cat="Tool guide", nodate=True,
         date="October 3, 2026", read="5 min read",
         title="Read the Windows registry with Registry Explorer",
         dek="Load a hive in Registry Explorer, use the forensic bookmarks, and read the keys that show USB use, program execution and persistence."),
    dict(slug="evtxecmd-windows-event-log-timeline", cls="c-tool", cat="Tool guide", nodate=True,
         date="October 3, 2026", read="5 min read",
         title="Turn Windows event logs into a timeline with EvtxECmd",
         dek="Parse Windows .evtx logs into a clean CSV with EvtxECmd, open them in Timeline Explorer, and read the Event IDs that matter."),
    dict(slug="volatility-3-memory-forensics-getting-started", cls="c-tool", cat="Tool guide", nodate=True,
         date="October 3, 2026", read="6 min read",
         title="Getting started with memory forensics in Volatility 3",
         dek="Install Volatility 3, list processes, follow them to network connections and command lines, and spot injected code in a memory image."),
    dict(slug="ios-imessage-forensics-cocoa-time", cls="c-mobile", cat="Mobile forensics",
         date="October 2, 2026", read="7 min read",
         title="Reading an iPhone sms.db: the iMessage joins and the Cocoa-time trap",
         dek="Join message, handle, chat and chat_message_join into a real thread, then decode Apple Cocoa time (nanoseconds since 2001) the way that trips students up."),
    dict(slug="detect-lateral-movement-windows-event-logs", cls="c-windows", cat="Windows forensics",
         date="October 2, 2026", read="7 min read",
         title="Detecting lateral movement in Windows event logs: the 4624 to 4688 pivot",
         dek="Match a remote logon to the processes it spawned by logon session, read subject against target correctly, and trace an attacker host to host."),
    dict(slug="gcfe-windows-forensics-practice-labs", cls="c-windows", cat="Windows forensics",
         date="October 2, 2026", read="5 min read",
         title="GCFE practice: a different Windows forensics case for every student",
         dek="Registry, prefetch, USB history and event logs: one authored case becomes a per-student Windows box with a verified answer key."),
    dict(slug="incident-response-exercise-edr-siem", cls="c-ir", cat="Incident response",
         date="October 2, 2026", read="6 min read",
         title="Run an incident response exercise from real EDR and SIEM evidence",
         dek="Work an IR case from the responder's own tooling, mapped to MITRE ATT&amp;CK and the NIST 800-61 phases, with time pressure built in."),
    dict(slug="teaching-mitre-attack-hands-on", cls="c-threat", cat="Threat-informed teaching",
         date="October 2, 2026", read="5 min read",
         title="Teach MITRE ATT&amp;CK with hands-on labs, not slides",
         dek="ATT&amp;CK-tagged cases make a technique something you find in the evidence and detect, not a cell to memorize on a chart."),
    dict(slug="detect-c2-beaconing-packet-capture", cls="c-network", cat="Network forensics",
         date="October 2, 2026", read="5 min read",
         title="Spotting C2 beaconing in a packet capture",
         dek="Teach students to read a PCAP by timing (interval, jitter and payload), follow the stream, and tell the beacon from benign noise."),
    dict(slug="dfir-learning-pathways-first-look-to-capstone", cls="c-course", cat="Course design",
         date="October 2, 2026", read="5 min read",
         title="From first look to capstone: building a DFIR learning pathway",
         dek="Sequence a course from a First Look on-ramp up the difficulty ladder to a cert-prep capstone, with guided mode easing beginners in."),
    dict(slug="forensics-exam-students-cant-copy", cls="c-exam", cat="Exam integrity",
         date="October 1, 2026", read="5 min read",
         title="Run a copy-resistant forensics exam",
         dek="Why shared evidence makes copying inevitable, and how per-student cases make most copied answers wrong, with answers in the browser and grades in your LMS."),
]

BY_SLUG = {p["slug"]: p for p in POSTS}


def read(slug):
    with open(os.path.join(BLOG, slug + ".html")) as fh:
        return fh.read()


def write(slug, s):
    with open(os.path.join(BLOG, slug + ".html"), "w") as fh:
        fh.write(s)


# Pull the shared header + footer straight from an existing page so they stay
# byte-identical to the rest of the site.
_src = read("detect-c2-beaconing-packet-capture")
HEADER = "<header>" + _src.split("<header>", 1)[1].split("</header>", 1)[0] + "</header>"
FOOTER = "<footer>" + _src.split("<footer>", 1)[1].split("</footer>", 1)[0] + "</footer>"
TAIL = _src.split("</footer>", 1)[1]  # goatcounter + theme.js + </body></html>

FONTS = ('<link rel="preconnect" href="https://fonts.googleapis.com">'
         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?'
         'family=Archivo:wdth,wght@100..125,500..900&family=Public+Sans:wght@400;500;600;700'
         '&family=JetBrains+Mono:wght@400;600;800&display=swap">')
ICON = ('<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=%27http://www.w3.org/2000/svg%27 '
        'viewBox=%270 0 64 64%27%3E%3Cpath fill=%27%23E5382F%27 d=%27M6 32c9-11 20-16 30-16 4 0 8 3 12 9 '
        '3-3 8.5-9.5 14.25-13.25C58.38 18.12 55.69 25.81 54.44 32c1.25 6.19 3.94 13.87 7.81 20.25C56.5 48.5 '
        '51 42 48 39c-4 6-8 9-12 9-10 0-21-5-30-16z%27/%3E%3C/svg%3E">')


def card(p, featured=False):
    img = f'../img/blog/{p["slug"]}.svg'
    href = f'{p["slug"]}.html'
    meta = f'<span class="cat {p["cls"]}">{p["cat"]}</span>'
    if featured:
        return f'''      <a class="feat" href="{href}" data-cat="{p["cat"]}">
        <div class="cover"><img src="{img}" alt="" width="1600" height="1000"></div>
        <div>
          <div class="meta-top">{meta}</div>
          <h2>{p["title"]}</h2>
          <p>{p["dek"]}</p>
          <span class="more">Read the post &rarr;</span>
        </div>
      </a>'''
    return f'''      <a class="pcard" href="{href}" data-cat="{p["cat"]}">
        <div class="cover"><img src="{img}" alt="" width="1600" height="1000" loading="lazy" decoding="async"></div>
        <div>
          <div class="meta-top">{meta}</div>
          <h3>{p["title"]}</h3>
          <p>{p["dek"]}</p>
        </div>
      </a>'''


def sidebar():
    # category order by first appearance, with per-category count and color dot
    order, counts, cls = [], {}, {}
    for p in POSTS:
        c = p["cat"]
        if c not in counts:
            order.append(c); cls[c] = p["cls"]
        counts[c] = counts.get(c, 0) + 1
    btns = [f'<button class="catf active" data-cat="all">All posts<span class="cct">{len(POSTS)}</span></button>']
    for c in order:
        btns.append(f'<button class="catf" data-cat="{c}"><span class="cdot {cls[c]}"></span>{c}'
                    f'<span class="cct">{counts[c]}</span></button>')
    return ('    <aside class="blog-aside">\n'
            '      <div class="aside-card">\n'
            '        <h4>Browse by category</h4>\n        '
            + "\n        ".join(btns) +
            '\n      </div>\n    </aside>')


FILTER_JS = '''<script>
(function(){
  var cards=[].slice.call(document.querySelectorAll('.feat,.pcard'));
  var btns=[].slice.call(document.querySelectorAll('.catf'));
  var empty=document.querySelector('.noposts');
  btns.forEach(function(b){
    b.addEventListener('click',function(){
      btns.forEach(function(x){x.classList.remove('active');});
      b.classList.add('active');
      var c=b.getAttribute('data-cat'),shown=0;
      cards.forEach(function(card){
        var m=(c==='all'||card.getAttribute('data-cat')===c);
        card.hidden=!m; if(m)shown++;
      });
      if(empty)empty.hidden=shown>0;
    });
  });
})();
</script>'''


def build_index():
    import random
    import datetime
    display = list(POSTS)
    random.Random(7).shuffle(display)  # mix categories, stable per build
    # The newest posts (every post with the latest date) lead, in POSTS order, the first one
    # featured; the rest keep the shuffled order.
    when = lambda p: datetime.datetime.strptime(p["date"], "%B %d, %Y")
    newest = max(when(p) for p in POSTS)
    pinned = [p for p in POSTS if when(p) == newest]
    display = pinned + [p for p in display if p not in pinned]
    feat = card(display[0], featured=True)
    rest = "\n".join(card(p) for p in display[1:])
    head = f'''<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Blog | Red Herrings</title>
<meta name="description" content="Teaching notes and product updates from Red Herrings: running hands-on digital forensics and incident response labs and exams that stay honest.">
<link rel="canonical" href="https://redherrings.app/blog/">
<meta name="robots" content="index,follow">
<meta name="theme-color" content="#E5382F">
<meta property="og:type" content="website">
<meta property="og:site_name" content="Red Herrings">
<meta property="og:url" content="https://redherrings.app/blog/">
<meta property="og:title" content="Red Herrings blog: DFIR teaching notes">
<meta property="og:description" content="Teaching notes on running hands-on digital forensics and incident response labs and exams that stay honest.">
<meta property="og:image" content="https://redherrings.app/img/og-2026-10b.png">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:image:alt" content="Red Herrings: randomized digital forensics and incident-response labs for the classroom.">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="Red Herrings blog: DFIR teaching notes">
<meta name="twitter:description" content="Teaching notes on running hands-on digital forensics and incident response labs and exams that stay honest.">
<meta name="twitter:image" content="https://redherrings.app/img/og-2026-10b.png">
{ICON}
{FONTS}
<link rel="stylesheet" href="../site.css">
<link rel="stylesheet" href="../blog.css">
</head>
<body>
{HEADER}

<main class="wrap" id="main">
  <div class="blog-head">
    <div class="crumb"><a href="/">Home</a> / Blog</div>
    <h1>Teaching notes</h1>
    <p>Notes on running hands-on digital forensics and incident response labs and exams that stay honest.</p>
  </div>

  <div class="blog-layout">
    <div class="blog-main">
{feat}
      <div class="posts">
{rest}
      </div>
      <p class="noposts" hidden>No posts in this category yet.</p>
    </div>
{sidebar()}
  </div>
</main>

{FILTER_JS}

{FOOTER}
{TAIL}'''
    write("index", head)
    print("rebuilt index.html")


def related_block(slug):
    i = next(k for k, p in enumerate(POSTS) if p["slug"] == slug)
    picks = [POSTS[(i + j) % len(POSTS)] for j in (1, 2, 3)]
    cards = []
    for p in picks:
        cards.append(f'''      <a class="rel" href="{p["slug"]}.html">
        <div class="cover"><img src="../img/blog/{p["slug"]}.svg" alt="" width="1600" height="1000" loading="lazy" decoding="async"></div>
        <span class="cat {p["cls"]}">{p["cat"]}</span>
        <h3>{p["title"]}</h3>
      </a>''')
    return ('    <section class="related">\n'
            '      <h2>More teaching notes</h2>\n'
            '      <div class="rel-grid">\n'
            + "\n".join(cards) +
            '\n      </div>\n    </section>')


def transform_post(slug):
    s = read(slug)
    p = BY_SLUG[slug]

    # Already in final form (new posts are written finished; old posts were
    # transformed on a previous run). Skip so the build stays rerunnable.
    if 'class="post-cover"' in s:
        return

    # 1) add blog.css after site.css
    if "../blog.css" not in s:
        s = s.replace('<link rel="stylesheet" href="../site.css">',
                      '<link rel="stylesheet" href="../site.css">\n<link rel="stylesheet" href="../blog.css">', 1)

    # 2) drop the per-post inline <style> block (blog.css owns it now)
    s = re.sub(r'\n<style>.*?</style>', '', s, count=1, flags=re.S)

    # 3) rewrite the article header (pagehead -> h1 + lede + cover, no byline/crumb-category)
    m = re.search(r'<div class="pagehead".*?<h1>(?P<h1>.*?)</h1>\s*'
                  r'<p class="lede">(?P<lede>.*?)</p>\s*</div>', s, flags=re.S)
    if not m:
        raise SystemExit(f"[{slug}] could not match pagehead block")
    h1 = m.group("h1").strip()
    lede = m.group("lede").strip()
    new_head = (
        f'<nav class="post-crumb"><a href="/">Home</a> / <a href="index.html">Blog</a></nav>\n'
        f'    <header class="post-head"><h1>{h1}</h1></header>\n'
        f'    <p class="lede">{lede}</p>\n'
        f'    <div class="post-cover"><img src="../img/blog/{slug}.svg" alt="" width="1600" height="1000"></div>'
    )
    s = s[:m.start()] + new_head + s[m.end():]

    # 4) insert related block before </article>
    if 'class="related"' not in s:
        s = s.replace('  </article>', related_block(slug) + '\n  </article>', 1)

    write(slug, s)
    print(f"transformed {slug}.html")


def main():
    build_index()
    for p in POSTS:
        transform_post(p["slug"])


if __name__ == "__main__":
    main()
