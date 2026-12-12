import { useState } from "react";
import WebApp from "@twa-dev/sdk";
import { inviteUrl } from "../telegram";

export function Invite({ id, title }: { id: number; title: string }) {
  const url = inviteUrl(id);
  const [feedback, setFeedback] = useState<"copied" | "manual" | null>(null);
  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setFeedback("copied");
    } catch {
      setFeedback("manual");
    }
  }
  return (
    <div className="invite">
      <button className="outline-button" onClick={() => void copy()}>
        Скопировать ссылку
      </button>
      {WebApp.initData && WebApp.isVersionAtLeast?.("6.1") && (
        <button
          className="outline-button"
          onClick={() =>
            WebApp.openTelegramLink(
              "https://t.me/share/url?" +
                new URLSearchParams({ url, text: title }),
            )
          }
        >
          Поделиться
        </button>
      )}
      {feedback === "copied" && <span role="status">Ссылка скопирована</span>}
      {feedback === "manual" && (
        <input
          readOnly
          aria-label="Ссылка на встречу"
          value={url}
          onFocus={(e) => e.target.select()}
        />
      )}
    </div>
  );
}
