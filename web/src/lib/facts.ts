import facts from "./facts.json";

/** The 18 features that were not in the locked test, held against facts of 2026. Made by scripts/152_facts_words.py from results/facts_2026.json. */
export type Fact = { answer: "agrees" | "does not agree" | "too few to tell"; against: string; said: string };
export const FACTS = facts.features as Record<string, Fact>;
export const NOT_A_TEST = facts.note;
