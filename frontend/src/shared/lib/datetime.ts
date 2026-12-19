const formatter = new Intl.DateTimeFormat("ja-JP", {
  timeZone: "Asia/Tokyo",
  year: "numeric",
  month: "2-digit",
  day: "2-digit",
  hour: "2-digit",
  minute: "2-digit",
});

// Times are always shown in Asia/Tokyo, whatever the time zone of the browser.
export function formatInTokyo(iso: string): string {
  return formatter.format(new Date(iso));
}
