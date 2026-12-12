import WebApp from "@twa-dev/sdk";
import type {
  Policy,
  PrivacyRequest,
  PrivacyRequestKind,
} from "./components/PolicyPanel";
import type {
  Attendance,
  MyGamesScope,
  Participant,
  Club,
  Game,
  GameFilters,
  NewGame,
  Profile,
  PublicUser,
} from "./types";

const API_URL = (
  import.meta.env.VITE_API_URL ||
  (import.meta.env.PROD ? "" : "http://127.0.0.1:8000")
)
  .replace(/\/$/, "")
  .replace(/\/api$/, "");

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
    : import.meta.env.DEV
      ? { "X-Dev-User-Id": import.meta.env.VITE_DEV_USER_ID || "100001" }
      : {};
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
  const controller = new AbortController();
  const timeout = window.setTimeout(() => controller.abort(), 15000);
  try {
    const response = await fetch(API_URL + path, {
      ...init,
      signal: controller.signal,
      headers: {
        "Content-Type": "application/json",
        ...authHeaders(),
        ...(init.headers || {}),
      },
    });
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
    return (await response.json()) as T;
  } catch (error) {
    if (error instanceof ApiError) throw error;
    throw new ApiError(
      "Нет соединения с сервером. Проверьте интернет и попробуйте снова.",
      0,
    );
  } finally {
    window.clearTimeout(timeout);
  }
}

export const api = {
  telegramAccess: (allowed: boolean) =>
    request<{ allowed: boolean }>("/api/me/telegram-access", {
      method: "POST",
      body: JSON.stringify({ allowed }),
    }),
  track: (
    kind: "open" | "view",
    channel: "direct" | "rudn" | "club" | "other",
    game_id?: number,
  ) =>
    request<unknown>("/api/events", {
      method: "POST",
      body: JSON.stringify({ kind, channel, game_id }),
    }),
  me: () => request<Profile>("/api/me"),
  saveProfile: ({
    display_name,
    city,
    interests,
    experience,
    role,
    master_specialization,
    master_bio,
    discoverable,
    organizer_contact,
  }: Profile) =>
    request<Profile>("/api/me", {
      method: "PUT",
      body: JSON.stringify({
        display_name,
        city,
        interests,
        experience,
        role,
        master_specialization,
        master_bio,
        discoverable,
        organizer_contact,
      }),
    }),
  policy: () => request<Policy>("/api/policy"),
  acceptPolicy: (rules_version: string, consent_version: string | null) =>
    request<Profile>("/api/me/policy", {
      method: "PUT",
      body: JSON.stringify({ rules_version, consent_version }),
    }),
  privacyRequests: () => request<PrivacyRequest[]>("/api/me/privacy-requests"),
  createPrivacyRequest: (kind: PrivacyRequestKind) =>
    request<PrivacyRequest>("/api/me/privacy-requests", {
      method: "POST",
      body: JSON.stringify({ kind }),
    }),
  requestExport: (id: number) =>
    request<unknown>("/api/me/privacy-requests/" + id + "/export"),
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
  mine: (scope: MyGamesScope, offset = 0) =>
    request<Game[]>(
      "/api/games/mine" + buildQuery({ scope, offset, limit: PAGE_SIZE }),
    ),
  editGame: (id: number, payload: Partial<NewGame>) =>
    request<Game>(`/api/games/${id}`, {
      method: "PATCH",
      body: JSON.stringify(payload),
    }),
  setGameStatus: (
    id: number,
    status: "completed" | "cancelled",
    reason?: string,
  ) =>
    request<Game>(`/api/games/${id}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status, reason }),
    }),
  participants: (id: number) =>
    request<Participant[]>(`/api/games/${id}/registrations`),
  attendance: (id: number, userId: number, status: Attendance) =>
    request<{ status: string }>(`/api/games/${id}/registrations/${userId}`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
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
