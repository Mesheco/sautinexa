import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { DeskPage } from "./DeskPage";
import { ProjectorPage } from "./ProjectorPage";
import { RemotePage } from "./RemotePage";
import { SessionGate } from "./session";
import { savedLook, showLook } from "./look";
import "./index.css";

const address = new URL(window.location.href);
const projector = address.pathname === "/projector";

if (!projector) showLook(savedLook(address.pathname === "/remote"));

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    {projector ? (
      <ProjectorPage
        churchId={address.searchParams.get("church") ?? ""}
        obs={address.searchParams.get("view") === "obs"}
      />
    ) : address.pathname === "/remote" ? (
      <SessionGate phone>
        <RemotePage />
      </SessionGate>
    ) : address.pathname === "/pastor" ? (
      <SessionGate desk>
        <DeskPage />
      </SessionGate>
    ) : (
      <App />
    )}
  </StrictMode>,
);
