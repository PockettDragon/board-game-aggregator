export type Role = "player" | "master" | "organizer";

export interface Profile {
  id: number;
  telegram_id: number;
  display_name: string;
  city: string;
  interests: string[];
  experience: string;
  role: Role;
  master_specialization: string;
  master_bio: string;
  discoverable: boolean;
  organizer_contact: string;
  can_publish: boolean;
  blocked: boolean;
  player_search_enabled: boolean;
  rules_version: string | null;
  consent_version: string | null;
}

export type GameStatus = "published" | "cancelled" | "completed";
export type RegistrationStatus =
  "registered" | "cancelled" | "attended" | "no_show";

export interface Game {
  id: number;
  cancellation_reason: string;
  entrance: string;
  price_details: string;
  duration_minutes: number | null;
  language: string;
  rpg_system: string;
  participation_rules: string;
  solo_welcome: boolean;
  title: string;
  description: string;
  game_type: "board" | "rpg";
  starts_at: string;
  city: string;
  venue: string;
  max_players: number;
  participants_count: number;
  available_places: number;
  price: number;
  experience: string;
  organizer_name: string;
  organizer_contact: string;
  organizer_id: number;
  club_id: number | null;
  is_registered: boolean;
  status: GameStatus;
  registration_status: RegistrationStatus | null;
}

export interface Club {
  id: number;
  name: string;
  address: string;
  city: string;
  description: string;
  contacts: string;
  website: string;
  games: string[];
  upcoming_games_count: number;
  pilot_approved: boolean;
}

export interface PublicUser {
  display_name: string;
  city: string;
  experience: string;
  role: Role;
}

export interface GameFilters {
  city?: string;
  type?: string;
  clubId?: number | null;
}

export type NewGame = Pick<
  Game,
  | "entrance"
  | "price_details"
  | "duration_minutes"
  | "language"
  | "rpg_system"
  | "participation_rules"
  | "solo_welcome"
  | "title"
  | "description"
  | "game_type"
  | "starts_at"
  | "city"
  | "venue"
  | "max_players"
  | "price"
  | "experience"
> & { club_id: number | null };

export type MyGamesScope = "registered" | "organized";
export type Attendance = "attended" | "no_show";
export interface Participant {
  user_id: number;
  display_name: string;
  status: RegistrationStatus;
}
