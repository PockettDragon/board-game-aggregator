import { useState, useEffect } from "react";
import type { Game, MyGamesScope } from "../types";
import { api, PAGE_SIZE } from "../api";
import { Empty } from "../components/Basics";
import { GameCard } from "../components/GameCard";

export function MyGames({
  scope,
  onScope,
  onOpen,
  canPublish,
  onError,
}: {
  scope: MyGamesScope;
  onScope: (scope: MyGamesScope) => void;
  onOpen: (game: Game) => void;
  canPublish: boolean;
  onError: (error: unknown, fallback: string) => void;
}) {
  const [offset, setOffset] = useState(0);
  const [games, setGames] = useState<Game[]>([]);
  const [hasMore, setHasMore] = useState(false);
  const [state, setState] = useState<"loading" | "failed" | "ready">("loading");
  const [retry, setRetry] = useState(0);
  useEffect(() => {
    let current = true;
    setState("loading");
    api
      .mine(scope, offset)
      .then((page) => {
        if (!current) return;
        setGames((prev) => (offset ? [...prev, ...page] : page));
        setHasMore(page.length === PAGE_SIZE);
        setState("ready");
      })
      .catch((error) => {
        if (!current) return;
        onError(error, "Не удалось загрузить встречи");
        setState("failed");
      });
    return () => {
      current = false;
    };
  }, [scope, offset, retry, onError]);
  return (
    <section>
      <div className="page-intro">
        <h1>{scope === "registered" ? "Мои игры" : "Мои мероприятия"}</h1>
      </div>
      {canPublish && (
        <div className="two-fields">
          {(["registered", "organized"] as const).map((s) => (
            <button
              key={s}
              className={s === scope ? "primary-button" : "outline-button"}
              aria-pressed={s === scope}
              onClick={() => onScope(s)}
            >
              {s === "registered" ? "Мои записи" : "Я организатор"}
            </button>
          ))}
        </div>
      )}
      <div className="game-list">
        {games.map((game) => (
          <GameCard key={game.id} game={game} click={() => onOpen(game)} />
        ))}
        {state === "loading" && <p role="status">Загружаем встречи…</p>}
        {state === "failed" && (
          <button
            className="outline-button"
            onClick={() => setRetry((i) => i + 1)}
          >
            Попробовать снова
          </button>
        )}
        {state === "ready" && games.length === 0 && (
          <Empty
            title="Здесь пока пусто"
            text={
              scope === "registered"
                ? "Выберите игру в каталоге и запишитесь."
                : "После публикации здесь появятся ваши встречи."
            }
          />
        )}
        {state === "ready" && hasMore && (
          <button
            className="outline-button"
            onClick={() => setOffset(games.length)}
          >
            Показать ещё
          </button>
        )}
      </div>
    </section>
  );
}
