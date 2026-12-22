"use strict";

(function (root) {
  const PANEL_VERSION = "2.0.0-rc7";

  function cleanVersion(value) {
    return String(value || "").trim();
  }

  function versionsMatch(panelVersion, backendVersion) {
    const panel = cleanVersion(panelVersion);
    const backend = cleanVersion(backendVersion);
    return !!panel && !!backend && panel === backend;
  }

  function mismatchNotice(panelVersion, backendVersion) {
    const panel = cleanVersion(panelVersion) || "unknown";
    const backend = cleanVersion(backendVersion);
    if (!backend || versionsMatch(panel, backend)) return "";
    return (
      `This Resolve panel is ${panel}, but AI Media Studio is ${backend}. ` +
      "Close Resolve, then re-run resolve_panel/install.ps1."
    );
  }

  const api = {
    PANEL_VERSION,
    versionsMatch,
    mismatchNotice,
  };

  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.aimsVersion = api;
})(typeof window !== "undefined" ? window : null);
