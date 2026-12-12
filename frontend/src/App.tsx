import {
  useCallback,
  useEffect,
  useRef,
  useState,
  type FormEvent,
} from "react";
import { api, ApiError, PAGE_SIZE } from "./api";
import { Intro } from "./components/Basics";
import { CreateGameModal } from "./components/CreateGameModal";
import { GameDetail } from "./components/GameDetail";
import { PlayersModal } from "./components/PlayersModal";
import { ProfileForm } from "./components/ProfileForm";
import { SessionExpired } from "./components/SessionExpired";
import { useDebounced } from "./hooks";
import { ClubsTab } from "./tabs/ClubsTab";
import { GamesTab } from "./tabs/GamesTab";
import { HomeTab } from "./tabs/HomeTab";
import type { Club, Game, NewGame, Profile, PublicUser } from "./types";
import { errorMessage } from "./utils";

type Tab = "home" | "games" | "clubs" | "profile";
type Notice = { kind: "success" | "error"; text: string } | null;

const emptyProfile: Profile = {
  id: 0,
  telegram_id: 0,
  display_name: "",
  city: "Москва",
  interests: [],
  experience: "Новичок",
  role: "player",
  master_specialization: "",
  master_bio: "",
  discoverable: false,
};

const NAV: { id: Tab; label: string; icon: string }[] = [
  { id: "home", label: "Главная", icon: "⌂" },
  { id: "games", label: "Игры", icon: "✣" },
  { id: "clubs", label: "Клубы", icon: "⌖" },
  { id: "profile", label: "Профиль", icon: "◉" },
];

