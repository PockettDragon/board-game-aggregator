import { useEffect, useState } from "react";
import { api } from "../api";
import type { Game, Participant, Attendance } from "../types";

type Props = {
  game: Game;
  onEdit: (mode: "copy" | "edit") => void;
  onUpdate: (game: Game) => void;
  onError: (error: unknown, fallback: string) => void;
  busy: boolean;
  setBusy: (value: boolean) => void;
};

const labels = {
  registered: "Без отметки",
  cancelled: "Запись отменена",
  attended: "Пришёл",
  no_show: "Не пришёл",
};

export function OrganizerPanel({
  game,
  onEdit,
  onUpdate,
  onError,
  busy,
  setBusy,
}: Props) {
  const [players, setPlayers] = useState<Participant[] | null>(null);
  const [failed, setFailed] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [closing, setClosing] = useState<"cancelled" | "completed" | null>(
    null,
  );
  const started = Date.parse(game.starts_at) <= Date.now();
  useEffect(() => {
    let current = true;
    setPlayers(null);
    setFailed(false);
    api
      .participants(game.id)
      .then((data) => {
        if (current) setPlayers(data);
      })
      .catch((error) => {
        if (!current) return;
        setFailed(true);
        onError(error, "Не удалось получить список");
      });
    return () => {
      current = false;
    };
  }, [game.id, game.status, game.participants_count, refresh, onError]);

  async function mark(player: Participant, status: Attendance) {
    setBusy(true);
    try {
      await api.attendance(game.id, player.user_id, status);
      setPlayers(
        (prev) =>
          prev?.map((item) =>
            item.user_id === player.user_id ? { ...item, status } : item,
          ) ?? null,
      );
    } catch (error) {
      onError(error, "Не удалось сохранить отметку");
      setRefresh((v) => v + 1);
    } finally {
      setBusy(false);
    }
  }

  async function close(reason: string) {
    if (!closing || busy) return;
    setBusy(true);
    try {
      onUpdate(await api.setGameStatus(game.id, closing, reason || undefined));
      setClosing(null);
    } catch (error) {
      onError(error, "Не удалось изменить статус");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="panel management">
      <h2>Управление встречей</h2>
      <div className="invite">
        {game.status === "published" && !started && (
          <button
            className="outline-button"
            disabled={busy}
            onClick={() => onEdit("edit")}
          >
            Изменить встречу
          </button>
        )}
        <button
          className="outline-button"
          disabled={busy}
          onClick={() => onEdit("copy")}
        >
          Повторить встречу
        </button>
      </div>
      <div className="section-heading">
        <h3>Участники</h3>
        <button
          className="text-button"
          disabled={busy}
          onClick={() => setRefresh((v) => v + 1)}
        >
          Обновить список
        </button>
      </div>
      {failed ? (
        <p role="alert">Список недоступен. Попробуйте обновить.</p>
      ) : players === null ? (
        <p role="status">Загружаем список…</p>
      ) : players.length === 0 ? (
        <p>Записей пока нет.</p>
      ) : (
        players.map((player) => (
          <div className="participant" key={player.user_id}>
            <strong>{player.display_name}</strong> · {labels[player.status]}
            {started &&
              game.status !== "cancelled" &&
              player.status !== "cancelled" && (
                <div className="invite">
                  {(["attended", "no_show"] as const).map((markAs) => (
                    <button
                      key={markAs}
                      className="outline-button"
                      disabled={busy || player.status === markAs}
                      onClick={() => void mark(player, markAs)}
                    >
                      {labels[markAs]}
                    </button>
                  ))}
                </div>
              )}
          </div>
        ))
      )}
      {game.status === "published" &&
        (closing ? (
          <form
            className="stack-form"
            onSubmit={(e) => {
              e.preventDefault();
              void close(
                String(
                  new FormData(e.currentTarget).get("reason") ?? "",
                ).trim(),
              );
            }}
          >
            {closing === "cancelled" ? (
              <label>
                Причина отмены (видна участникам)
                <input
                  name="reason"
                  required
                  pattern=".*\S.*"
                  maxLength={500}
                />
              </label>
            ) : (
              <p>
                Встреча состоялась? Неотмеченные записи останутся без отметки.
              </p>
            )}
            <button className="primary-button" disabled={busy}>
              {closing === "cancelled"
                ? "Подтвердить отмену"
                : "Подтвердить завершение"}
            </button>
            <button
              type="button"
              className="outline-button"
              disabled={busy}
              onClick={() => setClosing(null)}
            >
              Назад
            </button>
          </form>
        ) : (
          <div className="invite">
            {started && (
              <button
                className="primary-button"
                disabled={busy}
                onClick={() => setClosing("completed")}
              >
                Завершить встречу
              </button>
            )}
            <button
              className="outline-button"
              disabled={busy}
              onClick={() => setClosing("cancelled")}
            >
              Отменить встречу
            </button>
          </div>
        ))}
    </section>
  );
}
