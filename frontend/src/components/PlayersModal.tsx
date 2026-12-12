import type { PublicUser } from "../types";
import { roleLabel } from "../utils";
import { Empty, Modal } from "./Basics";

export function PlayersModal({
  players,
  city,
  onCityChange,
  onSearch,
  onClose,
}: {
  players: PublicUser[];
  city: string;
  onCityChange: (city: string) => void;
  onSearch: () => void;
  onClose: () => void;
}) {
  return (
    <Modal title="Игроки рядом" close={onClose}>
      <div className="player-search">
        <input
          value={city}
          onChange={(e) => onCityChange(e.target.value)}
          placeholder="Город"
        />
        <button className="small-button" onClick={onSearch}>
          Найти
        </button>
      </div>
      <div className="player-list">
        {players.map((player) => (
          <div className="player-card" key={player.id}>
            <div className="player-avatar">
              {player.display_name.slice(0, 1).toUpperCase()}
            </div>
            <div>
              <strong>{player.display_name}</strong>
              <p>
                {player.city} · {player.experience}
              </p>
              <small>
                {roleLabel[player.role]}
                {player.master_specialization
                  ? " · " + player.master_specialization
                  : ""}
              </small>
              <div className="tag-row">
                {player.interests.slice(0, 3).map((interest) => (
                  <span className="tag" key={interest}>
                    {interest}
                  </span>
                ))}
              </div>
            </div>
          </div>
        ))}
        {players.length === 0 && (
          <Empty
            title="Игроки не найдены"
            text="Пока никто в этом городе не разрешил показывать свой профиль в поиске."
          />
        )}
      </div>
    </Modal>
  );
}
