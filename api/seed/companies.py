"""Seed the target-company list.

Every ats_token below was verified on 2026-06-12 by hitting the live public
ATS endpoint and confirming a non-empty job board (see api/seed/_verify notes
in git history). Companies whose careers site runs a proprietary / login-walled ATS with no
public JSON board are set ats_name='jsearch_company': the per-company ATS loop
skips them (no parser), and scan/search_runner.py's company sweep pulls their
roles in via one employer-scoped JSearch query each (capped + round-robined by
day). ats_name='manual' remains reserved for context-only, never-scanned rows.

Token formats by ATS:
  greenhouse      : board slug                 -> boards-api.greenhouse.io/.../{slug}
  ashby           : org slug                   -> api.ashbyhq.com/posting-api/job-board/{slug}
  lever           : org slug                   -> api.lever.co/v0/postings/{slug}
  workday         : "{tenant}:{dc}:{site}"     -> {tenant}.{dc}.myworkdayjobs.com/...
  amazon          : token unused (single employer) -> amazon.jobs search.json
  jsearch_company : token unused (query uses the company name) -> search_runner
                    company sweep (The Muse company filter; JSearch fallback)

Tiering follows the dashboard rubric: commercial-first, $200K+ TC floor,
product-not-program, WLB-weighted.
  A = strong commercial fit, on-target comp, clear domain match — apply first.
  B = strong swing with one tradeoff (comp ceiling, WLB, or stage risk).
  C = lifestyle / passion / early-stage / below-floor bet.
The `domain` tag in notes is advisory; Claude re-derives domain per role at scan time.
"""
from sqlalchemy import select
from db import SessionLocal, Company

