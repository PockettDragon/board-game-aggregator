import type { Role } from "./types";

/** Значение для <input type="datetime-local"> через `days` дней, в локальном времени. */
export function dateInput(days = 2): string {
  const date = new Date(Date.now() + days * 86400000);
  date.setMinutes(date.getMinutes() - date.getTimezoneOffset());
  return date.toISOString().slice(0, 16);
}

export function dateLabel(value: string): string {
  return new Intl.DateTimeFormat("ru-RU", {
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
}

export function priceLabel(value: number): string {
  return value === 0 ? "Бесплатно" : value.toLocaleString("ru-RU") + " ₽";
}

export const roleLabel: Record<Role, string> = {
  player: "Игрок",
  master: "Мастер НРИ",
  organizer: "Организатор",
};

export function errorMessage(error: unknown, fallback: string): string {
  return error instanceof Error && error.message ? error.message : fallback;
}
