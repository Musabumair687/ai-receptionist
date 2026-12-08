export type User = {
  id: string;
  display_name: string;
  email: string;
  role: "owner" | "staff";
  archived_at: string | null;
};

export type Session = { access_token: string; user: User };
export type StaffActivation = { user: User; activation_url: string };
