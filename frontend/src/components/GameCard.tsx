import type { Game } from "../types";
import { registrationLabels, dateLabel, priceLabel } from "../utils";

export function GameCard({ game, click }: { game: Game; click: () => void }) {
  const isRpg = game.game_type === "rpg";
  return (
    <button className="game-card" onClick={click}>
      <div className={"game-cover " + (isRpg ? "cover-rpg" : "cover-board")}>
        <span>{isRpg ? "НРИ" : "BOARD GAME"}</span>
        <strong>{isRpg ? "⚔" : "⚄"}</strong>
      </div>
      <div className="game-card-body">
        <div className="card-topline">
          <span className="game-type">
            {isRpg ? "Настольная ролевая" : "Настольная игра"}
          </span>
          <span className="game-price">{priceLabel(game.price)}</span>
        </div>
        <h3>{game.title}</h3>
        <div className="game-facts">
          {game.status !== "published" ? (
            <span>
              {game.status === "cancelled"
                ? "Встреча отменена"
                : "Встреча завершена"}
            </span>
          ) : (
            <span>
              {game.available_places
                ? "Свободно мест: " + game.available_places
                : "Нет мест"}
            </span>
          )}
          {game.registration_status && (
            <span>{registrationLabels[game.registration_status]}</span>
          )}
        </div>
        <p className="game-description">{game.description}</p>
        <div className="game-facts">
          <span>◷ {dateLabel(game.starts_at)}</span>
          <span>
            ⌖ {game.city}, {game.venue}
          </span>
        </div>
        <div className="game-card-bottom">
          <span>
            ♙ {game.participants_count}/{game.max_players} игроков
          </span>
          <span className="card-link">Подробнее ↗</span>
        </div>
      </div>
    </button>
  );
}
