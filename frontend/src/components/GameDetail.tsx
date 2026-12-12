import type { Game } from "../types";
import { dateLabel, priceLabel } from "../utils";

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
  onJoin,
}: {
  game: Game;
  busy: boolean;
  onJoin: () => void;
}) {
  const isRpg = game.game_type === "rpg";
  const full = !game.is_registered && game.available_places === 0;
  const label = busy
    ? "Обновляем…"
    : game.is_registered
      ? "Отменить запись"
      : full
        ? "Нет свободных мест"
        : "Записаться на игру";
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
      <p className="detail-description">
        {game.description || "Организатор пока не добавил описание."}
      </p>
      <div className="detail-facts">
        <Fact label="Дата и время" value={dateLabel(game.starts_at)} />
        <Fact label="Место" value={game.venue + ", " + game.city} />
        <Fact label="Организатор" value={game.organizer_name} />
        <Fact
          label="Участники"
          value={game.participants_count + " из " + game.max_players}
        />
        <Fact label="Стоимость" value={priceLabel(game.price)} />
        <Fact label="Свободно мест" value={String(game.available_places)} />
      </div>
      <button
        className={
          game.is_registered
            ? "outline-button full-button"
            : "primary-button full-button"
        }
        disabled={busy || full}
        onClick={onJoin}
      >
        {label}
      </button>
    </div>
  );
}
