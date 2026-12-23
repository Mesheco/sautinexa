import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import App from "./App";
import { ProjectorPage } from "./ProjectorPage";
import { RemotePage } from "./RemotePage";
import { SessionGate } from "./session";
import "./index.css";

const address = new URL(window.location.href);
const projector = address.pathname === "/projector";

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
    ) : (
      <App />
    )}
  </StrictMode>,
);
