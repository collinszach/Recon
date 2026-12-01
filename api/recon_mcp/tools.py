"""Recon's MCP tools.

Read tools are always on. Write tools register only when RECON_MCP_WRITE=true,
and run_scan only when RECON_MCP_ALLOW_SCAN=true (a scan spends Claude API
money and takes minutes). The remote endpoint is reachable from the internet,
so the default posture is read-only.
"""

import json
import os
from contextlib import contextmanager
from datetime import date, datetime, timedelta, timezone

from mcp.server.fastmcp import FastMCP
from sqlalchemy import func, or_, select

from db import (Application, ApplicationEvent, Company, DailyBrief, MailMessage,
                Role, ScanRun, SessionLocal, Startup, StartupContact)

STAGES = ["watching", "drafting", "applied", "screen", "onsite", "offer", "closed"]
MAX_LIMIT = 100


def _flag(name: str) -> bool:
    return os.getenv(name, "").strip().lower() in {"1", "true", "yes", "on"}


@contextmanager
def _session():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def _iso(v):
    return v.isoformat() if isinstance(v, (date, datetime)) else v


def _dump(obj) -> str:
    return json.dumps(obj, indent=2, default=_iso)


def _clip(text: str | None, n: int) -> str | None:
    if not text:
        return text
    return text if len(text) <= n else text[:n].rstrip() + " …"


def _role_row(r: Role) -> dict:
    co = r.company
    return {
        "id": r.id, "company": co.name if co else None, "company_tier": co.tier if co else None,
        "title": r.title, "location": r.location, "metro": r.metro, "remote": r.remote_flag,
        "fit": r.fit_score, "score_tier": r.score_tier, "domain": r.domain,
        "is_mba": r.is_mba, "is_product_pm": r.is_product_pm, "tc_estimate": r.tc_estimate,
        "status": r.status, "posted_at": r.posted_at, "first_seen": r.first_seen,
        "url": r.url, "why_fit": _clip(r.why_fit, 400),
    }


def _app_row(a: Application) -> dict:
    return {
        "id": a.id, "company": a.company_name, "title": a.role_title, "url": a.role_url,
        "stage": a.stage, "outcome": a.outcome, "applied_at": a.applied_at,
        "next_action": a.next_action, "next_action_due": a.next_action_due,
        "role_id": a.role_id, "updated_at": a.updated_at,
    }


def _limit(n: int) -> int:
    return max(1, min(int(n or 1), MAX_LIMIT))


def _track_mode() -> str:
    from config import settings
    return "intern" if settings.intern_only else settings.track_mode


def _feed(query=None, company=None, company_tier=None, mba_only=False,
          first_seen_within_days=None, posted_within_days=None, include_backfill=True,
          us_only=True, raw=False, min_fit=None, limit=25, count_only=False):
    """Mirror of main.list_roles' tracker feed (relevance = in_active_track, not the
    scorer). Kept here rather than imported because importing main builds the whole
    FastAPI app, which needs the web/ mount the mcp container doesn't have."""
    from scan.eligibility import eligibility_reason, off_target_reason
    from scan.geo import is_us
    from scan.intern_filter import in_active_track
    mode = _track_mode()
    now = datetime.now(timezone.utc)
    with _session() as db:
        q = (select(Role).join(Company)
             .where(Role.status.in_(["open", "changed"]))
             .where(Role.is_duplicate.is_(False))
             .where(or_(Role.interest.is_(None), Role.interest != "down"))
             .where(Company.dismissed_at.is_(None)))
        if not raw and mode == "intern":
            # Same coarse SQL prefilter as the API: without it every call loads
            # ~40k open roles with their JD text.
            q = q.where(or_(Role.title.ilike("%intern%"), Role.title.ilike("%co-op%"),
                            Role.title.ilike("%coop%")))
        if mba_only:
            q = q.where(Role.is_mba.is_(True))
        if min_fit:
            q = q.where(Role.fit_score >= min_fit)
        if company:
            q = q.where(Company.name.ilike(f"%{company}%"))
        if company_tier:
            q = q.where(Company.tier == company_tier.upper())
        if first_seen_within_days:
            q = q.where(Role.first_seen >= now - timedelta(days=first_seen_within_days))
        if posted_within_days is not None:
            q = q.where(Role.posted_at >= now - timedelta(days=posted_within_days))
        if not include_backfill:
            q = q.where(Role.is_backfill.is_(False))
        for word in (query or "").split():
            q = q.where(or_(Role.title.ilike(f"%{word}%"), Role.location.ilike(f"%{word}%")))
        q = q.order_by(func.coalesce(Role.posted_at, Role.first_seen).desc().nullslast())
        out, n = [], 0
        for r in db.scalars(q).yield_per(500):
            if us_only and not is_us(r.location, r.state, r.title):
                continue
            if not raw:
                if eligibility_reason(r.title, r.description) or off_target_reason(r.title, r.department):
                    continue
                if not in_active_track(r.title, r.department, mode):
                    continue
            n += 1
            if not count_only:
                out.append(_role_row(r))
                if len(out) >= limit:
                    break
        return n if count_only else out


