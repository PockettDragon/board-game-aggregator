import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const sdk = vi.hoisted(() => ({ initData: "", close: vi.fn() }));
vi.mock("@twa-dev/sdk", () => ({ default: sdk }));

import { api, ApiError, buildQuery, extractDetail } from "./api";

function mockFetch(status: number, body: unknown) {
  const fn = vi.fn().mockResolvedValue({
    ok: status >= 200 && status < 300,
    status,
    json: async () => body,
  });
  vi.stubGlobal("fetch", fn);
  return fn;
}

beforeEach(() => {
  sdk.initData = "";
});
afterEach(() => vi.unstubAllGlobals());

describe("buildQuery", () => {
  it("skips empty values and encodes the rest", () => {
    expect(buildQuery({ city: "", type: null, club: undefined })).toBe("");
    expect(buildQuery({ city: "Нижний Новгород", limit: 20 })).toBe(
      "?city=%D0%9D%D0%B8%D0%B6%D0%BD%D0%B8%D0%B9+%D0%9D%D0%BE%D0%B2%D0%B3%D0%BE%D1%80%D0%BE%D0%B4&limit=20",
    );
  });
});

describe("extractDetail", () => {
  it("handles strings, validation arrays and unknown values", () => {
    expect(extractDetail("Игра не найдена", "x")).toBe("Игра не найдена");
    expect(
      extractDetail(
        [{ msg: "Value error, Дата игры должна быть в будущем" }],
        "x",
      ),
    ).toBe("Дата игры должна быть в будущем");
    expect(extractDetail(undefined, "запасной")).toBe("запасной");
  });
});

describe("api requests", () => {
  it("uses the dev header outside of Telegram", async () => {
    const fetchMock = mockFetch(200, []);
    await api.games({ city: " Москва ", type: "rpg", clubId: 3 }, 20);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toContain(
      "/api/games?city=%D0%9C%D0%BE%D1%81%D0%BA%D0%B2%D0%B0&game_type=rpg&club_id=3&limit=20&offset=20",
    );
    expect(init.headers["X-Dev-User-Id"]).toBeDefined();
    expect(init.headers["X-Telegram-Init-Data"]).toBeUndefined();
  });

  it("sends Telegram init data inside Telegram", async () => {
    sdk.initData = "auth_date=1&hash=abc";
    const fetchMock = mockFetch(200, {});
    await api.me();
    const headers = fetchMock.mock.calls[0][1].headers;
    expect(headers["X-Telegram-Init-Data"]).toBe("auth_date=1&hash=abc");
    expect(headers["X-Dev-User-Id"]).toBeUndefined();
  });

  it("sends pagination and skips empty filters", async () => {
    const fetchMock = mockFetch(200, []);
    await api.games();
    expect(fetchMock.mock.calls[0][0]).toMatch(
      /\/api\/games\?limit=20&offset=0$/,
    );
  });

  it("turns server errors into ApiError with status and readable message", async () => {
    mockFetch(409, { detail: "Свободных мест больше нет" });
    await expect(api.join(1)).rejects.toMatchObject({
      name: "ApiError",
      status: 409,
      message: "Свободных мест больше нет",
    });
  });

  it("reads 422 validation errors", async () => {
    mockFetch(422, {
      detail: [{ msg: "Value error, Дата игры должна быть в будущем" }],
    });
    await expect(api.saveProfile({} as never)).rejects.toThrow(
      "Дата игры должна быть в будущем",
    );
  });

  it("reports network failures", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
    );
    const error = await api.me().catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(0);
  });
});

it("sends the signed context and only changed game data", async () => {
  sdk.initData = "test";
  const fn = mockFetch(200, {});
  await api.editGame(12, { venue: "Новый адрес" });
  await api.mine("organized", 20);
  await api.track("view", "club", 12);
  expect(fn.mock.calls[0][0]).toMatch(/\/api\/games\/12$/);
  expect(fn.mock.calls[0][1]).toMatchObject({
    method: "PATCH",
    body: JSON.stringify({ venue: "Новый адрес" }),
  });
  expect(fn.mock.calls[1][0]).toContain(
    "games/mine?scope=organized&offset=20&limit=20",
  );
  expect(fn.mock.calls[2][1]).toMatchObject({
    method: "POST",
    body: JSON.stringify({ kind: "view", channel: "club", game_id: 12 }),
    headers: { "X-Telegram-Init-Data": "test" },
  });
});
