import WebApp from "@twa-dev/sdk";
import { useState } from "react";
import { api } from "../api";

export function TelegramAccess() {
  const [state, setState] = useState<
    "idle" | "pending" | "allowed" | "denied" | "error"
  >("idle");
  if (!WebApp.initData) return null;
  if (
    !WebApp.isVersionAtLeast?.("6.9") ||
    typeof WebApp.requestWriteAccess !== "function"
  )
    return (
      <p>
        Для уведомлений отправьте боту /start. Изменения видны в карточке
        встречи.
      </p>
    );
  function request() {
    setState("pending");
    try {
      WebApp.requestWriteAccess((allowed: boolean) => {
        api
          .telegramAccess(allowed)
          .then(() => setState(allowed ? "allowed" : "denied"))
          .catch(() => setState("error"));
      });
    } catch {
      setState("error");
    }
  }
  return (
    <div aria-live="polite">
      {state === "allowed" ? (
        <p>Сообщения бота разрешены.</p>
      ) : (
        <>
          {state === "denied" && (
            <p>
              Вы отказались от сообщений. Проверяйте изменения в карточке
              встречи.
            </p>
          )}
          {state === "error" && (
            <p>
              Не удалось сохранить выбор. Проверяйте изменения в карточке
              встречи.
            </p>
          )}
          <button
            type="button"
            className="outline-button"
            disabled={state === "pending"}
            onClick={request}
          >
            Разрешить уведомления в Telegram
          </button>
        </>
      )}
    </div>
  );
}
