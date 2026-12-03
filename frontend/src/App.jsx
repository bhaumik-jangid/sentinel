import { useState } from "react";
import Applications from "./Applications.jsx";
import Incidents from "./Incidents.jsx";
import Overview from "./Overview.jsx";

const TABS = { Overview, Applications, Incidents };

export default function App() {
  const [tab, setTab] = useState("Overview");
  const Page = TABS[tab];
  return (
    <>
      <header>
        <h1>Sentinel</h1>
        <nav>
          {Object.keys(TABS).map((t) => (
            <button key={t} className={t === tab ? "active" : ""} onClick={() => setTab(t)}>{t}</button>
          ))}
        </nav>
      </header>
      <main><Page /></main>
    </>
  );
}
