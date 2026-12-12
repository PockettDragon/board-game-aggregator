import { fireEvent, render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";
import { Modal } from "./components/Basics";
import { ClubCard } from "./components/ClubCard";
import { GameCard } from "./components/GameCard";
import { GameDetail } from "./components/GameDetail";
import { ProfileForm } from "./components/ProfileForm";
import { makeGame, makeProfile } from "./test/fixtures";

vi.mock("@twa-dev/sdk", () => ({ default: { initData: "", close: vi.fn() } }));

describe("GameCard", () => {
  it("shows title, price and participants", () => {
    const click = vi.fn();
    render(
      <GameCard
        game={makeGame({ price: 300, participants_count: 2, max_players: 5 })}
        click={click}
      />,
    );
    expect(screen.getByText("Вечер Каркассона")).toBeInTheDocument();
    expect(screen.getByText(/300/)).toBeInTheDocument();
    expect(screen.getByText(/2\/5 игроков/)).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button"));
    expect(click).toHaveBeenCalledOnce();
  });
});

describe("GameDetail", () => {
  it("lets the player sign up", () => {
    const onJoin = vi.fn();
    render(<GameDetail game={makeGame()} busy={false} onJoin={onJoin} />);
    fireEvent.click(screen.getByRole("button", { name: "Записаться на игру" }));
    expect(onJoin).toHaveBeenCalledOnce();
  });

  it("lets a registered player cancel", () => {
    render(
      <GameDetail
        game={makeGame({ is_registered: true })}
        busy={false}
        onJoin={() => undefined}
      />,
    );
    expect(
      screen.getByRole("button", { name: "Отменить запись" }),
    ).toBeEnabled();
  });

  it("disables sign-up when the game is full", () => {
    render(
      <GameDetail
        game={makeGame({ available_places: 0 })}
        busy={false}
        onJoin={() => undefined}
      />,
    );
    expect(
      screen.getByRole("button", { name: "Нет свободных мест" }),
    ).toBeDisabled();
  });

  it("disables the button while busy", () => {
    render(<GameDetail game={makeGame()} busy onJoin={() => undefined} />);
    expect(screen.getByRole("button", { name: "Обновляем…" })).toBeDisabled();
  });
});

describe("ProfileForm", () => {
  it("reports the discoverable checkbox, which is off by default", () => {
    const onChange = vi.fn();
    render(
      <ProfileForm
        profile={makeProfile()}
        busy={false}
        onChange={onChange}
        onSubmit={vi.fn()}
      />,
    );
    const checkbox = screen.getByRole("checkbox", {
      name: /Показывать меня в поиске игроков/,
    });
    expect(checkbox).not.toBeChecked();
    fireEvent.click(checkbox);
    expect(onChange).toHaveBeenCalledWith("discoverable", true);
  });

  it("shows master fields only for the master role", () => {
    const { rerender } = render(
      <ProfileForm
        profile={makeProfile()}
        busy={false}
        onChange={vi.fn()}
        onSubmit={vi.fn()}
      />,
    );
    expect(screen.queryByText("Специализация мастера")).not.toBeInTheDocument();
    rerender(
      <ProfileForm
        profile={makeProfile({ role: "master" })}
        busy={false}
        onChange={vi.fn()}
        onSubmit={vi.fn()}
      />,
    );
    expect(screen.getByText("Специализация мастера")).toBeInTheDocument();
  });
});

describe("ClubCard", () => {
  const club = {
    id: 1,
    name: "Кубик",
    address: "Москва",
    city: "Москва",
    description: "",
    contacts: "",
    website: "",
    games: ["НРИ"],
    pilot_approved: true,
    upcoming_games_count: 2,
  };

  it("links to the club events", () => {
    const onViewGames = vi.fn();
    render(<ClubCard club={club} index={0} onViewGames={onViewGames} />);
    fireEvent.click(
      screen.getByRole("button", { name: /Мероприятия клуба \(2\)/ }),
    );
    expect(onViewGames).toHaveBeenCalledOnce();
  });

  it("says when there are no events", () => {
    render(
      <ClubCard
        club={{ ...club, upcoming_games_count: 0 }}
        index={1}
        onViewGames={vi.fn()}
      />,
    );
    expect(
      screen.getByText("Пока нет опубликованных мероприятий"),
    ).toBeInTheDocument();
  });
});

describe("Modal", () => {
  it("closes by the button and by clicking the backdrop", () => {
    const close = vi.fn();
    const { container } = render(
      <Modal title="Окно" close={close}>
        <p>Содержимое</p>
      </Modal>,
    );
    fireEvent.click(screen.getByRole("button", { name: "Закрыть" }));
    fireEvent.mouseDown(container.querySelector(".modal-backdrop")!);
    fireEvent.mouseDown(screen.getByText("Содержимое"));
    expect(close).toHaveBeenCalledTimes(2);
  });
});
