import { useState } from "react";
import Applications from "./Applications.jsx";
import Incidents from "./Incidents.jsx";
import Overview from "./Overview.jsx";
import { useConfig } from "./useConfig.js";

const TABS = { Overview, Applications, Incidents };

export default function App() {
  const [tab, setTab] = useState("Overview");
  const Page = TABS[tab];
  const links = useConfig();
  return (
    <>
      <header>
        <h1>Sentinel</h1>
        <nav>
          {Object.keys(TABS).map((t) => (
            <button key={t} className={t === tab ? "active" : ""} onClick={() => setTab(t)}>{t}</button>
          ))}
        </nav>
        <span className="spacer" />
        <a href={links.nagios_ui} target="_blank" rel="noreferrer">Nagios ↗</a>
        <a href={links.haproxy_stats} target="_blank" rel="noreferrer">HAProxy ↗</a>
      </header>
      <main><Page /></main>
    </>
  );
}
