import React, { useState, useEffect } from 'react';
import { Card } from '../components/Card';
import { api } from '../lib/api';
import { Calendar, Loader } from 'lucide-react';

export function GameweeksPage() {
  const [gameweeks, setGameweeks] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    api.gameweeks()
      .then((data) => {
        setGameweeks(Array.isArray(data) ? data : data.events || []);
        setLoading(false);
      })
      .catch((err) => {
        setError('Failed to load gameweeks. Is the Worker API running?');
        setLoading(false);
      });
  }, []);

  const upcoming = gameweeks
    .filter((gw) => !gw.finished).slice(0, 8);

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-3xl font-bold text-slate-900">Gameweeks</h1>
          <p className="text-slate-600 mt-1">
            View upcoming Premier League gameweeks and deadlines
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Calendar size={20} className="text-blue-600" />
          <span className="text-sm font-medium text-slate-700">{upcoming.length} upcoming</span>
        </div>
      </div>

      {error && (
        <div className="bg-amber-50 border border-amber-200 rounded-lg p-4">
          {error}
        </div>
      )}

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        {loading ? (
          <div className="col-span-4 flex justify-center py-20">
            <Loader className="w-8 h-8 animate-spin text-blue-600" />
          </div>
        ) : (
          upcoming.map((gw) => (
            <Card
              key={gw.id}
              className="p-4 flex flex-col justify-between cursor-pointer hover:shadow-md transition-shadow"
              onClick={() => {}}
            >
              <div>
                <div className="flex items-center justify-between mb-2">
                  <span className="text-xs font-bold text-blue-600">GW {gw.id}</span>
                  {gw.is_next && (
                    <span className="text-xs bg-green-100 text-green-700 px-2 py-0.5 rounded">
                      Next
                    </span>
                  )}
                  {gw.is_current && (
                    <span className="text-xs bg-blue-100 text-blue-700 px-2 py-0.5 rounded">
                      Current
                    </span>
                  )}
                </div>
                <h3 className="text-sm font-medium text-slate-900">{gw.name}</h3>
              </div>
              <div className="mt-4">
                <p className="text-xs text-slate-500">Deadline</p>
                <p className="text-sm font-mono text-slate-900">
                  {new Date(gw.deadline_time).toLocaleString('en-GB', {
                    weekday: 'short',
                    day: 'numeric',
                    month: 'short',
                    hour: '2-digit',
                    minute: '2-digit',
                  })}
                </p>
              </div>
            </Card>
          ))
        )}
      </div>

      {!loading && upcoming.length === 0 && (
        <div className="bg-slate-50 border border-slate-200 rounded-lg p-8 text-center">
          <p className="text-slate-500">No upcoming gameweeks found</p>
        </div>
      )}
    </div>
  );
}
