import { useEffect, useState } from 'react';
import {
  listSources,
  upsertSource,
  patchSource,
  resetSourceStats,
  runPromotion,
} from '../api';
import type { PromoteResult, SourceProfile, SourceStatus } from '../types';

interface Props {
  onClose: () => void;
}

const STATUS_LABEL: Record<SourceStatus, string> = {
  trusted: 'Доверенный',
  probation: 'Новый / на проверке',
  watchlist: 'Ненадёжный',
};

const STATUS_COLOR: Record<SourceStatus, string> = {
  trusted: 'bg-emerald-700 text-emerald-100',
  probation: 'bg-yellow-700 text-yellow-100',
  watchlist: 'bg-red-800 text-red-200',
};

function emptyProfile(): SourceProfile {
  return {
    source_id: '',
    known_source: false,
    status: 'probation',
    prior_trust: 0.5,
    trust_score: 0.5,
    stats: {
      approved_triplets: 0,
      rejected_triplets: 0,
      superseded_triplets: 0,
      awaiting_evidence_triplets: 0,
      quarantine_triplets: 0,
      expired_triplets: 0,
    },
    created_at: new Date().toISOString(),
    updated_at: new Date().toISOString(),
    notes: '',
  };
}

export function SourcesModal({ onClose }: Props) {
  const [sources, setSources] = useState<SourceProfile[]>([]);
  const [selected, setSelected] = useState<SourceProfile | null>(null);
  const [form, setForm] = useState<SourceProfile>(emptyProfile());
  const [isNew, setIsNew] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [promoteResult, setPromoteResult] = useState<PromoteResult | null>(null);
  const [promoting, setPromoting] = useState(false);
  const [minCorroborations, setMinCorroborations] = useState(2);

  useEffect(() => {
    void listSources().then(setSources).catch((e: Error) => setError(e.message));
  }, []);

  const selectSource = (s: SourceProfile) => {
    setSelected(s);
    setForm({ ...s });
    setIsNew(false);
    setError(null);
    setPromoteResult(null);
  };

  const startNew = () => {
    setSelected(null);
    setForm(emptyProfile());
    setIsNew(true);
    setError(null);
    setPromoteResult(null);
  };

  const handleSave = async () => {
    setError(null);
    setSaving(true);
    try {
      let saved: SourceProfile;
      if (isNew) {
        saved = await upsertSource(form);
      } else {
        saved = await patchSource(form.source_id, {
          status: form.status,
          prior_trust: form.prior_trust,
          known_source: form.known_source,
          notes: form.notes,
        });
      }
      setSources((prev) => {
        const idx = prev.findIndex((s) => s.source_id === saved.source_id);
        return idx >= 0 ? prev.map((s, i) => (i === idx ? saved : s)) : [...prev, saved];
      });
      setSelected(saved);
      setForm({ ...saved });
      setIsNew(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const handleReset = async () => {
    if (!selected) return;
    setError(null);
    setSaving(true);
    try {
      const updated = await resetSourceStats(selected.source_id);
      setSources((prev) => prev.map((s) => (s.source_id === updated.source_id ? updated : s)));
      setSelected(updated);
      setForm({ ...updated });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setSaving(false);
    }
  };

  const handlePromote = async () => {
    setError(null);
    setPromoting(true);
    setPromoteResult(null);
    try {
      const result = await runPromotion({ min_corroborations: minCorroborations });
      setPromoteResult(result);
      const updated = await listSources();
      setSources(updated);
      if (selected) {
        const refreshed = updated.find((s) => s.source_id === selected.source_id);
        if (refreshed) { setSelected(refreshed); setForm({ ...refreshed }); }
      }
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setPromoting(false);
    }
  };

  const fmt = (n: number) => n.toFixed(2);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-6">
      <div className="flex h-full max-h-[88vh] w-full max-w-3xl flex-col overflow-hidden rounded-lg border border-slate-700 bg-slate-900 shadow-2xl">

        <header className="flex items-center justify-between border-b border-slate-700 px-5 py-3">
          <div className="text-base font-semibold text-slate-100">Управление источниками</div>
          <button
            onClick={onClose}
            className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
          >
            ✕
          </button>
        </header>

        {error && (
          <div className="border-b border-red-700 bg-red-900/40 px-5 py-2 text-xs text-red-200">
            {error}
          </div>
        )}

        <div className="flex flex-1 overflow-hidden">

          <aside className="flex w-56 flex-shrink-0 flex-col border-r border-slate-700">
            <div className="p-2">
              <button
                onClick={startNew}
                className="w-full rounded border border-dashed border-slate-600 px-3 py-2 text-xs text-slate-400 transition hover:border-blue-500 hover:text-blue-400"
              >
                + Новый источник
              </button>
            </div>
            <div className="flex-1 overflow-auto">
              {sources.length === 0 && (
                <div className="px-4 py-3 text-xs text-slate-500">Источников пока нет</div>
              )}
              {sources.map((s) => (
                <button
                  key={s.source_id}
                  onClick={() => selectSource(s)}
                  className={`w-full border-b border-slate-800 px-3 py-2.5 text-left transition ${
                    selected?.source_id === s.source_id
                      ? 'bg-slate-700'
                      : 'hover:bg-slate-800'
                  }`}
                >
                  <div className="truncate text-sm text-slate-100">{s.source_id}</div>
                  <div className="mt-1 flex items-center gap-2">
                    <span className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${STATUS_COLOR[s.status]}`}>
                      {STATUS_LABEL[s.status]}
                    </span>
                    <span className="text-[10px] text-slate-400">{fmt(s.trust_score)}</span>
                  </div>
                </button>
              ))}
            </div>
          </aside>

          <main className="flex flex-1 flex-col overflow-auto p-5">
            {!isNew && !selected ? (
              <div className="flex h-full items-center justify-center text-sm text-slate-500">
                Выберите источник или создайте новый
              </div>
            ) : (
              <div className="space-y-4">

                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-400">
                    Идентификатор источника
                  </label>
                  <input
                    type="text"
                    value={form.source_id}
                    onChange={(e) => setForm((f) => ({ ...f, source_id: e.target.value }))}
                    disabled={!isNew}
                    placeholder="Например: РИА Новости"
                    className="w-full rounded border border-slate-600 bg-slate-800 px-3 py-1.5 text-sm text-slate-100 placeholder-slate-500 disabled:cursor-not-allowed disabled:opacity-50"
                  />
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    Должен совпадать с полем publication_author в документах
                  </p>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-400">
                    Статус
                  </label>
                  <select
                    value={form.status}
                    onChange={(e) => setForm((f) => ({ ...f, status: e.target.value as SourceStatus }))}
                    className="w-full rounded border border-slate-600 bg-slate-800 px-3 py-1.5 text-sm text-slate-100"
                  >
                    <option value="trusted">Доверенный</option>
                    <option value="probation">Новый / на проверке</option>
                    <option value="watchlist">Ненадёжный</option>
                  </select>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    Статус вычисляется автоматически из оценки доверия. При выборе статуса вручную «Априорное доверие» корректируется соответственно.
                  </p>
                </div>

                <div>
                  <label className="mb-1 flex justify-between text-xs font-semibold uppercase tracking-wide text-slate-400">
                    <span>Априорное доверие</span>
                    <span className="text-slate-300">{fmt(form.prior_trust)}</span>
                  </label>
                  <input
                    type="range" min={0} max={1} step={0.05}
                    value={form.prior_trust}
                    onChange={(e) => setForm((f) => ({ ...f, prior_trust: parseFloat(e.target.value) }))}
                    className="w-full accent-blue-500"
                  />
                  <div className="mt-0.5 flex justify-between text-[10px] text-slate-500">
                    <span>0 — недоверие</span><span>1 — полное доверие</span>
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-semibold uppercase tracking-wide text-slate-400">
                    Заметки
                  </label>
                  <textarea
                    rows={2}
                    value={form.notes}
                    onChange={(e) => setForm((f) => ({ ...f, notes: e.target.value }))}
                    placeholder="Опционально"
                    className="w-full resize-none rounded border border-slate-600 bg-slate-800 px-3 py-1.5 text-sm text-slate-100 placeholder-slate-500"
                  />
                </div>

                {!isNew && selected && (
                  <div>
                    <div className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">
                      Статистика
                    </div>
                    <div className="grid grid-cols-3 gap-1 text-xs text-slate-300">
                      <span>✅ Принято: {selected.stats.approved_triplets}</span>
                      <span>❌ Отклонено: {selected.stats.rejected_triplets}</span>
                      <span>🔄 Вытеснено: {selected.stats.superseded_triplets}</span>
                      <span>⏳ Ожидает: {selected.stats.awaiting_evidence_triplets}</span>
                      <span>🚫 Карантин: {selected.stats.quarantine_triplets}</span>
                      <span>⌛ Истекло: {selected.stats.expired_triplets}</span>
                    </div>
                    <div className="mt-1 text-xs text-slate-500">
                      Расчётный trust_score: <span className="text-slate-300">{fmt(selected.trust_score)}</span>
                    </div>
                  </div>
                )}

                <div className="flex gap-2 pt-1">
                  {!isNew && selected && (
                    <button
                      onClick={handleReset}
                      disabled={saving}
                      className="rounded border border-slate-600 px-3 py-1.5 text-xs text-slate-300 transition hover:border-red-500 hover:text-red-400 disabled:opacity-50"
                    >
                      Сбросить статистику
                    </button>
                  )}
                  <button
                    onClick={handleSave}
                    disabled={saving || (!isNew && !selected) || (isNew && !form.source_id.trim())}
                    className="ml-auto rounded bg-blue-600 px-4 py-1.5 text-sm font-medium text-white shadow transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-500"
                  >
                    {saving ? 'Сохранение…' : 'Сохранить'}
                  </button>
                </div>
              </div>
            )}
          </main>
        </div>

        <footer className="flex items-center gap-4 border-t border-slate-700 px-5 py-3">
          <div className="flex items-center gap-2 text-xs text-slate-400">
            <span>Промоция awaiting → main, мин. подтверждений:</span>
            <input
              type="number" min={1} max={10}
              value={minCorroborations}
              onChange={(e) => setMinCorroborations(Math.max(1, parseInt(e.target.value) || 1))}
              className="w-14 rounded border border-slate-600 bg-slate-800 px-2 py-0.5 text-center text-slate-100"
            />
          </div>
          {promoteResult && (
            <span className="text-xs text-emerald-400">
              Просмотрено: {promoteResult.scanned}, промотировано: {promoteResult.promoted}
            </span>
          )}
          <button
            onClick={handlePromote}
            disabled={promoting}
            className="ml-auto rounded bg-violet-700 px-4 py-1.5 text-sm font-medium text-white shadow transition hover:bg-violet-600 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-500"
          >
            {promoting ? 'Запуск…' : 'Запустить промоцию'}
          </button>
        </footer>
      </div>
    </div>
  );
}