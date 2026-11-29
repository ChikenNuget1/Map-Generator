// One species, laid out like a page of a bestiary or a botanical atlas.
import type { ReactNode } from "react";
import type { Species } from "../../types";
import { titleCase } from "../../world";
import { EntityLink, Facts, RichText, Section, Sparkline, useNav } from "../common";
import Icon from "../icons";
import EntityHeader from "../profiles/EntityHeader";
import RangeMap from "./RangeMap";
import {
  CLASS_LABEL, DANGER, HABITAT, SCALE, STATUS, TOXIC, USE_LABEL, classIcon, fmtCount, fmtLength, fmtLife, fmtMass, isFauna,
} from "./labels";

const THREAT: Record<string, string> = {
  habitat: "Loss of habitat to fields, pasture and towns", hunting: "Hunting and collecting",
  persecution: "Killed as a danger to herds and people", introduced: "Rats and other animals brought by settlers",
};
const TREND: Record<string, string> = { increasing: "↗ Increasing", stable: "→ Stable", declining: "↘ Declining", extinct: "—" };
const SINGULAR: Record<string, string> = { Mammals: "Mammal", Birds: "Bird", Reptiles: "Reptile", Amphibians: "Amphibian",
  Insects: "Insect", Molluscs: "Mollusc", Crustaceans: "Crustacean", Trees: "Tree", Shrubs: "Shrub", Grasses: "Grass",
  Vines: "Vine", Succulents: "Succulent", Ferns: "Fern", Fungi: "Fungus", Seaweeds: "Seaweed", Dragons: "Dragon",
  "Mythic beasts": "Mythic beast", Serpents: "Serpent", Spirits: "Spirit", Hexapods: "Hexapod", Floaters: "Floater",
  Radiates: "Radiate", Swimmers: "Swimmer", Corals: "Coral", Worms: "Worm", "Giant trees": "Giant tree" };

function StatusScale({ sp }: { sp: Species }) {
  const st = STATUS[sp.status] ?? STATUS.LC;
  if (!SCALE.includes(sp.status)) {
    return (
      <div className="status-special" title={st.help}>
        <span className={`status-chip tone-${st.tone}`}>{st.label}</span>
        <span className="muted small">{st.help}</span>
      </div>
    );
  }
  return (
    <div className="status-block">
      <div className="status-scale" role="img" aria-label={`Conservation status: ${st.label}`}>
        {SCALE.map((k) => (
          <span key={k} className={`step ${k === sp.status ? "on" : ""}`} title={STATUS[k].label}
            style={k === sp.status ? { background: `var(--tone-${STATUS[k].tone})` } : undefined}>{k}</span>
        ))}
      </div>
      <div className="status-caption"><b>{st.label}</b>{sp.trend && sp.trend !== "extinct" && <span className="muted"> · {TREND[sp.trend]}</span>}
        <span className="muted small"> — {st.help}</span></div>
    </div>
  );
}

