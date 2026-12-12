import type { FormEvent } from "react";
import type { Club, NewGame } from "../types";
import { dateInput } from "../utils";
import { Modal } from "./Basics";

export function CreateGameModal({
  clubs,
  defaultCity,
  busy,
  onSubmit,
  onClose,
}: {
  clubs: Club[];
  defaultCity: string;
  busy: boolean;
  onSubmit: (payload: NewGame) => void;
  onClose: () => void;
}) {
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string, fallback = "") =>
      String(form.get(name) || fallback);
    onSubmit({
      title: text("title"),
      description: text("description"),
      game_type: text("game_type", "board") as NewGame["game_type"],
      starts_at: new Date(text("starts_at")).toISOString(),
      city: text("city", defaultCity),
      venue: text("venue"),
      max_players: Number(form.get("max_players") || 4),
      price: Number(form.get("price") || 0),
      experience: text("experience", "Любой"),
      club_id: form.get("club_id") ? Number(form.get("club_id")) : null,
    });
  }

  return (
    <Modal title="Новое мероприятие" close={onClose}>
      <form className="stack-form" onSubmit={handleSubmit}>
        <label>
          Название
          <input
            name="title"
            required
            minLength={2}
            placeholder="Например, вечер настольных игр"
          />
        </label>
        <label>
          Тип игры
          <select name="game_type">
            <option value="board">Настольная игра</option>
            <option value="rpg">Настольная ролевая игра (НРИ)</option>
          </select>
        </label>
        <label>
          Описание
          <textarea
            name="description"
            rows={3}
            placeholder="Что ждёт участников?"
          />
        </label>
        <label>
          Дата и время
          <input
            name="starts_at"
            type="datetime-local"
            required
            min={dateInput(0)}
            defaultValue={dateInput(2)}
          />
        </label>
        <div className="two-fields">
          <label>
            Город
            <input
              name="city"
              required
              defaultValue={defaultCity || "Москва"}
            />
          </label>
          <label>
            Макс. игроков
            <input
              name="max_players"
              type="number"
              min="2"
              max="50"
              defaultValue="4"
              required
            />
          </label>
        </div>
        <label>
          Место проведения
          <input
            name="venue"
            required
            placeholder="Адрес или название площадки"
          />
        </label>
        <div className="two-fields">
          <label>
            Стоимость, ₽
            <input
              name="price"
              type="number"
              min="0"
              max="100000"
              defaultValue="0"
            />
          </label>
          <label>
            Опыт
            <select name="experience">
              <option>Любой</option>
              <option>Новичок</option>
              <option>Есть опыт</option>
              <option>Опытный</option>
            </select>
          </label>
        </div>
        <label>
          Клуб (необязательно)
          <select name="club_id" defaultValue="">
            <option value="">Без привязки к клубу</option>
            {clubs.map((club) => (
              <option key={club.id} value={club.id}>
                {club.name}
              </option>
            ))}
          </select>
        </label>
        <button className="primary-button full-button" disabled={busy}>
          {busy ? "Публикуем…" : "Опубликовать игру"}
        </button>
      </form>
    </Modal>
  );
}
