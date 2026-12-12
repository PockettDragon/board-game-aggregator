import type { FormEvent } from "react";
import type { Profile } from "../types";

export function ProfileForm({
  profile,
  busy,
  onChange,
  onSubmit,
}: {
  profile: Profile;
  busy: boolean;
  onChange: <K extends keyof Profile>(key: K, value: Profile[K]) => void;
  onSubmit: (event: FormEvent<HTMLFormElement>) => void;
}) {
  return (
    <form className="profile-form panel" onSubmit={onSubmit}>
      <label>
        Игровое имя
        <input
          required
          minLength={2}
          maxLength={80}
          value={profile.display_name}
          onChange={(e) => onChange("display_name", e.target.value)}
          placeholder="Как тебя называть?"
        />
      </label>
      <label>
        Город
        <input
          required
          value={profile.city}
          onChange={(e) => onChange("city", e.target.value)}
        />
      </label>
      <label>
        Интересующие игры
        <input
          value={profile.interests.join(", ")}
          onChange={(e) =>
            onChange(
              "interests",
              e.target.value
                .split(",")
                .map((x) => x.trim())
                .filter(Boolean),
            )
          }
          placeholder="D&D, Каркассон, Манчкин"
        />
        <small>Перечисли через запятую.</small>
      </label>
      <label>
        Игровой опыт
        <select
          value={profile.experience}
          onChange={(e) => onChange("experience", e.target.value)}
        >
          <option>Новичок</option>
          <option>Есть опыт</option>
          <option>Опытный</option>
        </select>
      </label>
      <label>
        Моя роль
        <select
          value={profile.role}
          onChange={(e) => onChange("role", e.target.value as Profile["role"])}
        >
          <option value="player">Игрок</option>
          <option value="master">Мастер НРИ</option>
          <option value="organizer">Организатор</option>
        </select>
      </label>
      {profile.role === "master" && (
        <>
          <label>
            Специализация мастера
            <input
              value={profile.master_specialization}
              onChange={(e) =>
                onChange("master_specialization", e.target.value)
              }
              placeholder="D&D 5e, Pathfinder…"
            />
          </label>
          <label>
            Опыт мастера
            <textarea
              rows={3}
              value={profile.master_bio}
              onChange={(e) => onChange("master_bio", e.target.value)}
              placeholder="Расскажи о своём стиле и опыте."
            />
          </label>
        </>
      )}
      {profile.can_publish && (
        <label>
          Публичный Telegram-контакт организатора (для публикации)
          <input
            type="url"
            maxLength={240}
            value={profile.organizer_contact}
            onChange={(event) =>
              onChange("organizer_contact", event.target.value)
            }
            placeholder="https://t.me/..."
          />
        </label>
      )}
      {profile.player_search_enabled && (
        <label className="checkbox-label">
          <input
            type="checkbox"
            checked={profile.discoverable}
            onChange={(e) => onChange("discoverable", e.target.checked)}
          />
          <span>
            Показывать меня в поиске игроков
            <small>
              Другие игроки увидят игровое имя, город, роль и опыт. Выключено по
              умолчанию.
            </small>
          </span>
        </label>
      )}
      <button className="primary-button full-button" disabled={busy}>
        {busy ? "Сохраняем…" : "Сохранить профиль"}
      </button>
      <p className="privacy-note">
        Telegram ID используется для идентификации и не показывается другим
        игрокам.
      </p>
    </form>
  );
}
