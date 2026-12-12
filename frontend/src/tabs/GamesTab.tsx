import { Empty, Intro } from "../components/Basics";
import { GameCard } from "../components/GameCard";
import type { Game } from "../types";

export function GamesTab({
  games,
  city,
  kind,
  clubFilterActive,
  loading,
  hasMore,
  onCity,
  onKind,
  onResetClub,
  onOpenGame,
  onLoadMore,
  onCreate,
}: {
  games: Game[];
  city: string;
  kind: string;
  clubFilterActive: boolean;
  loading: boolean;
  hasMore: boolean;
  onCity: (value: string) => void;
  onKind: (value: string) => void;
  onResetClub: () => void;
  onOpenGame: (game: Game) => void;
  onLoadMore: () => void;
  onCreate?: () => void;
}) {
  return (
    <section>
      <Intro
        eyebrow="ИГРОВОЙ КАТАЛОГ"
        title={
          <>
            Найди свою
            <br />
            <span>партию.</span>
          </>
        }
        text="Выбирай событие и присоединяйся к игрокам."
      />
      <div className="filter-row">
        <input
          value={city}
          onChange={(e) => onCity(e.target.value)}
          placeholder="Город"
        />
        <select value={kind} onChange={(e) => onKind(e.target.value)}>
          <option value="">Все игры</option>
          <option value="board">Настольные</option>
          <option value="rpg">НРИ</option>
        </select>
      </div>
      <div className="list-meta">
        {loading ? "Загружаем…" : `Показано событий: ${games.length}`}
      </div>
      {clubFilterActive && (
        <button className="text-button" onClick={onResetClub}>
          Показать все игры ×
        </button>
      )}
      <div className="game-list">
        {games.map((game) => (
          <GameCard key={game.id} game={game} click={() => onOpenGame(game)} />
        ))}
        {!loading && games.length === 0 && (
          <Empty
            title="Ничего не найдено"
            text="Измени фильтры, чтобы увидеть больше игр."
            action={onCreate ? "Создать игру" : undefined}
            onAction={onCreate}
          />
        )}
      </div>
      {hasMore && (
        <button
          className="outline-button full-button"
          disabled={loading}
          onClick={onLoadMore}
        >
          Показать ещё
        </button>
      )}
      {onCreate && (
        <button className="outline-button full-button" onClick={onCreate}>
          ＋ Создать мероприятие
        </button>
      )}
    </section>
  );
}
