"""Small closed pilot. Reconstruct outcomes from the transactional ledger."""

import csv
import hashlib
import hmac
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from io import StringIO
from typing import Literal
from urllib.parse import parse_qsl

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from ..auth import get_current_user, lock_current_user, require_admin, require_rules
from ..config import settings
from ..database import get_db
from ..models import Game, GameTransition, PilotEvent, User, utc_now
from ..moderation import record_operator_action

router = APIRouter(prefix="/api")
operator = APIRouter(prefix="/api/admin", tags=["analytics"], dependencies=[Depends(require_admin)])
MOSCOW = timezone(timedelta(hours=3))
WINDOW = timedelta(days=28)


class Event(BaseModel):
    kind: Literal["open", "view"]
    channel: Literal["direct", "club", "rudn", "other"] = "direct"
    game_id: int | None = Field(default=None, ge=1, le=2147483647)


@router.post("/events", status_code=204)
def capture(payload: Event, request: Request, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    user = lock_current_user(db, user)
    require_rules(user)
    if (payload.kind == "view") != (payload.game_id is not None):
        raise HTTPException(422, "Укажите встречу только для просмотра")
    if payload.game_id:
        game = db.get(Game, payload.game_id)
        if not game or game.moderated:
            raise HTTPException(404, "Нет встречи")
    # get_current_user has already authenticated this exact header.
    channel = payload.channel
    signed = request.headers.get("X-Telegram-Init-Data")
    if signed:
        param = dict(parse_qsl(signed)).get("start_param", "")
        code = param.split("_")[-1]
        channel = code if code in ("club", "rudn", "direct", "other") else "direct"
    key = f"{user.id}:{payload.game_id or 0}"
    if db.get(PilotEvent, key) is None:
        db.add(PilotEvent(key=key, user_id=user.id, game_id=payload.game_id, channel=channel))
        db.commit()


def ratio(n, d):
    return {"numerator": n, "denominator": d, "rate": n / d if d else None}


def period(start, end):
    if not 0 < (end - start).days <= 93 or start.year < 2000:
        raise HTTPException(422, "Укажите интервал от 1 до 93 дней начиная с 2000 года")
    return datetime.combine(start, time.min, MOSCOW), datetime.combine(end, time.min, MOSCOW)


@operator.get("/analytics")
def analytics(start: date, end: date, db: Session = Depends(get_db)):
    left, right = period(start, end)
    now = utc_now()
    games = db.scalars(select(Game).options(selectinload(Game.registrations)).order_by(Game.starts_at)).all()
    held = [g for g in games if g.status == "completed" and left <= g.starts_at < right]
    stats = Counter(r.status for g in held for r in g.registrations)
    # A coordinator can record a late withdrawal after the meeting has started.
    late = set(
        db.scalars(
            select(GameTransition.registration_id)
            .join(Game, Game.id == GameTransition.game_id)
            .where(
                Game.status == "completed",
                Game.starts_at >= left,
                Game.starts_at < right,
                GameTransition.registration_id.is_not(None),
                GameTransition.status == "cancelled",
                GameTransition.changed_at >= Game.starts_at,
            )
        )
    )
    late_count = sum(r.id in late and r.status == "cancelled" for g in held for r in g.registrations)
    visits = defaultdict(list)
    publications = Counter()
    pending = []
    for g in games:
        if left <= g.created_at < right:
            publications[g.creator_user_id] += 1
        if g.status == "completed":
            for r in g.registrations:
                if r.status == "attended":
                    visits[r.user_id].append(g.starts_at)
        if left <= g.starts_at < right and g.starts_at <= now and g.status != "cancelled":
            missing = len(g.active_registrations)
            if missing or g.status != "completed":
                pending.append({"game_id": g.id, "unknown": missing, "status": g.status})
    first = [times for times in visits.values() if left <= times[0] < right]
    eligible = [t for t in first if t[0] + WINDOW <= now]

    def repeats(group):
        return ratio(sum(any(t[0] < v <= t[0] + WINDOW for v in t[1:]) for t in group), len(group))

    available = [
        t for t in eligible if any(g.status == "completed" and t[0] < g.starts_at <= t[0] + WINDOW for g in games)
    ]
    # Acquisition cohort by first opening. Count each account once per step.
    events = db.scalars(select(PilotEvent).where(PilotEvent.created_at >= left, PilotEvent.created_at < right)).all()
    channels = defaultdict(set)
    viewed = set()
    for event in events:
        if event.game_id is None:
            channels[event.channel].add(event.user_id)
        else:
            viewed.add(event.user_id)
    booked = set()
    cancellations = 0
    by_id = {g.id: g for g in games}
    transitions = db.scalars(
        select(GameTransition)
        .where(
            GameTransition.changed_at >= left,
            GameTransition.changed_at < right,
            GameTransition.registration_id.is_not(None),
        )
        .options(selectinload(GameTransition.registration))
    )
    for row in transitions:
        if row.status == "registered":
            booked.add(row.registration.user_id)
        if (
            row.status == "cancelled"
            and row.actor_user_id == row.registration.user_id
            and by_id[row.game_id].creator_user_id != row.actor_user_id
        ):
            cancellations += 1
    visitors = {uid for uid, times in visits.items() if any(left <= v < right for v in times)}
    active = late_count + stats["attended"] + stats["no_show"] + stats["registered"]
    report = {
        "completed": len(held),
        "cancelled_games": sum(g.status == "cancelled" and left <= g.starts_at < right for g in games),
        "visits": stats["attended"],
        "new_visitors": len(first),
        "unknown": stats["registered"],
        "late_cancellations": late_count,
        "no_show": stats["no_show"],
        "fill": ratio(active, sum(g.max_players for g in held)),
        "attendance": ratio(stats["attended"], active),
        "player_cancellations": cancellations,
        "repeat_28d": repeats(eligible),
        "repeat_with_opportunity": repeats(available),
        "repeat_publishers": ratio(sum(n > 1 for n in publications.values()), len(publications)),
        "channels": {
            k: {
                "opened": len(ids),
                "viewed": len(ids & viewed),
                "registered": len(ids & booked),
                "visited": ratio(len(ids & visitors), len(ids)),
            }
            for k, ids in channels.items()
        },
        "needs_review": pending,
    }
    record_operator_action(db, "analytics_read", "game")
    db.commit()
    return report


def alias(kind, number):
    if number is None:
        return "NA"
    return (
        kind
        + "_"
        + hmac.new(settings.admin_token.encode(), f"pilot:{kind}:{number}".encode(), hashlib.sha256).hexdigest()[:20]
    )


def safe(value):
    text = str(value)
    return "'" + text if text.lstrip().startswith(("=", "+", "-", "@")) or text.startswith(("\t", "\r", "\n")) else text


@operator.get("/analytics.csv", response_class=Response)
def export(start: date, end: date, db: Session = Depends(get_db)):
    left, right = period(start, end)
    output = StringIO()
    writer = csv.writer(output)
    writer.writerow(
        [
            "game",
            "organizer",
            "club",
            "published_utc",
            "start_msk",
            "game_status",
            "capacity",
            "player",
            "channel",
            "first_registered_utc",
            "outcome",
            "history_utc",
        ]
    )
    sources = {e.user_id: e.channel for e in db.scalars(select(PilotEvent).where(PilotEvent.game_id.is_(None)))}
    games = db.scalars(
        select(Game)
        .where(Game.starts_at >= left, Game.starts_at < right)
        .options(selectinload(Game.registrations))
        .order_by(Game.starts_at, Game.id)
    ).all()
    history = defaultdict(list)
    for row in db.scalars(
        select(GameTransition)
        .join(Game, Game.id == GameTransition.game_id)
        .where(Game.starts_at >= left, Game.starts_at < right)
        .order_by(GameTransition.id)
    ):
        if row.registration_id:
            history[row.registration_id].append(row.changed_at.isoformat() + " " + row.status)
    for g in games:
        base = [
            alias("g", g.id),
            alias("u", g.creator_user_id),
            alias("c", g.club_id),
            g.created_at.isoformat(),
            g.starts_at.astimezone(MOSCOW).isoformat(),
            g.status,
            g.max_players,
        ]
        for r in g.registrations or [None]:
            values = (
                [
                    alias("u", r.user_id),
                    sources.get(r.user_id, "NA"),
                    r.created_at.isoformat(),
                    r.status,
                    " | ".join(history[r.id]) or "NA",
                ]
                if r
                else ["NA"] * 5
            )
            writer.writerow(map(safe, base + values))
    record_operator_action(db, "analytics_exported", "game")
    db.commit()
    return Response(
        output.getvalue().encode("utf-8-sig"),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=pilot.csv", "Cache-Control": "no-store"},
    )
