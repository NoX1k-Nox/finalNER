import { useEffect, useState } from 'react';
import { listSources } from '../api';
import type { DocumentInput, Feed } from '../types';

interface Props {
  feed: Feed;
  onCancel: () => void;
  onAdd: (docs: DocumentInput[]) => void;
  onAddAndProcess: (docs: DocumentInput[]) => void;
  loading?: boolean;
}

const LANGUAGES = [
  { value: '', label: 'Авто' },
  { value: 'ru', label: 'Русский' },
  { value: 'nl', label: 'Голландский' },
  { value: 'fr', label: 'Французский' },
  { value: 'pt', label: 'Португальский' },
  { value: 'es', label: 'Испанский' },
  { value: 'it', label: 'Итальянский' },
  { value: 'de', label: 'Немецкий' },
  { value: 'en', label: 'Английский' },
];

function todayIso() {
  return new Date().toISOString().slice(0, 10);
}

function emptyDoc(): DocumentInput {
  return {
    title: '',
    text: '',
    publication_author: '',
    publication_date_datetime: todayIso(),
    language_id: '',
  };
}

export function AddDocumentsModal({ feed, onCancel, onAdd, onAddAndProcess, loading }: Props) {
  const [docs, setDocs] = useState<DocumentInput[]>([emptyDoc()]);
  const [knownSources, setKnownSources] = useState<string[]>([]);

  useEffect(() => {
    listSources().then((sources) =>
      setKnownSources(sources.map((s) => s.source_id).sort())
    ).catch(() => {});
  }, []);

  const update = (idx: number, field: keyof DocumentInput, value: string) => {
    setDocs((prev) => prev.map((d, i) => (i === idx ? { ...d, [field]: value } : d)));
  };

  const addEntry = () => setDocs((prev) => [...prev, emptyDoc()]);

  const removeEntry = (idx: number) =>
    setDocs((prev) => prev.filter((_, i) => i !== idx));

  const isValid = docs.every((d) => d.title.trim() && d.text.trim());

  const prepare = (): DocumentInput[] =>
    docs.map((d) => ({
      ...d,
      publication_author: d.publication_author || '',
      publication_date_datetime: d.publication_date_datetime
        ? new Date(d.publication_date_datetime).toISOString()
        : new Date().toISOString(),
      language_id: d.language_id || '',
    }));

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-6">
      <div className="flex h-full max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-lg border border-slate-700 bg-slate-900 shadow-2xl">
        <header className="flex items-center justify-between border-b border-slate-700 px-5 py-3">
          <div>
            <div className="text-base font-semibold text-slate-100">Добавить документы</div>
            <div className="text-xs text-slate-400">в ленту «{feed.name}»</div>
          </div>
          <button
            onClick={onCancel}
            className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
          >
            ✕
          </button>
        </header>

        <div className="flex-1 overflow-auto p-5 space-y-4">
          {docs.map((doc, idx) => (
            <div key={idx} className="rounded-lg border border-slate-700 bg-slate-800/50 p-4 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold uppercase tracking-wide text-slate-400">
                  Документ {idx + 1}
                </span>
                {docs.length > 1 && (
                  <button
                    onClick={() => removeEntry(idx)}
                    className="text-xs text-slate-500 hover:text-red-400 transition"
                  >
                    удалить
                  </button>
                )}
              </div>

              <input
                type="text"
                placeholder="Заголовок *"
                value={doc.title}
                onChange={(e) => update(idx, 'title', e.target.value)}
                className="w-full rounded border border-slate-600 bg-slate-800 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-blue-500 focus:outline-none"
              />

              <textarea
                placeholder="Текст документа *"
                value={doc.text}
                onChange={(e) => update(idx, 'text', e.target.value)}
                rows={5}
                className="w-full rounded border border-slate-600 bg-slate-800 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-blue-500 focus:outline-none resize-none"
              />

              <datalist id="known-sources-list">
                {knownSources.map((s) => (
                  <option key={s} value={s} />
                ))}
              </datalist>
              <div className="grid grid-cols-3 gap-3">
                <input
                  type="text"
                  list="known-sources-list"
                  placeholder="Источник"
                  value={doc.publication_author}
                  onChange={(e) => update(idx, 'publication_author', e.target.value)}
                  className="rounded border border-slate-600 bg-slate-800 px-3 py-2 text-sm text-slate-100 placeholder-slate-500 focus:border-blue-500 focus:outline-none"
                />
                <input
                  type="date"
                  value={doc.publication_date_datetime}
                  onChange={(e) => update(idx, 'publication_date_datetime', e.target.value)}
                  className="rounded border border-slate-600 bg-slate-800 px-3 py-2 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
                />
                <select
                  value={doc.language_id}
                  onChange={(e) => update(idx, 'language_id', e.target.value)}
                  className="rounded border border-slate-600 bg-slate-800 px-3 py-2 text-sm text-slate-100 focus:border-blue-500 focus:outline-none"
                >
                  {LANGUAGES.map((l) => (
                    <option key={l.value} value={l.value}>
                      {l.label}
                    </option>
                  ))}
                </select>
              </div>
            </div>
          ))}

          <button
            onClick={addEntry}
            className="flex w-full items-center justify-center gap-2 rounded border border-dashed border-slate-600 py-2 text-sm text-slate-400 transition hover:border-slate-400 hover:text-slate-200"
          >
            <span className="text-lg leading-none">+</span> Добавить ещё документ
          </button>
        </div>

        <footer className="flex items-center justify-end gap-2 border-t border-slate-700 px-5 py-3">
          <button
            onClick={onCancel}
            disabled={loading}
            className="rounded px-4 py-2 text-sm text-slate-300 hover:bg-slate-800 disabled:opacity-50"
          >
            Отмена
          </button>
          <button
            onClick={() => onAdd(prepare())}
            disabled={!isValid || loading}
            className="rounded border border-slate-600 px-4 py-2 text-sm text-slate-200 transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-40"
          >
            Добавить
          </button>
          <button
            onClick={() => onAddAndProcess(prepare())}
            disabled={!isValid || loading}
            className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white shadow transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-500"
          >
            {loading ? 'Добавляю…' : 'Добавить и обработать'}
          </button>
        </footer>
      </div>
    </div>
  );
}
