import type { Role } from "./types";

const MOSCOW = "Europe/Moscow";

const moscowInputFormat = new Intl.DateTimeFormat("sv-SE", {
  timeZone: MOSCOW,
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
});

/** Значение datetime-local через указанное число дней по Москве. */
export function dateInput(days = 2, base = Date.now()): string {
  return moscowInputFormat.format(base + days * 86400000).replace(" ", "T");
}

/** Время будущей встречи в Москве (UTC+03:00 в период пилота). */
export function moscowDateToIso(value: string): string {
  return new Date(value + "+03:00").toISOString();
}

export function dateLabel(value: string): string {
  const formatted = new Intl.DateTimeFormat("ru-RU", {
    timeZone: MOSCOW,
    day: "numeric",
    month: "long",
    hour: "2-digit",
    minute: "2-digit",
  }).format(new Date(value));
  return formatted + " МСК";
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

export const registrationLabels = {
  registered: "Вы записаны",
  attended: "Участие подтверждено",
  no_show: "Неявка",
  cancelled: "Запись отменена",
};