# (name, tier, ats_name, ats_token, careers_url, notes)
SEED = [
    # ════════════════════════════════════════════════════════════════════
    # DASHBOARD TARGETS — the original master-plan board
    # ════════════════════════════════════════════════════════════════════
    # ── Tier A ───────────────────────────────────────────────
    ("Samsara",            "A", "greenhouse", "samsara",        "https://www.samsara.com/company/careers", "SCM&Twins/Hardware · fleet IoT · the anchor target"),
    ("Databricks",         "A", "greenhouse", "databricks",     "https://www.databricks.com/company/careers", "AI&Data · Berkeley-founded, strongest Haas pipeline"),
    ("Rivian",             "A", "jsearch_company", None,             "https://careers.rivian.com",
        "Hardware/EV · Rivian uses iCIMS (no public Greenhouse/Lever/Ashby/Workday board); manual add."),
    ("NVIDIA",             "A", "workday",    "nvidia:wd5:NVIDIAExternalCareerSite", "https://www.nvidia.com/en-us/about-nvidia/careers/", "AI&Data · ~2000 reqs; Workday caps at 250/scan"),
    ("Microsoft",          "A", "jsearch_company", None,             "https://careers.microsoft.com",
        "Cloud/SCM · proprietary career site, not public Workday/Greenhouse; manual add (Aspire MBA PM track)."),
    ("Apple",              "A", "jsearch_company", None,             "https://jobs.apple.com",
        "Hardware · proprietary in-house ATS, no public JSON board; manual add (EPM roles want ME degrees)."),
    # ── Tier B ───────────────────────────────────────────────
    ("Mercury",            "B", "greenhouse", "mercury",        "https://mercury.com/jobs", "Finance · CORRECTED 2026-06-12: was empty on Ashby, live on Greenhouse"),
    ("Celonis",            "B", "greenhouse", "celonis",        "https://www.celonis.com/careers/", "SCM&Twins · process mining over SAP data — your EWM/TM background is their GTM profile"),
    ("Procore",            "B", "workday",    "procore:wd12:Procore_External_Careers", "https://careers.procore.com", "Platform/SCM · construction tech"),
    ("Waymo",              "B", "greenhouse", "waymo",          "https://waymo.com/careers/", "Hardware/Mobility · AV"),
    ("Google Cloud",       "B", "jsearch_company", None,             "https://careers.google.com",
        "Cloud/AI · proprietary in-house ATS, no public board; manual add."),
    ("Meta Reality Labs",  "B", "jsearch_company", None,             "https://www.metacareers.com",
        "Hardware/AR · proprietary in-house ATS, no public board; manual add."),
    # ── Tier C ───────────────────────────────────────────────
    ("onX Maps",           "C", "greenhouse", "onxmaps",        "https://www.onxmaps.com/careers", "Outdoor · you're the user (trail/offroad mapping)"),
    ("Oura",               "C", "greenhouse", "oura",           "https://ouraring.com/careers", "Wearables/Athlete · you're the user"),
    ("Strava",             "C", "ashby",      "strava",         "https://www.strava.com/careers", "Athlete · you're the user (runner/cyclist)"),
    ("Sonos",              "C", "workday",    "sonos:wd1:Sonos", "https://www.sonos.com/careers", "Hardware/Audio"),
    ("Boston Dynamics",    "C", "workday",    "bostondynamics:wd1:Boston_Dynamics", "https://bostondynamics.com/careers/", "Hardware/Robotics"),
    ("WHOOP",              "C", "lever",      "whoop",          "https://www.whoop.com/careers/", "Wearables/Athlete · you're the user"),

    # ════════════════════════════════════════════════════════════════════
    # EXPANDED TARGETS — fitting companies surfaced 2026-06-12, all boards
    # verified live. Grouped by the priority domain they map to.
    # ════════════════════════════════════════════════════════════════════

    # ── SCM & Digital Twins / Fleet (your core background) ────────────────
    ("Motive",             "A", "greenhouse", "gomotive",       "https://gomotive.com/company/careers/", "SCM&Twins/Hardware · DIRECT Samsara competitor (fleet IoT) — your sharpest new fit"),
    ("Flexport",           "A", "greenhouse", "flexport",       "https://www.flexport.com/careers/", "SCM&Twins · freight + shipment digital twins; dashboard-named SCM target"),
    ("project44",          "B", "greenhouse", "project44",      "https://www.project44.com/careers", "SCM&Twins · supply-chain visibility platform"),
    ("FourKites",          "B", "greenhouse", "fourkites",      "https://www.fourkites.com/careers/", "SCM&Twins · real-time supply-chain visibility"),
    ("Anaplan",            "C", "greenhouse", "anaplan",        "https://www.anaplan.com/company/careers/", "SCM&Twins · connected planning"),

    # ── AI & Data ─────────────────────────────────────────────────────────
    ("Scale AI",           "B", "greenhouse", "scaleai",        "https://scale.com/careers", "AI&Data · data infra for ML; dashboard-named"),
    ("OpenAI",             "B", "ashby",      "openai",         "https://openai.com/careers/", "AI&Data · frontier lab; tradeoff: brutal WLB"),
    ("Anthropic",          "B", "greenhouse", "anthropic",      "https://www.anthropic.com/careers", "AI&Data · frontier lab; tradeoff: WLB/intensity"),
    ("dbt Labs",           "B", "greenhouse", "fivetran",       "https://www.getdbt.com/about-us/careers", "AI&Data · merged into Fivetran (2026); their board IS Fivetran's greenhouse now — getdbt.com/careers links straight to fivetran.com job ids (2026-09-21)"),
    ("Glean",              "B", "greenhouse", "gleanwork",      "https://www.glean.com/careers", "AI&Data · enterprise AI search"),
    ("Fivetran",           "B", "greenhouse", "fivetran",       "https://www.fivetran.com/careers", "AI&Data · data integration/ELT"),
    ("Sigma Computing",    "C", "greenhouse", "sigmacomputing", "https://www.sigmacomputing.com/careers", "AI&Data · cloud BI"),
    ("Perplexity",         "C", "ashby",      "perplexity",     "https://www.perplexity.ai/hub/careers", "AI&Data · AI search; early-stage risk"),
    ("Cohere",             "C", "ashby",      "cohere",         "https://cohere.com/careers", "AI&Data · enterprise LLMs"),
    ("Physical Intelligence","C","ashby",     "physicalintelligence", "https://www.physicalintelligence.company/", "AI&Data/Hardware · robot foundation models; very early"),

    # ── Hardware / Robotics / Mobility ───────────────────────────────────
    ("Figure",             "B", "greenhouse", "figureai",       "https://www.figure.ai/careers", "Hardware/Robotics · humanoids; dashboard-named"),
    ("Zipline",            "B", "greenhouse", "flyzipline",     "https://www.flyzipline.com/careers", "Hardware/Logistics · autonomous drone delivery; dashboard-named"),
    ("Skydio",             "B", "ashby",      "skydio",         "https://www.skydio.com/careers", "Hardware · autonomous drones"),
    ("Verkada",            "B", "greenhouse", "verkada",        "https://www.verkada.com/careers/", "Hardware/IoT · physical security; commercial product PM heavy"),
    ("Zoox",               "B", "lever",      "zoox",           "https://zoox.com/careers", "Hardware/Mobility · AV (Amazon)"),
    ("Aurora",             "B", "ashby",      "aurora-operations-inc", "https://aurora.tech/careers", "Hardware/Mobility · autonomous trucking. Ashby slug is the legal entity, not the brand — unguessable from the name (2026-09-21)"),
    ("Nuro",               "C", "greenhouse", "nuro",           "https://www.nuro.ai/careers", "Hardware/Mobility · autonomous delivery"),
    ("Lucid Motors",       "C", "greenhouse", "lucidmotors",    "https://www.lucidmotors.com/careers", "Hardware/EV · secondary EV pick behind Rivian"),
    ("Carbon Robotics",    "C", "greenhouse", "carbonrobotics", "https://carbonrobotics.com/careers", "Hardware/Robotics · ag automation"),
    ("Path Robotics",      "C", "greenhouse", "pathrobotics",   "https://www.path-robotics.com/careers", "Hardware/Robotics · autonomous welding"),
    ("Agility Robotics",   "C", "greenhouse", "agilityrobotics","https://www.agilityrobotics.com/careers", "Hardware/Robotics · humanoid logistics"),
    ("Apptronik",          "C", "greenhouse", "apptronik",      "https://apptronik.com/careers", "Hardware/Robotics · humanoids"),
    ("Collaborative Robotics","C","ashby",    "cobot",          "https://www.collaborativerobotics.com/careers", "Hardware/Robotics · cobots; early-stage"),
    ("Formlabs",           "C", "greenhouse", "formlabs",       "https://careers.formlabs.com/", "Hardware · 3D printing"),
    ("Markforged",         "C", "greenhouse", "markforged",     "https://markforged.com/careers", "Hardware · industrial 3D printing"),

    # ── Athlete / Outdoor (you're the user — passion bets) ───────────────
    ("Peloton",            "C", "greenhouse", "peloton",        "https://www.onepeloton.com/careers", "Athlete/Hardware · connected fitness"),
    ("Zwift",              "C", "greenhouse", "zwift",          "https://www.zwift.com/careers", "Athlete · indoor cycling/running; you're the user"),
    ("AllTrails",          "C", "lever",      "alltrails",      "https://www.alltrails.com/careers", "Outdoor · trail app; you're the user (thin board — watch for openings)"),

    # ── Finance / Fintech (optional wedge) ───────────────────────────────
    ("Stripe",             "B", "greenhouse", "stripe",         "https://stripe.com/jobs", "Finance/Platform · payments infra"),
    ("Plaid",              "B", "ashby",      "plaid",          "https://plaid.com/careers/", "Finance · fintech data network"),
    ("Ramp",               "B", "ashby",      "ramp",           "https://ramp.com/careers", "Finance · spend management; fast-growing"),
    ("Brex",               "C", "greenhouse", "brex",           "https://www.brex.com/careers", "Finance · corporate cards/spend"),
    ("Affirm",             "C", "greenhouse", "affirm",         "https://www.affirm.com/careers", "Finance · BNPL"),
    ("Robinhood",          "C", "greenhouse", "robinhood",      "https://careers.robinhood.com", "Finance · retail brokerage"),

    # ── Platform / Product-craft ─────────────────────────────────────────
    ("Notion",             "B", "ashby",      "notion",         "https://www.notion.so/careers", "Platform/Venture · product-craft brand"),
    ("Figma",              "B", "greenhouse", "figma",          "https://www.figma.com/careers/", "Platform/Venture · product-craft brand"),
    ("Vercel",             "C", "greenhouse", "vercel",         "https://vercel.com/careers", "Platform · frontend cloud/devtools"),

    # ════════════════════════════════════════════════════════════════════
    # DISCOVERY ROUND 2 — fitting companies beyond the original board,
    # surfaced 2026-06-12 from APM/MBA-internship programs + domain search.
    # All boards verified live. Many run formal APM/product internships.
    # ════════════════════════════════════════════════════════════════════
    # ── Bullseye new fits (SCM+hardware / athlete / fintech APM) ─────────
    ("Locus Robotics",     "B", "greenhouse", "locusrobotics",  "https://locusrobotics.com/careers/", "SCM&Twins/Hardware · warehouse fulfillment robots — your SCM + embedded fit"),
    ("Eight Sleep",        "B", "ashby",      "eightsleep",     "https://www.eightsleep.com/careers/", "Athlete/Hardware · sleep & recovery; you're the target user"),
    ("Wayve",              "B", "greenhouse", "wayve",          "https://wayve.ai/careers/", "Hardware/AI · embodied AI for driving"),
    ("Sierra",             "B", "ashby",      "sierra",         "https://sierra.ai/careers", "AI&Data · frontier conversational-AI agents (Bret Taylor)"),
    ("Coinbase",           "B", "greenhouse", "coinbase",       "https://www.coinbase.com/careers", "Finance · crypto platform; formal APM program"),
    ("Instacart",          "B", "greenhouse", "instacart",      "https://instacart.careers/", "SCM/Platform · grocery logistics; APM program"),
    ("Airbnb",             "B", "greenhouse", "airbnb",         "https://careers.airbnb.com/", "Platform/Venture · product-craft brand; MBA PM pipeline"),
    ("Block",              "B", "greenhouse", "block",          "https://block.xyz/careers", "Finance · Square/Cash App; large product org"),
    # ── Athlete / health (passion, you're the user) ─────────────────────
    ("Levels",             "C", "ashby",      "levels",         "https://levels.com/careers", "Athlete/Health · metabolic wearables"),
    ("Superpower",         "C", "ashby",      "superpower",     "https://superpower.com/careers", "Health · preventive health platform"),
    ("Future",             "C", "greenhouse", "future",         "https://www.future.co/careers", "Athlete · remote fitness coaching"),
    # ── APM / product-program breadth (strong programs, domain-flex) ────
    ("Pinterest",          "C", "greenhouse", "pinterest",      "https://www.pinterestcareers.com/", "Platform · APM program"),
    ("Dropbox",            "C", "greenhouse", "dropbox",        "https://www.dropbox.com/jobs", "Platform · product org"),
    ("Reddit",             "C", "greenhouse", "reddit",         "https://www.redditinc.com/careers", "Platform · APM program"),
    ("Asana",              "C", "greenhouse", "asana",          "https://asana.com/jobs", "Platform · work-management PM craft"),
    ("Twilio",             "C", "greenhouse", "twilio",         "https://www.twilio.com/en-us/company/jobs", "Platform · developer/comms APIs"),
    ("Lyft",               "C", "greenhouse", "lyft",           "https://www.lyft.com/careers", "Mobility/Platform · APM program"),
    ("Coursera",           "C", "greenhouse", "coursera",       "https://careers.coursera.com/", "Platform/EdTech · learning products"),
    # ── Fintech breadth ─────────────────────────────────────────────────
    ("Chime",              "C", "greenhouse", "chime",          "https://careers.chime.com/", "Finance · consumer fintech"),
    ("Modern Treasury",    "C", "ashby",      "moderntreasury", "https://www.moderntreasury.com/careers", "Finance · payments infra"),
    # ── Hardware / robotics / mobility breadth ──────────────────────────
    ("Archer Aviation",    "C", "greenhouse", "archer",         "https://careers.archer.com/", "Hardware/Mobility · eVTOL aircraft"),
    ("Standard Bots",      "C", "ashby",      "standardbots",   "https://standardbots.com/careers", "Hardware/Robotics · affordable industrial cobots"),
    # ── AI & data breadth ───────────────────────────────────────────────
    ("Writer",             "C", "ashby",      "writer",         "https://writer.com/company/careers/", "AI&Data · enterprise generative AI"),
    ("Baseten",            "C", "ashby",      "baseten",        "https://www.baseten.co/careers/", "AI&Data · ML model serving infra"),
    ("Modal",              "C", "ashby",      "modal",          "https://modal.com/careers", "AI&Data · serverless ML compute"),

    # ════════════════════════════════════════════════════════════════════
    # DEFENSE / NATIONAL SECURITY — in scope per Zach (federal supply chain,
    # MBSE on a defense Smart MRO, Collins Aerospace/Raytheon). Ranked on merit.
    # ════════════════════════════════════════════════════════════════════
    ("Anduril",            "C", "greenhouse", "andurilindustries", "https://www.anduril.com/careers/", "Defense/Hardware/AI · autonomy + defense logistics — strong SCM+hardware+AI fit"),
    ("Palantir",           "C", "lever",      "palantir",       "https://www.palantir.com/careers/", "Defense/AI&Data · data platforms for gov + commercial — direct federal/data fit; caveat 2026-07-07: open roles skew software-dev/IC-heavy (fewer PM-shaped postings) and Zach's heard (unverified) WLB runs demanding — worth a closer look per-role rather than assuming"),
    ("Shield AI",          "C", "lever",      "shieldai",       "https://shield.ai/careers/", "Defense/AI · autonomous aircraft (Hivemind)"),
    ("Saronic",            "C", "ashby",      "saronic",        "https://www.saronic.com/careers", "Defense/Hardware · autonomous naval vessels"),
    ("Epirus",             "C", "greenhouse", "epirus",         "https://www.epirusinc.com/careers", "Defense/Hardware · directed-energy systems"),
    ("Mach Industries",    "C", "greenhouse", "machindustries", "https://www.machindustries.com/careers", "Defense/Hardware · advanced defense manufacturing (moved off ashby:mach, 2026-09-21)"),
    ("Rocket Lab",         "B", "greenhouse", "rocketlab",      "https://www.rocketlabusa.com/careers/", "Defense/Space · launch + space systems"),
    ("Helsing",            "C", "greenhouse", "helsing",        "https://helsing.ai/jobs", "Defense/AI · AI for defense (Europe — location tradeoff)"),
    ("Primer",             "C", "ashby",      "primer",         "https://primer.ai/careers/", "Defense/AI&Data · NLP for national security"),
    ("Astranis",           "B", "greenhouse", "astranis",       "https://www.astranis.com/careers", "Aerospace/Space · GEO satellites — aerospace sector, ME/hardware fit"),

    # ════════════════════════════════════════════════════════════════════
    # DISCOVERY ROUND 3 — employers concentrated in Zach's TARGET METROS
    # (Charleston / NYC / DC-NoVA-MD / SoCal / Boston / PA), surfaced &
    # board-verified live 2026-06-24. Resume-fit sectors: supply chain,
    # aerospace, defense, hardware/computer-parts, gaming, fintech/commerce.
    # Metro tag in the note is advisory; api/scan/geo.py tags each ROLE by its
    # actual posted location at scan time.
    # ════════════════════════════════════════════════════════════════════
    # ── Supply chain / manufacturing (core background) ──────────────────
    ("Altana",             "B", "greenhouse", "altanaai",       "https://altana.ai/careers", "SCM&Twins/AI · supply-chain & value-chain intelligence — bullseye SCM fit (NYC)"),
    ("Fictiv",             "B", "greenhouse", "fictiv",         "https://www.fictiv.com/careers", "SCM&Twins/Hardware · on-demand manufacturing marketplace — direct SCM+hardware fit (SoCal/SF)"),
    ("Micron",             "B", "workday",    "micron:wd1:External", "https://careers.micron.com", "Hardware/SCM · memory & storage (computer parts) — semiconductor supply chain, core fit; ~3000 reqs, Workday caps 250/scan"),
    ("Via",                "B", "greenhouse", "via",            "https://www.ridewithvia.com/careers", "SCM/Mobility · transit & logistics optimization (NYC)"),
    # ── Aerospace / space / defense hardware ────────────────────────────
    ("Relativity Space",   "B", "greenhouse", "relativity",     "https://www.relativityspace.com/careers", "Aerospace/Space · 3D-printed rockets — aero+hardware+ME fit (Long Beach, SoCal)"),
    ("Vast",               "B", "greenhouse", "vast",           "https://www.vastspace.com/careers", "Aerospace/Space · commercial space stations (Long Beach, SoCal)"),
    ("Impulse Space",      "C", "ashby",      "impulse",        "https://www.impulsespace.com/careers", "Aerospace/Space · in-space transportation (SoCal); small board"),
    ("Saildrone",          "C", "greenhouse", "saildroneinc",   "https://www.saildrone.com/careers", "Defense/Hardware · autonomous maritime vehicles — ocean data + national security"),
    ("Vannevar Labs",      "C", "greenhouse", "vannevarlabs",   "https://www.vannevarlabs.com/careers", "Defense/AI&Data · software for national security"),
    ("ID.me",              "B", "greenhouse", "idme",           "https://www.id.me/careers", "Gov-tech/Platform · digital identity for gov + commercial (McLean, DC/NoVA) — federal fit"),
    # ── Platform / data (NYC, Boston) ───────────────────────────────────
    ("Datadog",            "B", "greenhouse", "datadog",        "https://careers.datadoghq.com", "Platform/AI&Data · observability; strong product org (NYC)"),
    ("MongoDB",            "B", "greenhouse", "mongodb",        "https://www.mongodb.com/careers", "AI&Data/Platform · developer data platform (NYC)"),
    ("Toast",              "B", "greenhouse", "toast",          "https://careers.toasttab.com", "Platform/Commerce · restaurant SaaS + hardware (Boston)"),
    ("Klaviyo",            "C", "greenhouse", "klaviyo",        "https://www.klaviyo.com/careers", "AI&Data/Marketing · customer-data platform (Boston)"),
    ("CarGurus",           "C", "greenhouse", "cargurus",       "https://careers.cargurus.com", "Platform/Marketplace · auto marketplace (Boston)"),
    # ── Gaming (SoCal) ──────────────────────────────────────────────────
    ("Riot Games",         "C", "greenhouse", "riotgames",      "https://www.riotgames.com/en/work-with-us", "Gaming · League of Legends (LA, SoCal) — passion/brand bet"),
    ("Scopely",            "C", "greenhouse", "scopely",        "https://www.scopely.com/careers", "Gaming · mobile games (Culver City, SoCal)"),
    # ── Fintech / commerce (NYC) ────────────────────────────────────────
    ("Justworks",          "C", "greenhouse", "justworks",      "https://www.justworks.com/careers", "Finance/HR · PEO & payroll (NYC)"),
    ("Betterment",         "C", "greenhouse", "betterment",     "https://www.betterment.com/careers", "Finance · robo-advisor (NYC)"),
    ("Squarespace",        "C", "greenhouse", "squarespace",    "https://www.squarespace.com/careers", "Platform/Commerce · website & commerce builder (NYC)"),
    ("Fanatics",           "C", "greenhouse", "fanaticsinc",    "https://careers.fanatics.com", "Commerce · sports merch + betting (NYC)"),
    ("DoubleVerify",       "C", "greenhouse", "doubleverify",   "https://doubleverify.com/careers", "AdTech/Data · digital media measurement (NYC)"),
    ("Alloy",              "C", "greenhouse", "alloy",          "https://www.alloy.com/careers", "Finance · identity & fraud infrastructure (NYC)"),
    ("Capital Rx",         "C", "greenhouse", "judihealth",     "https://www.judi.health/about/careers", "Health/Finance · PBM platform (NYC) — rebranded to Judi Health, board slug followed (2026-09-21)"),
    # ── EdTech (PA) ─────────────────────────────────────────────────────
    ("Duolingo",           "C", "greenhouse", "duolingo",       "https://careers.duolingo.com", "EdTech · language learning (Pittsburgh, PA)"),

    # ════════════════════════════════════════════════════════════════════
    # DISCOVERY ROUND 4 — international + earlier-stage, surfaced &
    # board-verified live 2026-06-24. Zach is open to international and to
    # roles regardless of pay floor, so these aren't comp-gated — ranked on
    # domain fit (SCM, aerospace/space, defense, robotics, AI).
    # ════════════════════════════════════════════════════════════════════
    ("Dexory",             "B", "greenhouse", "dexory",         "https://www.dexory.com/careers", "SCM&Twins/Hardware · warehouse inventory robots + digital twin (UK) — bullseye SCM+robotics fit"),
    ("Isar Aerospace",     "B", "greenhouse", "isaraerospace",  "https://www.isaraerospace.com/careers", "Aerospace/Space · orbital launch vehicles (Germany) — aero+ME fit"),
    ("Ursa Major",         "C", "greenhouse", "ursamajor",      "https://www.ursamajor.com/careers", "Defense/Space · rocket propulsion (Colorado) — defense+hardware+ME fit"),
    ("Muon Space",         "C", "greenhouse", "muonspace",      "https://www.muonspace.com/careers", "Aerospace/Space · Earth-observation satellites (US)"),
    ("ElevenLabs",         "C", "ashby",      "elevenlabs",     "https://elevenlabs.io/careers", "AI&Data · voice AI (NYC/London) — fast-growing, intl"),
    ("Monzo",              "C", "greenhouse", "monzo",          "https://monzo.com/careers", "Finance · digital bank (London) — intl fintech"),
    # ── ATS pinned via careers-page detection (slug != name) ────────────
    ("Applied Intuition",  "B", "ashby",      "applied",        "https://www.appliedintuition.com/careers", "Autonomy/AI&Data · AV + defense simulation/validation — autonomy & defense fit (Mountain View/SoCal)"),
    ("Gecko Robotics",     "B", "ashby",      "gecko-robotics", "https://www.geckorobotics.com/careers", "Hardware/Robotics/AI · robots + AI for critical infrastructure (Pittsburgh, PA) — robotics+industrial fit"),
    ("Hermeus",            "C", "lever",      "hermeus",        "https://www.hermeus.com/careers", "Aerospace/Defense · hypersonic aircraft (Atlanta) — aero+ME+defense fit"),
    ("Mistral AI",         "C", "lever",      "mistral",        "https://mistral.ai/careers", "AI&Data · frontier LLM lab (France) — intl"),

    # ════════════════════════════════════════════════════════════════════
    # DISCOVERY ROUND 5 — big-name/recognizable tech surfaced from Zach's
    # own market-scan list 2026-07-07. Board-verified live (job counts
    # spot-checked, not just endpoint shape). Most large enterprises here
    # run proprietary/SSO-gated ATS -> manual. Tiers default to B pending
    # a real fit pass; adjust as roles come in.
    # ════════════════════════════════════════════════════════════════════
    # ── Resolved: Greenhouse ─────────────────────────────────────────────
    ("LinkedIn",           "B", "greenhouse", "linkedin",       "https://careers.linkedin.com", "Platform · professional network (Microsoft-owned)"),
    ("Okta",               "B", "greenhouse", "okta",           "https://www.okta.com/company/careers/", "Cloud/Security · identity & access management"),
    ("Cloudflare",         "B", "greenhouse", "cloudflare",     "https://www.cloudflare.com/careers/", "Cloud/Platform · CDN, edge network, security"),
    ("CoStar Group",       "B", "greenhouse", "costar",         "https://www.costargroup.com/careers", "Data/Platform · commercial real estate data & analytics"),
    ("Elastic",            "B", "greenhouse", "elastic",        "https://www.elastic.co/careers", "AI&Data · search/observability (Elasticsearch)"),
    ("PagerDuty",          "B", "greenhouse", "pagerduty",      "https://www.pagerduty.com/careers/", "Platform · incident response/on-call ops"),
    ("Adyen",              "B", "greenhouse", "adyen",          "https://www.adyen.com/careers", "Finance · global payments platform"),
    ("DoorDash",           "B", "greenhouse", "doordashusa",    "https://careersatdoordash.com/", "SCM/Platform · delivery logistics"),
    # ── Resolved: Ashby ──────────────────────────────────────────────────
    ("Confluent",          "B", "ashby",      "confluent",      "https://careers.confluent.io", "AI&Data · Kafka/streaming data infra"),
    ("Snowflake",          "B", "ashby",      "snowflake",      "https://careers.snowflake.com", "AI&Data · cloud data platform"),
    ("Snyk",               "B", "workday",    "snyk:wd103:External", "https://snyk.io/careers/all-jobs/", "Security · dev-first appsec. Moved off Ashby to Workday, datacenter wd103 (2026-09-21)"),
    # ── Resolved: Lever ──────────────────────────────────────────────────
    ("Spotify",            "B", "lever",      "spotify",        "https://www.lifeatspotify.com/", "Platform · audio streaming, product-craft brand"),
    ("Atlassian",          "B", "atlassian",  "atlassian",      "https://www.atlassian.com/company/careers", "Platform · Jira/Confluence — moved off Lever to iCIMS; parsers/atlassian.py reads their own JSON feed (2026-09-21)"),
    # ── Resolved: Workday ────────────────────────────────────────────────
    ("Palo Alto Networks", "B", "workday",    "paloaltonetworks:wd5:panwexternalcareers", "https://jobs.paloaltonetworks.com/en", "Security · network/cloud security platform"),
    ("Visa",               "B", "workday",    "visa:wd5:Visa",  "https://corporate.visa.com/en/careers.html", "Finance · global payments network"),
    ("CrowdStrike",        "B", "workday",    "crowdstrike:wd5:crowdstrikecareers", "https://www.crowdstrike.com/en-us/careers/", "Security · cloud-native endpoint/threat protection"),
    ("Capital One",        "B", "workday",    "capitalone:wd12:Capital_One", "https://www.capitalonecareers.com/", "Finance · consumer/commercial banking, tech-forward"),
    ("Mastercard",         "B", "workday",    "mastercard:wd1:CorporateCareers", "https://careers.mastercard.com/", "Finance · global payments network"),
    ("Autodesk",           "B", "workday",    "autodesk:wd1:Ext", "https://www.autodesk.com/careers", "SCM&Twins/Platform · design/engineering software (AutoCAD, Fusion)"),
    ("Workday",            "B", "workday",    "workday:wd5:Workday", "https://www.workday.com/en-us/company/careers.html", "Platform · HR/finance enterprise SaaS (runs its own product for its own ATS)"),
    # ── Company sweep (proprietary/SSO-gated, no public JSON board → JSearch) ──
    ("Amazon",             "B", "amazon",     None,             "https://www.amazon.jobs/en/", "Cloud/SCM · AWS + fulfillment/logistics; first-party amazon.jobs search.json parser (keyword-sampled)"),
    ("ServiceNow",         "B", "jsearch_company", None,             "https://www.servicenow.com/careers.html", "Platform · enterprise workflow/ITSM; bot-protected careers site, likely Workday behind SSO"),
    ("Adobe",              "B", "workday",    "adobe:wd5:external_experienced", "https://www.adobe.com/careers.html", "Platform · Creative Cloud/Document Cloud; resolved to Workday (adobe.wd5) 2026-07-13"),
    ("Bloomberg",          "B", "jsearch_company", None,             "https://careers.bloomberg.com/", "Finance/Data · financial data terminal & media; proprietary ATS"),
    ("Intuit",             "B", "jsearch_company", None,             "https://jobs.intuit.com/", "Finance/Platform · TurboTax/QuickBooks; proprietary careers portal"),
    ("PayPal",             "B", "jsearch_company", None,             "https://careers.pypl.com/", "Finance · online payments; bot-protected proprietary careers portal"),
    ("Salesforce",         "B", "jsearch_company", None,             "https://www.salesforce.com/company/careers/", "Platform · CRM/enterprise SaaS; proprietary careers portal"),
    ("Oracle",             "B", "jsearch_company", None,             "https://www.oracle.com/careers/", "Cloud/Platform · enterprise DB/ERP/cloud; runs its own HCM ATS"),
    ("Uber",               "B", "jsearch_company", None,             "https://www.uber.com/us/en/careers/", "Mobility/Platform · rideshare/delivery; proprietary careers portal"),
    ("Cisco",              "B", "jsearch_company", None,             "https://jobs.cisco.com", "Hardware/Platform · networking infra (also owns Splunk); proprietary careers portal"),
    ("Shopify",            "B", "jsearch_company", None,             "https://www.shopify.com/careers", "Platform · e-commerce infra; embeds an Ashby widget but no resolvable public posting-api slug found — worth another look"),
    ("Qualcomm",           "B", "jsearch_company", None,             "https://www.qualcomm.com/company/careers", "Hardware · mobile/wireless chipsets; likely Workday behind SSO, tenant not resolvable"),
    ("IBM",                "B", "jsearch_company", None,             "https://www.ibm.com/careers", "Cloud/AI · enterprise IT/consulting (owns HashiCorp); likely Workday behind SSO, tenant not resolvable"),
    ("AMD",                "B", "jsearch_company", None,             "https://careers.amd.com", "Hardware · CPU/GPU semiconductors; confirmed iCIMS ATS, no public JSON board"),
    ("HashiCorp",          "B", "jsearch_company", None,             "https://www.hashicorp.com/careers", "AI&Data/Platform · infra-as-code (Terraform/Vault), IBM-owned; bot-protected careers site"),
    ("Splunk",             "B", "jsearch_company", None,             "https://careers.cisco.com/global/en/splunk", "AI&Data · observability/SIEM, Cisco-owned; folded into Cisco's proprietary careers portal"),
    ("Etsy",               "B", "jsearch_company", None,             "https://careers.etsy.com/", "Platform · e-commerce marketplace; proprietary careers portal, no public board found"),

    # ════════════════════════════════════════════════════════════════════
    # DISCOVERY ROUND 6 — fintech/credit-card majors, 2026-07-07 (Zach said
    # he really likes this space). All major-bank ATS checked live; none had
    # a resolvable public JSON board (expected for this sector) -> manual.
    # ════════════════════════════════════════════════════════════════════
    ("American Express",   "B", "jsearch_company", None,             "https://www.americanexpress.com/en-us/careers/", "Finance · payments/card network + charge card issuer; proprietary careers portal, no public JSON board found"),
    ("Chase",              "B", "jsearch_company", None,             "https://jobs.chase.com", "Finance · JPMorgan Chase consumer/commercial banking; confirmed on Oracle Cloud HCM (jpmc.fa.oraclecloud.com), no public JSON board"),
    ("Discover",           "B", "jsearch_company", None,             "https://www.capitalonecareers.com/discover", "Finance · card network + direct bank, acquired by Capital One 2025 — careers now route through Capital One's Workday board (already seeded), no separate ATS token needed"),
    ("Synchrony",          "B", "jsearch_company", None,             "https://jobs.synchrony.com", "Finance · private-label/store credit cards; careers site blocked automated access, no public board found"),
    ("Citi",               "B", "workday",    "citi:wd5:2",     "https://jobs.citi.com", "Finance · Citigroup consumer/commercial banking; resolved to Workday (citi.wd5, site '2') 2026-07-13"),
    ("Wells Fargo",        "B", "jsearch_company", None,             "https://www.wellsfargojobs.com", "Finance · consumer/commercial banking; bot-protected careers portal (403), no public board found"),

    # ════════════════════════════════════════════════════════════════════
    # DISCOVERY ROUND 7 — surfaced via Zach's own application, 2026-07-16.
    # ════════════════════════════════════════════════════════════════════
    ("Tessera Labs",       "B", "ashby",      "tessera-labs",   "https://jobs.ashbyhq.com/tessera-labs", "AI&Data · AI-native enterprise workflow automation (SAP/Salesforce/Workday/Snowflake/Databricks integrations), $60M Series A led by a16z — Zach applied to the PM Intern role here (San Jose HQ / NYC / remote-eligible)"),

    # ════════════════════════════════════════════════════════════════════
    # MBA-RECRUITING EMPLOYERS (2026-08-15) — added because the target list
    # skewed tech/product/hardware and surfaced ZERO MBA-track internships
    # (Summer Associate / MBA Intern / APM). These run structured MBA summer
    # programs; most have no public Greenhouse/Lever/Ashby/Workday board, so
    # they go in via jsearch_company (search_runner's company sweep pulls
    # their postings in via one employer-scoped query, round-robined by day —
    # same mechanism as Rivian/Microsoft/Apple above).
    # ════════════════════════════════════════════════════════════════════
    ("Goldman Sachs",      "A", "jsearch_company", None, "https://www.goldmansachs.com/careers", "Finance · MBA Summer Associate program, one of the most established on the Street"),
    ("JPMorgan Chase",     "A", "jsearch_company", None, "https://careers.jpmorgan.com", "Finance · MBA Summer Associate across IB/AM/CIB"),
    ("Morgan Stanley",     "A", "jsearch_company", None, "https://www.morganstanley.com/careers", "Finance · MBA Summer Associate"),
    ("McKinsey & Company", "A", "jsearch_company", None, "https://www.mckinsey.com/careers", "Consulting · MBA Summer Associate/Business Analyst — top MBA recruiter"),
    ("Boston Consulting Group", "A", "jsearch_company", None, "https://careers.bcg.com", "Consulting · MBA Summer Associate"),
    ("Bain & Company",     "A", "jsearch_company", None, "https://www.bain.com/careers", "Consulting · MBA Summer Associate Consultant"),
    ("Deloitte",           "B", "jsearch_company", None, "https://www2.deloitte.com/us/en/careers.html", "Consulting · MBA Summer Associate, strategy/GPS practices"),
    ("Accenture",          "B", "jsearch_company", None, "https://www.accenture.com/us-en/careers", "Consulting · MBA Summer Associate"),
    ("PepsiCo",            "B", "jsearch_company", None, "https://www.pepsicojobs.com", "Product/Enterprise · MBA/APM rotational internship (brand/product management track)"),
    ("Procter & Gamble",   "B", "jsearch_company", None, "https://www.pgcareers.com", "Product/Enterprise · MBA brand management internship — classic APM-style pipeline"),
    ("General Mills",      "B", "jsearch_company", None, "https://careers.generalmills.com", "Product/Enterprise · MBA marketing/brand internship"),
    ("Target",             "B", "jsearch_company", None, "https://jobs.target.com", "Product/Enterprise · MBA internship across merchandising/product/strategy"),
    ("Ford Motor Company", "B", "jsearch_company", None, "https://corporate.ford.com/careers.html", "Hardware/Enterprise · MBA rotational internship"),
    ("General Motors",     "B", "jsearch_company", None, "https://search-careers.gm.com", "Hardware/Enterprise · MBA internship, product/strategy tracks"),
    ("UnitedHealth Group", "B", "jsearch_company", None, "https://careers.unitedhealthgroup.com", "Enterprise · MBA internship, strategy/product"),
    ("Delta Air Lines",    "B", "jsearch_company", None, "https://careers.delta.com", "Enterprise · MBA Leadership Development internship"),

    # ════════════════════════════════════════════════════════════════════
    # FORTUNE 500 BROAD SWEEP (2026-08-16) — Zach: "pull in all the fortune
    # 500 type of roles... scrape a whole ton of websites." Same jsearch_company
    # mechanism (no public ATS board for most of these; company-sweep pulls
    # roles in via TheMuse/Adzuna). Broad industry spread, not just tech.
    # ════════════════════════════════════════════════════════════════════
    ("Walmart",             "B", "jsearch_company", None, "https://careers.walmart.com", "Retail · Fortune 500"),
    ("Costco Wholesale",    "B", "jsearch_company", None, "https://www.costco.com/jobs.html", "Retail · Fortune 500"),
    ("The Home Depot",      "B", "jsearch_company", None, "https://careers.homedepot.com", "Retail · Fortune 500"),
    ("Lowe's",              "B", "jsearch_company", None, "https://talent.lowes.com", "Retail · Fortune 500"),
    ("Nike",                "B", "jsearch_company", None, "https://jobs.nike.com", "Consumer · Fortune 500"),
    ("Starbucks",           "B", "jsearch_company", None, "https://www.starbucks.com/careers", "Consumer · Fortune 500"),
    ("Verizon",             "B", "jsearch_company", None, "https://www.verizon.com/about/careers", "Telecom · Fortune 500"),
    ("AT&T",                "B", "jsearch_company", None, "https://www.att.jobs", "Telecom · Fortune 500"),
    ("T-Mobile",            "B", "jsearch_company", None, "https://careers.t-mobile.com", "Telecom · Fortune 500"),
    ("Comcast",             "B", "jsearch_company", None, "https://jobs.comcast.com", "Media/Telecom · Fortune 500"),
    ("Pfizer",              "B", "jsearch_company", None, "https://www.pfizer.com/about/careers", "Pharma · Fortune 500"),
    ("Johnson & Johnson",   "B", "jsearch_company", None, "https://jobs.jnj.com", "Pharma/Healthcare · Fortune 500"),
    ("Merck",               "B", "jsearch_company", None, "https://jobs.merck.com", "Pharma · Fortune 500"),
    ("Cigna",               "B", "jsearch_company", None, "https://jobs.cigna.com", "Healthcare/Insurance · Fortune 500"),
    ("Honeywell",           "B", "jsearch_company", None, "https://careers.honeywell.com", "Industrial · Fortune 500"),
    ("3M",                  "B", "jsearch_company", None, "https://www.3m.com/3M/en_US/careers-us", "Industrial · Fortune 500"),
    ("Caterpillar",         "B", "jsearch_company", None, "https://careers.caterpillar.com", "Industrial · Fortune 500"),
    ("ExxonMobil",          "B", "jsearch_company", None, "https://corporate.exxonmobil.com/careers", "Energy · Fortune 500"),
    ("Chevron",             "B", "jsearch_company", None, "https://www.chevron.com/careers", "Energy · Fortune 500"),
    ("The Walt Disney Company", "B", "jsearch_company", None, "https://jobs.disneycareers.com", "Media · Fortune 500"),
    ("State Farm",          "B", "jsearch_company", None, "https://www.statefarm.com/careers", "Insurance · Fortune 500"),
    ("Progressive Insurance", "B", "jsearch_company", None, "https://www.progressive.com/careers", "Insurance · Fortune 500"),
    ("UPS",                 "B", "jsearch_company", None, "https://www.jobs-ups.com", "Logistics · Fortune 500"),
    ("FedEx",               "B", "jsearch_company", None, "https://careers.fedex.com", "Logistics · Fortune 500"),
    ("The Coca-Cola Company", "B", "jsearch_company", None, "https://www.coca-colacompany.com/careers", "Consumer · Fortune 500"),
    ("Charles Schwab",      "B", "jsearch_company", None, "https://www.schwabjobs.com", "Finance · Fortune 500"),
    ("Lockheed Martin",     "C", "jsearch_company", None, "https://www.lockheedmartinjobs.com", "Defense/Aerospace · Fortune 500"),
    ("Northrop Grumman",    "C", "jsearch_company", None, "https://www.northropgrumman.com/careers", "Defense/Aerospace · Fortune 500"),
    ("Raytheon Technologies (RTX)", "C", "jsearch_company", None, "https://www.rtx.com/careers", "Defense/Aerospace · Fortune 500"),
    ("Charter Communications", "B", "jsearch_company", None, "https://jobs.charter.com", "Telecom · Fortune 500"),

    # ── Added 2026-09-28 ──────────────────────────────────────────────────────
    # Each token was checked for *identity*, not just a live response: the board's
    # own name and its postings had to match the company. A 200 with jobs is not
    # proof — five candidates answered with jobs from a different company that
    # happened to own the slug, and were dropped:
    #   wise      -> "Wise Worksite Field Sales" (insurance), not Wise the fintech
    #   axiom     -> Axiom Law (axiomlaw.com), not Axiom Space
    #   neon      -> Neon, the Brazilian bank, not Neon the Postgres company
    #   watershed -> Watershed Informatics (bioinformatics), not the carbon one
    #   arcadia   -> Arcadia's life-sciences data business, not the energy one
    # None of the five intended companies has a findable public board.
    ("Redwood Materials",   "B", "greenhouse", "redwoodmaterials", "https://job-boards.greenhouse.io/redwoodmaterials", "Climate · battery recycling & materials"),
    ("Antora Energy",       "B", "greenhouse", "antora",           "https://job-boards.greenhouse.io/antora",           "Climate · industrial thermal storage"),
    ("Fervo Energy",        "B", "greenhouse", "fervoenergy",      "https://job-boards.greenhouse.io/fervoenergy",      "Climate · next-gen geothermal"),
    ("CHAOS Industries",    "C", "greenhouse", "chaosindustries",  "https://job-boards.greenhouse.io/chaosindustries",  "Defense · sensing & radar"),
    ("Gusto",               "B", "greenhouse", "gusto",            "https://job-boards.greenhouse.io/gusto",            "Fintech · payroll & HR"),
    ("Carta",               "B", "greenhouse", "carta",            "https://job-boards.greenhouse.io/carta",            "Fintech · equity management"),
    ("Aptos Labs",          "B", "greenhouse", "aptoslabs",        "https://job-boards.greenhouse.io/aptoslabs",        "Fintech · blockchain infrastructure"),
    ("Incode Technologies", "B", "greenhouse", "incode",           "https://job-boards.greenhouse.io/incode",           "Fintech · identity verification"),
    ("Together AI",         "B", "greenhouse", "togetherai",       "https://job-boards.greenhouse.io/togetherai",       "AI&Data · inference & training cloud"),
    ("Isomorphic Labs",     "B", "greenhouse", "isomorphiclabs",   "https://job-boards.greenhouse.io/isomorphiclabs",   "AI&Data · AI drug discovery (DeepMind spin-out)"),
]


