import { Action, Empty } from "../components/Basics";
import { GameCard } from "../components/GameCard";
import type { Game } from "../types";

export function HomeTab({
  loading,
  upcoming,
  onOpenGame,
  onGames,
  onPlayers,
  onClubs,
  onCreate,
}: {
  loading: boolean;
  upcoming: Game[];
  onOpenGame: (game: Game) => void;
  onGames: () => void;
  onPlayers?: () => void;
  onClubs: () => void;
  onCreate?: () => void;
}) {
  return (
    <section>
      <div className="hero">
        <div className="eyebrow">
          <i className="pulse-dot" /> ИГРА НАЧИНАЕТСЯ ЗДЕСЬ
        </div>
        <h1>
          Твоя следующая
          <br />
          <span>игра уже рядом.</span>
        </h1>
        <p>Находи компанию, открывай новые игры и собирай свой стол.</p>
        <button className="primary-button hero-button" onClick={onGames}>
          Найти игру <b>↗</b>
        </button>
        <div className="hero-art">
          <div className="art-orbit orbit-one" />
          <div className="art-orbit orbit-two" />
          <div className="die die-main">⚄</div>
          <div className="die die-small">⚅</div>
        </div>
      </div>
      <div className="section-heading">
        <div>
          <div className="eyebrow muted">НАВИГАЦИЯ</div>
          <h2>Что будем делать?</h2>
        </div>
      </div>
      <div className="action-grid">
        <Action
          color="violet"
          icon="✣"
          title="Найти игру"
          desc="События рядом с тобой"
          click={onGames}
        />
        {onPlayers && (
          <Action
            color="blue"
            icon="◎"
            title="Найти игроков"
            desc="Люди с похожими интересами"
            click={onPlayers}
          />
        )}
        <Action
          color="orange"
          icon="⌖"
          title="Найти клуб"
          desc="Игровые пространства"
          click={onClubs}
        />
        {onCreate && (
          <Action
            color="green"
            icon="＋"
            title="Создать игру"
            desc="Собери свою компанию"
            click={onCreate}
          />
        )}
      </div>
      <div className="section-heading upcoming-heading">
        <div>
          <div className="eyebrow muted">НЕ ПРОПУСТИ</div>
          <h2>Ближайшие игры</h2>
        </div>
        <button className="text-button" onClick={onGames}>
          Все игры →
        </button>
      </div>
      <div className="game-list">
        {upcoming.map((game) => (
          <GameCard key={game.id} game={game} click={() => onOpenGame(game)} />
        ))}
        {loading && <p role="status">Загружаем игры…</p>}
        {!loading && upcoming.length === 0 && (
          <Empty
            title="Пока нет игр"
            text="Здесь появятся ближайшие встречи."
          />
        )}
      </div>
    </section>
  );
}
