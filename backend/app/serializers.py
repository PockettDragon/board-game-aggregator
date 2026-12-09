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
    )


def serialize_public_user(user: User) -> PublicUserOut:
    return PublicUserOut(
        id=user.id,
        display_name=user.display_name,
        city=user.city,
        interests=list(user.interests or []),
        experience=user.experience,
        role=user.role,
        master_specialization=user.master_specialization,
        master_bio=user.master_bio,
    )


def serialize_game(game: Game, current_user_id: int | None = None) -> GameOut:
    # Участников считаем по реальным записям: так список и is_registered всегда согласованы.
    participants = len(game.registrations)
    return GameOut(
        id=game.id,
        title=game.title,
        description=game.description,
        game_type=game.game_type,
        starts_at=game.starts_at,
        city=game.city,
        venue=game.venue,
        max_players=game.max_players,
        participants_count=participants,
        available_places=max(0, game.max_players - participants),
        price=game.price,
        experience=game.experience,
        organizer_name=game.organizer.display_name,
        organizer_id=game.creator_user_id,
        club_id=game.club_id,
        is_registered=current_user_id is not None
        and any(item.user_id == current_user_id for item in game.registrations),
    )


def serialize_club(club: Club, upcoming_games_count: int = 0) -> ClubOut:
    return ClubOut(
        id=club.id,
        name=club.name,
        address=club.address,
        city=club.city,
        description=club.description,
        contacts=club.contacts,
        website=club.website,
        games=list(club.games or []),
        upcoming_games_count=upcoming_games_count,
    )
