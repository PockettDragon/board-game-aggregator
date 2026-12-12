import React from "react";
import ReactDOM from "react-dom/client";
import WebApp from "@twa-dev/sdk";
import App from "./App";
import "./styles.css";
if (WebApp.initData && WebApp.isVersionAtLeast("6.9")) {
  WebApp.setHeaderColor("#11131a");
  WebApp.setBackgroundColor("#11131a");
}
WebApp.ready();
WebApp.expand();
ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>,
);
