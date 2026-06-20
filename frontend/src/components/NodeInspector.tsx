import type { FeedGraph, GraphEdge, GraphNode } from '../types';
import { colorForLabel } from '../colors';

const TRUST_GROUP_LABEL: Record<string, string> = {
  main: 'Подтверждён',
  awaiting_evidence: 'Ожидает',
  quarantine: 'Карантин',
};
const TRUST_GROUP_COLOR: Record<string, string> = {
  main: 'text-emerald-400',
  awaiting_evidence: 'text-amber-400',
  quarantine: 'text-red-400',
};

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="mt-2">
      <div className="text-xs font-semibold uppercase tracking-wide text-slate-500">{title}</div>
      <div className="mt-1">{children}</div>
    </div>
  );
}

function Row({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="flex gap-1 text-xs">
      <span className="shrink-0 text-slate-500">{label}:</span>
      <span className="text-slate-300 break-all">{value}</span>
    </div>
  );
}


interface NodeProps {
  node: GraphNode | null;
  graph: FeedGraph | null;
}

export function NodeInspector({ node, graph }: NodeProps) {
  if (!node || !graph) return null;
  const nodeById = new Map(graph.nodes.map((n) => [n.id, n]));

  if (node.is_community) {
    const memberEdges = graph.edges.filter(
      (e) => e.is_member_edge && e.source === node.id,
    );
    const members = memberEdges
      .map((e) => nodeById.get(e.target))
      .filter(Boolean) as typeof graph.nodes;

    return (
      <div className="absolute bottom-4 left-4 z-10 w-72 max-h-96 overflow-y-auto rounded-lg border border-teal-700/60 bg-slate-900/95 px-4 py-3 text-sm shadow-xl backdrop-blur-sm">
        <div className="flex items-center gap-2">
          <span className="inline-block h-3 w-3 shrink-0 rounded-full border border-teal-400" style={{ background: 'rgba(45,212,191,0.15)' }} />
          <div className="flex-1 min-w-0">
            <div className="font-medium text-teal-300 truncate">{node.name}</div>
            <div className="text-xs text-teal-600">Кластер · {members.length} узлов</div>
          </div>
        </div>
        {node.summary && (
          <Section title="Описание кластера">
            <p className="text-xs text-slate-300">{node.summary}</p>
          </Section>
        )}
        {members.length > 0 && (
          <Section title="Участники">
            <ul className="space-y-0.5">
              {members.map((m) => (
                <li key={m.id} className="flex items-center gap-1.5 text-xs">
                  <span
                    className="inline-block h-2 w-2 shrink-0 rounded-full"
                    style={{ background: colorForLabel(m.label) }}
                  />
                  <span className="text-slate-300 truncate">{m.name}</span>
                  {m.label && (
                    <span className="text-slate-500 shrink-0">({m.label})</span>
                  )}
                </li>
              ))}
            </ul>
          </Section>
        )}
      </div>
    );
  }

  const incoming = graph.edges.filter((e) => e.target === node.id && !e.is_member_edge);
  const outgoing = graph.edges.filter((e) => e.source === node.id && !e.is_member_edge);

  const communityEdge = graph.edges.find((e) => e.is_member_edge && e.target === node.id);
  const communityNode = communityEdge ? nodeById.get(communityEdge.source) : undefined;

  return (
    <div className="absolute bottom-4 left-4 z-10 w-72 max-h-96 overflow-y-auto rounded-lg border border-slate-700 bg-slate-900/95 px-4 py-3 text-sm shadow-xl backdrop-blur-sm">
      <div className="flex items-center gap-2">
        <span className="inline-block h-3 w-3 shrink-0 rounded-full" style={{ background: colorForLabel(node.label) }} />
        <div className="flex-1 min-w-0">
          <div className="font-medium text-slate-100 truncate">{node.name}</div>
          <div className="text-xs text-slate-400">{node.label || 'Entity'}</div>
        </div>
      </div>

      {communityNode && (
        <div className="mt-1.5 flex items-center gap-1 rounded bg-teal-950/60 px-2 py-1 text-xs text-teal-400 border border-teal-800/40">
          <span>Кластер:</span>
          <span className="font-medium truncate">{communityNode.name}</span>
        </div>
      )}

      <Section title="Системные">
        <Row label="UUID" value={<span className="font-mono text-[10px]">{node.id}</span>} />
        {node.labels && node.labels.filter(l => l !== 'Community').length > 0 && (
          <Row label="labels" value={node.labels.filter(l => l !== 'Community').join(', ')} />
        )}
      </Section>

      {Object.keys(node.attributes ?? {}).length > 0 && (
        <Section title="Свойства">
          {Object.entries(node.attributes).map(([k, v]) =>
            v === null || v === undefined || v === '' ? null : (
              <Row key={k} label={k} value={Array.isArray(v) ? v.join(', ') : String(v)} />
            ),
          )}
        </Section>
      )}

      {node.summary && (
        <Section title="Summary">
          <p className="text-xs text-slate-300">{node.summary}</p>
        </Section>
      )}

      {node.aliases && node.aliases.length > 0 && (
        <Section title="Алиасы / синонимы">
          <div className="flex flex-wrap gap-1">
            {node.aliases.map((a) => (
              <span key={a} className="rounded bg-slate-700 px-1.5 py-0.5 text-xs text-slate-300">
                {a}
              </span>
            ))}
          </div>
        </Section>
      )}

      {(incoming.length > 0 || outgoing.length > 0) && (
        <Section title={`Связи (${incoming.length + outgoing.length})`}>
          <ul className="space-y-0.5 text-xs">
            {outgoing.map((e) => {
              const tg = e.trust_group ?? 'main';
              const dot = tg === 'quarantine' ? 'text-red-400' : tg === 'awaiting_evidence' ? 'text-amber-400' : 'text-emerald-400';
              return (
                <li key={e.id} className="text-slate-300">
                  <span className={`${dot} mr-1`}>●</span>
                  <span className="text-amber-400">{e.name}</span>{' → '}
                  {nodeById.get(e.target)?.name ?? e.target.slice(0, 8)}
                </li>
              );
            })}
            {incoming.map((e) => {
              const tg = e.trust_group ?? 'main';
              const dot = tg === 'quarantine' ? 'text-red-400' : tg === 'awaiting_evidence' ? 'text-amber-400' : 'text-emerald-400';
              return (
                <li key={e.id} className="text-slate-300">
                  <span className={`${dot} mr-1`}>●</span>
                  {nodeById.get(e.source)?.name ?? e.source.slice(0, 8)}
                  {' → '}<span className="text-amber-400">{e.name}</span>
                </li>
              );
            })}
          </ul>
        </Section>
      )}
    </div>
  );
}


