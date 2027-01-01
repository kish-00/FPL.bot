import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  useBootstrap,
  useEntry,
  useFixtures,
  setSavedEntryId,
  indexPlayers,
  teamMap,
  fixturesForEvent,
  nextEvent,
  squadValue,
  availability,
  fixtureForTeam,
  formatDeadline,
  formatPoints,
  formatPrice,
} from '../lib/fpl';
import { Alert, Badge, EmptyState, FdrBadge, PageHeader, Section, Spinner, Stat } from '../components/ui';
import { SquadTable } from '../components/SquadTable';
import { ArrowRight, CalendarClock, Search, UserRound } from 'lucide-react';

const unavailablePlayers = (squad) =>
  squad.filter((p) => {
    const a = availability(p);
    return !a.ok;
  });

export function EntryPage() {
  const { entryId: paramId } = useParams();
  const entryId = parseInt(paramId, 10);
  const navigate = useNavigate();
  const { data: bootstrap, error: bootstrapError } = useBootstrap();
  const { data: fixtures } = useFixtures();
  const { entry, loading: entryLoading, error: entryError } = useEntry(Number.isFinite(entryId) ? entryId : null);
  const [changing, setChanging] = useState(false);
  const [next, setNext] = useState('');

  // Remember the last viewed team so Transfers and the nav can use it.
  useEffect(() => {
    if (Number.isFinite(entryId) && entryId > 0) setSavedEntryId(entryId);
  }, [entryId]);

  const playersById = useMemo(() => indexPlayers(bootstrap?.elements), [bootstrap]);
  const teams = useMemo(() => teamMap(bootstrap?.teams), [bootstrap]);
  const plannedEvent = useMemo(() => nextEvent(bootstrap?.events || []), [bootstrap]);
  const fixturesMap = useMemo(
    () => fixturesForEvent(fixtures || [], plannedEvent?.id),
    [fixtures, plannedEvent],
  );

  const squad = useMemo(
    () => (entry?.picks || []).map((pk) => playersById.get(Number(pk.element))).filter(Boolean),
    [entry, playersById],
  );

  if (!Number.isFinite(entryId) || entryId <= 0) {
    return (
      <Alert tone="warning" title="That entry ID doesn’t look right">
        Entry IDs are numbers — check the URL on your FPL “Points” page and{' '}
        <Link to="/#lookup" className="underline font-semibold">try again</Link>.
      </Alert>
    );
  }

  if (entryLoading || (!entry && !entryError)) {
    return <Spinner label={`Loading entry #${entryId}…`} />;
  }

  if (entryError || !entry) {
    return (
      <div className="space-y-4">
        <Alert tone="warning" title={`Couldn’t load entry #${entryId}`}>
          {entryError?.message || 'The entry could not be resolved from the public FPL API.'}
          <div className="mt-1 text-sm">
            Check the ID, or that the team has picked a squad this season. Nothing is wrong on your side.
          </div>
        </Alert>
        <ChangeTeamForm initial={String(entryId)} onSubmit={(id) => navigate(`/entry/${id}`)} />
      </div>
    );
  }

  const unavailable = unavailablePlayers(squad);
  const totalXp = squad.reduce((sum, p) => sum + (Number(p.ep_next) || 0), 0);

  // Captain quick pick: expected points first, easier fixture as tie-break.
  const captainPicks = [...squad]
    .map((p) => ({ player: p, fx: fixtureForTeam(p.team, fixturesMap.get(Number(p.team)), teams) }))
    .filter((c) => availability(c.player).ok)
    .sort(
      (a, b) =>
        (Number(b.player.ep_next) || 0) - (Number(a.player.ep_next) || 0) ||
        (a.fx?.difficulty ?? 3) - (b.fx?.difficulty ?? 3),
    )
    .slice(0, 3);

  const changeTeam = (id) => navigate(`/entry/${id}`);

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="My Team"
        title={entry.player_name && entry.player_name !== 'Unknown' ? entry.player_name : `Entry #${entry.entry_id ?? entryId}`}
        subtitle={
          <>
            {entry.name && entry.name !== 'Unknown' ? (<><span className="font-medium text-ink">{entry.name}</span> · </>) : null}
            Entry #{entry.entry_id ?? entryId} · squad as of the latest picks
          </>
        }
      >
        <Link to="/transfers" className="btn btn-primary btn-sm">
          Get transfer suggestions <ArrowRight size={14} aria-hidden="true" />
        </Link>
        <Link to="/agent" className="btn btn-secondary btn-sm">
          Weekly plan
        </Link>
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          onClick={() => {
            setNext('');
            setChanging((c) => !c);
          }}
          aria-expanded={changing}
        >
          <Search size={14} aria-hidden="true" /> {changing ? 'Cancel' : 'Change team'}
        </button>
      </PageHeader>

      {changing && (
        <ChangeTeamForm
          initial={next}
          autoFocus
          onSubmit={(id) => changeTeam(id)}
          onCancel={() => setChanging(false)}
        />
      )}

      {bootstrapError && (
        <Alert tone="danger" title="Live FPL data is unavailable">
          Squad details and fixtures can’t be shown right now.{' '}
          <button type="button" className="underline font-semibold" onClick={() => window.location.reload()}>
            Retry
          </button>
        </Alert>
      )}

      {/* ── Key numbers ──────────────────────────────────────────── */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        <Stat label="In the bank" value={entry.bank != null ? formatPrice(entry.bank * 10) : '—'} hint="Spendable this gameweek" />
        <Stat
          label="Free transfers"
          value={entry.free_transfers != null ? entry.free_transfers : '—'}
          hint={entry.free_transfers === 1 ? 'Extra moves cost −4 pts each' : entry.free_transfers > 1 ? 'Spend before the deadline' : 'Every move costs −4 pts'}
        />
        <Stat label="Squad value" value={formatPrice(squadValue(squad) * 10)} hint={`${squad.length} players · selling price may differ`} />
        <Stat label="Expected points" value={formatPoints(totalXp)} hint={`Next fixture, FPL xP`} tone="accent" />
      </div>

      {plannedEvent && (
        <p className="flex items-start gap-2 text-sm text-muted">
          <CalendarClock size={16} className="shrink-0 mt-0.5" aria-hidden="true" />
          <span>
            Planning for <strong className="text-ink">Gameweek {plannedEvent.id}</strong> · deadline {formatDeadline(plannedEvent.deadline_time)}
          </span>
        </p>
      )}

      {unavailable.length > 0 && (
        <Alert tone="warning" title={`${unavailable.length} squad player${unavailable.length > 1 ? 's' : ''} may not play`}>
          <ul className="mt-1 space-y-1 list-disc pl-4">
            {unavailable.map((p) => (
              <li key={p.id}>
                <span className="font-semibold">{p.web_name}</span>
                <span className="ml-1 text-amber-800">— {availability(p).label}</span>
                {p.news && <span className="ml-1 opacity-80">{p.news}</span>}
              </li>
            ))}
          </ul>
        </Alert>
      )}

      {/* ── Squad ─────────────────────────────────────────────────── */}
      <Section
        title="Squad"
        subtitle={`Grouped by position · price, form and FPL expected points · fixture difficulty (1 easy – 5 hard) for GW${plannedEvent?.id ?? ''}`}
        flush
      >
        <SquadTable players={squad} teams={teams} fixturesMap={fixturesMap} caption={`Squad for entry ${entryId}`} />
      </Section>

      {/* ── Captain quick pick ───────────────────────────────────── */}
      <Section
        title="Quick captain pick"
        subtitle="Ranked by FPL expected points for the next fixture, easier fixture as tie-break. The weekly plan refines this for form and opposition."
      >
        {captainPicks.length === 0 ? (
          <EmptyState title="No fit players to rank" />
        ) : (
          <ol className="grid sm:grid-cols-3 gap-3">
            {captainPicks.map(({ player, fx }, i) => (
              <li key={player.id} className={`card-flat flex items-center gap-3 ${i === 0 ? 'border-accent ring-1 ring-accent' : ''}`}>
                <span className="w-8 h-8 rounded-full bg-accent text-white font-bold text-sm flex items-center justify-center shrink-0">{i + 1}</span>
                <div className="min-w-0 flex-1">
                  <p className="font-semibold text-ink truncate">
                    {player.web_name}
                    {i === 0 && <Badge tone="accent" className="ml-1.5">Captain</Badge>}
                  </p>
                  <p className="text-xs text-muted flex items-center gap-1.5">
                    {fx ? (
                      <>
                        {fx.opponent} <span>({fx.venue})</span> <FdrBadge n={fx.difficulty} />
                      </>
                    ) : (
                      'No fixture'
                    )}
                  </p>
                </div>
                <div className="text-right">
                  <p className="text-lg font-bold text-ink">{formatPoints(player.ep_next)}</p>
                  <p className="text-2xs text-muted uppercase tracking-wider">xP</p>
                </div>
              </li>
            ))}
          </ol>
        )}
        <p className="mt-4 text-xs text-muted flex items-start gap-2">
          <UserRound size={14} className="shrink-0 mt-0.5" aria-hidden="true" />
          Vice-captain: pick the second player here from a different club so a late withdrawal doesn’t void your armband.
        </p>
      </Section>

      <p className="text-xs text-muted text-center">
        Squad read from the public FPL API — no login required. Last viewed entry is remembered in this browser only.
      </p>
    </div>
  );
}

function ChangeTeamForm({ initial = '', onSubmit, onCancel, autoFocus = false }) {
  const [value, setValue] = useState(initial);
  const [invalid, setInvalid] = useState(false);
  const id = React.useId();
  return (
    <form
      className="card flex flex-col sm:flex-row sm:items-end gap-3"
      onSubmit={(e) => {
        e.preventDefault();
        const n = parseInt(value, 10);
        if (!Number.isFinite(n) || n <= 0) {
          setInvalid(true);
          return;
        }
        onSubmit(n);
      }}
    >
      <div className="flex-1">
        <label htmlFor={id} className="field-label">
          FPL entry ID
        </label>
        <input
          id={id}
          type="text"
          inputMode="numeric"
          autoFocus={autoFocus}
          value={value}
          onChange={(e) => {
            setValue(e.target.value);
            setInvalid(false);
          }}
          placeholder="e.g. 123456"
          aria-invalid={invalid}
          className="input-field max-w-xs"
        />
      </div>
      <div className="flex gap-2">
        <button type="submit" className="btn btn-primary btn-sm">
          Load team
        </button>
        {onCancel && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={onCancel}>
            Cancel
          </button>
        )}
      </div>
    </form>
  );
}
