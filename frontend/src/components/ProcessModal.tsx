import { useEffect, useMemo, useState } from 'react';
import type {
  ConceptType,
  ConceptTypeLink,
  ConceptTypeProperty,
  Feed,
  ProcessSelection,
} from '../types';
import { colorForLabel } from '../colors';

interface Props {
  feed: Feed;
  conceptTypes: ConceptType[];
  links: ConceptTypeLink[];
  properties: ConceptTypeProperty[];
  onCancel: () => void;
  onSubmit: (selection: ProcessSelection) => void;
}

export function ProcessModal({
  feed,
  conceptTypes,
  links,
  properties,
  onCancel,
  onSubmit,
}: Props) {
  const [conceptIds, setConceptIds] = useState(new Set(feed.selected_concept_type_ids));
  const [linkIds, setLinkIds] = useState(new Set(feed.selected_link_type_ids));
  const [propIds, setPropIds] = useState(new Set(feed.selected_property_ids));
  const [onlyNew, setOnlyNew] = useState(true);

  useEffect(() => {
    setConceptIds(new Set(feed.selected_concept_type_ids));
    setLinkIds(new Set(feed.selected_link_type_ids));
    setPropIds(new Set(feed.selected_property_ids));
  }, [feed.id]);

  const conceptIndex = useMemo(
    () => new Map(conceptTypes.map((c) => [c.id, c])),
    [conceptTypes],
  );
  const childrenOf = useMemo(() => {
    const map = new Map<number | null, ConceptType[]>();
    for (const c of conceptTypes) {
      const list = map.get(c.based_id) ?? [];
      list.push(c);
      map.set(c.based_id, list);
    }
    return map;
  }, [conceptTypes]);
  const roots = useMemo(
    () => (childrenOf.get(null) ?? []).slice().sort((a, b) => a.id - b.id),
    [childrenOf],
  );

  const propertiesByConcept = useMemo(() => {
    const map = new Map<number, ConceptTypeProperty[]>();
    for (const p of properties) {
      for (const ct of p.concept_type_ids) {
        const list = map.get(ct) ?? [];
        list.push(p);
        map.set(ct, list);
      }
    }
    return map;
  }, [properties]);

  const toggle = (set: Set<number>, id: number) => {
    const next = new Set(set);
    if (next.has(id)) next.delete(id);
    else next.add(id);
    return next;
  };

  const toggleConcept = (id: number) => {
    const next = new Set(conceptIds);
    const willBeOff = next.has(id);
    const stack = [id];
    const seen = new Set<number>();
    while (stack.length) {
      const cur = stack.pop()!;
      if (seen.has(cur)) continue;
      seen.add(cur);
      if (willBeOff) next.delete(cur);
      else next.add(cur);
      for (const child of childrenOf.get(cur) ?? []) stack.push(child.id);
    }
    setConceptIds(next);
  };

  const renderConcept = (c: ConceptType, depth: number) => (
    <li key={c.id}>
      <label
        className="flex cursor-pointer items-center gap-2 rounded px-2 py-1 hover:bg-slate-800"
        style={{ paddingLeft: 8 + depth * 18 }}
      >
        <input
          type="checkbox"
          checked={conceptIds.has(c.id)}
          onChange={() => toggleConcept(c.id)}
          className="h-4 w-4 accent-blue-500"
        />
        <span
          className="inline-block h-2.5 w-2.5 rounded-full"
          style={{ background: colorForLabel(c.alias) }}
        />
        <span className="text-sm text-slate-100">{c.display_name || c.name}</span>
        <span className="text-xs text-slate-500">({c.alias})</span>
      </label>
      <ul className="space-y-0.5">
        {(childrenOf.get(c.id) ?? [])
          .slice()
          .sort((a, b) => a.id - b.id)
          .map((child) => renderConcept(child, depth + 1))}
      </ul>
    </li>
  );

  const linksFiltered = useMemo(() => {
    return links.filter(
      (l) =>
        l.from_concept_type_ids.some((id) => conceptIds.has(id)) ||
        l.to_concept_type_ids.some((id) => conceptIds.has(id)) ||
        l.from_concept_type_ids.some((id) =>
          [...conceptIds].some((cid) => isDescendantOf(cid, id, conceptIndex)),
        ) ||
        l.to_concept_type_ids.some((id) =>
          [...conceptIds].some((cid) => isDescendantOf(cid, id, conceptIndex)),
        ),
    );
  }, [links, conceptIds, conceptIndex]);

  const handleSubmit = () => {
    onSubmit({
      conceptTypeIds: [...conceptIds].sort((a, b) => a - b),
      linkTypeIds: [...linkIds].sort((a, b) => a - b),
      propertyIds: [...propIds].sort((a, b) => a - b),
      onlyNew,
    });
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 p-6">
      <div className="flex h-full max-h-[90vh] w-full max-w-4xl flex-col overflow-hidden rounded-lg border border-slate-700 bg-slate-900 shadow-2xl">
        <header className="flex items-center justify-between border-b border-slate-700 px-5 py-3">
          <div>
            <div className="text-base font-semibold text-slate-100">
              Запуск обработки ленты
            </div>
            <div className="text-xs text-slate-400">«{feed.name}»</div>
          </div>
          <button
            onClick={onCancel}
            className="rounded p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
          >
            ✕
          </button>
        </header>

        <div className="grid flex-1 grid-cols-3 gap-4 overflow-auto p-5">
          <section>
            <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
              Типы концептов{' '}
              <span className="text-slate-600">({conceptIds.size}/{conceptTypes.length})</span>
            </div>
            <ul className="space-y-0.5">{roots.map((c) => renderConcept(c, 0))}</ul>
          </section>

          <section>
            <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
              Типы связей{' '}
              <span className="text-slate-600">({linkIds.size}/{links.length})</span>
            </div>
            <ul className="space-y-0.5">
              {linksFiltered.map((l) => (
                <li key={l.id}>
                  <label className="flex cursor-pointer items-center gap-2 rounded px-2 py-1 hover:bg-slate-800">
                    <input
                      type="checkbox"
                      checked={linkIds.has(l.id)}
                      onChange={() => setLinkIds((s) => toggle(s, l.id))}
                      className="h-4 w-4 accent-blue-500"
                    />
                    <span className="text-sm text-slate-100">{l.name}</span>
                    <span className="text-xs text-slate-500">({l.alias})</span>
                  </label>
                  {l.description && (
                    <div className="mb-1 ml-9 text-xs text-slate-500">{l.description}</div>
                  )}
                </li>
              ))}
              {linksFiltered.length === 0 && (
                <li className="text-xs text-slate-500">
                  Выберите типы концептов слева, чтобы увидеть связи
                </li>
              )}
            </ul>
          </section>

          <section>
            <div className="mb-2 text-xs font-semibold uppercase tracking-wide text-slate-400">
              Характеристики{' '}
              <span className="text-slate-600">({propIds.size})</span>
            </div>
            {[...conceptIds]
              .map((id) => conceptIndex.get(id))
              .filter((c): c is ConceptType => Boolean(c))
              .sort((a, b) => a.level - b.level || a.id - b.id)
              .map((c) => {
                const ownProps = propertiesByConcept.get(c.id) ?? [];
                if (ownProps.length === 0) return null;
                return (
                  <div key={c.id} className="mb-3">
                    <div
                      className="text-xs font-semibold"
                      style={{ color: colorForLabel(c.alias) }}
                    >
                      {c.display_name || c.name}
                    </div>
                    <ul className="mt-0.5 space-y-0.5">
                      {ownProps.map((p) => (
                        <li key={p.id}>
                          <label className="flex cursor-pointer items-center gap-2 rounded px-2 py-1 hover:bg-slate-800">
                            <input
                              type="checkbox"
                              checked={propIds.has(p.id)}
                              onChange={() => setPropIds((s) => toggle(s, p.id))}
                              className="h-4 w-4 accent-blue-500"
                            />
                            <span className="text-sm text-slate-100">
                              {p.display_name || p.name}
                            </span>
                            <span className="text-xs text-slate-500">
                              {p.alias} · {p.value_type}
                            </span>
                          </label>
                        </li>
                      ))}
                    </ul>
                  </div>
                );
              })}
          </section>
        </div>

        <footer className="flex items-center justify-between border-t border-slate-700 px-5 py-3">
          <label className="flex cursor-pointer items-center gap-2 text-sm text-slate-200">
            <input
              type="checkbox"
              checked={onlyNew}
              onChange={(e) => setOnlyNew(e.target.checked)}
              className="h-4 w-4 accent-blue-500"
            />
            Только новые документы
          </label>
          <div className="flex gap-2">
            <button
              onClick={onCancel}
              className="rounded px-4 py-2 text-sm text-slate-300 hover:bg-slate-800"
            >
              Отмена
            </button>
            <button
              onClick={handleSubmit}
              disabled={conceptIds.size === 0}
              className="rounded bg-emerald-600 px-4 py-2 text-sm font-medium text-white shadow transition hover:bg-emerald-500 disabled:cursor-not-allowed disabled:bg-slate-700"
            >
              Запустить обработку
            </button>
          </div>
        </footer>
      </div>
    </div>
  );
}

function isDescendantOf(
  candidateId: number,
  ancestorId: number,
  index: Map<number, ConceptType>,
): boolean {
  let cur = index.get(candidateId);
  const seen = new Set<number>();
  while (cur && !seen.has(cur.id)) {
    if (cur.id === ancestorId) return true;
    seen.add(cur.id);
    if (cur.based_id === null) break;
    cur = index.get(cur.based_id);
  }
  return false;
}
