import { useMemo, useState } from 'react';
import type { FeedGraph } from '../types';
import { colorForLabel } from '../colors';

export interface GraphFilterState {
  sources: Set<string> | null;
  labels: Set<string> | null;
  nodeIds: Set<string> | null;
  trustGroups: string[];
  dateFrom: string | null;
  dateTo: string | null;
  showCommunities: boolean;
}

export const EMPTY_FILTER: GraphFilterState = {
  sources: null,
  labels: null,
  nodeIds: null,
  trustGroups: ['main'],
  dateFrom: null,
  dateTo: null,
  showCommunities: false,
};

const TRUST_GROUPS = [
  { id: 'main', label: 'Подтверждённые', activeClass: 'bg-emerald-900/50 text-emerald-300' },
  { id: 'awaiting_evidence', label: 'Ожидают подтверждения', activeClass: 'bg-amber-900/50 text-amber-300' },
  { id: 'quarantine', label: 'Карантин', activeClass: 'bg-red-900/50 text-red-300' },
] as const;

export function isFilterActive(f: GraphFilterState): boolean {
  return (
    f.sources !== null ||
    f.labels !== null ||
    f.nodeIds !== null ||
    f.dateFrom !== null ||
    f.dateTo !== null ||
    !(f.trustGroups.length === 1 && f.trustGroups[0] === 'main')
  );
}

interface Props {
  graph: FeedGraph | null;
  filter: GraphFilterState;
  onFilterChange: (next: GraphFilterState) => void;
}