def build_server(name: str = "recon", **settings) -> FastMCP:
    server = FastMCP(name, **settings)
    write_enabled = _flag("RECON_MCP_WRITE")
    scan_enabled = _flag("RECON_MCP_ALLOW_SCAN")

    # ── read ────────────────────────────────────────────────────────────────

    @server.tool()
    def recon_status() -> str:
        """Snapshot of Recon: roles in the tracker feed (all, and new in the last 24h
        and 7 days), applications by stage, pending inbox proposals, and the latest
        finished scan. Call this first to orient."""
        from config import settings as cfg
        with _session() as db:
            open_q = select(func.count()).select_from(Role).where(Role.status.in_(["open", "changed"]))
            stages = dict(db.execute(select(Application.stage, func.count())
                                     .group_by(Application.stage)).all())
            last = db.scalar(select(ScanRun).where(ScanRun.finished_at.isnot(None))
                             .order_by(ScanRun.started_at.desc()))
            running = db.scalar(select(func.count()).select_from(ScanRun)
                                .where(ScanRun.finished_at.is_(None),
                                       ScanRun.started_at >= datetime.now(timezone.utc) - timedelta(hours=2)))
            return _dump({
                "track_mode": _track_mode(), "scoring_enabled": cfg.scoring_enabled,
                "open_roles_all": db.scalar(open_q),
                "feed_roles": _feed(count_only=True),
                "feed_new_last_24h": _feed(first_seen_within_days=1, include_backfill=False,
                                           count_only=True),
                "feed_new_last_7d": _feed(first_seen_within_days=7, include_backfill=False,
                                          count_only=True),
                "scan_in_progress": bool(running),
                "tracked_companies": db.scalar(select(func.count()).select_from(Company)),
                "applications_by_stage": {s: stages.get(s, 0) for s in STAGES},
                "pending_inbox_proposals": db.scalar(select(func.count()).select_from(MailMessage)
                                                     .where(MailMessage.status == "pending")),
                "last_scan": None if not last else {
                    "started_at": last.started_at, "finished_at": last.finished_at,
                    "companies_scanned": last.companies_scanned, "new": last.new_count,
                    "changed": last.changed_count, "closed": last.closed_count,
                    "est_cost_usd": last.est_cost_usd, "errors": _clip(last.errors, 500),
                },
                "write_tools": write_enabled, "scan_tool": scan_enabled,
            })

    @server.tool()
    def search_roles(query: str | None = None, company: str | None = None,
                     company_tier: str | None = None, mba_only: bool = False,
                     first_seen_within_days: int | None = None,
                     posted_within_days: int | None = None,
                     include_backfill: bool = True, us_only: bool = True,
                     raw: bool = False, min_fit: float | None = None,
                     limit: int = 25) -> str:
        """Search Recon's tracker feed: open roles in the tracks Zach watches
        (internships), newest posting first. Applies the same filters as the app:
        not dismissed, not a duplicate, eligible (no PhD-only, undergrad-only or
        clearance roles), product/strategy/ops/data work, US. Recon's fit scorer is
        off, so most roles carry no fit score.
        query: words matched against title and location. company: name substring.
        company_tier: A, B or C. first_seen_within_days: Recon first saw it in the
        last N days. posted_within_days: the employer's posting date (undated roles
        excluded). include_backfill=false drops a newly connected board's back
        catalogue. raw=true skips the track and eligibility filters and searches
        every open role. min_fit only filters roles that do have a score."""
        return _dump(_feed(query=query, company=company, company_tier=company_tier,
                           mba_only=mba_only, first_seen_within_days=first_seen_within_days,
                           posted_within_days=posted_within_days,
                           include_backfill=include_backfill, us_only=us_only, raw=raw,
                           min_fit=min_fit, limit=_limit(limit)))

    @server.tool()
    def get_role(role_id: int) -> str:
        """Full detail for one role: scoring rationale, concerns and the job description
        (clipped to 6,000 characters)."""
        with _session() as db:
            r = db.get(Role, role_id)
            if not r:
                return f"role {role_id} not found"
            out = _role_row(r)
            out.update(why_fit=r.why_fit, concerns=r.concerns, curriculum_hook=r.curriculum_hook,
                       department=r.department, interest=r.interest,
                       description=_clip(r.description, 6000))
            return _dump(out)

    @server.tool()
    def list_companies(tier: str | None = None, query: str | None = None,
                       include_snoozed: bool = False, limit: int = 100) -> str:
        """Recon's target companies with tier, sector, ATS board (name and token),
        careers URL and notes. Use the ATS token to read public boards directly."""
        with _session() as db:
            q = select(Company).where(Company.dismissed_at.is_(None)).order_by(Company.tier, Company.name)
            if tier:
                q = q.where(Company.tier == tier.upper())
            if query:
                q = q.where(or_(Company.name.ilike(f"%{query}%"), Company.notes.ilike(f"%{query}%")))
            if not include_snoozed:
                q = q.where(or_(Company.snoozed_until.is_(None), Company.snoozed_until < date.today()))
            rows = db.scalars(q.limit(_limit(limit))).all()
            return _dump([{"id": c.id, "name": c.name, "tier": c.tier, "sector": c.sector,
                           "ats_name": c.ats_name, "ats_token": c.ats_token,
                           "careers_url": c.careers_url, "notes": _clip(c.notes, 300),
                           "snoozed_until": c.snoozed_until} for c in rows])

    @server.tool()
    def list_applications(stage: str | None = None, company: str | None = None,
                          include_closed: bool = False) -> str:
        """Pipeline applications. stage: watching, drafting, applied, screen, onsite,
        offer or closed. Closed ones are hidden unless include_closed or stage=closed."""
        with _session() as db:
            q = select(Application).order_by(Application.updated_at.desc())
            if stage:
                q = q.where(Application.stage == stage)
            elif not include_closed:
                q = q.where(Application.stage != "closed")
            if company:
                q = q.where(Application.company_name.ilike(f"%{company}%"))
            return _dump([_app_row(a) for a in db.scalars(q).all()])

    @server.tool()
    def get_application(app_id: int) -> str:
        """One application with its notes, stage history and linked emails."""
        with _session() as db:
            a = db.get(Application, app_id)
            if not a:
                return f"application {app_id} not found"
            out = _app_row(a)
            out["notes"] = a.notes
            out["history"] = [{"at": e.at, "from": e.from_stage, "to": e.to_stage,
                               "note": e.note, "actor": e.actor, "undone_at": e.undone_at}
                              for e in db.scalars(select(ApplicationEvent)
                                                  .where(ApplicationEvent.application_id == a.id)
                                                  .order_by(ApplicationEvent.at)).all()]
            out["emails"] = [{"received_at": m.received_at, "from": m.from_addr,
                              "subject": m.subject, "kind": m.kind, "status": m.status}
                             for m in db.scalars(select(MailMessage)
                                                 .where(MailMessage.application_id == a.id)
                                                 .order_by(MailMessage.received_at.desc())).all()]
            return _dump(out)

    @server.tool()
    def list_inbox_updates(days: int = 7, status: str | None = None, limit: int = 50) -> str:
        """Application emails Recon's Gmail poller classified (ack, screen, rejection,
        offer, info_request, other) in the last N days, with the proposed stage move and
        the phrase that triggered it. status: pending, accepted, dismissed, etc."""
        with _session() as db:
            cutoff = datetime.now(timezone.utc) - timedelta(days=days)
            q = (select(MailMessage).where(MailMessage.received_at >= cutoff)
                 .order_by(MailMessage.received_at.desc()))
            if status:
                q = q.where(MailMessage.status == status)
            rows = db.scalars(q.limit(_limit(limit))).all()
            return _dump([{"id": m.id, "received_at": m.received_at, "from": m.from_addr,
                           "subject": m.subject, "snippet": _clip(m.snippet, 300),
                           "kind": m.kind, "proposed_stage": m.proposed_stage,
                           "confidence": m.confidence, "evidence": _clip(m.evidence, 300),
                           "status": m.status, "application_id": m.application_id}
                          for m in rows])

    @server.tool()
    def list_startups(sector: str | None = None, query: str | None = None, limit: int = 50) -> str:
        """Startups Zach is tracking, newest first, with stage, funding and contacts.
        sector: fintech, defense, sustainability_energy, product_tech_data, other."""
        with _session() as db:
            q = select(Startup).order_by(Startup.created_at.desc())
            if sector:
                q = q.where(Startup.sector == sector)
            if query:
                q = q.where(or_(Startup.name.ilike(f"%{query}%"), Startup.one_liner.ilike(f"%{query}%")))
            rows = db.scalars(q.limit(_limit(limit))).all()
            return _dump([{"id": s.id, "name": s.name, "sector": s.sector, "stage": s.stage,
                           "hq": s.hq_location, "website": s.website, "one_liner": s.one_liner,
                           "last_round": {"type": s.last_round_type, "usd_m": s.last_round_m,
                                          "date": s.last_round_date},
                           "total_raised_m": s.total_raised_m, "notes": _clip(s.notes, 300),
                           "contacts": [{"name": c.name, "role": c.role, "linkedin": c.linkedin,
                                         "warmth": c.warmth} for c in s.contacts]}
                          for s in rows])

    @server.tool()
    def get_daily_brief(d: str | None = None) -> str:
        """The daily brief markdown for a date (YYYY-MM-DD), or the latest one."""
        with _session() as db:
            b = None
            if d:
                b = db.scalar(select(DailyBrief).where(DailyBrief.brief_date == date.fromisoformat(d)))
            if not b:
                b = db.scalar(select(DailyBrief).order_by(DailyBrief.brief_date.desc()))
            return b.markdown if b else "No brief yet."

    if write_enabled:
        _register_writes(server)
    if scan_enabled:
        @server.tool()
        def run_scan() -> str:
            """Run a full scan now (fetch boards, reconcile, score, brief). Slow and
            spends Claude API credit; prefer reading the last scan's results."""
            from scan.runner import run_daily_scan
            return _dump(run_daily_scan())

    return server


