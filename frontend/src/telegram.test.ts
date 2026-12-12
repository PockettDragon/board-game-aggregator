import { it, expect, vi } from "vitest";
import { launchGame, inviteUrl } from "./telegram";
vi.mock("@twa-dev/sdk", () => ({ default: { initDataUnsafe: {} } }));
it("scopes shared links to a game and an allowlisted channel", () => {
  expect(launchGame("g123_rudn", "?game=999")).toEqual({
    id: 123,
    channel: "rudn",
    invalid: false,
  });
  expect(launchGame(undefined, "?game=3").id).toBe(3);
  expect(launchGame(undefined, "?tgWebAppStartParam=g7_club").id).toBe(7);
  expect(inviteUrl(42, "https://t.me/table_bot/app")).toBe(
    "https://t.me/table_bot/app?startapp=g42_direct",
  );
  expect(inviteUrl(42, "https://t.me/table_bot")).toBe(
    "https://t.me/table_bot?startapp=g42_direct",
  );
});
it.each([
  "g-1",
  "g0",
  "g123_bad",
  "g1_rudn/",
  "g2.1",
  "g01",
  "g9999999999999999",
  "g123?x=5",
])("rejects %s", (value) => {
  expect(launchGame(value, "?game=1")).toMatchObject({
    id: null,
    invalid: true,
  });
});
