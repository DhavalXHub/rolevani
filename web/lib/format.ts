import type { Listing } from "./types";

const rupees = new Intl.NumberFormat("en-IN", { maximumFractionDigits: 0 });
const day = new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", timeZone: "Asia/Kolkata" });
const dayAndYear = new Intl.DateTimeFormat("en-IN", {
  day: "numeric",
  month: "short",
  year: "numeric",
  timeZone: "Asia/Kolkata",
});
const clock = new Intl.DateTimeFormat("en-IN", {
  hour: "numeric",
  minute: "2-digit",
  timeZone: "Asia/Kolkata",
});

export const NOT_STATED = "Not stated";

export const SOURCE_NAMES: Record<string, string> = {
  ashby: "Ashby",
  greenhouse: "Greenhouse",
  himalayas: "Himalayas",
  lever: "Lever",
  recruitee: "Recruitee",
  remotive: "Remotive",
  smartrecruiters: "SmartRecruiters",
  workable: "Workable",
};

function yearly(amount: number) {
  return amount >= 100_000
    ? `${(amount / 100_000).toLocaleString("en-IN", { maximumFractionDigits: 1 })} lakh`
    : rupees.format(amount);
}

// Pay in another currency is shown as the listing wrote it, never converted.
function shortQuote(quote: string | null) {
  if (!quote || quote.length > 40 || !/\d/.test(quote)) return null;
  return quote.replace(/^([\d,.]+) - \1\b/, "$1");
}

type Pay = Pick<Listing, "pay_status" | "pay_min" | "pay_max" | "pay_period" | "pay_quote">;

export function formatPay(listing: Pay): string {
  const { pay_min: low, pay_max: high, pay_period: period } = listing;
  if (listing.pay_status === "unpaid") return "Unpaid";
  if (listing.pay_status === "unstated") return NOT_STATED;
  if (low === null || high === null || period === null)
    return shortQuote(listing.pay_quote) ?? "Paid, amount in details";
  const show = period === "year" ? yearly : rupees.format;
  const range = low === high ? `₹${show(low)}` : `₹${show(low)} to ${show(high)}`;
  return `${range} a ${period}`;
}

export function formatDate(value: string | null, now = new Date()): string {
  if (!value) return NOT_STATED;
  const date = new Date(value);
  return date.getFullYear() === now.getFullYear() ? day.format(date) : dayAndYear.format(date);
}

export function formatAge(value: string | null, now = new Date()): string {
  if (!value) return "never";
  const minutes = Math.max(0, Math.round((now.getTime() - new Date(value).getTime()) / 60_000));
  if (minutes < 1) return "just now";
  if (minutes < 60) return `${minutes} min ago`;
  if (minutes < 24 * 60) return `${Math.round(minutes / 60)} h ago`;
  return `${formatDate(value, now)}, ${clock.format(new Date(value))}`;
}

const WORKPLACES = { remote: "Remote", hybrid: "Hybrid", office: "In office" };
const LEVELS = { internship: "Internship", fresher: "Fresher job", experienced: "Experienced job" };

export function formatPlace(listing: Listing): string {
  const cities =
    listing.cities.slice(0, 2).join(", ") +
    (listing.cities.length > 2 ? ` and ${listing.cities.length - 2} more` : "");
  if (listing.workplace === "remote") {
    return listing.in_india ? (cities ? `Remote, ${cities}` : "Remote, India") : "Remote, country not stated";
  }
  const place = cities || listing.location_text || NOT_STATED;
  return listing.workplace === "hybrid" ? `${place} (hybrid)` : place;
}

export const formatWorkplace = (listing: Listing) =>
  listing.workplace ? WORKPLACES[listing.workplace] : NOT_STATED;
export const formatLevel = (listing: Listing) => (listing.level ? LEVELS[listing.level] : "Level not stated");
export const formatDuration = (months: number | null) =>
  months === null ? NOT_STATED : months === 1 ? "1 month" : `${Number(months)} months`;

const FORM_FILLING = new Set(["greenhouse", "lever", "ashby"]);

export function applyMethod(listing: Listing): "email" | "form" | "site" {
  if (listing.apply_email) return "email";
  return FORM_FILLING.has(listing.source) ? "form" : "site";
}

/** Turn 2027-01 or 2027-01-01 into Jan 2027. */
export const formatMonth = (value: string | null) =>
  value
    ? new Date(`${value.slice(0, 7)}-15`).toLocaleDateString("en-IN", {
        month: "short",
        year: "numeric",
        timeZone: "Asia/Kolkata",
      })
    : NOT_STATED;

/** Pay for places where nothing beside it says that it is the pay. */
export function payText(listing: Pay): string {
  const pay = formatPay(listing);
  return pay === NOT_STATED ? "Pay not stated" : pay;
}

export const APPLY_LABELS = { email: "Apply from here", form: "Fill the form for me", site: "Apply on site" };
