export type Clinic = {
  id: string;
  name: string;
  email: string | null;
  phone_e164: string | null;
  address: string | null;
  timezone: string;
  currency: string;
};

export const weekdays = [
  "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday",
] as const;

export type Period = { opens_at: string; closes_at: string };
export type BusinessHours = Record<(typeof weekdays)[number], Period[]>;

export type AISettings = {
  enabled: boolean;
  welcome_message: string;
  response_language: string;
  handoff_preference: "on_request" | "when_needed";
};
