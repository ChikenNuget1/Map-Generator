import type { Settlement } from "../../types";
import { fmtNum, titleCase } from "../../world";
import { Chip, EntityLink, Facts, RichText, Section, Sparkline, useNav } from "../common";
import EntityHeader from "./EntityHeader";
import { EventList } from "./EventList";

const FACTOR_LABEL: Record<string, string> = {
  harbour: "Natural harbour", river_mouth: "River mouth", confluence: "River confluence", lakeshore: "Lakeshore",
  coast: "Coastal", defensible_hill: "Defensible hill", oasis: "Desert oasis", fertile_land: "Fertile farmland",
  resources: "Mineral deposits", river: "River crossing",
};

export default function SettlementProfile({ s }: { s: Settlement }) {
  const { idx } = useNav();
  const st = s.stats || { tier: "" };
  const owner = s.owners[s.owners.length - 1][0];
  const ruined = s.ruined !== null;
  const roads = idx.p.map.roads.filter((r) => r.from === s.id || r.to === s.id);
  const routes = idx.p.map.tradeRoutes.filter((t) => t.via.includes(s.id));
  const ety = s.etymology;
  const distinctOwners = s.owners.filter((o, i, arr) => o[0] >= 0 && (i === 0 || arr[i - 1][0] !== o[0]));

  return (
    <div className="profile">
      <EntityHeader kind="settlement" id={s.id} name={s.name} notes={s.notes} lore={!ruined}
        subtitle={<>
          <Chip>{ruined ? "Ruins" : titleCase(st.tier)}</Chip>
          {(st.roles || []).map((r) => <Chip key={r}>{r}</Chip>)}
          {!ruined && <span className="muted"> {owner >= 0 ? <>in <EntityLink kind="country" id={owner} /></> : "independent"}</span>}
        </>} />

      <p className="lead"><RichText text={s.text?.why} /></p>
      <p><RichText text={s.text?.origin} /> <RichText text={s.text?.development} /></p>

      <Facts rows={[
        ["Population", ruined ? `abandoned ${idx.year(s.ruined)}` : fmtNum(s.population)],
        ["Founded", <>{idx.year(s.founded)}{s.founding_event >= 0 && <> · <EntityLink kind="event" id={s.founding_event} /></>}</>],
        ["Founders", s.founder_polity >= 0 ? <EntityLink kind="country" id={s.founder_polity} /> : <><EntityLink kind="culture" id={s.founder_culture} form="adj" /> settlers</>],
        ["Sponsor", s.founder_figure >= 0 ? <EntityLink kind="figure" id={s.founder_figure} /> : null],
        ["Site", s.factors.map((f) => FACTOR_LABEL[f] || f).join(", ")],
        ["Name", ety ? <>{ety.new_of !== undefined ? <>after <EntityLink kind="settlement" id={ety.new_of} /></> :
          <><EntityLink kind="culture" id={ety.culture} form="adj" /> <i>{(ety.words || []).join("·")}</i> — “{(ety.glosses || []).join(" ")}”</>}</> : null],
        ["Culture", <EntityLink kind="culture" id={s.culture} />],
        ["Religion", <EntityLink kind="religion" id={s.religion} />],
        ["Industries", (st.industries || []).join(", ")],
        ["Resources nearby", (st.resources || []).map((r) => idx.p.resourceTypes[r]?.label ?? r).join(", ")],
        ["Growth (100 yrs)", st.growth_100y !== null && st.growth_100y !== undefined ? `${st.growth_100y > 0 ? "+" : ""}${Math.round(st.growth_100y * 100)}%` : null],
      ]} />

      {s.pop_history.length > 2 && (
        <Section title="Population over time">
          <Sparkline points={s.pop_history} />
          <div className="spark-axis muted small"><span>{s.pop_history[0][0]}</span><span>{s.pop_history[s.pop_history.length - 1][0]}</span></div>
        </Section>
      )}

      {s.landmarks.length > 0 && (
        <Section title="Landmarks">
          <ul className="landmarks">
            {s.landmarks.map((lid) => {
              const lm = idx.landmark(lid);
              return (
                <li key={lid}>
                  <b><RichText text={lm.name} /></b> <span className="muted">— {titleCase(lm.type)}, built {idx.year(lm.built)}
                    {lm.builder_figure >= 0 && <> by <EntityLink kind="figure" id={lm.builder_figure} /></>}</span>
                  {lm.cause_event >= 0 && <span className="muted"> (after <EntityLink kind="event" id={lm.cause_event} />)</span>}
                  {lm.status !== "standing" && <Chip colour="#7a6a5a">{lm.status}{lm.status_event >= 0 ? "" : ""}</Chip>}
                  {lm.status !== "standing" && lm.status_event >= 0 && <span className="muted"> in <EntityLink kind="event" id={lm.status_event} /></span>}
                </li>
              );
            })}
          </ul>
        </Section>
      )}

      {distinctOwners.length > 0 && (
        <Section title="Rulers of the city">
          <ol className="owners">
            {distinctOwners.map(([pid, y, e], i) => (
              <li key={i}><EntityLink kind="country" id={pid} /> <span className="muted">from {idx.year(y)}</span>
                {e >= 0 && i > 0 && <span className="muted"> · <EntityLink kind="event" id={e} /></span>}</li>
            ))}
          </ol>
        </Section>
      )}

      {(roads.length > 0 || routes.length > 0) && (
        <Section title="Connections">
          {roads.length > 0 && <p>Roads to {roads.map((r, i) => <span key={i}>{i ? ", " : ""}<EntityLink kind="settlement" id={r.from === s.id ? r.to : r.from} /></span>)}.</p>}
          {routes.length > 0 && (
            <ul>{routes.map((t) => (
              <li key={t.id}>Trade route: <EntityLink kind="country" id={t.exporter} /> → <EntityLink kind="country" id={t.importer} /> carrying {t.goods.map((g) => idx.p.resourceTypes[g]?.label.toLowerCase() ?? g).join(", ")}</li>
            ))}</ul>
          )}
        </Section>
      )}

      <Section title="Events here">
        <EventList events={(idx.eventsAtSettlement.get(s.id) || []).map((i) => idx.event(i))} />
      </Section>
    </div>
  );
}