interface EdgeProps {
  edge: GraphEdge | null;
  graph: FeedGraph | null;
}

export function EdgeInspector({ edge, graph }: EdgeProps) {
  if (!edge || !graph) return null;
  const nodeById = new Map(graph.nodes.map((n) => [n.id, n]));
  const sourceName = nodeById.get(edge.source)?.name ?? edge.source.slice(0, 8);
  const targetName = nodeById.get(edge.target)?.name ?? edge.target.slice(0, 8);
  const trustGroup = edge.trust_group ?? 'main';

  return (
    <div className="absolute bottom-4 left-4 z-10 w-72 max-h-96 overflow-y-auto rounded-lg border border-slate-700 bg-slate-900/95 px-4 py-3 text-sm shadow-xl backdrop-blur-sm">
      <div className="font-medium text-amber-400">{edge.name}</div>
      <div className="mt-0.5 text-xs text-slate-400">
        {sourceName} → {targetName}
      </div>

      {edge.fact && (
        <Section title="Факт">
          <p className="text-xs text-slate-300">{edge.fact}</p>
        </Section>
      )}

      <Section title="Характеристики">
        <Row
          label="Статус"
          value={
            <span className={TRUST_GROUP_COLOR[trustGroup] ?? 'text-slate-300'}>
              {TRUST_GROUP_LABEL[trustGroup] ?? trustGroup}
            </span>
          }
        />
        {edge.source_id && <Row label="Источник" value={edge.source_id} />}
        {edge.valid_at && <Row label="Актуален с" value={edge.valid_at.slice(0, 10)} />}
        {edge.invalid_at && <Row label="Устарел с" value={edge.invalid_at.slice(0, 10)} />}
        <Row label="UUID" value={<span className="font-mono text-[10px]">{edge.id}</span>} />
      </Section>

      {Object.keys(edge.attributes ?? {}).length > 0 && (
        <Section title="Дополнительно">
          {Object.entries(edge.attributes ?? {}).map(([k, v]) =>
            v === null || v === undefined || v === '' ? null : (
              <Row key={k} label={k} value={Array.isArray(v) ? v.join(', ') : String(v)} />
            ),
          )}
        </Section>
      )}
    </div>
  );
}
