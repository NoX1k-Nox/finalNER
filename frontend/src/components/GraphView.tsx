import { useEffect, useMemo, useRef, useState } from 'react';
import ForceGraph2D, { type ForceGraphMethods } from 'react-force-graph-2d';
import type { FeedGraph, GraphEdge, GraphNode } from '../types';
import { colorForLabel } from '../colors';

interface Props {
  graph: FeedGraph | null;
  highlightedNodeIds: Set<string>;
  highlightedEdgeIds: Set<string>;
  selectedNodeId: string | null;
  onSelectNode: (node: GraphNode | null) => void;
  onSelectEdge: (edge: GraphEdge | null) => void;
}

interface RFGNode extends GraphNode {
  __color: string;
  __highlighted: boolean;
}

interface RFGEdge extends Omit<GraphEdge, 'source' | 'target'> {
  source: string;
  target: string;
  __highlighted: boolean;
}

const COMMUNITY_FILL = 'rgba(45, 212, 191, 0.08)';
const COMMUNITY_STROKE = '#2DD4BF';
const COMMUNITY_RADIUS = 18;
const ENTITY_RADIUS_DEFAULT = 5;
const ENTITY_RADIUS_ACTIVE = 7;

export function GraphView({
  graph,
  highlightedNodeIds,
  highlightedEdgeIds,
  selectedNodeId,
  onSelectNode,
  onSelectEdge,
}: Props) {
  const fgRef = useRef<ForceGraphMethods<RFGNode, RFGEdge> | undefined>(undefined);
  const containerRef = useRef<HTMLDivElement | null>(null);
  const [dims, setDims] = useState<{ w: number; h: number }>({ w: 0, h: 0 });

  const data = useMemo(() => {
    if (!graph) return { nodes: [] as RFGNode[], links: [] as RFGEdge[] };
    const nodes: RFGNode[] = graph.nodes.map((n) => ({
      ...n,
      __color: colorForLabel(n.label),
      __highlighted: highlightedNodeIds.has(n.id),
    }));
    const validIds = new Set(nodes.map((n) => n.id));
    const links: RFGEdge[] = graph.edges
      .filter((e) => validIds.has(e.source) && validIds.has(e.target))
      .map((e) => ({ ...e, __highlighted: highlightedEdgeIds.has(e.id) }));
    return { nodes, links };
  }, [graph, highlightedNodeIds, highlightedEdgeIds]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el) return;
    const obs = new ResizeObserver((entries) => {
      const { width, height } = entries[0].contentRect;
      setDims({ w: width, h: height });
    });
    obs.observe(el);
    return () => obs.disconnect();
  }, []);

  useEffect(() => {
    if (!fgRef.current || data.nodes.length === 0) return;
    setTimeout(() => fgRef.current?.zoomToFit(400, 60), 200);
  }, [graph?.feed_ids?.join(','), data.nodes.length]);

  return (
    <div ref={containerRef} className="relative h-full w-full bg-slate-950">
      {!graph || graph.nodes.length === 0 ? (
        <div className="flex h-full w-full items-center justify-center text-sm text-slate-500">
          {graph
            ? 'В графе пока нет узлов для этой ленты. Нажмите «Обработать новые документы».'
            : 'Выберите ленту слева'}
        </div>
      ) : (
        <ForceGraph2D
          ref={fgRef}
          width={dims.w || undefined}
          height={dims.h || undefined}
          graphData={data}
          backgroundColor="#020617"
          nodeRelSize={6}
          linkCanvasObjectMode={() => 'replace'}
          linkCanvasObject={(link, ctx) => {
            const l = link as any as RFGEdge;
            const srcPos = (link as any).source as { x?: number; y?: number } | null;
            const tgtPos = (link as any).target as { x?: number; y?: number } | null;
            if (!srcPos || !tgtPos || srcPos.x == null || tgtPos.x == null) return;
            const sx = srcPos.x;
            const sy = srcPos.y ?? 0;
            const tx = tgtPos.x;
            const ty = tgtPos.y ?? 0;

            ctx.beginPath();
            ctx.moveTo(sx, sy);
            ctx.lineTo(tx, ty);

            if (l.is_member_edge) {
              ctx.setLineDash([3, 5]);
              ctx.strokeStyle = 'rgba(45, 212, 191, 0.25)';
              ctx.lineWidth = 0.8;
            } else if (l.__highlighted) {
              ctx.setLineDash([]);
              ctx.strokeStyle = 'rgba(250, 204, 21, 0.95)';
              ctx.lineWidth = 2.5;
            } else {
              ctx.setLineDash([]);
              const g = l.trust_group ?? 'main';
              if (g === 'quarantine') ctx.strokeStyle = 'rgba(248, 113, 113, 0.65)';
              else if (g === 'awaiting_evidence') ctx.strokeStyle = 'rgba(251, 191, 36, 0.55)';
              else ctx.strokeStyle = 'rgba(148, 163, 184, 0.45)';
              ctx.lineWidth = 1;
            }
            ctx.stroke();
            ctx.setLineDash([]);

            if (!l.is_member_edge) {
              const dx = tx - sx;
              const dy = ty - sy;
              const len = Math.sqrt(dx * dx + dy * dy);
              if (len < 1) return;
              const ux = dx / len;
              const uy = dy / len;
              const arrowLen = 4;
              const arrowAngle = 0.45;
              const ax = tx - ux * arrowLen;
              const ay = ty - uy * arrowLen;
              const angle = Math.atan2(uy, ux);
              ctx.beginPath();
              ctx.moveTo(tx, ty);
              ctx.lineTo(
                ax - arrowLen * 0.5 * Math.cos(angle - arrowAngle),
                ay - arrowLen * 0.5 * Math.sin(angle - arrowAngle),
              );
              ctx.lineTo(
                ax - arrowLen * 0.5 * Math.cos(angle + arrowAngle),
                ay - arrowLen * 0.5 * Math.sin(angle + arrowAngle),
              );
              ctx.closePath();
              ctx.fillStyle = ctx.strokeStyle as string;
              ctx.fill();
            }
          }}
          nodeCanvasObject={(node, ctx, globalScale) => {
            const n = node as RFGNode & { x: number; y: number };
            const isSelected = n.id === selectedNodeId;
            const isHighlighted = n.__highlighted;

            if (n.is_community) {
              const r = COMMUNITY_RADIUS;
              ctx.beginPath();
              ctx.arc(n.x, n.y, r, 0, 2 * Math.PI);
              ctx.fillStyle = isSelected
                ? 'rgba(45, 212, 191, 0.18)'
                : COMMUNITY_FILL;
              ctx.fill();

              ctx.setLineDash([4, 3]);
              ctx.strokeStyle = isSelected ? '#5eead4' : COMMUNITY_STROKE;
              ctx.lineWidth = isSelected ? 2 : 1.2;
              ctx.stroke();
              ctx.setLineDash([]);

              const memberCount = n.attributes?.member_count as number | undefined;
              if (memberCount) {
                const badgeR = 7;
                ctx.beginPath();
                ctx.arc(n.x + r - 3, n.y - r + 3, badgeR, 0, 2 * Math.PI);
                ctx.fillStyle = COMMUNITY_STROKE;
                ctx.fill();
                ctx.fillStyle = '#020617';
                ctx.font = `bold ${Math.max(7 / globalScale, 5)}px sans-serif`;
                ctx.textAlign = 'center';
                ctx.textBaseline = 'middle';
                ctx.fillText(String(memberCount), n.x + r - 3, n.y - r + 3);
              }

              const fontSize = Math.max(11 / globalScale, 5);
              ctx.font = `600 ${fontSize}px sans-serif`;
              ctx.textAlign = 'center';
              ctx.textBaseline = 'top';
              ctx.fillStyle = '#5eead4';
              const label = n.name.length > 22 ? n.name.slice(0, 20) + '…' : n.name;
              ctx.fillText(label, n.x, n.y + r + 2);
            } else {
              const radius =
                isSelected || isHighlighted ? ENTITY_RADIUS_ACTIVE : ENTITY_RADIUS_DEFAULT;
              ctx.beginPath();
              ctx.arc(n.x, n.y, radius, 0, 2 * Math.PI);
              ctx.fillStyle = n.__color;
              ctx.fill();

              if (isSelected) {
                ctx.strokeStyle = '#fff';
                ctx.lineWidth = 2;
                ctx.stroke();
              } else if (isHighlighted) {
                ctx.strokeStyle = '#fde047';
                ctx.lineWidth = 2;
                ctx.stroke();
              }

              const fontSize = Math.max(10 / globalScale, 4);
              ctx.font = `${fontSize}px sans-serif`;
              ctx.textAlign = 'center';
              ctx.textBaseline = 'top';
              ctx.fillStyle = '#e2e8f0';
              ctx.fillText(n.name || '', n.x, n.y + radius + 1);
            }
          }}
          nodePointerAreaPaint={(node, color, ctx) => {
            const n = node as RFGNode & { x: number; y: number };
            const r = n.is_community ? COMMUNITY_RADIUS : ENTITY_RADIUS_DEFAULT;
            ctx.beginPath();
            ctx.arc(n.x, n.y, r, 0, 2 * Math.PI);
            ctx.fillStyle = color;
            ctx.fill();
          }}
          onNodeClick={(node) => {
            onSelectEdge(null);
            onSelectNode(node as RFGNode);
            const n = node as RFGNode & { x: number; y: number };
            fgRef.current?.centerAt(n.x, n.y, 600);
            fgRef.current?.zoom(2, 600);
          }}
          onLinkClick={(link) => {
            const l = link as RFGEdge & { source: string | RFGNode; target: string | RFGNode };
            if ((l as RFGEdge).is_member_edge) return;
            const sourceId = typeof l.source === 'string' ? l.source : (l.source as RFGNode).id;
            const targetId = typeof l.target === 'string' ? l.target : (l.target as RFGNode).id;
            onSelectNode(null);
            onSelectEdge({ ...l, source: sourceId, target: targetId });
          }}
          onBackgroundClick={() => { onSelectNode(null); onSelectEdge(null); }}
        />
      )}
    </div>
  );
}
