import WebApp from "@twa-dev/sdk";
import { useEffect } from "react";

type Channel = "direct" | "rudn" | "club" | "other";
function channel(value?: string | null): Channel {
  return value === "rudn" || value === "club" || value === "other"
    ? value
    : "direct";
}

// Navigation only. The API verifies Telegram initData and determines attribution.
export function launchGame(
  start = WebApp.initDataUnsafe?.start_param,
  search = window.location.search,
) {
  const params = new URLSearchParams(search);
  const telegram =
    start ?? params.get("tgWebAppStartParam") ?? params.get("startapp");
  const match =
    telegram !== null
      ? /^(?:g|game_)([1-9]\d{0,15})(?:_(direct|club|rudn|other))?$/.exec(
          telegram,
        )
      : null;
  const raw = telegram !== null ? match?.[1] : params.get("game");
  const id =
    raw && /^[1-9]\d{0,15}$/.test(raw) && Number.isSafeInteger(Number(raw))
      ? Number(raw)
      : null;
  return {
    id,
    invalid: !id && (telegram !== null || params.has("game")),
    channel: channel(telegram !== null ? match?.[2] : params.get("source")),
  };
}

export function inviteUrl(
  id: number,
  app: string | undefined = import.meta.env.VITE_MINI_APP_URL,
) {
  if (app && /^https:\/\/t\.me\/[a-z0-9_]+(?:\/[a-z0-9_]+)?\/?$/i.test(app))
    return app + "?startapp=g" + id + "_direct";
  return window.location.origin + window.location.pathname + "?game=" + id;
}

export function useTelegramBack(back: (() => void) | null) {
  useEffect(() => {
    if (!WebApp.initData || !WebApp.isVersionAtLeast?.("6.1") || !back) return;
    const button = WebApp.BackButton;
    button.onClick(back);
    button.show();
    return () => {
      button.offClick(back);
      button.hide();
    };
  }, [back]);
}
