import React from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate, Link } from 'react-router-dom';
import { Layout } from './components/Layout';
import { EmptyState } from './components/ui';
import { getSavedEntryId } from './lib/fpl';
import { HomePage } from './pages/Home';
import { SquadPage } from './pages/Squad';
import { PlayersPage } from './pages/Players';
import { GameweeksPage } from './pages/Gameweeks';
import { TransfersPage } from './pages/Transfers';
import { AgentPage } from './pages/Agent';
import { EntryPage } from './pages/Entry';

/** /my-team → the remembered entry, or the lookup prompt when there is none. */
function MyTeamRedirect() {
  const id = getSavedEntryId();
  return id ? <Navigate to={`/entry/${id}`} replace /> : <Navigate to="/#lookup" replace />;
}

function NotFound() {
  return (
    <EmptyState title="That page doesn’t exist">
      <p className="mt-2">
        <Link to="/" className="underline font-semibold text-accent">Back to the homepage</Link> ·{' '}
        <Link to="/players" className="underline font-semibold text-accent">browse players</Link>
      </p>
    </EmptyState>
  );
}

export default function App() {
  return (
    <Router>
      <Layout>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/my-team" element={<MyTeamRedirect />} />
          <Route path="/squad" element={<SquadPage />} />
          <Route path="/players" element={<PlayersPage />} />
          <Route path="/gameweeks" element={<GameweeksPage />} />
          <Route path="/transfers" element={<TransfersPage />} />
          <Route path="/agent" element={<AgentPage />} />
          <Route path="/entry/:entryId" element={<EntryPage />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </Layout>
    </Router>
  );
}