export default function SpeciesEntry({ sp, onBack, theme, bookLabel }: { sp: Species; onBack: () => void; theme: string; bookLabel: string }) {
  const { idx } = useNav();
  const fauna = isFauna(sp);
  const group = CLASS_LABEL[sp.cls] ?? titleCase(sp.cls);
  const kindLabel = `${bookLabel} · ${SINGULAR[group] ?? group}${sp.kin && sp.kin !== group ? ` · ${sp.kin}` : ""}`;
  // the name is a word of a world language: show where it comes from and what it means
  const ety = sp.etymology;
  const etymology = ety && (
    <span className="etymology">
      From <EntityLink kind="culture" id={ety.culture} form="adj" />{" "}
      {ety.words.map((w, i) => (
        <span key={i}>{i ? " + " : ""}<i>{w}</i> <span className="gloss">‘{ety.glosses[i]}’</span></span>
      ))}
    </span>
  );
  const native = sp.native.map(([c, word], i) => (
    <span key={c}>{i ? "; " : ""}<i>{word}</i> to the <EntityLink kind="culture" id={c} /></span>
  ));
  const fieldRows: [string, ReactNode][] = fauna ? [
    ["Length", sp.size ? `${fmtLength(sp.size.length[0])} – ${fmtLength(sp.size.length[1])}` : null],
    ["Weight", sp.size ? `${fmtMass(sp.size.mass[0])} – ${fmtMass(sp.size.mass[1])}` : null],
    ["Lifespan", sp.lifespan ? fmtLife(sp.lifespan) : null],
    ["Diet", sp.diet ? sp.diet.charAt(0).toUpperCase() + sp.diet.slice(1) : null],
    ["Habits", sp.social ? titleCase(sp.social).replace(/^./, (c) => c.toUpperCase()) : null],
    ["Active", sp.activity ? sp.activity.charAt(0).toUpperCase() + sp.activity.slice(1) : null],
    ["Danger to people", sp.kind === "domestic" ? null : DANGER[sp.danger] ?? null],
  ] : [
    ["Growth form", sp.form ? titleCase(sp.form) : null],
    ["Height", sp.height ? `${fmtLength(sp.height[0])} – ${fmtLength(sp.height[1])}` : null],
    ["Leaves", sp.leaf ? sp.leaf.charAt(0).toUpperCase() + sp.leaf.slice(1) : null],
    ["Flowers", sp.flowers ? `${sp.flowers.charAt(0).toUpperCase() + sp.flowers.slice(1)}${sp.season && !sp.flowers.startsWith("none") ? `, ${sp.season}` : ""}` : null],
    ["Fruit", sp.fruit ? sp.fruit.charAt(0).toUpperCase() + sp.fruit.slice(1) : null],
    ["Lifespan", sp.lifespan ? fmtLife(sp.lifespan) : null],
    ["Toxicity", TOXIC[sp.toxic ?? 0]],
  ];
  const lm = sp.landmass;
  return (
    <article className={`species-entry book-${fauna ? "fauna" : "flora"}`}>
      <div className="entry-top">
        <button className="btn btn-ghost" onClick={onBack}><Icon name="back" size={16} />All entries</button>
      </div>
      <div className="entry-plate">
        <div className={`plate-icon tone-${(STATUS[sp.status] ?? STATUS.LC).tone}`} aria-hidden="true"><Icon name={classIcon(sp)} size={44} /></div>
        <div className="entry-head">
          <EntityHeader kind="species" id={sp.id} name={sp.name} notes={sp.notes} kindLabel={kindLabel}
            subtitle={<div className="entry-names">
              <i className="scientific">{sp.scientific}</i>
              {etymology}
              {native.length > 0 && <span className="native">Also called {native}</span>}
            </div>} />
          <StatusScale sp={sp} />
        </div>
      </div>

      <div className="entry-grid">
        <div className="entry-main">
          {sp.text?.summary && <p className="lead entry-lead"><RichText text={sp.text.summary} /></p>}
          <Section title="Field notes">
            <Facts rows={fieldRows} />
          </Section>
          {sp.uses.length > 0 && (
            <Section title={fauna ? "Uses and dealings with people" : "Uses"}>
              <div className="reasons">{sp.uses.map((u) => <span key={u} className="reason">{USE_LABEL[u] ?? titleCase(u)}</span>)}</div>
              {sp.trade && (
                <p className="small" style={{ marginTop: 8 }}>
                  Traded as <b>{sp.trade.label.toLowerCase()}</b>
                  {sp.trade.price !== null && <> (world price {Math.round((sp.trade.price - 1) * 100) >= 0 ? "+" : "−"}{Math.abs(Math.round((sp.trade.price - 1) * 100))}% against normal)</>}
                  {sp.trade.producers.length > 0 && <>; chiefly from {sp.trade.producers.map((c, i) => <span key={c}>{i ? ", " : ""}<EntityLink kind="country" id={c} /></span>)}</>}.
                </p>
              )}
            </Section>
          )}
          {sp.domestication && (
            <Section title={fauna ? "Breeds and keeping" : "Cultivation"}>
              <Facts rows={[
                [fauna ? "First tamed by" : "First grown by", <EntityLink kind="culture" id={sp.domestication.culture} />],
                [fauna ? "Kept by" : "Grown by", <>{sp.domestication.cultures.map((c, i) => <span key={c}>{i ? ", " : ""}<EntityLink kind="culture" id={c} /></span>)}</>],
                ["Breeds", sp.breeds && sp.breeds.length ? sp.breeds.join(", ") : null],
                ["Wild ancestor", sp.ancestor !== undefined && sp.ancestor !== null ? <EntityLink kind="species" id={sp.ancestor} /> : null],
              ]} />
            </Section>
          )}
          {sp.text?.lore && (
            <Section title="Lore and history">
              <p className="prose"><RichText text={sp.text.lore} /></p>
            </Section>
          )}
          {sp.abundance && sp.abundance.length > 2 && sp.status !== "UNC" && (
            <Section title="Numbers through history" right={<span className="muted small">100 = untouched by people</span>}>
              <Sparkline points={sp.abundance.map(([y, v]) => [y, Math.round(v * 100)])} label={`Abundance of the ${sp.name} through history`} />
              <div className="legend-ticks"><span>{sp.abundance[0][0]}</span><span>{sp.abundance[sp.abundance.length - 1][0]}</span></div>
            </Section>
          )}
        </div>

        <aside className="entry-side">
          <RangeMap sp={sp} theme={theme} />
          <Facts rows={[
            ["Habitats", sp.habitats.map((h) => HABITAT[h] ?? h).join(", ")],
            ["Native to", lm >= 0 && !sp.domestication ? <EntityLink kind="feature" id={lm} /> : null],
            ["Elevation", sp.elevation && sp.landmass >= 0 ? `${sp.elevation[0].toLocaleString()} – ${sp.elevation[1].toLocaleString()} m` : null],
            [sp.status === "EX" ? "Once found in" : "Found in", sp.countries.length ? <>{sp.countries.slice(0, 6).map(([c], i) => <span key={c}>{i ? ", " : ""}<EntityLink kind="country" id={c} /></span>)}</> : null],
            ["Population", sp.population ? `about ${fmtCount(sp.population)}` : null],
            ["Island form", sp.island && !sp.domestication ? "Yes, found only on one island" : null],
            ["Protected in", sp.protected_in?.length ? <>{sp.protected_in.map((c, i) => <span key={c}>{i ? ", " : ""}<EntityLink kind="country" id={c} /></span>)}</> : null],
          ]} />
          {sp.threats && sp.threats.length > 0 && sp.status !== "LC" && (
            <Section title={sp.status === "EX" ? "What it faced" : "Threats"}>
              <ul className="list">{sp.threats.map((t) => <li key={t}>{t === "hunting" && !fauna ? "Felling and gathering" : THREAT[t] ?? t}</li>)}</ul>
            </Section>
          )}
          {sp.extinct && (
            <div className="extinct-note">
              <Icon name="alert" size={16} />
              <span>Last recorded around {idx.year(sp.extinct.year)}.</span>
            </div>
          )}
        </aside>
      </div>
    </article>
  );
}