export default function App() {
  const [tab, setTab] = useState<Tab>("home");
  const [profile, setProfile] = useState<Profile>(emptyProfile);
  const [games, setGames] = useState<Game[]>([]);
  const [upcoming, setUpcoming] = useState<Game[]>([]);
  const [clubs, setClubs] = useState<Club[]>([]);
  const [players, setPlayers] = useState<PublicUser[]>([]);
  const [selected, setSelected] = useState<Game | null>(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [playersOpen, setPlayersOpen] = useState(false);
  const [city, setCity] = useState("");
  const [kind, setKind] = useState("");
  const [clubFilter, setClubFilter] = useState<number | null>(null);
  const [playerCity, setPlayerCity] = useState("Москва");
  const [loading, setLoading] = useState(true);
  const [gamesLoading, setGamesLoading] = useState(false);
  const [hasMore, setHasMore] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState<Notice>(null);
  const [sessionExpired, setSessionExpired] = useState(false);

  const debouncedCity = useDebounced(city);
  const latestRequest = useRef(0);

  const handleError = useCallback((error: unknown, fallback: string) => {
    if (error instanceof ApiError && error.status === 401) {
      setSessionExpired(true);
      return;
    }
    setNotice({ kind: "error", text: errorMessage(error, fallback) });
  }, []);

  // Первичная загрузка: профиль и клубы.
  useEffect(() => {
    void (async () => {
      try {
        const [me, clubList] = await Promise.all([api.me(), api.clubs()]);
        setProfile(me);
        setClubs(clubList);
      } catch (error) {
        handleError(error, "Не удалось загрузить данные");
      } finally {
        setLoading(false);
      }
    })();
  }, [handleError]);

  // Ближайшие игры для главной.
  useEffect(() => {
    api
      .games({}, 0, 2)
      .then(setUpcoming)
      .catch((error) => handleError(error, "Не удалось загрузить игры"));
  }, [reloadKey, handleError]);

  // Каталог: фильтры применяются на сервере, ответы устаревших запросов отбрасываются.
  const loadGames = useCallback(
    async (offset: number) => {
      const requestId = ++latestRequest.current;
      setGamesLoading(true);
      try {
        const page = await api.games(
          { city: debouncedCity, type: kind, clubId: clubFilter },
          offset,
        );
        if (requestId !== latestRequest.current) return;
        setGames((previous) => (offset === 0 ? page : [...previous, ...page]));
        setHasMore(page.length === PAGE_SIZE);
      } catch (error) {
        if (requestId === latestRequest.current)
          handleError(error, "Не удалось загрузить игры");
      } finally {
        if (requestId === latestRequest.current) setGamesLoading(false);
      }
    },
    [debouncedCity, kind, clubFilter, handleError],
  );

  useEffect(() => {
    void loadGames(0);
  }, [loadGames, reloadKey]);

  useEffect(() => {
    if (!notice) return;
    const id = window.setTimeout(() => setNotice(null), 4000);
    return () => window.clearTimeout(id);
  }, [notice]);

  function applyGameUpdate(updated: Game) {
    const replace = (list: Game[]) =>
      list.map((game) => (game.id === updated.id ? updated : game));
    setGames(replace);
    setUpcoming(replace);
    setSelected((current) => (current?.id === updated.id ? updated : current));
  }

  async function findPlayers() {
    try {
      setPlayers(await api.users(playerCity));
      setPlayersOpen(true);
    } catch (error) {
      handleError(error, "Не удалось загрузить игроков");
    }
  }

  async function toggleRegistration(game: Game) {
    setBusy(true);
    try {
      if (game.is_registered) await api.leave(game.id);
      else await api.join(game.id);
      applyGameUpdate(await api.game(game.id));
      setNotice({
        kind: "success",
        text: game.is_registered ? "Запись отменена" : "Вы записаны на игру",
      });
    } catch (error) {
      handleError(error, "Не удалось изменить запись");
      // Состояние игры могло измениться (кто-то занял последнее место) — обновим карточку.
      api
        .game(game.id)
        .then(applyGameUpdate)
        .catch(() => undefined);
    } finally {
      setBusy(false);
    }
  }

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      setProfile(await api.saveProfile(profile));
      setNotice({ kind: "success", text: "Профиль сохранён" });
    } catch (error) {
      handleError(error, "Не удалось сохранить профиль");
    } finally {
      setBusy(false);
    }
  }

  async function createGame(payload: NewGame) {
    setBusy(true);
    try {
      const created = await api.createGame(payload);
      setReloadKey((key) => key + 1);
      setCreateOpen(false);
      setTab("games");
      setSelected(created);
      setNotice({ kind: "success", text: "Игра опубликована" });
    } catch (error) {
      handleError(error, "Не удалось создать игру");
    } finally {
      setBusy(false);
    }
  }

  function changeProfile<K extends keyof Profile>(key: K, value: Profile[K]) {
    setProfile((current) => ({ ...current, [key]: value }));
  }

  function goTo(next: Tab) {
    setTab(next);
    setSelected(null);
  }

  function showClubGames(clubId: number) {
    setClubFilter(clubId);
    setTab("games");
  }

  if (sessionExpired) {
    return (
      <div className="app-shell">
        <main className="main-content">
          <SessionExpired />
        </main>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <header className="topbar">
        <button className="brand" onClick={() => goTo("home")}>
          <span className="brand-mark">T</span>
          <span>
            table<span className="brand-accent">up</span>
          </span>
        </button>
        <button className="avatar-button" onClick={() => goTo("profile")}>
          {(profile.display_name || "И").slice(0, 1).toUpperCase()}
        </button>
      </header>
      {notice && <div className={"toast " + notice.kind}>{notice.text}</div>}
      <main className="main-content">
        {loading ? (
          <div className="loading-state">
            <div className="spinner" />
            <p>Собираем игровое поле…</p>
          </div>
        ) : selected ? (
          <section>
            <button className="back-button" onClick={() => setSelected(null)}>
              ← Назад к играм
            </button>
            <GameDetail
              game={selected}
              busy={busy}
              onJoin={() => void toggleRegistration(selected)}
            />
          </section>
        ) : (
          <>
            {tab === "home" && (
              <HomeTab
                upcoming={upcoming}
                onOpenGame={setSelected}
                onGames={() => setTab("games")}
                onPlayers={() => void findPlayers()}
                onClubs={() => setTab("clubs")}
                onCreate={() => setCreateOpen(true)}
              />
            )}
            {tab === "games" && (
              <GamesTab
                games={games}
                city={city}
                kind={kind}
                clubFilterActive={clubFilter !== null}
                loading={gamesLoading}
                hasMore={hasMore}
                onCity={setCity}
                onKind={setKind}
                onResetClub={() => setClubFilter(null)}
                onOpenGame={setSelected}
                onLoadMore={() => void loadGames(games.length)}
                onCreate={() => setCreateOpen(true)}
              />
            )}
            {tab === "clubs" && (
              <ClubsTab clubs={clubs} onViewGames={showClubGames} />
            )}
            {tab === "profile" && (
              <section>
                <Intro
                  eyebrow="ТВОЯ ИГРОВАЯ КАРТОЧКА"
                  title={
                    <>
                      Профиль
                      <br />
                      <span>игрока.</span>
                    </>
                  }
                  text="Расскажи о себе, чтобы находить подходящие компании."
                />
                <ProfileForm
                  profile={profile}
                  busy={busy}
                  onChange={changeProfile}
                  onSubmit={(e) => void saveProfile(e)}
                />
              </section>
            )}
          </>
        )}
      </main>
      <nav className="bottom-nav">
        {NAV.map((item) => (
          <button
            key={item.id}
            className={
              tab === item.id && !selected ? "nav-item active" : "nav-item"
            }
            onClick={() => goTo(item.id)}
          >
            <span className="nav-icon">{item.icon}</span>
            <span>{item.label}</span>
          </button>
        ))}
      </nav>
      {createOpen && (
        <CreateGameModal
          clubs={clubs}
          defaultCity={profile.city}
          busy={busy}
          onSubmit={(payload) => void createGame(payload)}
          onClose={() => setCreateOpen(false)}
        />
      )}
      {playersOpen && (
        <PlayersModal
          players={players}
          city={playerCity}
          onCityChange={setPlayerCity}
          onSearch={() => void findPlayers()}
          onClose={() => setPlayersOpen(false)}
        />
      )}
    </div>
  );
}
