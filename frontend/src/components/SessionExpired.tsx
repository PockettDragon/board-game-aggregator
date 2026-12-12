import WebApp from "@twa-dev/sdk";

export function SessionExpired() {
  return (
    <section className="panel session-expired" role="alert">
      <span className="empty-symbol">✣</span>
      <h2>Сессия истекла</h2>
      <p>
        Не удалось подтвердить вашу личность в Telegram. Закройте приложение и
        откройте его снова.
      </p>
      <button className="primary-button" onClick={() => WebApp.close()}>
        Закрыть приложение
      </button>
    </section>
  );
}
