import type { Settlement } from "../../types";
import { fmtNum, fmtPop, titleCase } from "../../world";
import { Chip, EntityLink, Facts, RichText, Section, Sparkline, Stat, StatGrid, Tabs, useNav } from "../common";
import Icon from "../icons";
import EntityHeader from "./EntityHeader";
import { EventList } from "./EventList";
import { NewsCard } from "../news/NewsFeed";

const FACTOR_LABEL: Record<string, string> = {
  harbour: "Natural harbour", river_mouth: "River mouth", confluence: "River confluence", lakeshore: "Lakeshore",
  coast: "Coastal", defensible_hill: "Defensible hill", oasis: "Desert oasis", fertile_land: "Fertile farmland",
  resources: "Mineral deposits", river: "River crossing",
};

export default function SettlementProfile({ s }: { s: Settlement }) {
  const { idx, setYear } = useNav();
  const st = s.stats || { tier: "" };
  const owner = s.owners[s.owners.length - 1][0];
  const ruined = s.ruined !== null;
  const roads = idx.p.map.roads.filter((r) => r.from === s.id || r.to === s.id);
  const routes = idx.p.map.tradeRoutes.filter((t) => t.via.includes(s.id));
  const ety = s.etymology;
  const distinctOwners = s.owners.filter((o, i, arr) => o[0] >= 0 && (i === 0 || arr[i - 1][0] !== o[0]));
  const events = (idx.eventsAtSettlement.get(s.id) || []).map((i) => idx.event(i));
  const res = (g: string) => idx.p.resourceTypes[g]?.label ?? g;
  const news = (idx.p.news?.items || []).filter((it) => it.refs.some(([k, id]) => k === "settlement" && id === s.id)).slice(0, 4);

  const overview = () => (
    <>
      <p className="lead"><RichText text={s.text?.why} /></p>
      <p className="prose"><RichText text={s.text?.origin} /> <RichText text={s.text?.development} /></p>
      <Section title="Why here?">
        <div className="reasons">{s.factors.map((f) => <span key={f} className="reason">{FACTOR_LABEL[f] || f}</span>)}</div>
      </Section>
      <Facts rows={[
        ["Name", ety ? <>{ety.new_of !== undefined ? <>after <EntityLink kind="settlement" id={ety.new_of} /></> :
          <><EntityLink kind="culture" id={ety.culture} form="adj" /> <i>{(ety.words || []).join("·")}</i> — “{(ety.glosses || []).join(" ")}”</>}</> : null],
        ["People", <EntityLink kind="culture" id={s.culture} />],
        ["Faith", <EntityLink kind="religion" id={s.religion} />],
        ["Known for", (st.roles || []).join(", ")],
        ["Industries", (st.industries || []).join(", ")],
        ["Market", st.market ? st.market.charAt(0).toUpperCase() + st.market.slice(1) : null],
        ["Nearby resources", (st.resources || []).map(res).join(", ")],
      ]} />
      {news.length > 0 && (
        <Section title="In the news">
          {news.map((it) => <NewsCard key={it.id} it={it} />)}
        </Section>
      )}
      {s.landmarks.length > 0 && (
        <Section title="Landmarks">
          <div className="event-chain">
            {s.landmarks.map((lid) => {
              const lm = idx.landmark(lid);
              return (
                <div key={lid} className="callout sev-1" style={{ borderLeftColor: lm.status === "standing" ? "var(--gold)" : "var(--rule-strong)" }}>
                  <Icon name="temple" size={16} />
                  <div>
                    <b><RichText text={lm.name} /></b>{lm.status !== "standing" && <> <Chip>{lm.status}</Chip></>}
                    <div className="muted small">
                      {titleCase(lm.type)}, built {idx.year(lm.built)}{lm.builder_figure >= 0 && <> by <EntityLink kind="figure" id={lm.builder_figure} /></>}
                      {lm.cause_event >= 0 && <> after <EntityLink kind="event" id={lm.cause_event} /></>}
                      {lm.status !== "standing" && lm.status_event >= 0 && <> · {lm.status} in <EntityLink kind="event" id={lm.status_event} /></>}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </Section>
      )}
    </>
  );

  const historyTab = () => (
    <>
      {s.pop_history.length > 2 && (
        <Section title="Population over time">
          <Sparkline points={s.pop_history} label={`Population of ${s.name} over time`} />
          <div className="spark-axis"><span>{s.pop_history[0][0] > 0 ? s.pop_history[0][0] : "earliest"}</span><span>{s.pop_history[s.pop_history.length - 1][0]}</span></div>
        </Section>
      )}
      {distinctOwners.length > 0 && (
        <Section title={`Rulers of ${s.name}`}>
          <ol className="list">
            {distinctOwners.map(([pid, y, e], i) => (
              <li key={i}><EntityLink kind="country" id={pid} /> <span className="muted">from {idx.year(y)}</span>
                {e >= 0 && i > 0 && <> · <EntityLink kind="event" id={e} /></>}</li>
            ))}
          </ol>
        </Section>
      )}
      <Section title="Events here" right={s.founded > 0 ? <button className="text-btn" onClick={() => setYear(s.founded)}><Icon name="clock" size={14} />Map at founding</button> : undefined}>
        <EventList events={events} />
      </Section>
    </>
  );

  const connections = () => (
    <>
      {roads.length > 0 && (
        <Section title="Roads lead to">
          <div className="place-grid">{roads.map((r, i) => {
            const other = r.from === s.id ? r.to : r.from;
            return <div key={i}><EntityLink kind="settlement" id={other} /><span className="muted">{r.class === "major" ? "main road" : "track"}</span></div>;
          })}</div>
        </Section>
      )}
      {routes.length > 0 && (
        <Section title="Trade routes through here">
          <ul className="list">{routes.map((t) => (
            <li key={t.id}><EntityLink kind="country" id={t.exporter} /> → <EntityLink kind="country" id={t.importer} />: {t.goods.map((g) => res(g).toLowerCase()).join(", ")}</li>
          ))}</ul>
        </Section>
      )}
      {!roads.length && !routes.length && <p className="muted">No recorded roads or trade routes.</p>}
    </>
  );

  return (
    <div className="profile">
      <EntityHeader kind="settlement" id={s.id} name={s.name} notes={s.notes} lore={!ruined}
        kindLabel={ruined ? "Ruins" : titleCase(st.tier || "Settlement")}
        subtitle={<>
          {(st.roles || []).slice(0, 4).map((r) => <Chip key={r}>{r}</Chip>)}
          {!ruined && <span>{owner >= 0 ? <>in <EntityLink kind="country" id={owner} /></> : "Independent"}</span>}
        </>} />
      <StatGrid>
        <Stat label="Population" icon="users" value={ruined ? "Abandoned" : fmtNum(s.population)}
          sub={ruined ? idx.year(s.ruined) : st.growth_100y !== null && st.growth_100y !== undefined ? `${st.growth_100y > 0 ? "+" : ""}${Math.round(st.growth_100y * 100)}% in a century` : undefined} />
        <Stat label="Founded" icon="calendar" value={s.founded > 0 ? s.founded : "Ancient"} sub={s.founded > 0 ? idx.p.calendar : "before records"} />
        <Stat label="Founders" icon="flag" value={s.founder_polity >= 0 ? <EntityLink kind="country" id={s.founder_polity} /> : <EntityLink kind="culture" id={s.founder_culture} />}
          sub={s.founding_event >= 0 ? "see founding event" : undefined} />
        <Stat label="Changed hands" icon="swords" value={`${Math.max(0, distinctOwners.length - 1)} times`} sub={distinctOwners.length > 1 ? `${distinctOwners.length} rulers` : "never conquered"} />
      </StatGrid>
      <Tabs tabs={[
        { id: "overview", label: "Overview", content: overview },
        { id: "history", label: `History${events.length ? ` (${events.length})` : ""}`, content: historyTab },
        { id: "connections", label: "Connections", content: connections },
      ]} />
    </div>
  );
}
