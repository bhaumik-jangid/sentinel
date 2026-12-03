export const NAME_RE = /^[a-z][a-z0-9-]{1,20}$/;
export const RESERVED = ["default", "infra"];
export const BUSY = ["deploying", "scaling", "deleting"];

export const fmtTime = (iso) => (iso ? new Date(iso).toLocaleString() : "–");

export function duration(from, to) {
  if (!from || !to) return "–";
  const s = Math.max(0, Math.round((new Date(to) - new Date(from)) / 1000));
  return s < 60 ? `${s}s` : `${Math.floor(s / 60)}m ${s % 60}s`;
}

// Mirrors the API's rules so the form can explain problems before submitting.
export function nameError(name) {
  if (!name) return "";
  if (!NAME_RE.test(name)) return "2-21 characters: lowercase letters, digits, hyphens; start with a letter";
  if (RESERVED.includes(name)) return `"${name}" is reserved`;
  return "";
}

export const serverNames = (app, count) =>
  Array.from({ length: count }, (_, i) => `sent-${app}-web-${String(i + 1).padStart(2, "0")}`);
