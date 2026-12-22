import React from 'react';
import { Card } from '../components/Card';
import { api } from '../lib/api';
import { Activity, Users, Calendar, TrendingUp } from 'lucide-react';

const statCards = [
  {
    title: 'Total Players',
    value: '—',
    icon: Users,
    color: 'text-blue-600',
  },
  {
    title: 'Upcoming GWs',
    value: '—',
    icon: Calendar,
    color: 'text-green-600',
  },
  {
    title: 'Price Changes',
    value: '—',
    icon: TrendingUp,
    color: 'text-purple-600',
  },
  {
    title: 'System Health',
    value: 'Checking…',
    icon: Activity,
    color: 'text-orange-600',
  },
];

export function HomePage() {
  return (
    <div>
      <div className="mb-8">
        <h1 className="text-3xl font-bold text-slate-900">FPL.bot Dashboard</h1>
        <p className="text-slate-600 mt-2">
          Fantasy Premier League squad optimization, powered by CBC solver and ML predictions.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
        {statCards.map((card) => (
          <Card key={card.title} className="bg-white border border-slate-200 rounded-xl p-6">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-sm font-medium text-slate-500">{card.title}</p>
                <p className="text-2xl font-bold text-slate-900">{card.value}</p>
              </div>
              <div className="w-10 h-10 rounded-lg bg-{card.color.split('-')[1]}-100 flex items-center justify-center text-{card.color}">
                <card.icon size={20} />
              </div>
            </div>
          </Card>
        ))}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        <Card className="p-6">
          <h3 className="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
            <Users size={20} className="text-blue-600" />
            Quick Actions
          </h3>
          <div className="space-y-3">
            <button className="btn-primary w-full">
              Optimize My Squad
            </button>
            <button className="btn-secondary w-full">
              Browse Players
            </button>
            <button className="btn-secondary w-full">
              View Gameweeks
            </button>
            <button className="btn-secondary w-full">
              ML Predictions
            </button>
          </div>
        </Card>

        <Card className="p-6">
          <h3 className="text-lg font-bold text-slate-900 mb-4 flex items-center gap-2">
            <Activity size={20} className="text-blue-600" />
            System Status
          </h3>
          <div className="space-y-4">
            <div className="flex items-center justify-between py-2 border-b border-slate-100">
              <span className="text-sm text-slate-600">Worker API</span>
              <span className="text-xs font-medium bg-green-100 text-green-800 px-2 py-0.5 rounded">
                Online
              </span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-slate-100">
              <span className="text-sm text-slate-600">CBC Solver</span>
              <span className="text-xs font-medium bg-green-100 text-green-800 px-2 py-0.5 rounded">
                Available
              </span>
            </div>
            <div className="flex items-center justify-between py-2 border-b border-slate-100">
              <span className="text-sm text-slate-600">ML Models</span>
              <span className="text-xs font-medium bg-yellow-100 text-yellow-800 px-2 py-0.5 rounded">
                Trained
              </span>
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
