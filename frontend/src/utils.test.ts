import { describe, expect, it } from "vitest";
import {
  dateInput,
  dateLabel,
  errorMessage,
  moscowDateToIso,
  priceLabel,
} from "./utils";

describe("utils", () => {
  it("shows free games as «Бесплатно» and formats prices in rubles", () => {
    expect(priceLabel(0)).toBe("Бесплатно");
    expect(priceLabel(1500)).toMatch(/^1\s500 ₽$/);
  });

  it("builds a datetime-local value", () => {
    expect(dateInput(0)).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/);
    expect(dateInput(2) > dateInput(0)).toBe(true);
  });

  it("formats dates in Russian with a time", () => {
    const label = dateLabel("2030-05-01T17:00:00Z");
    expect(label).toMatch(/мая/);
    expect(label).toContain("20:00 МСК");
    expect(moscowDateToIso("2030-05-01T20:00")).toBe(
      "2030-05-01T17:00:00.000Z",
    );
  });

  it("extracts an error message with a fallback", () => {
    expect(errorMessage(new Error("Свободных мест больше нет"), "x")).toBe(
      "Свободных мест больше нет",
    );
    expect(errorMessage("строка", "Не удалось")).toBe("Не удалось");
  });
});