AGGREGATOR_SOURCES = {"adzuna", "jsearch", "jsearch_company", "themuse", "usajobs", ""}


# Nov 2026: Zach wants to stay away from cleared work, so defense-first
# companies drop to Tier C (still scanned for the odd commercial role; the
# eligibility gate in scan/eligibility.py hides anything clearance-bound).
# seed() never touches the tier of an existing row, so this map carries the
# change to live databases: a row moves only if it still has the tier it was
# seeded with, which means a tier Zach set by hand is left alone.
RETIER_2026_11 = {
    "Anduril": "A", "Palantir": "A", "Lockheed Martin": "A", "Northrop Grumman": "A",
    "Raytheon Technologies (RTX)": "A", "Shield AI": "B", "Saronic": "B", "Epirus": "B",
    "Mach Industries": "B", "Helsing": "B", "Vannevar Labs": "B", "Ursa Major": "B",
    "Hermeus": "B", "CHAOS Industries": "B", "Primer": "C", "Saildrone": "C",
}
RETIER_NOTE = "Demoted to C 2026-11: avoiding cleared/defense work."


def _apply_retier(db) -> int:
    moved = 0
    for name, old_tier in RETIER_2026_11.items():
        co = db.scalar(select(Company).where(Company.name == name))
        if co is None or co.tier != old_tier or old_tier == "C":
            if co is not None and old_tier == "C" and RETIER_NOTE not in (co.notes or ""):
                co.notes = f"{co.notes} · {RETIER_NOTE}" if co.notes else RETIER_NOTE
            continue
        co.tier = "C"
        co.notes = f"{co.notes} · {RETIER_NOTE}" if co.notes else RETIER_NOTE
        moved += 1
    return moved


