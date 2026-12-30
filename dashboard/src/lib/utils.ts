/**
 * Utility functions for the FPL.bot dashboard.
 */

export const formatPrice = (tenths: number): string => {
  const n = Number(tenths) / 10;
  return n === n ? `£${n.toFixed(1)}m` : `£0.0m`;
};

export const formatPoints = (val: number): string => {
  const n = Number(val);
  return n === n ? n.toFixed(1) : "0.0";
};

export const positionColor = (position: string): string => {
  const colors: Record<string, string> = {
    GK: 'text-blue-600 bg-blue-100',
    DEF: 'text-green-600 bg-green-100',
    MID: 'text-purple-600 bg-purple-100',
    FWD: 'text-red-600 bg-red-100',
  };
  return colors[position] || 'text-slate-600 bg-slate-100';
};

export const positionShort = (position: string): string => {
  const map: Record<string, string> = {
    GK: 'GK',
    DEF: 'DEF',
    MID: 'MID',
    FWD: 'FWD',
  };
  return map[position] || position;
};

export const sortByXP = (players: any[]): any[] => {
  return [...players].sort((a, b) => (b.ep_next || 0) - (a.ep_next || 0));
};

export const filterByPosition = (players: any[], position: string): any[] => {
  if (!position || position === 'ALL') return players;
  return players.filter(p => p.element_type === positionMap[position]);
};

const positionMap: Record<string, number> = {
  GK: 1,
  DEF: 2,
  MID: 3,
  FWD: 4,
};

export const getTeamColor = (teamName: string): string => {
  // Deterministic color based on team name hash
  let hash = 0;
  for (let i = 0; i < teamName.length; i++) {
    hash = teamName.charCodeAt(i) + ((hash << 5) - hash);
  }
  const hue = Math.abs(hash % 360);
  return `hsl(${hue}, 70%, 60%)`;
};
