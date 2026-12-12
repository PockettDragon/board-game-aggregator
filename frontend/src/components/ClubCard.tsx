import type { Club } from "../types";

const SYMBOLS = ["⌖", "✣", "⚄"];

export function ClubCard({
  club,
  index,
  onViewGames,
}: {
  club: Club;
  index: number;
  onViewGames: () => void;
}) {
  return (
    <article className="club-card panel">
      <div className={"club-visual club-visual-" + (index % 3)}>
        <span className="club-symbol">{SYMBOLS[index % 3]}</span>
        <span className="club-city">{club.city}</span>
      </div>
      <div className="club-content">
        <div className="eyebrow muted">ИГРОВАЯ ПЛОЩАДКА</div>
        <h3>{club.name}</h3>
        <p>{club.description}</p>
        <div className="club-address">⌖ {club.address}</div>
        <div className="tag-row">
          {club.games.map((game) => (
            <span className="tag" key={game}>
              {game}
            </span>
          ))}
        </div>
        {club.contacts && (
          <div className="club-contact">Контакты: {club.contacts}</div>
        )}
        {club.website && (
          <a
            className="club-link"
            href={club.website}
            target="_blank"
            rel="noreferrer"
          >
            Сайт клуба ↗
          </a>
        )}
        {club.upcoming_games_count > 0 ? (
          <button className="text-button" onClick={onViewGames}>
            Мероприятия клуба ({club.upcoming_games_count}) →
          </button>
        ) : (
          <div className="club-contact">
            Пока нет опубликованных мероприятий
          </div>
        )}
      </div>
    </article>
  );
}
