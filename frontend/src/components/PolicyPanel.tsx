import { useState, type FormEvent } from "react";

export interface Policy {
  rules_version: string;
  rules_url: string;
  privacy_url: string;
  complaints_url: string;
  consent_version: string;
  consent_url: string;
}

export type PrivacyRequestKind = "export" | "erase";

export interface PrivacyRequest {
  id: number;
  kind: PrivacyRequestKind;
  status: "pending" | "completed";
}

function ExternalLink({ url, label }: { url: string; label: string }) {
  return (
    <a
      className="text-button"
      href={url}
      target="_blank"
      rel="noopener noreferrer"
    >
      {label}
    </a>
  );
}

export function PolicyPanel({
  policy,
  rulesVersion,
  consentVersion,
  requests,
  busy,
  onAccept,
  onRequest,
  onDownload,
}: {
  policy: Policy;
  rulesVersion: string | null;
  consentVersion: string | null;
  requests: PrivacyRequest[];
  busy: boolean;
  onAccept: (rules: string, consent: string | null) => void;
  onRequest: (kind: PrivacyRequestKind) => void;
  onDownload: (id: number) => void;
}) {
  const [acceptRules, setAcceptRules] = useState(false);
  const [acceptConsent, setAcceptConsent] = useState(false);
  const [confirmErase, setConfirmErase] = useState(false);
  const needsRules =
    !!policy.rules_version && policy.rules_version !== rulesVersion;
  const needsConsent =
    !!policy.consent_version && policy.consent_version !== consentVersion;

  function accept(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    onAccept(policy.rules_version, policy.consent_version || null);
  }

  return (
    <section className="profile-form panel" aria-labelledby="policy-title">
      <h2 id="policy-title">Правила и данные</h2>
      {policy.rules_url && (
        <ExternalLink url={policy.rules_url} label="Правила пилота" />
      )}
      {policy.privacy_url && (
        <ExternalLink
          url={policy.privacy_url}
          label="Политика обработки данных"
        />
      )}
      {policy.complaints_url && (
        <ExternalLink url={policy.complaints_url} label="Подать жалобу" />
      )}
      {(needsRules || needsConsent) && (
        <form className="profile-form" onSubmit={accept}>
          {needsRules && (
            <label className="checkbox-label">
              <input
                type="checkbox"
                checked={acceptRules}
                onChange={(event) => setAcceptRules(event.target.checked)}
              />
              <span>
                Принимаю правила пилота, версия {policy.rules_version}
              </span>
            </label>
          )}
          {needsConsent && (
            <>
              <ExternalLink
                url={policy.consent_url}
                label="Текст отдельного согласия"
              />
              <label className="checkbox-label">
                <input
                  type="checkbox"
                  checked={acceptConsent}
                  onChange={(event) => setAcceptConsent(event.target.checked)}
                />
                <span>Даю согласие, версия {policy.consent_version}</span>
              </label>
            </>
          )}
          <button
            className="outline-button"
            disabled={
              busy ||
              (needsRules && !acceptRules) ||
              (needsConsent && !acceptConsent)
            }
          >
            Подтвердить
          </button>
        </form>
      )}
      <button
        type="button"
        className="outline-button"
        disabled={busy}
        onClick={() => onRequest("export")}
      >
        Запросить выгрузку данных
      </button>
      {confirmErase ? (
        <div>
          <p>Оператор проверит запрос на удаление данных аккаунта.</p>
          <button
            type="button"
            disabled={busy}
            onClick={() => {
              setConfirmErase(false);
              onRequest("erase");
            }}
          >
            Подтвердить запрос
          </button>
          <button type="button" onClick={() => setConfirmErase(false)}>
            Отмена
          </button>
        </div>
      ) : (
        <button
          type="button"
          className="outline-button"
          disabled={busy}
          onClick={() => setConfirmErase(true)}
        >
          Запросить удаление данных
        </button>
      )}
      {requests.length > 0 && (
        <ul aria-label="Запросы по данным">
          {requests.map((request) => (
            <li key={request.id}>
              {request.kind === "export" ? "Выгрузка" : "Удаление"} №
              {request.id}.{" "}
              {request.status === "pending" ? "На проверке" : "Выполнено"}
              {request.kind === "export" && request.status === "completed" && (
                <button
                  type="button"
                  className="text-button"
                  disabled={busy}
                  onClick={() => onDownload(request.id)}
                >
                  Скачать JSON
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
