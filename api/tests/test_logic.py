"""Pure-logic checks for the classifiers. No DB, no network, no dependencies.

Every case here is one that actually went wrong, or one whose breaking would
be silent and expensive. Run: `python3 api/tests/test_logic.py`.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from mail.classify import classify, placeholder_title, role_title, same_role  # noqa: E402
from tracking.timing import classify as timing_kind, expect  # noqa: E402
from startups.pitchbook import parse as pb_parse  # noqa: E402
from datetime import date  # noqa: E402
from scan.geo import is_us, metro_of, states_of         # noqa: E402
from scan.intern_filter import in_active_track, is_internship, is_pure_swe  # noqa: E402

failures: list[str] = []


def check(label, got, want):
    if got != want:
        failures.append(f"{label}: got {got!r}, want {want!r}")


# ── geo ────────────────────────────────────────────────────────────────────
# A Netherlands office written "Amsterdam, NH" must not parse as New Hampshire.
check("amsterdam-nh", states_of("Amsterdam, NH"), ["international"])
# A multi-city posting must keep every state, and must not lose its US leg to
# an international hint in another segment.
check("multi-city", states_of("Atlanta, GA; London, UK"), ["GA", "international"])
check("multi-city-us", is_us("Atlanta, GA; London, UK", "GA,international"), True)
# Bare cities and Adzuna's county form.
check("bare-city", states_of("San Francisco"), ["CA"])
check("county-form", states_of("Pittsburgh, Allegheny County"), ["PA"])
check("amazon-prefix", states_of("US-CA-Menlo Park"), ["CA"])
check("metro", metro_of("Sunnyvale"), "bay_area")
# Ambiguous cities stay unresolved rather than being guessed.
for city in ("Portland", "Columbus", "Springfield"):
    check(f"ambiguous-{city}", states_of(city), [])
# US-only filtering, including the title as last resort.
check("intl-title", is_us(None, None, "Internship – Strategy Luxembourg"), False)
check("us-unparseable", is_us("TAURUS", None, "Analyst, New York"), True)
check("location-wins", is_us("Boston, MA", "MA", "Hamburg Steel Account"), True)

# ── track classification ───────────────────────────────────────────────────
check("swe-intern-excluded", in_active_track("Software Engineering Intern, Android", None, "intern"), False)
check("pm-intern-included", in_active_track("Product Management Intern", None, "intern"), True)
check("is-internship", is_internship("Summer 2027 Intern, Operations"), True)
check("pure-swe", is_pure_swe("Senior Software Engineer"), True)
# Full-time roles must not leak into an intern-only feed.
check("fulltime-excluded", in_active_track("Senior Product Manager", None, "intern"), False)

# ── mail classification ────────────────────────────────────────────────────
def kind(subject, body=""):
    return classify(subject, body)["kind"]


check("ack", kind("Thank you for applying to Databricks!"), "ack")
check("rejection", kind("Update", "we have decided to move forward with other candidates"), "rejection")
check("rejection-2", kind("Update", "we will not be moving forward with your candidacy"), "rejection")
check("screen", kind("Next steps", "we would like to schedule a call with our recruiter"), "screen")
check("offer", kind("Good news", "we are pleased to offer you the position"), "offer")
check("assessment", kind("Action required", "please complete the online assessment"), "info_request")
# A newsletter must propose nothing — the guard against a tracker that lies.
check("newsletter", kind("Weekly digest", "five articles about product management"), "other")
check("newsletter-no-stage", classify("Weekly digest", "articles")["proposed_stage"], None)
# An acknowledgement proposes no stage on its own; the poller decides that
# against the application's current stage.
check("ack-no-stage", classify("Thank you for applying", "")["proposed_stage"], None)

# Real October 2026 mail the first rules read as nothing (the hourly poll was
# also crashing, so nobody noticed). Wording verbatim from the emails.
check("reject-unable-to-move", kind("Thank you for your interest",
      "Based on your assessment results, we're unable to move forward with your application"), "rejection")
check("reject-decided-not-to", kind("Your application - Product Management Intern at Datadog",
      "but we have decided not to move forward with your application at this time."), "rejection")
# The opposite message must not read as a rejection.
check("advance-not-reject", kind("Next steps",
      "we have decided to move forward with your candidacy and would like to schedule a call"), "screen")
# Nike's confirmation invites a tax-credit survey; it is still a confirmation.
check("nike-ack", kind("You have successfully applied to NIKE!",
      "Thank you for your interest in the Digital Growth Graduate Internship opening. "
      "We invite you to complete the WOTC by going to the survey here"), "ack")
check("atlassian-ack", kind("Atlassian: Thanks for Completing Your Application",
      "Thank you again for your interest in the Product Management Intern, 2027 Summer U.S. position."), "ack")
check("microsoft-ack", kind("Thank you for your application!",
      "Thank you for taking the time to submit your application for Business Program "
      "Management INTERN (Job number: 200058904)."), "ack")

# Role titles: the application gets the role, not the subject line.
for label, subj, body, want in [
    ("c3", "Thank you for applying to C3 AI", "Thank you for your interest in C3 AI and for applying "
     "to the AI Product Manager - MBA Intern (Summer 2027) role.", "AI Product Manager - MBA Intern (Summer 2027)"),
    ("intuit", "Application Received!", "taking the time to apply for the Summer 2027: Technical Program "
     "Manager (TPM) Intern position.", "Summer 2027: Technical Program Manager (TPM) Intern"),
    ("microsoft", "Thank you for your application!", "submit your application for Business Program "
     "Management INTERN (Job number: 200058904).", "Business Program Management INTERN"),
    ("mastercard", "Thank you for your application!", "We have received your application for the role: "
     "Product Management Intern, Summer 2027 - United States . At", "Product Management Intern, Summer 2027"),
    ("workday-req", "Thanks for Applying to Adobe", "we received your application for the R171856 2027 "
     "Intern - Enterprise Architecture Analyst role.", "2027 Intern - Enterprise Architecture Analyst"),
    ("nike-inc", "You have successfully applied to NIKE!", "Thank you for your interest in the NIKE, Inc. "
     "Digital Growth Graduate Internship opening with NIKE, Inc., home", "Digital Growth Graduate Internship"),
    ("gm-subject", "Your application to 2027 Summer Intern - Digital Product: Product Management (MBA) is in!",
     "Thanks for applying to GM.", "2027 Summer Intern - Digital Product: Product Management (MBA)"),
    ("unstated", "Thanks for applying to Google", "Thanks for applying to Google! There are a ton", None),
]:
    check(f"role-{label}", role_title(subj, body), want)

check("same-role-wording", same_role("Product Management Intern, 2027 Summer U.S.", "Product Management Intern"), True)
check("same-role-manager", same_role("Product Manager Intern", "Product Management Intern"), True)
# Intuit's TPM and PM applications are two applications.
check("different-role", same_role("Summer 2027: Technical Program Manager (TPM) Intern",
                                  "Summer 2027: Product Manager Intern"), False)
# From the first full poll (2026-10-20): an Amex draft reminder read as a
# rejection, and a Skydio rejection for one role nearly closed another.
check("draft-reminder-not-reject", kind("Submit your application",
      "If you choose not to move forward with your application, you may delete it"), "other")
check("role-subject-dash", role_title(
      "Update on your Skydio Application - Operations Program Management Intern", ""),
      "Operations Program Management Intern")
check("role-not-boilerplate", role_title("Thank you for applying to Muon Space",
      "If your application seems like a good fit for the position we will contact you soon."), None)
check("role-location-us", role_title("An update", "for the role: Technical Program Management "
      "Intern, Summer 2027 – New York City, NY, US . At"), "Technical Program Management Intern, Summer 2027")
check("same-role-not-contained", same_role("Product Manager: Internship Opportunities",
      "Product Management Intern - CTJ - TS with Security Clearance"), False)
check("same-role-one-word", same_role("MBA Product Intern - Summer 2027",
      "Product Development Internship Program - Summer 2027"), False)
check("role-zero-width", role_title(
      "Update on your \u200b\u200bAI Program Manager Intern\u200b application - Mercedes-Benz R&D", ""),
      "AI Program Manager Intern")
# ── expected-response timing ───────────────────────────────────────────────
check("timing-mba", timing_kind("Summer 2027: MBA Strategy & Operations Intern", "Intuit"), "mba_cycle")
check("timing-off-cycle", timing_kind("Technical Program Manager Intern (Spring 2027)", "Zipline"), "off_cycle")
check("timing-structured", timing_kind("Product Management Intern (Summer 2027)", "Databricks"), "structured")
check("timing-rolling", timing_kind("Product Manager, Intern", "Tessera Labs"), "rolling")
# An MBA application in October is early, not late — the calendar hasn't opened.
check("timing-mba-early", expect("MBA Product Intern", "Intuit", "applied", date(2026, 10, 6),
      None, today=date(2026, 10, 20))["state"], "early")
check("timing-rolling-dead", expect("Product Manager, Intern", "Tessera Labs", "applied",
      date(2026, 7, 17), None, today=date(2026, 10, 20))["state"], "likely_no")
check("timing-saved-none", expect("PM Intern", "Acme", "watching", None, None), None)
check("role-amex-received", role_title("Thank you for applying",
      "Your application for the position of Campus Graduate Masters Summer Internship Program - 2027 "
      "AI Engineer, Enterprise Technology Services- New York, NY has been received."),
      "Campus Graduate Masters Summer Internship Program - 2027 AI Engineer, Enterprise Technology Services")
# ── PitchBook import ───────────────────────────────────────────────────────
# Shaped like a real export: title rows above the header, USD-millions money,
# PitchBook's dd-Mon-yyyy dates, a footer.
_pb = (
    "PitchBook Data, Inc.\nSearch: Companies\n\n"
    "Companies,Website,Description,HQ Location,Primary Industry Sector,Verticals,"
    "Last Financing Date,Last Financing Deal Type,Last Financing Size,Total Raised,Employees,Year Founded\n"
    "Acme Robotics,acmerobotics.com,Warehouse robots,\"San Francisco, CA\",Information Technology,"
    "Robotics and Drones,14-Aug-2026,Early Stage VC,\"$45.00\",\"$80.50\",120,2021\n"
    "Volt Grid,www.voltgrid.io,Grid-scale battery storage,\"Austin, TX\",Energy,Climate Tech,"
    "02-Mar-2026,Later Stage VC,120.00,310.00,\"1,050\",2019\n"
    "Data provided by PitchBook\n")
_rows, _cols = pb_parse(_pb)
check("pb-count", len(_rows), 2)
check("pb-website", _rows[0]["website"], "https://acmerobotics.com")
check("pb-money", (_rows[0]["last_round_m"], _rows[0]["total_raised_m"]), (45.0, 80.5))
check("pb-date", str(_rows[1]["last_round_date"]), "2026-03-02")
check("pb-headcount", _rows[1]["headcount"], 1050)
check("pb-sector-energy", _rows[1]["sector"], "sustainability_energy")
check("pb-sector-tech", _rows[0]["sector"], "product_tech_data")
# Startup HQs come as "City, ST" or "City, State"; both must resolve for the
# location priority to work.
check("hq-abbrev", states_of("San Francisco, CA"), ["CA"])
check("hq-dc", "DC" in states_of("Washington, DC"), True)
check("hq-full-state", states_of("Durham, North Carolina"), ["NC"])
# Board names that are the company's domain squashed together (2026-10-23).
from scan.identity import judge as _judge  # noqa: E402
check("idn-domain-name", _judge("Turbalance", "https://turbalabs.com", "Turba Labs", [], [])[0], "promote")
check("idn-domain-name-2", _judge("Sirona", "https://sironamedical.com", "Sirona Medical", [], [])[0], "promote")
check("idn-still-rejects", _judge("Watershed", "https://watershed.com", "Watershed Informatics", [], [])[0], "reject")
# Ashby's publicWebsite arrives as a posting URL: a match promotes, a mismatch rejects.
check("idn-ashby-site", _judge("Rogo", "https://rogo.com", None, ["https://rogo.com/"], [])[0], "promote")
check("idn-ashby-wrong", _judge("Moment", "https://moment.com", None, ["https://momentlabs.io"], [])[0], "reject")
# Careers-page discovery keeps the slug's case (Lever's is case-sensitive).
from scan.ats_discovery import boards_in_html  # noqa: E402
check("careers-lever-case", boards_in_html('<script src="https://api.lever.co/v0/postings/MachinaLabs?mode=json">'),
      [("lever", "MachinaLabs")])
check("careers-gh-embed", boards_in_html('<script src="https://boards.greenhouse.io/embed/job_board/js?for=acmeco"></script>'),
      [("greenhouse", "acmeco")])
check("careers-ashby", boards_in_html('<a href="https://jobs.ashbyhq.com/Acme-Robotics/123">Jobs</a>'),
      [("ashby", "Acme-Robotics")])
check("careers-none", boards_in_html('<a href="https://www.linkedin.com/company/acme/jobs">'), [])
check("placeholder", placeholder_title("Thank you for applying to Relay!"), True)
check("real-title", placeholder_title("AI Program Manager Intern"), False)
check("unrecorded-is-placeholder", placeholder_title("(role not recorded)"), True)

if failures:
    print(f"FAILED ({len(failures)}):")
    for f in failures:
        print("  -", f)
    sys.exit(1)
print("all logic checks passed")

# ── eligibility / target (appended 2026-09-22) ─────────────────────────────
from scan.eligibility import eligibility_reason, off_target_reason  # noqa: E402

check("phd", eligibility_reason("PhD Research Intern", "PhD candidates only"), "PhD required")
check("phd-preferred-ok", eligibility_reason("Product Intern", "PhD preferred but not required"), None)
check("sophomore", eligibility_reason("2027 Sophomore Internship Program"), "undergraduate-only program")
check("clearance", eligibility_reason("PM Intern", "Must currently hold an active TS/SCI clearance"),
      "requires an existing security clearance")
# Nov 2026: he is avoiding cleared work, so a sponsored clearance is a gate too.
check("clearance-sponsored", eligibility_reason("PM Intern", "Ability to obtain a security clearance"),
      "cleared work (Zach is avoiding clearance roles)")
check("clearance-ts", eligibility_reason("Product Intern", "Candidates must be eligible to obtain a TS/SCI clearance."),
      "cleared work (Zach is avoiding clearance roles)")
check("clearance-not-required", eligibility_reason("PM Intern", "No security clearance required for this role."), None)
check("no-clearance-mention", eligibility_reason("Product Manager Intern", "Own the roadmap for our fleet IoT product."), None)
# Mentioning a PhD is not requiring one — the first live run filtered 117 roles
# on this, including an MS/PhD posting and a JD listing "BS/MS/PhD".
check("phd-degree-list-title", eligibility_reason("2027 Summer Intern, MS/PhD, Software/ML"), None)
check("phd-degree-list-body",
      eligibility_reason("Thermal Engineering Intern", "BS/MS/PhD in Mechanical Engineering"), None)
check("phd-enrolled", eligibility_reason("Data Science Intern", "Must be enrolled in a PhD program"),
      "PhD required")
check("phd-title", eligibility_reason("PhD Research Intern, Networking"), "PhD required")
check("keep-pm", off_target_reason("Product Management Intern - Summer 2027"), None)
check("keep-tpm", off_target_reason("Technical Program Manager Intern"), None)
check("keep-strategy", off_target_reason("Business Strategy & Operations Intern"), None)
check("drop-mech", off_target_reason("Mechanical Engineering Intern"), "not a product/strategy role")
check("drop-clinical", off_target_reason("Clinical Operations Intern"), "not a product/strategy role")

if failures:
    print(f"FAILED ({len(failures)}):")
    for f in failures:
        print("  -", f)
    sys.exit(1)
print("all logic checks passed (including eligibility)")


# ── job-description extraction (appended 2026-09-22) ───────────────────────
# Greenhouse JDs reached the reader as one unbroken 6,000-character paragraph
# with literal &nbsp; in it, because the parser turned every tag and newline
# into a space and unescaped only once. These lock the structure in.
from parsers.base import html_to_text                    # noqa: E402

# Shaped like a real Greenhouse `content`: HTML that is itself escaped, so its
# entities are escaped twice.
GH = ("&lt;div&gt;&lt;p&gt;&lt;strong&gt;ABOUT ROCKET LAB&lt;/strong&gt;&lt;/p&gt;"
      "&lt;p&gt;We move fast.&amp;nbsp;Come shape the future.&lt;/p&gt;"
      "&lt;p&gt;WHAT YOU&amp;rsquo;LL DO&lt;/p&gt;"
      "&lt;ul&gt;&lt;li&gt;Sourcing&lt;/li&gt;&lt;li&gt;Supplier relationships&lt;/li&gt;&lt;/ul&gt;"
      "&lt;/div&gt;")
gh = html_to_text(GH, pre_unescape=True)

check("gh: heading on its own line", gh.splitlines()[0], "ABOUT ROCKET LAB")
check("gh: paragraphs survive", gh.count("\n") >= 4, True)
check("gh: no literal entity", "&nbsp;" in gh or "&rsquo;" in gh, False)
check("gh: no non-breaking space", "\u00a0" in gh, False)
check("gh: bullets are separate lines", "Sourcing" in gh.splitlines(), True)
check("gh: apostrophe unescaped", "YOU\u2019LL DO" in gh, True)
# The space that &nbsp; became must not glue two sentences together.
check("gh: nbsp became a space", "fast. Come shape" in gh, True)

# The backfill path fetches live pages, whose HTML is not double-escaped.
PLAIN = "<div><h2>Role</h2><p>One.</p><br><p>Two &amp; three.</p></div>"
pl = html_to_text(PLAIN)
check("plain: heading split", pl.splitlines()[0], "Role")
check("plain: ampersand unescaped", "Two & three." in pl, True)
check("plain: no tags left", "<" in pl, False)

# Tags that carry no block meaning must not invent line breaks.
check("inline tags don't break", html_to_text("<p>a <strong>b</strong> c</p>"), "a b c")

print("all logic checks passed (including JD extraction)")

# ── board identity (appended 2026-09-28) ───────────────────────────────────
# Every case below is real. Five hand-picked slugs answered with live postings
# from a different company; probe() alone would have accepted all five.
from scan.identity import identity_key, judge, site_domain   # noqa: E402

GH = "https://job-boards.greenhouse.io/x/jobs/1"
LV = "https://jobs.lever.co/x/abc"

# A tracked startup must match the Company that already scans it.
for startup, company in [("Anduril Industries", "Anduril"), ("Palantir Technologies", "Palantir"),
                         ("Saronic Technologies", "Saronic"), ("Primer AI", "Primer"),
                         ("Altana AI", "Altana"), ("Gusto, Inc.", "Gusto")]:
    check(f"dedup: {startup}", identity_key(startup), identity_key(company))
# ...but descriptors that distinguish companies are kept.
check("axiom space != axiom", identity_key("Axiom Space") == identity_key("Axiom"), False)

check("domain", site_domain("https://www.axiomspace.com/careers"), "axiomspace.com")

def verdict(*a):
    return judge(*a)[0]

# The five that were wrong.
check("wise: insurance board", verdict("Wise", "https://wise.com",
      "Wise Worksite Field Sales", [GH], []), "reject")
check("axiom: law firm board, website known", verdict("Axiom Space", "https://www.axiomspace.com",
      "Axiom", ["https://www.axiomlaw.com/careers/x"], []), "reject")
check("axiom: law firm board, no website", verdict("Axiom Space", None,
      "Axiom", ["https://www.axiomlaw.com/careers/x"], []), "reject")
check("watershed: bioinformatics board", verdict("Watershed", "https://watershed.com",
      "Watershed Informatics", [GH], []), "reject")
check("neon: bank postings say 'Neon' but never 'neon.tech'", verdict("Neon", "https://neon.tech",
      None, [LV], ["Na Neon, buscamos um Analista de Growth"]), "review")
check("arcadia: no energy domain in postings", verdict("Arcadia", "https://www.arcadia.com",
      None, [LV], ["Customer Insights role in Life Sciences"]), "review")

# The genuine ones.
check("redwood: exact board name", verdict("Redwood Materials", None,
      "Redwood Materials", [GH], []), "promote")
check("gusto: legal suffix on board", verdict("Gusto", None, "Gusto, Inc.", [GH], []), "promote")
check("aptos: 'Labs' dropped on board", verdict("Aptos Labs", None, "Aptos", [GH], []), "promote")
check("own domain in postings", verdict("Neon", "https://neon.tech",
      None, [LV], ["Build Postgres at neon.tech"]), "promote")
check("postings link to own site", verdict("Acme", "https://acme.com",
      "Something Else", ["https://careers.acme.com/j/1"], []), "promote")

print("all logic checks passed (including board identity)")

# ── company news (appended 2026-11-02) ─────────────────────────────────────
from news.tagging import mentions, phrases_for, tag, title_key, url_key  # noqa: E402

check("news: funding", tag("Rocket Lab raises $40M Series B to scale Neutron"), ["funding"])
check("news: layoffs", tag("Peloton lays off 6% of staff in latest restructuring"), ["layoffs"])
check("news: laid off", tag("Hundreds laid off at Rivian plant"), ["layoffs"])
check("news: freeze beats hiring", tag("Salesforce pauses hiring for engineers"), ["hiring_freeze"])
check("news: leadership", tag("Stripe names former Google exec as new CFO"), ["leadership"])
check("news: ceo exit", tag("Intel CEO steps down after board clash"), ["leadership"])
check("news: acquisition", tag("Databricks to acquire Tabular for $1B"), ["acquisition"])
check("news: launch", tag("Anthropic launches new Claude models"), ["launch"])
# Found in the first local run: the noun is not a product launch.
check("news: launch noun", tag("Rocket Lab raises $350M", "The launch company said the round..."),
      ["funding"])
check("news: hiring", tag("Anduril plans to hire 1,000 at new Ohio factory"), ["hiring"])
check("news: untagged", tag("Five things to know about Waymo"), [])
check("news: order", tag("Brex lays off 20% as it raises $50M at lower valuation"),
      ["layoffs", "funding"])

# Matching is case-sensitive and word-bounded: the name, not the word.
check("news: apple co", mentions(["Apple"], "Apple cuts Vision Pro production"), True)
check("news: apple pie", mentions(["Apple"], "The best apple pie recipes of the fall"), False)
check("news: substring", mentions(["Ramp"], "Shipping firms rampup capacity"), False)
check("news: in description", mentions(["Figma"], "Design tools roundup", "Figma ships Dev Mode"), True)
check("news: curly apostrophe", mentions(["Lowe's"], "Lowe’s expands pro business"), True)
# Ambiguous names search for something specific, too-generic ones not at all.
check("news: target override", phrases_for("Target")[0], "Target Corp")
check("news: generic skipped", phrases_for("Future"), [])
check("news: suffix stripped", phrases_for("Gusto, Inc."), ["Gusto"])
check("news: paren stripped", phrases_for("Acme (ACM)"), ["Acme"])
check("news: leading the", phrases_for("The Trade Desk"), ["Trade Desk"])

# Dedupe keys: the same article under tracking params, and the same wire
# story under two outlets' headline suffixes, must collapse.
check("news: url key", url_key("https://www.reuters.com/tech/x/?utm_source=a&id=7"),
      url_key("http://reuters.com/tech/x?id=7"))
check("news: title key", title_key("Rocket Lab raises $40M - Reuters"),
      title_key("Rocket Lab raises $40M | Yahoo Finance"))
check("news: hyphen kept", title_key("Rocket Lab's re-usable booster flies"),
      "rocket lab s re usable booster flies")

if failures:
    print(f"FAILED ({len(failures)}):")
    for f in failures:
        print("  -", f)
    sys.exit(1)
print("all logic checks passed (including company news)")
