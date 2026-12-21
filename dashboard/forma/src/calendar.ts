import ICAL from "ical.js";
import { shift } from "./plan.ts";
export function calendarDates(raw: string) {
  if (raw.length > 2000000 || !raw.includes("BEGIN:VCALENDAR")) throw Error();
  const dates = new Set<string>();
  const events = new ICAL.Component(ICAL.parse(raw)).getAllSubcomponents(
    "vevent",
  );
  for (const item of events) {
    const e = new ICAL.Event(item);
    if (
      !/holiday|half[ -]?term|inset|school closed|non[- ]pupil|staff training|vacation|(?:christmas|spring|summer|winter|easter) break|إجازة|عطلة/i.test(
        e.summary || "",
      ) ||
      item.getFirstPropertyValue("status") === "CANCELLED"
    )
      continue;
    const iterator = e.iterator();
    for (let i = 0; i < 1000; i++) {
      const next = iterator.next();
      if (!next || next.year > 2035) break;
      const { startDate, endDate } = e.getOccurrenceDetails(next);
      const from = startDate.toString().slice(0, 10);
      const to = endDate.toString().slice(0, 10);
      if (next.year < 2025) continue;
      for (let n = 0; n < 100; n++) {
        const d = shift(from, n);
        if (n && d >= to) break;
        dates.add(d);
      }
      if (dates.size > 3000) throw Error();
    }
  }
  if (!dates.size) throw Error();
  return [...dates].sort();
}
export async function syncCalendar(url: string) {
  const link = new URL(url.trim().replace(/^webcal:/, "https:"));
  if (link.protocol !== "https:" || link.username || link.password)
    throw Error();
  const result = await fetch(link, {
    signal: AbortSignal.timeout(12000),
    credentials: "omit",
    referrerPolicy: "no-referrer",
    cache: "no-store",
  });
  if (!result.ok) throw Error();
  return calendarDates(await result.text());
}
