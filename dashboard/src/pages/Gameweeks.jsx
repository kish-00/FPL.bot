import React, { useEffect, useMemo, useState } from 'react';
import { useBootstrap, useFixtures, nextEvent, teamMap } from '../lib/fpl';
import { Alert, Badge, EmptyState, PageHeader, Section, Spinner } from '../components/ui';
import { CalendarClock, Clock } from 'lucide-react';

const shortTime = (iso) =>
  iso
    ? new Date(iso).toLocaleString('en-GB', { weekday: 'short', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' })
    : '—';

export function GameweeksPage() {
  const { data: bootstrap, error: bootstrapError } = useBootstrap();
  const { data: fixtures, error: fixturesError } = useFixtures();
  const planned = useMemo(() => nextEvent(bootstrap?.events || []), [bootstrap]);
  const teams = useMemo(() => teamMap(bootstrap?.teams), [bootstrap]);
  const [selected, setSelected] = useState(null);

  useEffect(() => {
    if (planned && selected == null) setSelected(planned.id);
  }, [planned, selected]);

  const events = bootstrap?.events || [];
  const upcoming = events.filter((e) => !e.finished).slice(0, 8);
  const selectable = events.filter((e) => !e.finished && e.id >= (planned?.id || 0)).slice(0, 5);
  const shown = selected ?? planned?.id ?? null;

  const fixtureRows = useMemo(
    () =>
      (fixtures || [])
        .filter((f) => shown != null && Number(f.event) === Number(shown))
        .sort((a, b) => new Date(a.kickoff_time) - new Date(b.kickoff_time)),
    [fixtures, shown],
  );

  if (bootstrapError) {
    return (
      <Alert tone="danger" title="Couldn’t load the fixture list">
        The data service didn’t respond.{' '}
        <button type="button" className="underline font-semibold" onClick={() => window.location.reload()}>Retry</button>
      </Alert>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Fixtures"
        title="Fixtures & deadlines"
        subtitle="Who plays whom, with FPL’s fixture difficulty rating (1 easy – 5 hard) — for planning transfers, captaincy and chips."
      />

      {!bootstrap ? (
        <Spinner label="Loading fixtures…" />
      ) : (
        <>
          <Section title="Upcoming deadlines" subtitle="Times shown in your local timezone" flush={false}>
            <ol className="grid grid-cols-2 md:grid-cols-4 gap-3">
              {upcoming.map((gw) => {
                const isNext = planned && gw.id === planned.id;
                return (
                  <li
                    key={gw.id}
                    className={`card-flat flex flex-col gap-1 ${isNext ? 'border-accent ring-1 ring-accent' : ''}`}
                  >
                    <div className="flex items-center justify-between">
                      <span className="font-bold text-ink font-display">Gameweek {gw.id}</span>
                      {isNext && <Badge tone="accent">Next</Badge>}
                      {gw.is_current && !isNext && <Badge tone="info">In progress</Badge>}
                    </div>
                    <span className="text-sm text-muted">{shortTime(gw.deadline_time)}</span>
                  </li>
                );
              })}
            </ol>
          </Section>

          {selectable.length > 0 && (
            <Section
              title={shown != null ? `Fixtures for Gameweek ${shown}` : 'Fixtures'}
              subtitle={`${fixtureRows.length} fixtures · difficulty rating shown for each club`}
              action={
                <div className="segmented" role="group" aria-label="Choose a gameweek">
                  {selectable.map((gw) => (
                    <button
                      key={gw.id}
                      type="button"
                      aria-pressed={Number(gw.id) === Number(shown)}
                      onClick={() => setSelected(gw.id)}
                    >
                      GW {gw.id}
                    </button>
                  ))}
                </div>
              }
              flush
            >
              {fixturesError ? (
                <Alert tone="warning" title="Fixture details are unavailable right now">
                  Deadlines above are still accurate.
                </Alert>
              ) : !fixtures ? (
                <Spinner label="Loading fixtures…" />
              ) : fixtureRows.length === 0 ? (
                <EmptyState title="No fixtures announced for this gameweek yet" />
              ) : (
                <div className="overflow-x-auto">
                  <table className="tbl">
                    <caption className="sr-only">Fixtures for the selected gameweek with difficulty ratings</caption>
                    <thead>
                      <tr>
                        <th scope="col">Home</th>
                        <th scope="col" className="num" colSpan={2}>Difficulty (home / away)</th>
                        <th scope="col">Away</th>
                        <th scope="col" className="hidden md:table-cell"><span className="inline-flex items-center gap-1"><Clock size={12} aria-hidden="true" /> Kickoff</span></th>
                      </tr>
                    </thead>
                    <tbody>
                      {fixtureRows.map((f) => {
                        const home = teams.get(Number(f.team_h));
                        const away = teams.get(Number(f.team_a));
                        return (
                          <tr key={f.id}>
                            <td className="whitespace-nowrap">
                              <span className="font-semibold text-ink">{home?.name || `#${f.team_h}`}</span>{' '}
                              <span className="text-xs text-muted">{home?.short_name}</span>
                            </td>
                            <td className="num"><span className={`fdr fdr-${f.team_h_difficulty}`}>{f.team_h_difficulty}</span></td>
                            <td className="num"><span className={`fdr fdr-${f.team_a_difficulty}`}>{f.team_a_difficulty}</span></td>
                            <td className="whitespace-nowrap">
                              <span className="font-semibold text-ink">{away?.name || `#${f.team_a}`}</span>{' '}
                              <span className="text-xs text-muted">{away?.short_name}</span>
                            </td>
                            <td className="hidden md:table-cell text-muted whitespace-nowrap">{shortTime(f.kickoff_time)}</td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              )}
            </Section>
          )}

          <p className="text-xs text-muted flex items-center gap-2">
            <CalendarClock size={14} aria-hidden="true" />
            Difficulty ratings come straight from the FPL API. Double and blank gameweeks appear here as soon as the league announces them.
          </p>
        </>
      )}
    </div>
  );
}
