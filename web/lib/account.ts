import { api, send } from "./api";
import type { Listing } from "./types";

export type Me =
  | { signed_in: false }
  | {
      signed_in: true;
      name: string;
      email: string;
      is_admin: boolean;
      may_send: boolean;
      gmail_connected: boolean;
    };

export type Study = { course: string; school: string; end_year: number | null; result: string };
export type Work = { role: string; organisation: string; dates: string; details: string };
export type Project = { name: string; details: string; link: string };
export type Facts = {
  full_name: string;
  email: string;
  phone: string;
  city: string;
  linkedin: string;
  github: string;
  website: string;
  skills: string[];
  studies: Study[];
  work: Work[];
  projects: Project[];
  years_of_experience: number | null;
  available_from: string;
  level: "student" | "fresher" | "experienced" | null;
  wants_paid_only: boolean;
};
export type Profile = {
  facts: Facts;
  confirmed_at: string | null;
  resume: { filename: string; uploaded_at: string } | null;
};

export const STATUSES = ["interested", "prepared", "applied", "interview", "offer", "closed"] as const;
export type Status = (typeof STATUSES)[number];
export type Snapshot = Pick<
  Listing,
  | "title"
  | "company"
  | "cities"
  | "workplace"
  | "pay_status"
  | "pay_min"
  | "pay_max"
  | "pay_period"
  | "pay_quote"
  | "location_text"
  | "source"
> & {
  description: string;
  listing_url: string;
  apply_url: string;
  form_url?: string | null;
  apply_email: string | null;
  warnings: { code: string; reason: string; quote: string }[];
};
export type Answer = { question: string; answer: string };
export type Application = {
  id: number;
  listing_id: number | null;
  snapshot: Snapshot;
  method: "email" | "form" | "site";
  status: Status;
  subject: string;
  note: string;
  answers: Answer[];
  claims: { text: string; facts: string[] }[];
  drafted_by: string | null;
  private_notes: string;
  send_started_at: string | null;
  sent_at: string | null;
  sent: { to: string; subject: string; body: string; attachment: string | null } | null;
  created_at: string;
  updated_at: string;
  is_closed: boolean | null;
  events?: { what: string; at: string }[];
};
export type EmailPreview = {
  from: string;
  to: string;
  subject: string;
  body: string;
  attachment: string | null;
  fingerprint: string;
  compose_link: string;
  can_send: boolean;
};
export type Match = {
  score: number | null;
  parts: { name: string; points: number; of: number; reason: string }[];
  missing: string[];
  blockers: string[];
};

const remove = <T>(path: string) => api<T>(path, { method: "DELETE" });

export const getMe = () => api<Me>("/me");
export const getProfile = () => api<Profile>("/profile");
export const saveProfile = (facts: Facts, confirm: boolean) =>
  send<Profile>("/profile", { facts, confirm }, "PUT");
export const uploadResume = (file: File) =>
  api<{ filename: string; suggested: Facts }>(
    `/resume?${new URLSearchParams({ consent: "true", filename: file.name.slice(0, 120) })}`,
    { method: "POST", headers: { "Content-Type": "application/pdf" }, body: file },
  );
export const deleteResume = () => remove("/resume");

export const getApplications = () => api<Application[]>("/applications");
export const getApplication = (id: number) => api<Application>(`/applications/${id}`);
export const saveListing = (listingId: number) =>
  send<Application>("/applications", { listing_id: listingId });
export const savePasted = (listing: { title: string; company: string; text: string; link: string }) =>
  send<Application>("/applications/pasted", listing);
export const changeApplication = (
  id: number,
  change: Partial<Pick<Application, "status" | "subject" | "note" | "answers" | "private_notes">>,
) => send<Application>(`/applications/${id}`, change, "PATCH");
export const deleteApplication = (id: number) => remove(`/applications/${id}`);
export const draftApplication = (id: number) => send<Application>(`/applications/${id}/draft`, {});
export const previewEmail = (id: number) => api<EmailPreview>(`/applications/${id}/email`);
export const sendEmail = (id: number, fingerprint: string) =>
  send<Application>(`/applications/${id}/send`, { fingerprint });

export const getMatches = (ids: number[]) => api<Record<string, Match>>(`/matches?ids=${ids.join(",")}`);
export const disconnectGmail = () => remove("/gmail");
export const deleteAccount = () => remove("/account");
