import WebApp from "@twa-dev/sdk";
import { OrganizerPanel } from "./components/OrganizerPanel";
import { TelegramAccess } from "./components/TelegramAccess";
import { MyGames } from "./tabs/MyGames";
import type { MyGamesScope } from "./types";
import { launchGame, useTelegramBack } from "./telegram";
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
import {
  PolicyPanel,
  type Policy,
  type PrivacyRequest,
  type PrivacyRequestKind,
} from "./components/PolicyPanel";
import { ProfileForm } from "./components/ProfileForm";
import { SessionExpired } from "./components/SessionExpired";
import { useDebounced } from "./hooks";
import { ClubsTab } from "./tabs/ClubsTab";
import { GamesTab } from "./tabs/GamesTab";
import { HomeTab } from "./tabs/HomeTab";
import type { Club, Game, NewGame, Profile, PublicUser } from "./types";
import { errorMessage } from "./utils";

type Tab = "home" | "mine" | "games" | "clubs" | "profile";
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
  organizer_contact: "",
  can_publish: false,
  blocked: false,
  player_search_enabled: false,
  rules_version: null,
  consent_version: null,
};

const NAV: { id: Tab; label: string; icon: string }[] = [
  { id: "home", label: "Главная", icon: "⌂" },
  { id: "games", label: "Игры", icon: "✣" },
  { id: "mine", label: "Мои игры", icon: "◷" },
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
  const [editor, setEditor] = useState<"new" | "edit" | "copy" | null>(null);
  const [scope, setScope] = useState<MyGamesScope>("registered");
  const [launch] = useState(() => launchGame());
  const [attempt, setAttempt] = useState(0);
  const [loadError, setLoadError] = useState(false);
  const [linkError, setLinkError] = useState(false);
  const [gamesError, setGamesError] = useState(false);
  const [homeLoading, setHomeLoading] = useState(true);
  const [homeError, setHomeError] = useState(false);
  const [registrationWarning, setRegistrationWarning] = useState("");
  const missingTelegram = import.meta.env.PROD && !WebApp.initData;
  const owner = selected?.organizer_id === profile.id;
  const authorized = !!profile.id && !profile.blocked;
  const [savedContact, setSavedContact] = useState("");
  const [returnGame, setReturnGame] = useState<Game | null>(null);
  const [rulesRequired, setRulesRequired] = useState(false);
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
  const [policy, setPolicy] = useState<Policy | null>(null);
  const [privacyRequests, setPrivacyRequests] = useState<PrivacyRequest[]>([]);

  const debouncedCity = useDebounced(city);
  const latestRequest = useRef(0);

  const handleError = useCallback((error: unknown, fallback: string) => {
    if (error instanceof ApiError && error.status === 401) {
      setSessionExpired(true);
      return;
    }
    setNotice({ kind: "error", text: errorMessage(error, fallback) });
  }, []);

  useEffect(() => {
    if (missingTelegram) return;
    let active = true;
    async function init() {
      try {
        const me = await api.me();
        if (!active) return;
        setProfile(me);
        setSavedContact(me.organizer_contact);
        if (me.blocked) {
          setTab("profile");
          return;
        }
        const list = await api.clubs();
        if (!active) return;
        setClubs(list);
        if (launch.invalid) setLinkError(true);
        if (launch.id) {
          try {
            const game = await api.game(launch.id);
            if (active) {
              setSelected(game);
              setTab("games");
            }
          } catch (error) {
            if (!active) return;
            if (error instanceof ApiError && error.status === 404)
              setLinkError(true);
            else throw error;
          }
        }
      } catch (error) {
        if (active) {
          handleError(error, "Не удалось загрузить данные");
          setLoadError(true);
        }
      } finally {
        if (active) setLoading(false);
      }
    }
    void init();
    return () => {
      active = false;
    };
  }, [handleError, attempt, launch, missingTelegram]);

  const selectedId = selected?.id;
  useEffect(() => {
    if (!authorized) return;
    void api.track("open", launch.channel).catch(() => undefined);
  }, [
    authorized,
    profile.rules_version,
    profile.consent_version,
    launch.channel,
  ]);
  useEffect(() => {
    if (!authorized || !selectedId) return;
    void api.track("view", launch.channel, selectedId).catch(() => undefined);
  }, [
    authorized,
    profile.rules_version,
    profile.consent_version,
    selectedId,
    launch.channel,
  ]);

  useEffect(() => {
    if (!authorized) return;
    let active = true;
    setHomeError(false);
    setHomeLoading(true);
    api
      .games({}, 0, 2)
      .then((list) => {
        if (active) setUpcoming(list);
      })
      .catch((error) => {
        if (active) {
          setHomeError(true);
          handleError(error, "Не удалось загрузить игры");
        }
      })
      .finally(() => {
        if (active) setHomeLoading(false);
      });
    return () => {
      active = false;
    };
  }, [reloadKey, handleError, authorized]);

  // Каталог: фильтры применяются на сервере, ответы устаревших запросов отбрасываются.
  const loadGames = useCallback(
    async (offset: number) => {
      const requestId = ++latestRequest.current;
      setGamesLoading(true);
      setGamesError(false);
      try {
        const page = await api.games(
          { city: debouncedCity, type: kind, clubId: clubFilter },
          offset,
        );
        if (requestId !== latestRequest.current) return;
        setGames((previous) => (offset === 0 ? page : [...previous, ...page]));
        setHasMore(page.length === PAGE_SIZE);
      } catch (error) {
        if (requestId === latestRequest.current) {
          setGamesError(true);
          handleError(error, "Не удалось загрузить игры");
        }
      } finally {
        if (requestId === latestRequest.current) setGamesLoading(false);
      }
    },
    [debouncedCity, kind, clubFilter, handleError],
  );

  useEffect(() => {
    if (authorized) void loadGames(0);
  }, [loadGames, reloadKey, authorized]);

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

  async function openPolicy() {
    setBusy(true);
    try {
      const [documents, requests] = await Promise.all([
        api.policy(),
        api.privacyRequests(),
      ]);
      setPolicy(documents);
      window.requestAnimationFrame(() =>
        document
          .getElementById("policy-title")
          ?.scrollIntoView?.({ block: "start" }),
      );
      setPrivacyRequests(requests);
    } catch (error) {
      handleError(error, "Не удалось открыть правила и запросы");
    } finally {
      setBusy(false);
    }
  }

  async function acceptPolicy(rules: string, consent: string | null) {
    setBusy(true);
    try {
      const accepted = await api.acceptPolicy(rules, consent);
      setProfile((current) => ({
        ...current,
        rules_version: accepted.rules_version,
        consent_version: accepted.consent_version,
      }));
      if (returnGame) {
        setSelected(returnGame);
        setTab("games");
        setReturnGame(null);
      }
    } catch (error) {
      handleError(error, "Не удалось сохранить подтверждение");
    } finally {
      setBusy(false);
    }
  }

  async function createPrivacyRequest(kind: PrivacyRequestKind) {
    setBusy(true);
    try {
      const request = await api.createPrivacyRequest(kind);
      setPrivacyRequests((current) => [
        request,
        ...current.filter(({ id }) => id !== request.id),
      ]);
    } catch (error) {
      handleError(error, "Не удалось отправить запрос");
    } finally {
      setBusy(false);
    }
  }

  async function downloadExport(id: number) {
    setBusy(true);
    try {
      const data = await api.requestExport(id);
      const url = URL.createObjectURL(
        new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }),
      );
      const link = document.createElement("a");
      link.href = url;
      link.download = "tableup-data.json";
      document.body.append(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (error) {
      handleError(error, "Не удалось скачать данные");
    } finally {
      setBusy(false);
    }
  }

  async function refreshGame(id: number) {
    setBusy(true);
    try {
      applyGameUpdate(await api.game(id));
      setRegistrationWarning("");
    } catch (error) {
      handleError(error, "Не удалось обновить встречу");
    } finally {
      setBusy(false);
    }
  }

  async function toggleRegistration(game: Game) {
    if (busy || registrationWarning) return;
    setBusy(true);
    let confirmed = false;
    let uncertain = false;
    try {
      if (game.is_registered) await api.leave(game.id);
      else await api.join(game.id);
      confirmed = true;
    } catch (error) {
      if (error instanceof ApiError && error.status === 403)
        setRulesRequired(true);
      uncertain =
        !(error instanceof ApiError) ||
        error.status === 0 ||
        error.status >= 500;
      if (!uncertain) handleError(error, "Не удалось изменить запись");
      if (error instanceof ApiError && error.status === 401) {
        setBusy(false);
        return;
      }
    }
    try {
      const updated = await api.game(game.id);
      applyGameUpdate(updated);
      if (uncertain) {
        setNotice({
          kind: "success",
          text: updated.is_registered
            ? "Проверили запись. Вы в списке участников."
            : "Проверили запись. Активной записи нет.",
        });
      }
      if (confirmed && updated.is_registered !== game.is_registered) {
        setNotice({
          kind: "success",
          text: game.is_registered ? "Запись отменена" : "Вы записаны на игру",
        });
      }
    } catch (error) {
      if (error instanceof ApiError && error.status === 401)
        setSessionExpired(true);
      setRegistrationWarning(
        confirmed
          ? game.is_registered
            ? "Сервер подтвердил отмену. Обновите карточку."
            : "Сервер подтвердил запись. Обновите карточку."
          : "Статус записи неизвестен. Обновите карточку.",
      );
    } finally {
      setBusy(false);
    }
  }

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    try {
      const saved = await api.saveProfile(profile);
      setProfile(saved);
      setSavedContact(saved.organizer_contact);
      setNotice({ kind: "success", text: "Профиль сохранён" });
    } catch (error) {
      handleError(error, "Не удалось сохранить профиль");
    } finally {
      setBusy(false);
    }
  }

  function openEditor(mode: "new" | "copy" | "edit") {
    if (!savedContact) {
      setReturnGame(selected);
      goTo("profile");
      setNotice({
        kind: "error",
        text: "Сначала сохраните публичный контакт организатора в профиле.",
      });
      return;
    }
    setEditor(mode);
  }
  async function saveGame(payload: NewGame) {
    if (busy) return;
    setBusy(true);
    try {
      let result: Game;
      if (editor === "edit" && selected) {
        const changes = Object.fromEntries(
          Object.entries(payload).filter(
            ([key, value]) => selected[key as keyof NewGame] !== value,
          ),
        );
        if (!Object.keys(changes).length) {
          setEditor(null);
          return;
        }
        result = await api.editGame(selected.id, changes);
      } else {
        result = await api.createGame(payload);
        setTab("mine");
        setScope("organized");
      }
      setReloadKey((key) => key + 1);
      setEditor(null);
      setSelected(result);
      setNotice({
        kind: "success",
        text: editor === "edit" ? "Изменения сохранены" : "Игра опубликована",
      });
    } catch (error) {
      handleError(error, "Не удалось сохранить встречу");
    } finally {
      setBusy(false);
    }
  }

  function changeProfile<K extends keyof Profile>(key: K, value: Profile[K]) {
    setProfile((current) => ({ ...current, [key]: value }));
  }

  function goTo(next: Tab) {
    if (registrationWarning) setReloadKey((k) => k + 1);
    setRegistrationWarning("");
    setRulesRequired(false);
    setLinkError(false);
    if (next !== "profile") setReturnGame(null);
    setTab(next);
    setSelected(null);
  }

  function showClubGames(clubId: number) {
    setClubFilter(clubId);
    setTab("games");
  }

  function back() {
    if (busy) return;
    if (editor) setEditor(null);
    else if (playersOpen) setPlayersOpen(false);
    else if (selected) goTo(tab);
    else goTo("home");
  }

  useTelegramBack(
    !sessionExpired && (editor || playersOpen || selected || tab !== "home")
      ? back
      : null,
  );

  if (missingTelegram)
    return (
      <main className="app-shell">
        <h1>Откройте TableUp в Telegram</h1>
        <p>Запустите мини-приложение из бота, чтобы войти и увидеть встречи.</p>
      </main>
    );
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
        <button
          disabled={busy || profile.blocked}
          className="brand"
          onClick={() => goTo("home")}
        >
          <span className="brand-mark">T</span>
          <span>
            table<span className="brand-accent">up</span>
          </span>
        </button>
        <button
          aria-label="Открыть профиль"
          disabled={busy}
          className="avatar-button"
          onClick={() => goTo("profile")}
        >
          {(profile.display_name || "И").slice(0, 1).toUpperCase()}
        </button>
      </header>
      {notice && (
        <div role="status" className={"toast " + notice.kind}>
          {notice.text}
        </div>
      )}
      <main className="main-content">
        {loading ? (
          <div className="loading-state">
            <div className="spinner" />
            <p>Собираем игровое поле…</p>
          </div>
        ) : loadError ? (
          <div className="panel management">
            <p>Не удалось загрузить приложение.</p>
            <button
              className="outline-button"
              onClick={() => {
                setLoading(true);
                setLoadError(false);
                setAttempt((v) => v + 1);
              }}
            >
              Попробовать снова
            </button>
          </div>
        ) : selected ? (
          <section>
            <button disabled={busy} className="back-button" onClick={back}>
              ← Назад к играм
            </button>
            <GameDetail
              key={"game-" + selected.id}
              owner={owner}
              game={selected}
              busy={busy}
              stale={!!registrationWarning}
              onJoin={() => void toggleRegistration(selected)}
            />
            {registrationWarning && <p role="alert">{registrationWarning}</p>}
            {rulesRequired && (
              <button
                className="outline-button full-button"
                onClick={() => {
                  setReturnGame(selected);
                  goTo("profile");
                  void openPolicy();
                }}
              >
                Правила и данные
              </button>
            )}
            {!registrationWarning &&
              selected.is_registered &&
              selected.status === "published" && <TelegramAccess />}
            {owner && profile.can_publish && (
              <OrganizerPanel
                key={selected.id}
                game={selected}
                onEdit={openEditor}
                onUpdate={(game) => {
                  applyGameUpdate(game);
                  setReloadKey((k) => k + 1);
                }}
                onError={handleError}
                busy={busy}
                setBusy={setBusy}
              />
            )}
            <button
              className="outline-button full-button"
              disabled={busy}
              onClick={() => void refreshGame(selected.id)}
            >
              Обновить карточку
            </button>
            {(selected.status !== "published" ||
              !selected.available_places ||
              Date.parse(selected.starts_at) <= Date.now()) && (
              <button
                className="outline-button full-button"
                disabled={busy}
                onClick={() => {
                  setCity("");
                  setKind("");
                  setClubFilter(null);
                  goTo("games");
                }}
              >
                Другие ближайшие встречи
              </button>
            )}
          </section>
        ) : (
          <>
            {linkError && (
              <p role="alert">
                Ссылка неверна или встреча недоступна. Выберите другую игру.
              </p>
            )}
            {tab === "mine" && authorized && (
              <MyGames
                key={scope}
                canPublish={profile.can_publish}
                scope={scope}
                onScope={setScope}
                onOpen={setSelected}
                onError={handleError}
              />
            )}
            {((tab === "home" && homeError) ||
              (tab === "games" && gamesError)) && (
              <button
                className="outline-button full-button"
                onClick={() => setReloadKey((k) => k + 1)}
              >
                Не удалось загрузить игры. Повторить
              </button>
            )}
            {tab === "home" && !homeError && (
              <HomeTab
                loading={homeLoading}
                upcoming={upcoming}
                onOpenGame={setSelected}
                onGames={() => setTab("games")}
                onPlayers={
                  profile.player_search_enabled
                    ? () => void findPlayers()
                    : undefined
                }
                onClubs={() => setTab("clubs")}
                onCreate={
                  profile.can_publish ? () => openEditor("new") : undefined
                }
              />
            )}
            {tab === "games" && !gamesError && (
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
                onCreate={
                  profile.can_publish ? () => openEditor("new") : undefined
                }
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
                {returnGame && (
                  <button
                    className="outline-button full-button"
                    disabled={busy}
                    onClick={() => {
                      setSelected(returnGame);
                      setReturnGame(null);
                      setTab("games");
                    }}
                  >
                    Вернуться к встрече
                  </button>
                )}
                {profile.blocked ? (
                  <p>Доступ к участию в пилоте ограничен.</p>
                ) : (
                  <ProfileForm
                    profile={profile}
                    busy={busy}
                    onChange={changeProfile}
                    onSubmit={(e) => void saveProfile(e)}
                  />
                )}
                {policy ? (
                  <PolicyPanel
                    key={policy.rules_version + ":" + policy.consent_version}
                    policy={policy}
                    rulesVersion={profile.rules_version}
                    consentVersion={profile.consent_version}
                    requests={privacyRequests}
                    busy={busy}
                    onAccept={(rules, consent) =>
                      void acceptPolicy(rules, consent)
                    }
                    onRequest={(kind) => void createPrivacyRequest(kind)}
                    onDownload={(id) => void downloadExport(id)}
                  />
                ) : (
                  <button
                    type="button"
                    className="outline-button"
                    disabled={busy}
                    onClick={() => void openPolicy()}
                  >
                    Правила и данные
                  </button>
                )}
              </section>
            )}
          </>
        )}
      </main>
      <nav className="bottom-nav">
        {NAV.map((item) => (
          <button
            disabled={busy || (profile.blocked && item.id !== "profile")}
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
      {editor && (
        <CreateGameModal
          editing={editor === "edit"}
          source={editor !== "new" && selected ? selected : undefined}
          clubs={clubs.filter((club) => club.pilot_approved)}
          defaultCity={profile.city}
          busy={busy}
          onSubmit={(payload) => void saveGame(payload)}
          onClose={back}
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
