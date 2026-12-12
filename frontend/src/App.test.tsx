import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const sdk = vi.hoisted(() => ({ initData: "", close: vi.fn() }));
vi.mock("@twa-dev/sdk", () => ({ default: sdk }));

const apiMock = vi.hoisted(() => ({
  track: vi.fn().mockResolvedValue(null),
  mine: vi.fn(),
  participants: vi.fn(),
  attendance: vi.fn(),
  setGameStatus: vi.fn(),
  editGame: vi.fn(),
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

describe("Пилот", () => {
  beforeEach(() => {
    apiMock.participants.mockResolvedValue([]);
    window.history.replaceState(null, "", "/");
  });

  it("открывает ссылку после входа и сохраняет отменённую встречу", async () => {
    window.history.replaceState(null, "", "/?startapp=g123_rudn");
    apiMock.game.mockResolvedValue(
      makeGame({
        id: 123,
        status: "cancelled",
        cancellation_reason: "Клуб закрыт",
      }),
    );
    render(<App />);
    expect(await screen.findByText(/Клуб закрыт/)).toBeVisible();
    expect(apiMock.game).toHaveBeenCalledWith(123);
    expect(apiMock.track).toHaveBeenCalledWith("view", "rudn", 123);
    expect(
      screen.getByRole("button", { name: "Встреча отменена" }),
    ).toBeDisabled();
    fireEvent.click(screen.getByText("Другие ближайшие встречи"));
    expect(await screen.findByDisplayValue("Все игры")).toBeVisible();
  });

  it("после неверной ссылки показывает альтернативы", async () => {
    window.history.replaceState(null, "", "/?startapp=g0_rudn");
    render(<App />);
    expect(await screen.findByText(/Ссылка неверна/)).toBeVisible();
    expect(await screen.findByText("Вечер Каркассона")).toBeVisible();
    expect(apiMock.game).not.toHaveBeenCalled();
  });

  it("повторяет загрузку после ошибки профиля", async () => {
    apiMock.me.mockRejectedValueOnce(new ApiError("Сбой", 503));
    render(<App />);
    fireEvent.click(await screen.findByText("Попробовать снова"));
    expect(await screen.findByText("Вечер Каркассона")).toBeVisible();
  });

  it("показывает историю независимо от каталога и разрешает отмену", async () => {
    const signed = makeGame({
      id: 60,
      title: "Другая игра",
      is_registered: true,
      registration_status: "registered",
    });
    apiMock.mine.mockResolvedValue([signed]);
    apiMock.leave.mockResolvedValue({ status: "cancelled" });
    apiMock.game.mockResolvedValue({
      ...signed,
      is_registered: false,
      registration_status: "cancelled",
    });
    render(<App />);
    await screen.findByText("Вечер Каркассона");
    fireEvent.click(screen.getByText("Мои игры"));
    fireEvent.click(await screen.findByText("Другая игра"));
    expect(apiMock.mine).toHaveBeenCalledWith("registered", 0);
    fireEvent.click(screen.getByText("Отменить запись"));
    expect(await screen.findByText("Записаться на игру")).toBeEnabled();
    expect(apiMock.leave).toHaveBeenCalledWith(60);
  });

  it("блокирует повторную запись после подтверждения до обновления", async () => {
    apiMock.join.mockResolvedValue({ status: "registered" });
    apiMock.game
      .mockRejectedValueOnce(new ApiError("Сбой", 0))
      .mockResolvedValue(makeGame({ is_registered: true }));
    render(<App />);
    fireEvent.click(await screen.findByText("Вечер Каркассона"));
    const join = screen.getByText("Записаться на игру");
    fireEvent.click(join);
    fireEvent.click(join);
    expect(await screen.findByText(/Сервер подтвердил запись/)).toBeVisible();
    expect(apiMock.join).toHaveBeenCalledOnce();
    expect(join).toBeDisabled();
    fireEvent.click(screen.getByText("Обновить карточку"));
    expect(await screen.findByText("Отменить запись")).toBeEnabled();
  });

  it("даёт организатору редактировать и отменить с причиной", async () => {
    apiMock.me.mockResolvedValue(
      makeProfile({ id: 10, organizer_contact: "https://t.me/tableup" }),
    );
    apiMock.editGame.mockResolvedValue(makeGame({ title: "Новый вечер" }));
    apiMock.setGameStatus.mockResolvedValue(
      makeGame({ status: "cancelled", cancellation_reason: "Выходной" }),
    );
    render(<App />);
    fireEvent.click(await screen.findByText("Вечер Каркассона"));
    expect(screen.queryByText("Записаться на игру")).toBeNull();
    expect(await screen.findByText("Записей пока нет.")).toBeVisible();
    fireEvent.click(screen.getByText("Изменить встречу"));
    expect(screen.getByLabelText("Дата и время (МСК)")).toHaveValue(
      "2030-05-01T20:00",
    );
    fireEvent.change(screen.getByLabelText("Название"), {
      target: { value: "Новый вечер" },
    });
    fireEvent.click(screen.getByText("Сохранить изменения"));
    expect(await screen.findByText("Новый вечер")).toBeVisible();
    expect(apiMock.editGame).toHaveBeenCalledWith(1, { title: "Новый вечер" });
    fireEvent.click(screen.getByText("Отменить встречу"));
    expect(apiMock.setGameStatus).not.toHaveBeenCalled();
    fireEvent.change(screen.getByLabelText(/Причина отмены/), {
      target: { value: "Выходной" },
    });
    fireEvent.click(screen.getByText("Подтвердить отмену"));
    expect(await screen.findByText(/Выходной/)).toBeVisible();
    expect(apiMock.setGameStatus).toHaveBeenCalledWith(
      1,
      "cancelled",
      "Выходной",
    );
  });

  it("отмечает и исправляет явку после начала", async () => {
    apiMock.me.mockResolvedValue(makeProfile({ id: 10 }));
    apiMock.games.mockResolvedValue([
      makeGame({ starts_at: "2020-01-01T00:00:00Z" }),
    ]);
    apiMock.participants.mockResolvedValue([
      { user_id: 20, status: "registered", display_name: "Саша" },
    ]);
    apiMock.attendance.mockResolvedValue({ status: "ok" });
    render(<App />);
    fireEvent.click(await screen.findByText("Вечер Каркассона"));
    fireEvent.click(await screen.findByRole("button", { name: "Пришёл" }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Пришёл" })).toBeDisabled(),
    );
    fireEvent.click(screen.getByRole("button", { name: "Не пришёл" }));
    await waitFor(() =>
      expect(screen.getByRole("button", { name: "Не пришёл" })).toBeDisabled(),
    );
    expect(apiMock.attendance).toHaveBeenLastCalledWith(1, 20, "no_show");
  });
});

it("проверяет запись при потере ответа на POST", async () => {
  window.history.replaceState(null, "", "/");
  apiMock.join.mockRejectedValueOnce(new ApiError("Сеть", 0));
  apiMock.game.mockResolvedValueOnce(makeGame({ is_registered: true }));
  render(<App />);
  fireEvent.click(await screen.findByText("Вечер Каркассона"));
  fireEvent.click(screen.getByText("Записаться на игру"));
  expect(
    await screen.findByText("Проверили запись. Вы в списке участников."),
  ).toBeVisible();
  expect(apiMock.join).toHaveBeenCalledOnce();
});

it("показывает ошибку и повторную загрузку для пустого кабинета", async () => {
  window.history.replaceState(null, "", "/");
  apiMock.mine
    .mockRejectedValueOnce(new ApiError("Сеть", 0))
    .mockResolvedValueOnce([]);
  render(<App />);
  await screen.findByText("Вечер Каркассона");
  fireEvent.click(screen.getByText("Мои игры"));
  fireEvent.click(await screen.findByText("Попробовать снова"));
  expect(await screen.findByText("Здесь пока пусто")).toBeVisible();
});
