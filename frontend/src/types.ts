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
}

export interface Game {
  id: number;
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
  organizer_id: number;
  club_id: number | null;
  is_registered: boolean;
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
}

export interface PublicUser {
  id: number;
  display_name: string;
  city: string;
  interests: string[];
  experience: string;
  role: Role;
  master_specialization: string;
  master_bio: string;
}

export interface GameFilters {
  city?: string;
  type?: string;
  clubId?: number | null;
}

export type NewGame = Pick<
  Game,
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
