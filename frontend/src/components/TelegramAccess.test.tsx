import { fireEvent, render, screen } from "@testing-library/react";
import { it, vi, expect } from "vitest";
import { TelegramAccess } from "./TelegramAccess";

const sdk = vi.hoisted(() => ({
  initData: "signed",
  isVersionAtLeast: vi.fn(() => true),
  requestWriteAccess: vi.fn(),
}));
const telegramAccess = vi.hoisted(() => vi.fn().mockResolvedValue({}));
vi.mock("@twa-dev/sdk", () => ({ default: sdk }));
vi.mock("../api", () => ({ api: { telegramAccess } }));

it.each([true, false])(
  "records write permission %s after explicit request",
  async (allowed) => {
    sdk.requestWriteAccess.mockImplementationOnce((callback) =>
      callback(allowed),
    );
    render(<TelegramAccess />);
    fireEvent.click(screen.getByRole("button"));
    expect(telegramAccess).toHaveBeenCalledWith(allowed);
    expect(
      await screen.findByText(allowed ? /разрешены/ : /отказались/),
    ).toBeInTheDocument();
  },
);

it("suggests /start on older clients", () => {
  sdk.isVersionAtLeast.mockReturnValueOnce(false);
  render(<TelegramAccess />);
  expect(screen.getByText(/start/)).toBeInTheDocument();
});
