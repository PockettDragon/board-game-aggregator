import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const sdk = vi.hoisted(() => ({ initData: "", close: vi.fn() }));
vi.mock("@twa-dev/sdk", () => ({ default: sdk }));

const apiMock = vi.hoisted(() => ({
  me: vi.fn(),
  saveProfile: vi.fn(),
  games: vi.fn(),
  game: vi.fn(),
  createGame: vi.fn(),
  join: vi.fn(),
  leave: vi.fn(),
  clubs: vi.fn(),
  users: vi.fn(),
}));
vi.mock("./api", async (importOriginal) => ({
  ...(await importOriginal<typeof import("./api")>()),
  api: apiMock,
}));

import App from "./App";
import { ApiError, PAGE_SIZE } from "./api";
import { makeGame, makeProfile } from "./test/fixtures";

beforeEach(() => {
  vi.clearAllMocks();
  apiMock.me.mockResolvedValue(makeProfile());
  apiMock.clubs.mockResolvedValue([]);
  apiMock.games.mockResolvedValue([makeGame()]);
});

describe("App", () => {
  it("shows upcoming games on the home page", async () => {
    render(<App />);
    expect(await screen.findByText("Вечер Каркассона")).toBeInTheDocument();
    expect(screen.getByText("Ближайшие игры")).toBeInTheDocument();
  });

  it("applies the game type filter on the server", async () => {
    render(<App />);
    await screen.findByText("Вечер Каркассона");
    fireEvent.click(screen.getByRole("button", { name: /Игры/ }));
    fireEvent.change(await screen.findByDisplayValue("Все игры"), {
      target: { value: "rpg" },
    });
    await waitFor(() =>
      expect(apiMock.games).toHaveBeenCalledWith(
        expect.objectContaining({ type: "rpg" }),
        0,
      ),
    );
  });

  it("loads the next page with the correct offset", async () => {
    const firstPage = Array.from({ length: PAGE_SIZE }, (_, i) =>
      makeGame({ id: i + 1, title: `Игра ${i + 1}` }),
    );
    apiMock.games.mockImplementation(async (_filters: unknown, offset = 0) =>
      offset === 0
        ? firstPage
        : [makeGame({ id: 999, title: "Последняя игра" })],
    );
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: /Игры/ }));
    fireEvent.click(
      await screen.findByRole("button", { name: "Показать ещё" }),
    );
    expect(await screen.findByText("Последняя игра")).toBeInTheDocument();
    expect(apiMock.games).toHaveBeenCalledWith(expect.anything(), PAGE_SIZE);
    await waitFor(() =>
      expect(
        screen.queryByRole("button", { name: "Показать ещё" }),
      ).not.toBeInTheDocument(),
    );
  });

  it("registers for a game and updates only that game", async () => {
    apiMock.join.mockResolvedValue({ status: "registered" });
    apiMock.game.mockResolvedValue(
      makeGame({
        is_registered: true,
        participants_count: 2,
        available_places: 2,
      }),
    );
    render(<App />);
    fireEvent.click(await screen.findByText("Вечер Каркассона"));
    fireEvent.click(
      await screen.findByRole("button", { name: "Записаться на игру" }),
    );
    expect(
      await screen.findByRole("button", { name: "Отменить запись" }),
    ).toBeInTheDocument();
    expect(apiMock.join).toHaveBeenCalledWith(1);
    expect(apiMock.game).toHaveBeenCalledWith(1);
  });

  it("shows a server error and refreshes the game when sign-up fails", async () => {
    apiMock.join.mockRejectedValue(
      new ApiError("Свободных мест больше нет", 409),
    );
    apiMock.game.mockResolvedValue(
      makeGame({ available_places: 0, participants_count: 4 }),
    );
    render(<App />);
    fireEvent.click(await screen.findByText("Вечер Каркассона"));
    fireEvent.click(
      await screen.findByRole("button", { name: "Записаться на игру" }),
    );
    expect(
      await screen.findByText("Свободных мест больше нет"),
    ).toBeInTheDocument();
    expect(
      await screen.findByRole("button", { name: "Нет свободных мест" }),
    ).toBeDisabled();
  });

  it("shows the session-expired screen on 401 and can close the app", async () => {
    apiMock.me.mockRejectedValue(
      new ApiError("Срок действия Telegram Init Data истёк", 401),
    );
    render(<App />);
    expect(await screen.findByText("Сессия истекла")).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Закрыть приложение" }));
    expect(sdk.close).toHaveBeenCalledOnce();
  });

  it("opens the players search and explains the empty result", async () => {
    apiMock.users.mockResolvedValue([]);
    render(<App />);
    fireEvent.click(
      await screen.findByRole("button", { name: /Найти игроков/ }),
    );
    expect(await screen.findByText("Игроки не найдены")).toBeInTheDocument();
  });
});
