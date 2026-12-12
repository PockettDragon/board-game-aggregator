from .config import settings
from .links import secure_link
from .models import Club, Game, User
from .schemas import ClubOut, GameOut, ProfileOut, PublicUserOut


def serialize_profile(user: User) -> ProfileOut:
    return ProfileOut(
        id=user.id,
        telegram_id=user.telegram_id,
        display_name=user.display_name,
        city=user.city,
        interests=list(user.interests or []),
        experience=user.experience,
        role=user.role,
        master_specialization=user.master_specialization,
        master_bio=user.master_bio,
        discoverable=user.discoverable,
        organizer_contact=user.organizer_contact,
        can_publish=user.organizer_approved and not user.blocked,
        blocked=user.blocked,
        player_search_enabled=settings.player_search_enabled,
        rules_version=user.rules_version,
        consent_version=user.consent_version,
    )


def serialize_public_user(user: User) -> PublicUserOut:
    return PublicUserOut(
        display_name=user.display_name,
        city=user.city,
        experience=user.experience,
        role=user.role,
    )


def serialize_game(game: Game, current_user_id: int | None = None) -> GameOut:
    participants = len(game.active_registrations)
    registration = next((item for item in game.registrations if item.user_id == current_user_id), None)
    return GameOut(
        id=game.id,
        title=game.title,
        description=game.description,
        game_type=game.game_type,
        starts_at=game.starts_at,
        city=game.city,
        entrance=game.entrance,
        price_details=game.price_details,
        language=game.language,
        rpg_system=game.rpg_system,
        participation_rules=game.participation_rules,
        cancellation_reason=game.cancellation_reason if registration or game.creator_user_id == current_user_id else "",
        duration_minutes=game.duration_minutes,
        solo_welcome=game.solo_welcome,
        venue=game.venue,
        max_players=game.max_players,
        participants_count=participants,
        available_places=max(0, game.max_players - participants),
        price=game.price,
        experience=game.experience,
        organizer_name=game.organizer.display_name,
        organizer_contact=(
            game.organizer.organizer_contact
            if game.status == "published" and game.organizer.organizer_approved and not game.organizer.blocked
            else ""
        ),
        organizer_id=game.creator_user_id,
        club_id=game.club_id,
        status=game.status,
        registration_status=registration.status if registration else None,
        is_registered=registration is not None and registration.status == "registered",
    )


def serialize_club(club: Club, upcoming_games_count: int = 0) -> ClubOut:
    return ClubOut(
        id=club.id,
        name=club.name,
        address=club.address,
        city=club.city,
        description=club.description,
        contacts=club.contacts,
        website=club.website if secure_link(club.website) else "",
        pilot_approved=club.pilot_approved,
        games=list(club.games or []),
        upcoming_games_count=upcoming_games_count,
    )
