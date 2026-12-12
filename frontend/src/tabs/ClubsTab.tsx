import { Empty, Intro } from "../components/Basics";
import { ClubCard } from "../components/ClubCard";
import type { Club } from "../types";

export function ClubsTab({
  clubs,
  onViewGames,
}: {
  clubs: Club[];
  onViewGames: (clubId: number) => void;
}) {
  return (
    <section>
      <Intro
        eyebrow="ИГРОВЫЕ ПРОСТРАНСТВА"
        title={
          <>
            Места для
            <br />
            <span>встреч.</span>
          </>
        }
        text="Клубы и площадки, где собираются игроки."
      />
      <div className="club-list">
        {clubs.map((club, index) => (
          <ClubCard
            key={club.id}
            club={club}
            index={index}
            onViewGames={() => onViewGames(club.id)}
          />
        ))}
        {clubs.length === 0 && (
          <Empty
            title="Клубы появятся здесь"
            text="Список площадок пока пуст."
          />
        )}
      </div>
    </section>
  );
}