def _register_writes(server: FastMCP) -> None:

    @server.tool()
    def track_role(role_id: int | None = None, company: str | None = None,
                   title: str | None = None, url: str | None = None,
                   stage: str = "watching", note: str | None = None) -> str:
        """Add a role to the application pipeline. Pass role_id for a role Recon
        already has, or company + title (+ url) for one it doesn't. No-op if the
        role is already in the pipeline."""
        if stage not in STAGES:
            return f"stage must be one of {STAGES}"
        with _session() as db:
            r = db.get(Role, role_id) if role_id else None
            if role_id and not r:
                return f"role {role_id} not found"
            company_name = r.company.name if r else (company or "").strip()
            role_title = r.title if r else (title or "").strip()
            if not company_name or not role_title:
                return "need role_id, or company and title"
            dup = select(Application)
            dup = dup.where(Application.role_id == r.id) if r else dup.where(
                func.lower(Application.company_name) == company_name.lower(),
                func.lower(Application.role_title) == role_title.lower())
            existing = db.scalar(dup)
            if existing:
                return f"already tracked as application {existing.id} (stage {existing.stage})"
            a = Application(role_id=r.id if r else None, company_name=company_name,
                            role_title=role_title, role_url=(r.url if r else url), stage=stage,
                            notes=note)
            if stage == "applied":
                a.applied_at = datetime.now(timezone.utc)
            db.add(a)
            db.flush()
            db.add(ApplicationEvent(application_id=a.id, from_stage=None, to_stage=stage,
                                    note=note, actor="mcp"))
            db.commit()
            return f"tracked {company_name}: {role_title} as application {a.id} ({stage})"

    @server.tool()
    def update_application(app_id: int, stage: str | None = None, note: str | None = None,
                           next_action: str | None = None,
                           next_action_due: str | None = None) -> str:
        """Move an application to a new stage, append a note, or set the next action
        and its due date (YYYY-MM-DD). Stage changes are logged in its history."""
        if stage and stage not in STAGES:
            return f"stage must be one of {STAGES}"
        with _session() as db:
            a = db.get(Application, app_id)
            if not a:
                return f"application {app_id} not found"
            if stage and stage != a.stage:
                db.add(ApplicationEvent(application_id=a.id, from_stage=a.stage, to_stage=stage,
                                        note=note, actor="mcp"))
                a.stage = stage
                if stage == "applied" and a.applied_at is None:
                    a.applied_at = datetime.now(timezone.utc)
            if note:
                a.notes = f"{a.notes}\n{note}" if a.notes else note
            if next_action is not None:
                a.next_action = next_action
            if next_action_due is not None:
                a.next_action_due = date.fromisoformat(next_action_due) if next_action_due else None
            db.commit()
            return _dump(_app_row(a))

    @server.tool()
    def add_company(name: str, ats_name: str, ats_token: str | None = None, tier: str = "B",
                    careers_url: str | None = None, notes: str | None = None) -> str:
        """Add a target company. ats_name: greenhouse, ashby, lever, workday
        (token "tenant:dc:site"), jsearch_company (no public board) or manual."""
        with _session() as db:
            if db.scalar(select(Company).where(func.lower(Company.name) == name.strip().lower())):
                return f"{name} already tracked"
            db.add(Company(name=name.strip(), tier=tier.upper(), ats_name=ats_name,
                           ats_token=ats_token, careers_url=careers_url,
                           notes=notes or f"added via MCP {date.today()}"))
            db.commit()
            return f"added {name} ({ats_name}:{ats_token}) tier {tier.upper()}"

    @server.tool()
    def add_role(company: str, title: str, url: str | None = None,
                 location: str | None = None, description: str | None = None,
                 score: bool = True) -> str:
        """Add one role found outside Recon's scanned boards. Creates the company if
        unknown, geo-tags it and (score=true) scores it with Claude right away."""
        from parsers.base import NormalizedRole
        from scan.geo import metro_of
        with _session() as db:
            co = db.scalar(select(Company).where(func.lower(Company.name) == company.strip().lower()))
            if co is None:
                co = Company(name=company.strip(), tier="B", ats_name="manual",
                             notes=f"auto-added via MCP add_role {date.today()}")
                db.add(co)
                db.flush()
            nr = NormalizedRole(ats_job_id=f"manual:{url or title}", title=title,
                                location=location, description=description or "")
            if db.scalar(select(Role).where(Role.company_id == co.id,
                                            Role.ats_job_id == nr.ats_job_id)):
                return f"role already tracked for {co.name}"
            role = Role(company_id=co.id, ats_job_id=nr.ats_job_id, source="manual",
                        title=nr.title, location=nr.location, metro=metro_of(nr.location),
                        remote_flag=nr.remote_flag, url=url, description=nr.description or None,
                        description_hash=nr.description_hash, status="open")
            db.add(role)
            db.flush()
            if score:
                from scoring.claude_scorer import score_roles
                score_roles(db, [role])
            db.commit()
            return _dump(_role_row(role))

    @server.tool()
    def add_startup(name: str, sector: str | None = None, one_liner: str | None = None,
                    website: str | None = None, stage: str | None = None,
                    hq_location: str | None = None, last_round_type: str | None = None,
                    last_round_m: float | None = None, last_round_date: str | None = None,
                    notes: str | None = None) -> str:
        """Track a startup. sector: fintech, defense, sustainability_energy,
        product_tech_data or other. last_round_m is USD millions; date is YYYY-MM-DD.
        Only pass facts from a source you read."""
        with _session() as db:
            if db.scalar(select(Startup).where(func.lower(Startup.name) == name.strip().lower())):
                return f"{name} already tracked"
            s = Startup(name=name.strip(), sector=sector, one_liner=one_liner, website=website,
                        stage=stage, hq_location=hq_location, last_round_type=last_round_type,
                        last_round_m=last_round_m,
                        last_round_date=date.fromisoformat(last_round_date) if last_round_date else None,
                        notes=notes, source="mcp")
            db.add(s)
            db.commit()
            return f"added startup {s.name} (id {s.id})"

    @server.tool()
    def add_startup_contact(startup_id: int, name: str, role: str | None = None,
                            linkedin: str | None = None, email: str | None = None,
                            warmth: str | None = None, notes: str | None = None) -> str:
        """Add a real, sourced contact at a tracked startup. warmth: warm (shared
        Haas/VT/Deloitte tie), lukewarm, cold. Never invent people or emails."""
        with _session() as db:
            s = db.get(Startup, startup_id)
            if not s:
                return f"startup {startup_id} not found"
            if any((c.name or "").lower() == name.strip().lower() for c in s.contacts):
                return f"{name} already listed for {s.name}"
            db.add(StartupContact(startup_id=s.id, name=name.strip(), role=role, linkedin=linkedin,
                                  email=email, warmth=warmth, notes=notes))
            db.commit()
            return f"added {name} to {s.name}"