export function GraphFilter({ graph, filter, onFilterChange }: Props) {
  const [nodeSearch, setNodeSearch] = useState('');

  const { allSources, allLabels, allNodes } = useMemo(() => {
    if (!graph) return { allSources: [] as string[], allLabels: [] as string[], allNodes: [] as FeedGraph['nodes'] };
    const sourcesSet = new Set<string>();
    for (const e of graph.edges) {
      if (e.source_id) sourcesSet.add(e.source_id);
    }
    const labelsSet = new Set<string>();
    for (const n of graph.nodes) {
      if (n.label) labelsSet.add(n.label);
    }
    return {
      allSources: [...sourcesSet].sort(),
      allLabels: [...labelsSet].sort(),
      allNodes: [...graph.nodes].sort((a, b) => (a.name || '').localeCompare(b.name || '', 'ru')),
    };
  }, [graph]);

  const filteredNodes = useMemo(() => {
    const q = nodeSearch.trim().toLowerCase();
    return q ? allNodes.filter((n) => (n.name || '').toLowerCase().includes(q)) : allNodes;
  }, [allNodes, nodeSearch]);

  const toggleSource = (s: string) => {
    const active = filter.sources ?? new Set(allSources);
    const next = new Set(active);
    if (next.has(s)) next.delete(s); else next.add(s);
    onFilterChange({ ...filter, sources: next.size === allSources.length ? null : next });
  };

  const toggleLabel = (l: string) => {
    const active = filter.labels ?? new Set(allLabels);
    const next = new Set(active);
    if (next.has(l)) next.delete(l); else next.add(l);
    onFilterChange({ ...filter, labels: next.size === allLabels.length ? null : next });
  };

  const toggleNode = (id: string) => {
    const active = filter.nodeIds ?? new Set<string>();
    const next = new Set(active);
    if (next.has(id)) next.delete(id); else next.add(id);
    onFilterChange({ ...filter, nodeIds: next.size === 0 ? null : next });
  };

  const toggleTrustGroup = (id: string) => {
    const next = filter.trustGroups.includes(id)
      ? filter.trustGroups.filter((x) => x !== id)
      : [...filter.trustGroups, id];
    onFilterChange({ ...filter, trustGroups: next });
  };

  const isSourceChecked = (s: string) => filter.sources === null || filter.sources.has(s);
  const isLabelChecked = (l: string) => filter.labels === null || filter.labels.has(l);
  const isNodeChecked = (id: string) => filter.nodeIds !== null && filter.nodeIds.has(id);

  if (!graph) return null;

  return (
    <div className="border-b border-slate-800 bg-slate-900/80 px-4 py-3 space-y-3">
      {isFilterActive(filter) && (
        <button
          onClick={() => { onFilterChange(EMPTY_FILTER); setNodeSearch(''); }}
          className="text-xs text-amber-400 hover:text-amber-300"
        >
          Сбросить все фильтры
        </button>
      )}

      <div className="flex flex-wrap items-end gap-6 text-xs">
        <div>
          <div className="mb-1.5 font-medium text-slate-300">Статус фактов</div>
          <div className="flex flex-wrap gap-1.5">
            {TRUST_GROUPS.map((g) => {
              const checked = filter.trustGroups.includes(g.id);
              return (
                <label
                  key={g.id}
                  className={`flex cursor-pointer items-center gap-1 rounded px-2 py-0.5 transition ${
                    checked ? g.activeClass : 'bg-slate-800 text-slate-500'
                  }`}
                >
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => toggleTrustGroup(g.id)}
                    className="accent-current"
                  />
                  {g.label}
                </label>
              );
            })}
            {filter.trustGroups.length === 0 && (
              <span className="self-center text-slate-500">все факты</span>
            )}
          </div>
        </div>

        <div>
          <div className="mb-1.5 font-medium text-slate-300">Кластеры</div>
          <label className="flex cursor-pointer items-center gap-1.5">
            <input
              type="checkbox"
              checked={filter.showCommunities}
              onChange={(e) => onFilterChange({ ...filter, showCommunities: e.target.checked })}
              className="accent-teal-400"
            />
            <span className={filter.showCommunities ? 'text-teal-300' : 'text-slate-500'}>
              Показывать кластеры
            </span>
          </label>
        </div>

        <div>
          <div className="mb-1.5 font-medium text-slate-300">Дата актуальности</div>
          <div className="flex items-center gap-2">
            <span className="text-slate-500">с</span>
            <input
              type="date"
              value={filter.dateFrom ?? ''}
              onChange={(e) => onFilterChange({ ...filter, dateFrom: e.target.value || null })}
              className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-xs text-slate-200 outline-none focus:border-blue-600 [color-scheme:dark]"
            />
            <span className="text-slate-500">по</span>
            <input
              type="date"
              value={filter.dateTo ?? ''}
              onChange={(e) => onFilterChange({ ...filter, dateTo: e.target.value || null })}
              className="rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-xs text-slate-200 outline-none focus:border-blue-600 [color-scheme:dark]"
            />
          </div>
        </div>
      </div>

      <div className="flex flex-wrap gap-x-8 gap-y-3 text-xs">
        {allSources.length > 0 && (
          <div className="w-40 min-w-0">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="font-medium text-slate-300">Источники</span>
              <button
                onClick={() => onFilterChange({ ...filter, sources: filter.sources === null ? new Set() : null })}
                className="text-slate-600 hover:text-slate-400"
              >
                {filter.sources === null ? 'снять все' : 'выбрать все'}
              </button>
            </div>
            <div className="max-h-36 overflow-y-auto space-y-1">
              {allSources.map((s) => (
                <label key={s} className="flex cursor-pointer items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={isSourceChecked(s)}
                    onChange={() => toggleSource(s)}
                    className="h-3 w-3 shrink-0 accent-blue-500"
                  />
                  <span className="truncate text-slate-300">{s}</span>
                </label>
              ))}
            </div>
          </div>
        )}

        {allLabels.length > 0 && (
          <div className="w-36 min-w-0">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="font-medium text-slate-300">Концепты</span>
              <button
                onClick={() => onFilterChange({ ...filter, labels: filter.labels === null ? new Set() : null })}
                className="text-slate-600 hover:text-slate-400"
              >
                {filter.labels === null ? 'снять все' : 'выбрать все'}
              </button>
            </div>
            <div className="max-h-36 overflow-y-auto space-y-1">
              {allLabels.map((l) => (
                <label key={l} className="flex cursor-pointer items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={isLabelChecked(l)}
                    onChange={() => toggleLabel(l)}
                    className="h-3 w-3 shrink-0 accent-blue-500"
                  />
                  <span className="inline-block h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: colorForLabel(l) }} />
                  <span className="text-slate-300">{l}</span>
                </label>
              ))}
            </div>
          </div>
        )}

        {allNodes.length > 0 && (
          <div className="flex-1 min-w-0">
            <div className="mb-1.5 flex items-center justify-between">
              <span className="font-medium text-slate-300">
                Узлы{filter.nodeIds !== null ? ` · ${filter.nodeIds.size} выбрано` : ''}
              </span>
              {filter.nodeIds !== null && (
                <button
                  onClick={() => { onFilterChange({ ...filter, nodeIds: null }); setNodeSearch(''); }}
                  className="text-slate-600 hover:text-slate-400"
                >
                  сбросить
                </button>
              )}
            </div>
            <input
              type="text"
              value={nodeSearch}
              onChange={(e) => setNodeSearch(e.target.value)}
              placeholder="поиск узла…"
              className="mb-1 w-full rounded border border-slate-700 bg-slate-800 px-2 py-0.5 text-xs text-slate-200 placeholder-slate-500 outline-none focus:border-blue-600"
            />
            <div className="max-h-28 overflow-y-auto space-y-1">
              {filteredNodes.map((n) => (
                <label key={n.id} className="flex cursor-pointer items-center gap-1.5">
                  <input
                    type="checkbox"
                    checked={isNodeChecked(n.id)}
                    onChange={() => toggleNode(n.id)}
                    className="h-3 w-3 shrink-0 accent-blue-500"
                  />
                  <span className="inline-block h-2 w-2 shrink-0 rounded-full" style={{ backgroundColor: colorForLabel(n.label) }} />
                  <span className="truncate text-slate-300">{n.name}</span>
                </label>
              ))}
              {filteredNodes.length === 0 && nodeSearch && (
                <span className="text-slate-500">нет совпадений</span>
              )}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
