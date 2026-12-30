import React from 'react';
import { BrowserRouter as Router, Routes, Route } from 'react-router-dom';
import { Layout } from './components/Layout';
import { HomePage } from './pages/Home';
import { SquadPage } from './pages/Squad';
import { PlayersPage } from './pages/Players';
import { GameweeksPage } from './pages/Gameweeks';
import { MlPage } from './pages/Ml';
import { TransfersPage } from './pages/Transfers';
import { DraftPage } from './pages/Draft';
import { AgentPage } from './pages/Agent';
import { EntryPage } from './pages/Entry';

function App() {
  return (
    <Router>
      <Layout>
        <Routes>
          <Route path="/" element={<HomePage />} />
          <Route path="/squad" element={<SquadPage />} />
          <Route path="/players" element={<PlayersPage />} />
          <Route path="/gameweeks" element={<GameweeksPage />} />
          <Route path="/ml" element={<MlPage />} />
          <Route path="/transfers" element={<TransfersPage />} />
          <Route path="/draft" element={<DraftPage />} />
          <Route path="/agent" element={<AgentPage />} />
          <Route path="/entry/:entryId" element={<EntryPage />} />
        </Routes>
      </Layout>
    </Router>
  );
}

export default App;
