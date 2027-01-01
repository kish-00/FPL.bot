import React, { useEffect, useMemo, useState } from 'react';
import { useBootstrap, formatPoints, formatPrice, fmtPct, availability, elementTypeOf, POS, POS_TONE } from '../lib/fpl';
import { Alert, EmptyState, PageHeader, Section, Spinner } from '../components/ui';
import { Search } from 'lucide-react';

const POSITIONS = [
  ['ALL', 'All'],
  ['GK', 'Goalkeepers'],
  ['DEF', 'Defenders'],
  ['MID', 'Midfielders'],
  ['FWD', 'Forwards'],
];
const SORTS = [
  ['ep_next', 'Expected points'],
  ['form', 'Form'],
  ['now_cost', 'Price'],
  ['total_points', 'Total points'],
  ['selected_by_percent', 'Ownership'],
];
const PAGE_SIZE = 25;

export function PlayersPage() {
  const { data: bootstrap, error } = useBootstrap();
  const [filter, setFilter] = useState('ALL');
  const [search, setSearch] = useState('');
  const [sortBy, setSortBy] = useState('ep_next');
  const [availableOnly, setAvailableOnly] = useState(false);
  const [page, setPage] = useState(1);

  const players = useMemo(() => (bootstrap?.elements || []).filter((p) => elementTypeOf(p) && !p.removed), [bootstrap]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return players
      .filter((p) => filter === 'ALL' || POS[elementTypeOf(p)]?.code === filter)
      .filter((p) => !q || p.web_name?.toLowerCase().includes(q) || p.team_name?.toLowerCase().includes(q))
      .filter((p) => !availableOnly || availability(p).ok)
      .sort((a, b) => {
        const aVal = a[sortBy];
        const bVal = b[sortBy];
        return (Number(bVal) || 0) - (Number(aVal) || 0);
      });
  }, [players, filter, search, availableOnly, sortBy]);

  useEffect(() => {
    setPage(1);
  }, [filter, search, availableOnly, sortBy]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginated = filtered.slice((safePage - 1) * PAGE_SIZE, safePage * PAGE_SIZE);

  if (error) {
    return (
      <Alert tone="danger" title="Couldn’t load player data">
        The data service didn’t respond.{' '}
        <button type="button" className="underline font-semibold" onClick={() => window.location.reload()}>Retry</button>
      </Alert>
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        eyebrow="Players"
        title="Browse the market"
        subtitle="Every player with FPL’s expected points, form, price and ownership. Use the search to find a transfer target."
      />

      {!bootstrap ? (
        <Spinner label="Loading players…" />
      ) : (
        <Section flush>
          {/* ── Controls ───────────────────────────────────────────── */}
          <div className="px-5 pt-5 pb-4 flex flex-col gap-3">
            <div className="flex flex-col lg:flex-row lg:items-center gap-3">
              <div className="segmented" role="group" aria-label="Filter by position">
                {POSITIONS.map(([value, label]) => (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={filter === value}
                    onClick={() => setFilter(value)}
                    title={label}
                  >
                    {value === 'ALL' ? 'All' : value}
                  </button>
                ))}
              </div>
              <div className="flex items-center gap-3 lg:ml-auto">
                <label htmlFor="sort" className="text-xs font-semibold text-muted">
                  Sort by
                </label>
                <select
                  id="sort"
                  value={sortBy}
                  onChange={(e) => setSortBy(e.target.value)}
                  className="input-field py-1.5 pr-8 text-sm max-w-[11rem]"
                >
                  {SORTS.map(([value, label]) => (
                    <option key={value} value={value}>
                      {label}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div className="flex flex-col sm:flex-row sm:items-center gap-3">
              <div className="relative flex-1 max-w-md">
                <Search className="w-4 h-4 text-muted absolute left-3 top-1/2 -translate-y-1/2" aria-hidden="true" />
                <input
                  id="player-search"
                  type="search"
                  placeholder="Search player or club…"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                  className="input-field pl-9"
                  aria-label="Search players or clubs"
                />
              </div>
              <label className="inline-flex items-center gap-2 text-sm text-ink cursor-pointer">
                <input
                  type="checkbox"
                  className="w-4 h-4 accent-[#37003c] cursor-pointer"
                  checked={availableOnly}
                  onChange={(e) => setAvailableOnly(e.target.checked)}
                />
                Available only
              </label>
              <span className="text-xs text-muted sm:ml-auto">
                {filtered.length.toLocaleString()} of {players.length.toLocaleString()} players
              </span>
            </div>
          </div>

          {/* ── Table ─────────────────────────────────────────────── */}
          {paginated.length === 0 ? (
            <EmptyState title="No players match" />
          ) : (
            <div className="overflow-x-auto">
              <table className="tbl">
                <caption className="sr-only">Players with expected points, form, price, points and ownership</caption>
                <thead>
                  <tr>
                    <th scope="col">Player</th>
                    <th scope="col">Pos</th>
                    <th scope="col" className="hidden sm:table-cell">Club</th>
                    <th scope="col" className="num">Price</th>
                    <th scope="col" className="num">xP</th>
                    <th scope="col" className="hidden md:table-cell num">Form</th>
                    <th scope="col" className="num">Pts</th>
                    <th scope="col" className="hidden sm:table-cell num">Own %</th>
                  </tr>
                </thead>
                <tbody>
                  {paginated.map((p) => {
                    const type = elementTypeOf(p);
                    const avail = availability(p);
                    return (
                      <tr key={p.id}>
                        <td>
                          <div className="flex items-center gap-2 min-w-[8rem]">
                            <span
                              className={`w-2 h-2 rounded-full shrink-0 ${avail.tone === 'success' ? 'bg-success' : avail.tone === 'warning' ? 'bg-amber-500' : avail.tone === 'danger' ? 'bg-danger' : 'bg-muted'}`}
                              aria-hidden="true"
                            />
                            <span className="font-semibold text-ink">{p.web_name}</span>
                            {p.news && (
                              <span className="text-xs text-muted truncate max-w-[10rem]" title={p.news}>
                                {p.news}
                              </span>
                            )}
                          </div>
                        </td>
                        <td>
                          <span className={`badge ${POS_TONE[type] || 'badge-neutral'}`}>{POS[type]?.code}</span>
                        </td>
                        <td className="hidden sm:table-cell text-muted whitespace-nowrap">{p.team_name}</td>
                        <td className="num">{formatPrice(p.now_cost)}</td>
                        <td className="num text-accent">{formatPoints(p.ep_next)}</td>
                        <td className="hidden md:table-cell num text-muted">{formatPoints(p.form)}</td>
                        <td className="num">{p.total_points ?? '—'}</td>
                        <td className="hidden sm:table-cell num text-muted">{fmtPct(p.selected_by_percent)}</td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}

          {/* ── Pagination ────────────────────────────────────────── */}
          {filtered.length > PAGE_SIZE && (
            <nav className="flex items-center justify-between px-5 py-4 border-t border-border" aria-label="Pagination">
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setPage((p) => Math.max(p - 1, 1))}
                disabled={safePage === 1}
              >
                Previous
              </button>
              <span className="text-sm text-muted">
                Page {safePage} of {totalPages} · showing {(safePage - 1) * PAGE_SIZE + 1}–{Math.min(safePage * PAGE_SIZE, filtered.length)}
              </span>
              <button
                type="button"
                className="btn btn-secondary btn-sm"
                onClick={() => setPage((p) => Math.min(p + 1, totalPages))}
                disabled={safePage >= totalPages}
              >
                Next
              </button>
            </nav>
          )}
        </Section>
      )}
    </div>
  );
}
