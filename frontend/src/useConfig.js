import { useEffect, useState } from "react";
import { api } from "./api.js";

const DEFAULTS = { nagios_ui: "http://127.0.0.1:8080/nagios4/", haproxy_stats: "http://127.0.0.1:8404/" };
let cached;

// Links to the monitoring UIs. Falls back to the standard local addresses if the API cannot say.
export function useConfig() {
  const [config, setConfig] = useState(DEFAULTS);
  useEffect(() => {
    cached ||= api.config().catch(() => DEFAULTS);
    cached.then(setConfig);
  }, []);
  return config;
}
