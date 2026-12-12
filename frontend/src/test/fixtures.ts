import type { Game, Profile } from "../types";

export function makeGame(overrides: Partial<Game> = {}): Game {
  return {
    id: 1,
    entrance: "Главный вход",
    price_details: "Без доплат",
    duration_minutes: 90,
    language: "",
    rpg_system: "",
    participation_rules: "Без ограничений",
    solo_welcome: true,
    cancellation_reason: "",
    title: "Вечер Каркассона",
    description: "Спокойная партия для новичков",
    game_type: "board",
    starts_at: "2030-05-01T17:00:00Z",
    city: "Москва",
    venue: "Кубик",
    max_players: 4,
    participants_count: 1,
    available_places: 3,
    price: 0,
    experience: "Любой",
    organizer_name: "Организатор",
    organizer_contact: "",
    organizer_id: 10,
    club_id: null,
    is_registered: false,
    status: "published",
    registration_status: null,
    ...overrides,
  };
}

export function makeProfile(overrides: Partial<Profile> = {}): Profile {
  return {
    id: 1,
    telegram_id: 100,
    display_name: "Аня",
    city: "Москва",
    interests: [],
    experience: "Новичок",
    role: "player",
    master_specialization: "",
    master_bio: "",
    discoverable: false,
    organizer_contact: "",
    can_publish: true,
    blocked: false,
    player_search_enabled: true,
    rules_version: null,
    consent_version: null,
    ...overrides,
  };
}
