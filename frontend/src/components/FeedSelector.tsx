import type { Feed } from '../types';

interface Props {
  feeds: Feed[];
  selectedFeedIds: number[];
  onToggle: (feedId: number) => void;
  onSelectAll: () => void;
  onDeselectAll: () => void;
  onProcess: () => void;
  onAddDocuments: () => void;
  onSources: () => void;
  isProcessing: boolean;
  jobStatus?: string | null;
}

export function FeedSelector({
  feeds,
  selectedFeedIds,
  onToggle,
  onSelectAll,
  onDeselectAll,
  onProcess,
  onAddDocuments,
  onSources,
  isProcessing,
  jobStatus,
}: Props) {
  const selectedSet = new Set(selectedFeedIds);
  const allSelected = feeds.length > 0 && selectedFeedIds.length === feeds.length;
  const singleSelected = selectedFeedIds.length === 1;

  return (
    <aside className="flex h-full w-72 flex-col border-r border-slate-800 bg-slate-900">
      <div className="border-b border-slate-800 px-4 py-3">
        <h1 className="text-lg font-semibold text-slate-100">finalNER</h1>
        <p className="text-xs text-slate-400">граф знаний по новостным лентам</p>
      </div>
      <div className="flex-1 overflow-auto px-2 py-3">
        <div className="mb-1 flex items-center justify-between px-2">
          <span className="text-xs font-semibold uppercase tracking-wide text-slate-500">
            Ленты{selectedFeedIds.length > 0 ? ` · ${selectedFeedIds.length}/${feeds.length}` : ''}
          </span>
          <button
            onClick={allSelected ? onDeselectAll : onSelectAll}
            className="text-xs text-slate-500 hover:text-slate-300 transition"
          >
            {allSelected ? 'снять все' : 'выбрать все'}
          </button>
        </div>
        <ul className="space-y-0.5">
          {feeds.map((feed) => {
            const checked = selectedSet.has(feed.id);
            return (
              <li key={feed.id}>
                <label className={`flex cursor-pointer items-start gap-2.5 rounded px-3 py-2 transition ${
                  checked ? 'bg-slate-800' : 'hover:bg-slate-800/50'
                }`}>
                  <input
                    type="checkbox"
                    checked={checked}
                    onChange={() => onToggle(feed.id)}
                    className="mt-0.5 h-3.5 w-3.5 shrink-0 accent-blue-500"
                  />
                  <div className="min-w-0">
                    <div className={`text-sm font-medium truncate ${checked ? 'text-slate-100' : 'text-slate-300'}`}>
                      {feed.name}
                    </div>
                    {feed.description && (
                      <div className="mt-0.5 text-xs text-slate-500 truncate">
                        {feed.description}
                      </div>
                    )}
                  </div>
                </label>
              </li>
            );
          })}
        </ul>
      </div>
      {singleSelected && (
        <div className="border-t border-slate-800 p-3 space-y-2">
          <button
            onClick={onProcess}
            disabled={isProcessing}
            className="w-full rounded bg-emerald-600 px-3 py-2 text-sm font-medium text-white shadow transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-500"
          >
            {isProcessing ? 'Обработка…' : 'Обработать новые документы'}
          </button>
          {jobStatus && (
            <div className="text-xs text-slate-400">статус: {jobStatus}</div>
          )}
          <button
            onClick={onAddDocuments}
            disabled={isProcessing}
            className="w-full rounded border border-slate-700 px-3 py-2 text-sm text-slate-300 transition hover:border-slate-500 hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
          >
            + Добавить документы
          </button>
          <button
            onClick={onSources}
            className="w-full rounded border border-slate-700 px-3 py-2 text-sm text-slate-300 transition hover:border-slate-500 hover:bg-slate-800"
          >
            Источники
          </button>
        </div>
      )}
    </aside>
  );
}
