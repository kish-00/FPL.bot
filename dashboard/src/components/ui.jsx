/**
 * Small presentational primitives shared by every page. All take `className`
 * for layout tweaks and render with the design-system classes in index.css.
 */
import React from 'react';
import { AlertTriangle, Info, CheckCircle2, Inbox, Loader2, Clock } from 'lucide-react';
import { formatCountdown, splitCountdown, useCountdown } from '../lib/fpl';

const TONE_BADGE = {
  neutral: 'badge-neutral',
  success: 'badge-success',
  danger: 'badge-danger',
  warning: 'badge-warning',
  info: 'badge-info',
  accent: 'badge-accent',
};

const TONE_TEXT = {
  neutral: 'text-muted',
  success: 'text-success',
  danger: 'text-danger',
  warning: 'text-warning',
  info: 'text-info',
  accent: 'text-accent',
};

/** Page title block with optional right-aligned actions (stack on mobile). */
export function PageHeader({ eyebrow, title, subtitle, children }) {
  return (
    <header className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div className="min-w-0">
        {eyebrow && <p className="eyebrow mb-1.5">{eyebrow}</p>}
        <h1 className="page-title">{title}</h1>
        {subtitle && <p className="text-muted mt-2 max-w-2xl">{subtitle}</p>}
      </div>
      {children && <div className="flex flex-wrap items-center gap-3 shrink-0">{children}</div>}
    </header>
  );
}

export function Stat({ label, value, hint, tone = 'neutral', className = '' }) {
  return (
    <div className={`card-flat flex flex-col gap-1 ${className}`}>
      <span className="stat-label">{label}</span>
      <span className={`stat-value ${TONE_TEXT[tone] || ''}`}>{value}</span>
      {hint && <span className="text-xs text-muted">{hint}</span>}
    </div>
  );
}

export function Badge({ tone = 'neutral', className = '', children, title }) {
  return (
    <span className={`badge ${TONE_BADGE[tone] || TONE_BADGE.neutral} ${className}`} title={title}>
      {children}
    </span>
  );
}

const ALERT_ICON = { warning: AlertTriangle, danger: AlertTriangle, info: Info, success: CheckCircle2 };

export function Alert({ tone = 'info', title, children, className = '' }) {
  const Icon = ALERT_ICON[tone] || Info;
  return (
    <div className={`alert alert-${tone} ${className}`} role={tone === 'info' || tone === 'success' ? 'status' : 'alert'}>
      <Icon size={18} className="shrink-0 mt-0.5" aria-hidden="true" />
      <div className="min-w-0">
        {title && <p className="font-semibold">{title}</p>}
        {children && <div className={title ? 'mt-1 text-sm/6 [&_a]:underline [&_a]:font-medium' : 'text-sm/6 [&_a]:underline [&_a]:font-medium'}>{children}</div>}
      </div>
    </div>
  );
}

export function EmptyState({ icon: Icon = Inbox, title, children }) {
  return (
    <div className="flex flex-col items-center justify-center text-center py-10 px-4">
      <Icon size={28} className="text-muted mb-3" aria-hidden="true" />
      <p className="font-semibold text-ink">{title}</p>
      {children && <div className="text-sm text-muted mt-1 max-w-md">{children}</div>}
    </div>
  );
}

export function Spinner({ label = 'Loading…', className = '' }) {
  return (
    <div className={`flex items-center justify-center gap-3 py-16 text-muted ${className}`} role="status" aria-live="polite">
      <Loader2 size={22} className="animate-spin" aria-hidden="true" />
      <span className="text-sm font-medium">{label}</span>
    </div>
  );
}

/** Loading placeholder block. */
export function Skeleton({ className = '' }) {
  return <div className={`skeleton ${className}`} aria-hidden="true" />;
}

/** Card with a title row; `flush` drops inner padding for tables. */
export function Section({ title, subtitle, action, children, flush = false, className = '' }) {
  return (
    <section className={`card ${flush ? 'p-0 sm:p-0' : ''} ${className}`} aria-label={typeof title === 'string' ? title : undefined}>
      {(title || action) && (
        <header className={`flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between ${flush ? 'px-5 pt-5' : ''}`}>
          <div>
            {title && <h2 className="section-title">{title}</h2>}
            {subtitle && <p className="text-sm text-muted mt-0.5">{subtitle}</p>}
          </div>
          {action && <div className="shrink-0">{action}</div>}
        </header>
      )}
        <div className={flush ? 'pt-4' : ''}>{children}</div>
    </section>
  );
}

export function FdrBadge({ n, showLabel = false }) {
  if (n == null) return <span className="text-muted">—</span>;
  const tone = n <= 2 ? 'easy' : n === 3 ? 'neutral' : 'hard';
  return (
    <span className="inline-flex items-center gap-1" title={`Fixture difficulty ${n}/5 (${tone})`} aria-label={`Fixture difficulty ${n} of 5`}>
      <span className={`fdr fdr-${n}`}>{n}</span>
      {showLabel && <span className="text-xs text-muted capitalize">{tone}</span>}
    </span>
  );
}

/** Days / hours / minutes / seconds blocks with a label. */
export function Countdown({ to, label = 'to the deadline', passed = 'Deadline passed' }) {
  const ms = useCountdown(to);
  if (ms == null) {
    return (
      <span className="inline-flex items-center gap-2 text-muted text-sm">
        <Clock size={16} aria-hidden="true" /> Deadline loading…
      </span>
    );
  }
  const p = splitCountdown(ms);
  const blocks = [
    ['d', p.days],
    ['h', p.hours],
    ['m', p.minutes],
    ['s', p.seconds],
  ].filter(([unit]) => unit !== 'd' || p.days > 0);
  return (
    <span className="inline-flex flex-col gap-1.5" role="timer" aria-label={ms > 0 ? `${formatCountdown(ms)} ${label}` : passed}>
      <span className="inline-flex items-center gap-1.5">
        {ms > 0 ? (
          blocks.map(([unit, value], i) => (
            <React.Fragment key={unit}>
              {i > 0 && <span className="text-muted/70 font-semibold" aria-hidden="true">:</span>}
              <span className="countdown text-2xl sm:text-3xl text-ink">{String(value).padStart(2, '0')}</span>
              <span className="text-2xs text-muted font-semibold uppercase mr-1" aria-hidden="true">{unit}</span>
            </React.Fragment>
          ))
        ) : (
          <span className="text-xl font-bold text-muted">{passed}</span>
        )}
      </span>
      <span className="text-xs text-muted">{ms > 0 ? label : 'Plans roll forward to the next gameweek automatically'}</span>
    </span>
  );
}
