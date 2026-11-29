// Words for people and families: occupations, titles, kinds of family, migrations and social classes.
import type { Family, Person, SocialClass } from "../../types";

export const CLASS_ORDER: SocialClass[] = ["elite", "clergy", "merchant", "artisan", "worker", "peasant"];
// classes keep one colour everywhere (fixed categorical order, validated palette)
export const CLASS_COLOUR: Record<SocialClass, string> = {
  elite: "var(--series-1)", clergy: "var(--series-5)", merchant: "var(--series-4)", artisan: "var(--series-3)",
  worker: "var(--series-2)", peasant: "var(--series-6)",
};

export const OCCUPATION: Record<string, string> = {
  ship_captain: "ship's captain", mine_overseer: "mine overseer", guild_master: "guild master", factory_owner: "factory owner",
  union_leader: "union leader", lighthouse_keeper: "lighthouse keeper", market_warden: "market warden",
  caravan_master: "caravan master", station_master: "station master", scavenger_chief: "scavenger chief", hedge_mage: "hedge mage",
  royal: "royal", plantation_hands: "plantation hands", salt_workers: "salt workers", factory_workers: "factory workers",
  doctors_and_nurses: "doctors and nurses", service_workers: "shop and service workers", civil_servants: "civil servants",
  managers_and_lawyers: "managers and lawyers", naval_crews: "naval crews", landowners: "landowners and courtiers",
};
export const occupation = (k: string) => OCCUPATION[k] ?? k.replace(/_/g, " ");

export const FAMILY_KIND: Record<Family["kind"], string> = {
  royal: "Royal house", noble: "Noble house", political: "Political family", merchant: "Merchant family",
  industrial: "Industrial family", gentry: "Family", common: "Family",
};
export const STATUS: Record<string, string> = {
  reigning: "Reigning", deposed: "Deposed", extinct: "Extinct", flourishing: "Flourishing", dwindling: "Dwindling",
  remembered: "No living line recorded",
};
export const MIGRATION: Record<string, string> = {
  settlers: "Settlers", refugees: "Refugees from conquest", exiles: "Exiled family", famine: "Fleeing famine",
  faithful: "Keeping the old faith", persecuted: "Fleeing persecution", to_the_cities: "To the cities",
  economic: "Seeking work", war_refugees: "War refugees",
};
export const RIVALRY: Record<string, string> = {
  civil_war: "opposite sides in a civil war", throne: "the throne", trade: "the same trade", lost_seat: "a lost seat",
};

/** A person's title in words: King, Queen Consort, Crown Princess… depends on the government and the era. */
export function titleOf(p: Person, govTitle?: [string, string]): string {
  const f = p.sex === "f";
  switch (p.title) {
    case "monarch": return govTitle ? govTitle[f ? 1 : 0] : f ? "Queen" : "King";
    case "heir": return "Heir to the throne";
    case "prince": return f ? "Princess" : "Prince";
    case "consort": return "Consort";
    case "pretender": return "Pretender";
    case "lord": return f ? "Lady of the house" : "Lord of the house";
    case "head": return "Head of the family";
    default: return "";
  }
}

export function lifespan(p: Person, cal: string): string {
  if (p.died === null) return `b. ${p.born > 0 ? p.born : "?"}`;
  return `${p.born > 0 ? p.born : "?"}–${p.died}${cal ? "" : ""}`;
}
