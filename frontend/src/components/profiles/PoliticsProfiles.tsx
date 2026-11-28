// Province and faction pages (phase 2: administrative divisions and internal politics).
import type { ReactNode } from "react";
import type { Faction, Province, WorldEvent } from "../../types";
import { fmtPop, titleCase } from "../../world";
import { Chip, EntityLink, Facts, RichText, Section, ShareList, Stat, StatGrid, useNav } from "../common";
import EntityHeader from "./EntityHeader";
import { EventList } from "./EventList";

export const FACTION_KIND: Record<string, string> = {
  royalists: "Royalists", ruling_party: "Ruling party", establishment: "Establishment", separatists: "Separatists",
  revanchists: "Revanchists", religious_minority: "Religious minority", clergy: "Clergy", merchants: "Merchant interest",
  war_party: "War party", peace_party: "Peace party", hawks: "Hawks", monarchists: "Monarchists", reformers: "Reformers",
  labour: "Labour movement", guild: "Guilds",
};

const BASE_LABEL: Record<string, string> = {
  dynasty: "Backed by the house", culture: "Draws on the", province: "Rooted in", country: "Grievance against",
  religion: "Faith", settlement: "Stronghold",
};

const capitalise = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);

export function ProvinceProfile({ pv }: { pv: Province }) {
  const { idx } = useNav();
  const country = idx.country(pv.country);
  const towns = pv.settlements.map((s) => idx.settlement(s)).filter(Boolean).sort((a, b) => b.population - a.population);
  const factions = (idx.p.entities.factions || []).filter((fa) => fa.agenda.some((g) => g.province === pv.id) || fa.base.province === pv.id);
  const siblings = (country?.stats?.provinces || []).filter((x) => x !== pv.id);
  const seen = new Set<number>();
  const events: WorldEvent[] = [];
  for (const sid of pv.settlements) {
    for (const eid of idx.eventsAtSettlement.get(sid) || []) {
      if (seen.has(eid)) continue;
      seen.add(eid);
      events.push(idx.event(eid));
    }
  }
  return (
    <div className="profile">
      <EntityHeader kind="province" id={pv.id} name={pv.name} notes={pv.notes} kindLabel={titleCase(pv.term)}
        subtitle={<>
          <span>Part of <EntityLink kind="country" id={pv.country} /></span>
          {pv.capital_province && <Chip>Capital province</Chip>}
          {pv.frontier && <Chip outline>Frontier</Chip>}
        </>} />
      <StatGrid>
        <Stat label="Population" icon="users" value={fmtPop(pv.population)}
          sub={`${Math.round((pv.urban_population / Math.max(1, pv.population)) * 100)}% in towns`} />
        <Stat label="Area" icon="map" value={`${fmtPop(pv.area_km2)} km²`}
          sub={country?.stats ? `${Math.round((pv.area_km2 / Math.max(1, country.stats.area_km2)) * 100)}% of the country` : undefined} />
        <Stat label="Seat" icon="castle" value={<EntityLink kind="settlement" id={pv.seat} />} sub={`${towns.length} settlements`} />
      </StatGrid>
      <p className="lead"><RichText text={pv.text?.description} /></p>
      <Facts rows={[
        ["Once the heart of", pv.former_country >= 0 ? <EntityLink kind="country" id={pv.former_country} /> : null],
        ["Came under its rulers", pv.annexed_event >= 0 && !pv.capital_province ? <><EntityLink kind="event" id={pv.annexed_event} />{pv.annexed_year ? <span className="muted"> · {pv.annexed_year}</span> : null}</> : null],
        ["Other provinces", siblings.length ? <>{siblings.map((x, i) => <span key={x}>{i ? ", " : ""}<EntityLink kind="province" id={x} /></span>)}</> : null],
      ]} />
      {pv.cultures.length > 0 && (
        <Section title="People and faiths">
          <ShareList rows={pv.cultures.map(([k, share]) => ({ label: <EntityLink kind="culture" id={k} />, share }))} />
          <div style={{ height: 8 }} />
          <ShareList rows={pv.religions.map(([k, share]) => ({ label: <EntityLink kind="religion" id={k} />, share, colour: "var(--lane-culture)" }))} />
        </Section>
      )}
      {factions.length > 0 && (
        <Section title="Political movements">
          <ul className="list">{factions.map((fa) => (
            <li key={fa.id}><EntityLink kind="faction" id={fa.id}>{capitalise(idx.name("faction", fa.id))}</EntityLink>{" "}
              <span className="muted">{FACTION_KIND[fa.kind] ?? titleCase(fa.kind)} · {fa.influence}% influence</span></li>
          ))}</ul>
        </Section>
      )}
      <Section title={`Settlements (${towns.length})`}>
        <div className="place-grid">{towns.slice(0, 24).map((s) => (
          <div key={s.id}><EntityLink kind="settlement" id={s.id} /><span className="muted">{s.id === pv.seat ? "seat · " : ""}{fmtPop(s.population)}</span></div>
        ))}</div>
      </Section>
      <Section title="Local history">
        <EventList events={events} minImportance={2} limit={20} />
      </Section>
    </div>
  );
}

