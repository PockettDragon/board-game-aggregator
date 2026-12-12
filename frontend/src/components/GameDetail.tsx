import { Invite } from "./Invite";
import type { Game } from "../types";
import { registrationLabels, dateLabel, priceLabel } from "../utils";

function Fact({ label, value }: { label: string; value: string }) {
  return (
    <div className="fact">
      <small>{label}</small>
      <strong>{value}</strong>
    </div>
  );
}

export function GameDetail({
  game,
  busy,
  owner,
  stale,
  onJoin,
}: {
  game: Game;
  busy: boolean;
  owner?: boolean;
  stale?: boolean;
  onJoin: () => void;
}) {
  const isRpg = game.game_type === "rpg";
  const full = !game.is_registered && game.available_places === 0;
  const closedLabel =
    game.status === "cancelled"
      ? "Встреча отменена"
      : game.status === "completed"
        ? "Встреча завершена"
        : Date.parse(game.starts_at) <= Date.now()
          ? "Встреча уже началась"
          : "";
  const label = stale
    ? "Обновите карточку"
    : busy
      ? "Обновляем…"
      : closedLabel ||
        (game.is_registered
          ? "Отменить запись"
          : full
            ? "Нет свободных мест"
            : "Записаться на игру");
  return (
    <div className="detail-card panel">
      <div className={"detail-art " + (isRpg ? "cover-rpg" : "cover-board")}>
        <span>{isRpg ? "НАСТОЛЬНАЯ РОЛЕВАЯ ИГРА" : "НАСТОЛЬНАЯ ИГРА"}</span>
        <strong>{isRpg ? "⚔" : "⚄"}</strong>
      </div>
      <div className="eyebrow muted">
        {isRpg ? "НРИ" : "BOARD GAME"} · {game.experience}
      </div>
      <h1>{game.title}</h1>
      {closedLabel && (
        <p role="status">
          {closedLabel} {game.cancellation_reason}
        </p>
      )}
      {owner && <p>Вы организатор встречи</p>}
      {!stale && game.registration_status && (
        <p>{registrationLabels[game.registration_status]}</p>
      )}
      <div className="invite">
        {game.solo_welcome && <span>Можно одному</span>}
        {["Любой", "Новичок"].includes(game.experience) && (
          <span>Подходит новичкам</span>
        )}
      </div>
      <p className="detail-description">
        {game.description || "Организатор пока не добавил описание."}
      </p>
      <div className="detail-facts">
        <Fact label="Дата и время" value={dateLabel(game.starts_at)} />
        <Fact label="Место" value={game.venue + ", " + game.city} />
        {game.duration_minutes && (
          <Fact label="Длительность" value={game.duration_minutes + " мин"} />
        )}
        {game.entrance && <Fact label="Как войти" value={game.entrance} />}
        {game.price_details && (
          <Fact label="Что входит в стоимость" value={game.price_details} />
        )}
        {game.language && <Fact label="Язык" value={game.language} />}
        {isRpg && game.rpg_system && (
          <Fact label="Система НРИ" value={game.rpg_system} />
        )}
        {game.participation_rules && (
          <Fact label="Правила участия" value={game.participation_rules} />
        )}
        <Fact label="Организатор" value={game.organizer_name} />
        {game.organizer_contact && (
          <a
            className="text-button"
            href={game.organizer_contact}
            target="_blank"
            rel="noopener noreferrer"
          >
            Связаться с организатором
          </a>
        )}
        <Fact
          label="Участники"
          value={game.participants_count + " из " + game.max_players}
        />
        <Fact label="Стоимость" value={priceLabel(game.price)} />
        {!closedLabel && (
          <Fact label="Свободно мест" value={String(game.available_places)} />
        )}
      </div>
      {full && !closedLabel && game.organizer_contact && (
        <p>Мест нет. Уточните у организатора, возможен ли резерв.</p>
      )}
      {!owner && (
        <button
          className={
            game.is_registered
              ? "outline-button full-button"
              : "primary-button full-button"
          }
          disabled={stale || busy || full || Boolean(closedLabel)}
          onClick={onJoin}
        >
          {label}
        </button>
      )}
      {!closedLabel && <Invite id={game.id} title={game.title} />}
    </div>
  );
}
