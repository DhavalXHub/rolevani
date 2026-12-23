export type Sort = "newest" | "oldest" | "match" | "pay" | "nearest";

export type Filters = {
  kind: "internship" | "job" | null;
  level: "fresher" | "experienced" | null;
  topic: string | null;
  words: string;
  skills: string[];
  paid: boolean;
  min_pay: number | null;
  city: string | null;
  state: string | null;
  km: number;
  lat: number | null;
  lon: number | null;
  workplace: "remote" | "hybrid" | "office" | null;
  /** Remote openings count as well as those near the place. */
  or_remote: boolean;
  max_months: number | null;
  /** The month in which it starts, as 2027-01. */
  start_month: string | null;
  graduation_year: number | null;
  posted_within_days: number | null;
  sort: Sort;
};

export type Listing = {
  id: number;
  title: string;
  company: string;
  location_text: string;
  cities: string[];
  in_india: boolean;
  workplace: "remote" | "hybrid" | "office" | null;
  level: "internship" | "fresher" | "experienced" | null;
  pay_status: "paid" | "unpaid" | "unstated";
  pay_min: number | null;
  pay_max: number | null;
  pay_period: "month" | "year" | null;
  pay_quote: string | null;
  duration_months: number | null;
  start_at: string | null;
  graduation_years: number[] | null;
  posted_at: string | null;
  deadline_at: string | null;
  apply_email: string | null;
  warning_count: number;
  source: string;
  last_checked_at: string | null;
  distance?: number | null;
  also_on?: string[] | null;
};

export type ListingDetail = Listing & {
  description: string;
  listing_url: string;
  apply_url: string;
  topics: string[];
  warnings: { code: string; reason: string; quote: string }[];
  closed_at: string | null;
  sources: { source: string; url: string; last_checked_at: string | null }[];
};

export type Coverage = {
  source: string;
  label: string;
  companies: number;
  failing: number;
  oldest_check: string | null;
  latest_check: string | null;
};

export type Suggestion = { label: string; filters: Filters; total: number };
export type Section = "confirmed" | "unstated";

export type SearchReply = {
  items: Listing[];
  upto: number;
  totals: Record<Section, number>;
  suggestions: Suggestion[];
  coverage: Coverage[];
};

/** The start page holds both sections from the start. */
export type FirstReply = SearchReply & { unstated: Listing[] };

export type Understood = {
  filters: Filters;
  corrections: Record<string, string>;
  unexplained: string[];
  topic_includes: string[];
};

export const NO_FILTERS: Filters = {
  kind: null,
  level: null,
  topic: null,
  words: "",
  skills: [],
  paid: false,
  min_pay: null,
  city: null,
  state: null,
  km: 50,
  lat: null,
  lon: null,
  workplace: null,
  or_remote: false,
  max_months: null,
  start_month: null,
  graduation_year: null,
  posted_within_days: null,
  sort: "newest",
};

/** The start page. The filter shows in the filter row and can be removed. */
export const START_FILTERS: Filters = { ...NO_FILTERS, level: "fresher" };