def seed() -> int:
    db = SessionLocal()
    added = updated = 0
    try:
        _apply_retier(db)
        for name, tier, ats, token, url, notes in SEED:
            exists = db.scalar(select(Company).where(Company.name == name))
            if exists:
                # Keep verified ATS routing current without clobbering user edits
                # to tier/notes — only repair stale ats_name/ats_token.
                #
                # Never downgrade a direct board to an aggregator, though: ATS
                # discovery (scan/ats_discovery.py, scan/workday_discovery.py)
                # writes a real board onto companies seeded as jsearch_company
                # or adzuna, and this ran on every API boot and reverted it.
                # Accenture was resolved to workday:accenture:wd103:
                # AccentureCareers and was back to jsearch_company after the
                # next restart — silently, since the scan just carries on with
                # the aggregator. Seed still wins when it names a real board,
                # so hand-curated fixes keep flowing.
                seed_is_aggregator = (ats or "") in AGGREGATOR_SOURCES
                db_is_direct = (exists.ats_name or "") not in AGGREGATOR_SOURCES and exists.ats_name
                if seed_is_aggregator and db_is_direct:
                    continue
                if (exists.ats_name, exists.ats_token) != (ats, token):
                    exists.ats_name = ats
                    exists.ats_token = token
                    updated += 1
                continue
            db.add(Company(name=name, tier=tier, ats_name=ats,
                           ats_token=token, careers_url=url, notes=notes))
            added += 1
        db.commit()
        return added
    finally:
        db.close()


if __name__ == "__main__":
    print(f"seeded {seed()} companies")
