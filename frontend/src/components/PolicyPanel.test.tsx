import { fireEvent, render, screen } from "@testing-library/react";
import { expect, it, vi } from "vitest";
import { PolicyPanel } from "./PolicyPanel";

it("requires separate acknowledgements for rules and configured consent", () => {
  const onAccept = vi.fn();
  render(
    <PolicyPanel
      policy={{
        rules_version: "rules-1",
        rules_url: "https://tableup.example/rules",
        privacy_url: "https://tableup.example/privacy",
        complaints_url: "https://tableup.example/complaints",
        consent_version: "consent-1",
        consent_url: "https://tableup.example/consent",
      }}
      rulesVersion={null}
      consentVersion={null}
      requests={[]}
      busy={false}
      onAccept={onAccept}
      onRequest={vi.fn()}
      onDownload={vi.fn()}
    />,
  );
  expect(screen.getByRole("link", { name: "Подать жалобу" })).toHaveAttribute(
    "href",
    "https://tableup.example/complaints",
  );
  const submit = screen.getByRole("button", { name: "Подтвердить" });
  expect(submit).toBeDisabled();
  fireEvent.click(screen.getByRole("checkbox", { name: /Принимаю правила/ }));
  expect(submit).toBeDisabled();
  fireEvent.click(screen.getByRole("checkbox", { name: /Даю согласие/ }));
  fireEvent.click(submit);
  expect(onAccept).toHaveBeenCalledWith("rules-1", "consent-1");
});
