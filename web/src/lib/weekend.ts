import type { Calendar, CalendarRace } from "./data";

/** The visitor's own date, as 2027-03-14. */
export const localDay = (d: Date) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;

/** The race weekend to show: this one until the day after the race, otherwise the next one. Null when the calendar has ended. */
export function nextWeekend(calendar: Calendar, today: Date): CalendarRace | null {
  const now = localDay(today);
  return calendar.races.find((r) => r.date >= now) ?? null;
}
export function daysUntil(iso: string, today: Date): number {
  return Math.round((Date.parse(`${iso}T00:00:00Z`) - Date.parse(`${localDay(today)}T00:00:00Z`)) / 86_400_000);
}
