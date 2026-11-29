// Words for cities: kinds of town and district, statuses, housing, places.
export const CITY_TYPE: Record<string, string> = {
  capital: "Capital", port_city: "Port city", fortress_town: "Fortress town", frontier_outpost: "Frontier outpost",
  mining_town: "Mining town", industrial_city: "Industrial city", temple_city: "Temple city", university_town: "University town",
  market_town: "Market town", colony: "Colonial town", farming_village: "Farming village", fishing_village: "Fishing village",
  hamlet: "Hamlet", regional_town: "Provincial town", ruins: "Ruins",
};
export const LAYOUT: Record<string, string> = {
  walled_radial: "Walled, radial streets", river_linear: "Strung along the river", harbour_crescent: "Crescent round the harbour",
  hill_terraces: "Terraced up a hill", planned_grid: "Planned grid", organic: "Winding lanes", modern_sprawl: "Modern sprawl",
  village_cluster: "Village cluster", ruined: "Ruined",
};
export const DISTRICT_KIND: Record<string, string> = {
  village_centre: "Village centre", farmsteads: "Farmsteads", old_town: "Old town", citadel: "Citadel", palace: "Palace quarter",
  temple: "Temple quarter", harbour: "Harbour", riverside: "Riverside", market: "Market quarter", craft: "Craftsmen's quarter",
  merchant: "Merchants' quarter", wealthy: "Wealthy quarter", mining: "Mining district", industrial: "Industrial district",
  station: "Station quarter", university: "University quarter", garrison: "Garrison", government: "Government quarter",
  workers: "Workers' quarter", slum: "Slums", foreign: "Foreign quarter", refugee: "Refugee quarter", new_town: "New town",
  suburb: "Suburbs", outskirts: "Outskirts", ruined: "Ruined quarter",
};
export const DISTRICT_STATUS: Record<string, string> = {
  thriving: "Thriving", prosperous: "Prosperous", steady: "Steady", crowded: "Crowded", declining: "Declining",
  abandoned: "Abandoned", rebuilt: "Rebuilt", renewed: "Renewed", ruined: "Ruined",
};
export const HOUSING: Record<string, string> = {
  mansions: "Mansions", townhouses: "Townhouses", row_houses: "Row houses", hovels: "Hovels", terraces: "Brick terraces",
  tenements: "Tenements", shanties: "Shanties", apartment_blocks: "Apartment blocks", villas: "Villas", detached_houses: "Detached houses",
  estates: "Housing estates", towers: "Residential towers", blocks: "Habitation blocks", farmhouses: "Farmhouses", camp: "Tents and huts",
  derelict: "Derelict",
};
export const PLACE_CATEGORY: Record<string, string> = {
  landmark: "Landmarks", memorial: "Monuments and memorials", facility: "Public facilities", business: "Businesses", residence: "Great houses",
};
// districts are coloured by what they are for (fixed categorical order from the validated palette)
export const DISTRICT_GROUP: Record<string, [string, string]> = {
  old_town: ["core", "var(--series-4)"], village_centre: ["core", "var(--series-4)"], citadel: ["core", "var(--series-4)"],
  palace: ["power", "var(--series-1)"], government: ["power", "var(--series-1)"], garrison: ["power", "var(--series-1)"],
  wealthy: ["power", "var(--series-1)"], merchant: ["power", "var(--series-1)"],
  temple: ["faith", "var(--series-5)"], university: ["faith", "var(--series-5)"],
  harbour: ["trade", "var(--series-3)"], market: ["trade", "var(--series-3)"], riverside: ["trade", "var(--series-3)"],
  station: ["trade", "var(--series-3)"],
  craft: ["work", "var(--series-2)"], industrial: ["work", "var(--series-2)"], mining: ["work", "var(--series-2)"],
  new_town: ["homes", "var(--series-6)"], workers: ["homes", "var(--series-6)"], slum: ["homes", "var(--series-6)"],
  suburb: ["homes", "var(--series-6)"], foreign: ["homes", "var(--series-6)"], refugee: ["homes", "var(--series-6)"],
  farmsteads: ["land", "var(--rule-strong)"], outskirts: ["land", "var(--rule-strong)"], ruined: ["land", "var(--rule-strong)"],
};
export const GROUP_LABEL: [string, string, string][] = [
  ["core", "Old core", "var(--series-4)"], ["power", "Power and wealth", "var(--series-1)"], ["faith", "Faith and learning", "var(--series-5)"],
  ["trade", "Trade and transport", "var(--series-3)"], ["work", "Work and industry", "var(--series-2)"], ["homes", "Homes", "var(--series-6)"],
  ["land", "Fields and ruins", "var(--rule-strong)"],
];
export const PLACE_KIND: Record<string, string> = {
  city_walls: "Walls", gate: "Gate", statue: "Statue", siege_memorial: "Siege memorial", battle_memorial: "Battle memorial",
  plague_column: "Plague column", disaster_memorial: "Memorial", war_memorial: "War memorial", independence_monument: "Monument",
  square: "Square", mine_memorial: "Miners' memorial", palace_residence: "Palace", castle: "Castle", mansion: "Mansion",
  townhouse_residence: "Townhouse", trading_house: "Trading house", company_office: "Company offices", factory: "Works",
  mine: "Mine", quarry: "Quarry", oil_field: "Oil field", exchange_house: "Exchange", trading_post: "Store",
  shipping_office: "Shipping office", printing_press: "Press", market_stalls: "Market", weavers_hall: "Weavers' hall",
  railway_station: "Railway station", town_hall: "Town hall", fire_station: "Fire station", fire_watch: "Fire watch",
  police_station: "Police station", post_office: "Post office", customs_house: "Customs house", harbour_office: "Harbour office",
  power_station: "Power station", tram_depot: "Tram depot", union_hall: "Union hall", relief_hall: "Relief hall",
  market_hall: "Market hall", temple_school: "Temple school", central_bank: "Central bank", coffee_house: "Coffee house",
  department_store: "Department store", counting_house: "Counting house", fish_market: "Fish market", caravan_yard: "Caravan yard",
};
export const placeKind = (k: string) => PLACE_KIND[k] ?? k.replace(/_/g, " ").replace(/^\w/, (c) => c.toUpperCase());
