import WebApp from "@twa-dev/sdk";
import type {
  Club,
  Game,
  GameFilters,
  NewGame,
  Profile,
  PublicUser,
} from "./types";

const API_URL = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

/** Размер страницы каталога игр; если сервер вернул ровно столько — возможно, есть следующая страница. */
export const PAGE_SIZE = 20;

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

/** Собирает query-строку, пропуская пустые значения. Не зависит от URLSearchParams.size (нет в старых WebView). */
export function buildQuery(
  params: Record<string, string | number | null | undefined>,
): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined || value === "") continue;
    search.set(key, String(value));
  }
  const query = search.toString();
  return query ? "?" + query : "";
}

function authHeaders(): Record<string, string> {
  return WebApp.initData
    ? { "X-Telegram-Init-Data": WebApp.initData }
    : { "X-Dev-User-Id": import.meta.env.VITE_DEV_USER_ID || "100001" };
}

/** FastAPI отдаёт detail строкой (HTTPException) или списком ошибок валидации (422). */
export function extractDetail(detail: unknown, fallback: string): string {
  if (typeof detail === "string" && detail) return detail;
  if (Array.isArray(detail)) {
    const messages = detail
      .map((item) =>
        item && typeof item.msg === "string"
          ? item.msg.replace(/^Value error, /, "")
          : "",
      )
      .filter(Boolean);
    if (messages.length) return messages.join(". ");
  }
  return fallback;
}

async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(API_URL + path, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...authHeaders(),
        ...(init.headers || {}),
      },
    });
  } catch {
    throw new ApiError(
      "Нет соединения с сервером. Проверьте интернет и попробуйте снова.",
      0,
    );
  }
  if (!response.ok) {
    let message = "Не удалось выполнить запрос";
    try {
      const body = await response.json();
      message = extractDetail(body.detail, message);
    } catch {
      /* Тело ответа может быть пустым. */
    }
    throw new ApiError(message, response.status);
  }
  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  me: () => request<Profile>("/api/me"),
  saveProfile: (payload: Profile) =>
    request<Profile>("/api/me", {
      method: "PUT",
      body: JSON.stringify(payload),
    }),
  games: (filters: GameFilters = {}, offset = 0, limit = PAGE_SIZE) =>
    request<Game[]>(
      "/api/games" +
        buildQuery({
          city: filters.city?.trim(),
          game_type: filters.type,
          club_id: filters.clubId,
          limit,
          offset,
        }),
    ),
  game: (id: number) => request<Game>("/api/games/" + id),
  createGame: (payload: NewGame) =>
    request<Game>("/api/games", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  join: (id: number) =>
    request<{ status: string }>("/api/games/" + id + "/registrations", {
      method: "POST",
    }),
  leave: (id: number) =>
    request<{ status: string }>("/api/games/" + id + "/registrations", {
      method: "DELETE",
    }),
  clubs: () => request<Club[]>("/api/clubs"),
  users: (city = "") =>
    request<PublicUser[]>("/api/users" + buildQuery({ city: city.trim() })),
};