function Goal({ g }: { g: Record<string, any> }) {
  const { idx } = useNav();
  switch (g.goal) {
    case "status_quo": return <>Keep <EntityLink kind="figure" id={g.figure} /> in power{g.dynasty >= 0 && <> and the <EntityLink kind="dynasty" id={g.dynasty} /> on the throne</>}</>;
    case "independence": return <>Independence for <EntityLink kind="province" id={g.province} /></>;
    case "union": return <>Bring <EntityLink kind="province" id={g.province} /> into <EntityLink kind="country" id={g.country} /></>;
    case "reclaim": return <>Win back {(g.settlements || []).map((s: number, i: number) => <span key={s}>{i ? ", " : ""}<EntityLink kind="settlement" id={s} /></span>)} from <EntityLink kind="country" id={g.country} /></>;
    case "faith": return <>Advance <EntityLink kind="religion" id={g.religion} /></>;
    case "trade": return g.country >= 0 ? <>Open trade with <EntityLink kind="country" id={g.country} /></> : <>Protect the interests of trade</>;
    case "war": return <>War with <EntityLink kind="country" id={g.country} /></>;
    case "peace": return <>Peace with <EntityLink kind="country" id={g.country} /></>;
    case "restore": return <>Restore {g.dynasty >= 0 ? <EntityLink kind="dynasty" id={g.dynasty} /> : "the old crown"} and the {idx.govLabel(g.government || "feudal_monarchy").toLowerCase()}</>;
    case "reform": return <>Reform the state</>;
    case "labour": return <>Better pay and conditions for workers</>;
    case "monopoly": return <>Keep the guild monopolies in <EntityLink kind="settlement" id={g.settlement} /></>;
    default: return <>{titleCase(String(g.goal))}</>;
  }
}

export function FactionProfile({ fa }: { fa: Faction }) {
  const { idx } = useNav();
  const rivals = (idx.p.entities.factions || []).filter((x) => x.country === fa.country && x.id !== fa.id)
    .sort((a, b) => b.influence - a.influence);
  const all = [fa, ...rivals].sort((a, b) => b.influence - a.influence);
  return (
    <div className="profile">
      <EntityHeader kind="faction" id={fa.id} name={capitalise(fa.name)} notes={fa.notes} kindLabel={FACTION_KIND[fa.kind] ?? "Faction"}
        subtitle={<>
          <span>In <EntityLink kind="country" id={fa.country} /></span>
          {fa.founded ? <Chip>Since {fa.founded}</Chip> : null}
        </>} />
      <StatGrid>
        <Stat label="Influence" icon="users" value={`${fa.influence}%`} sub={`rank ${all.findIndex((x) => x.id === fa.id) + 1} of ${all.length}`} />
        {fa.leader >= 0 && <Stat label="Leader" icon="person" value={<EntityLink kind="figure" id={fa.leader} />} />}
      </StatGrid>
      <p className="lead"><RichText text={fa.text?.description} /></p>
      <Section title="What it wants">
        <ul className="list">{fa.agenda.map((g, i) => <li key={i}><Goal g={g} /></li>)}</ul>
      </Section>
      <Facts rows={[
        ["Took shape after", fa.founded_event >= 0 ? <EntityLink kind="event" id={fa.founded_event} /> : null] as [string, ReactNode],
      ]} />
      <Facts rows={Object.entries(fa.base).filter(([, v]) => typeof v === "number" && v >= 0).map(([k, v]) => [
        BASE_LABEL[k] ?? titleCase(k), <EntityLink kind={k} id={v} />,
      ] as [string, ReactNode])} />
      <Section title="Balance of power">
        <ShareList rows={all.map((x) => ({
          label: x.id === fa.id ? <b>{capitalise(idx.name("faction", x.id))}</b> : <EntityLink kind="faction" id={x.id}>{capitalise(idx.name("faction", x.id))}</EntityLink>,
          share: x.influence / 100,
        }))} />
      </Section>
    </div>
  );
}
