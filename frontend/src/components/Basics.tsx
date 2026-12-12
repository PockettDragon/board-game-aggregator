import type { ReactNode } from "react";

export function Action({
  color,
  icon,
  title,
  desc,
  click,
}: {
  color: string;
  icon: string;
  title: string;
  desc: string;
  click: () => void;
}) {
  return (
    <button className={"action-card action-" + color} onClick={click}>
      <span className="action-icon">{icon}</span>
      <strong>{title}</strong>
      <small>{desc}</small>
      <span className="card-arrow">↗</span>
    </button>
  );
}

export function Intro({
  eyebrow,
  title,
  text,
}: {
  eyebrow: string;
  title: ReactNode;
  text: string;
}) {
  return (
    <div className="page-intro">
      <div className="eyebrow muted">{eyebrow}</div>
      <h1>{title}</h1>
      <p>{text}</p>
    </div>
  );
}

export function Empty({
  title,
  text,
  action,
  onAction,
}: {
  title: string;
  text: string;
  action?: string;
  onAction?: () => void;
}) {
  return (
    <div className="empty-state">
      <span className="empty-symbol">✣</span>
      <h3>{title}</h3>
      <p>{text}</p>
      {action && onAction && (
        <button className="text-button" onClick={onAction}>
          {action} ↗
        </button>
      )}
    </div>
  );
}

export function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  return (
    <div
      className="modal-backdrop"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) close();
      }}
    >
      <section
        className="modal panel"
        role="dialog"
        aria-modal="true"
        aria-label={title}
      >
        <div className="modal-heading">
          <h2>{title}</h2>
          <button className="close-button" onClick={close} aria-label="Закрыть">
            ×
          </button>
        </div>
        {children}
      </section>
    </div>
  );
}
