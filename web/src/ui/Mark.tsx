import type { Result } from "../lib/groups";

/** A small slanted mark for the result of a check. Full, filled red, outlined or striped, and always beside the words. */
export const Mark = ({ of }: { of: Result }) => <i className={`mk ${of}`} aria-hidden="true" />;
