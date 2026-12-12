import { useState, type FormEvent } from "react";
import type { Club, Game, NewGame } from "../types";
import { dateInput, moscowDateToIso } from "../utils";
import { Modal } from "./Basics";

export function CreateGameModal({
  source,
  editing,
  clubs,
  defaultCity,
  busy,
  onSubmit,
  onClose,
}: {
  source?: Game;
  editing?: boolean;
  clubs: Club[];
  defaultCity: string;
  busy: boolean;
  onSubmit: (payload: NewGame) => void;
  onClose: () => void;
}) {
  const [clubId, setClubId] = useState(source?.club_id ?? null);
  const selected = clubs.find((c) => c.id === clubId);
  const originalDate =
    editing && source ? dateInput(0, Date.parse(source.starts_at)) : undefined;
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    const text = (name: string, fallback = "") =>
      String(form.get(name) || fallback);
    onSubmit({
      solo_welcome: true,
      entrance: text("entrance"),
      price_details: text("price_details"),
      duration_minutes: Number(form.get("duration_minutes")),
      language: text("language"),
      rpg_system: text("game_type") === "rpg" ? text("rpg_system") : "",
      participation_rules: text("participation_rules"),
      title: text("title"),
      description: text("description"),
      game_type: text("game_type", "board") as NewGame["game_type"],
      starts_at:
        source && originalDate === text("starts_at")
          ? source.starts_at
          : moscowDateToIso(text("starts_at")),
      city: text("city", defaultCity),
      venue: text("venue"),
      max_players: Number(form.get("max_players") || 4),
      price: Number(form.get("price") || 0),
      experience: text("experience", "Любой"),
      club_id: form.get("club_id") ? Number(form.get("club_id")) : null,
    });
  }

  return (
    <Modal
      title={
        editing
          ? "Изменить встречу"
          : source
            ? "Повторить встречу"
            : "Новое мероприятие"
      }
      close={onClose}
    >
      <form className="stack-form" onSubmit={handleSubmit}>
        <label>
          Название
          <input
            name="title"
            defaultValue={source?.title}
            maxLength={120}
            required
            minLength={2}
            placeholder="Например, вечер настольных игр"
          />
        </label>
        <label>
          Тип игры
          <select name="game_type" defaultValue={source?.game_type}>
            <option value="board">Настольная игра</option>
            <option value="rpg">Настольная ролевая игра (НРИ)</option>
          </select>
        </label>
        <label>
          Описание
          <textarea
            name="description"
            defaultValue={source?.description}
            maxLength={2000}
            rows={3}
            placeholder="Что ждёт участников?"
          />
        </label>
        <label>
          Дата и время (МСК)
          <input
            name="starts_at"
            type="datetime-local"
            required
            min={dateInput(0)}
            defaultValue={originalDate ?? (source ? "" : dateInput(2))}
          />
        </label>
        <div className="two-fields">
          <label>
            Город
            <input
              name="city"
              required
              key={clubId ?? "city"}
              readOnly={!!selected}
              defaultValue={
                selected?.city || source?.city || defaultCity || "Москва"
              }
              minLength={2}
              maxLength={80}
            />
          </label>
          <label>
            Мест для записи
            <input
              name="max_players"
              type="number"
              min={editing ? Math.max(1, source?.participants_count ?? 0) : 1}
              max="50"
              defaultValue={source?.max_players ?? 4}
              required
            />
          </label>
        </div>
        <label>
          Точный адрес
          <input
            name="venue"
            key={clubId ?? "venue"}
            readOnly={!!selected}
            defaultValue={selected?.address ?? source?.venue}
            minLength={2}
            maxLength={240}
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
              step="0.01"
              defaultValue={source?.price ?? 0}
            />
          </label>
          <label>
            Опыт
            <select name="experience" defaultValue={source?.experience}>
              <option>Любой</option>
              <option>Новичок</option>
              <option>Есть опыт</option>
              <option>Опытный</option>
            </select>
          </label>
        </div>
        <label>
          {import.meta.env.PROD
            ? "Согласованная площадка"
            : "Клуб (необязательно)"}
          <select
            required={import.meta.env.PROD}
            name="club_id"
            value={clubId ?? ""}
            onChange={(e) => setClubId(Number(e.target.value) || null)}
          >
            <option value="">
              {import.meta.env.PROD
                ? "Выберите площадку"
                : "Без привязки к клубу"}
            </option>
            {clubs.map((club) => (
              <option key={club.id} value={club.id}>
                {club.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Как войти
          <input
            name="entrance"
            required
            maxLength={240}
            defaultValue={source?.entrance}
          />
        </label>
        <label>
          Что входит в стоимость
          <input
            name="price_details"
            required
            maxLength={240}
            defaultValue={source?.price_details}
            placeholder="Например, аренда стола и игры"
          />
        </label>
        <div className="two-fields">
          <label>
            Длительность, мин
            <input
              name="duration_minutes"
              type="number"
              min={1}
              max={1440}
              required
              defaultValue={source?.duration_minutes ?? ""}
            />
          </label>
          <label>
            Язык
            <input
              name="language"
              maxLength={60}
              defaultValue={source?.language}
            />
          </label>
        </div>
        <label>
          Система НРИ (для ролевых игр)
          <input
            name="rpg_system"
            maxLength={80}
            defaultValue={source?.rpg_system}
          />
        </label>
        <label>
          Правила участия
          <textarea
            name="participation_rules"
            required
            maxLength={1000}
            defaultValue={source?.participation_rules}
            placeholder="Укажите требования и минимальный состав, если он нужен"
          />
        </label>
        <label className="checkbox-label">
          <input
            type="checkbox"
            required
            defaultChecked={source?.solo_welcome}
          />{" "}
          <span>Можно прийти одному</span>
        </label>
        <button className="primary-button full-button" disabled={busy}>
          {busy
            ? "Сохраняем…"
            : editing
              ? "Сохранить изменения"
              : "Опубликовать игру"}
        </button>
      </form>
    </Modal>
  );
}
