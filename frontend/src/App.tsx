import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Chat } from './components/Chat';
import { FeedSelector } from './components/FeedSelector';
import { GraphFilter, EMPTY_FILTER, isFilterActive } from './components/GraphFilter';
import type { GraphFilterState } from './components/GraphFilter';
import { GraphView } from './components/GraphView';
import { EdgeInspector, NodeInspector } from './components/NodeInspector';
import { AddDocumentsModal } from './components/AddDocumentsModal';
import { ProcessModal } from './components/ProcessModal';
import { SourcesModal } from './components/SourcesModal';
import {
  addDocuments,
  chatWithFeeds,
  runCommand,
  getMultiFeedGraph,
  getJob,
  listConceptTypes,
  listFeeds,
  listLinkTypes,
  listProperties,
  startProcessing,
} from './api';
import type {
  ChatTurn,
  Citation,
  ConceptType,
  ConceptTypeLink,
  ConceptTypeProperty,
  DocumentInput,
  Feed,
  FeedGraph,
  GraphEdge,
  GraphNode,
  JobRecord,
  ProcessSelection,
} from './types';

export default function App() {
  const [feeds, setFeeds] = useState<Feed[]>([]);
  const [selectedFeedIds, setSelectedFeedIds] = useState<number[]>([]);
  const [graph, setGraph] = useState<FeedGraph | null>(null);
  const [graphLoading, setGraphLoading] = useState(false);
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null);
  const [chatHistory, setChatHistory] = useState<ChatTurn[]>([]);
  const [chatBusy, setChatBusy] = useState(false);
  const [hoverCitations, setHoverCitations] = useState<Citation[] | null>(null);
  const [job, setJob] = useState<JobRecord | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [conceptTypes, setConceptTypes] = useState<ConceptType[]>([]);
  const [linkTypes, setLinkTypes] = useState<ConceptTypeLink[]>([]);
  const [properties, setProperties] = useState<ConceptTypeProperty[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [addDocsOpen, setAddDocsOpen] = useState(false);
  const [addDocsLoading, setAddDocsLoading] = useState(false);
  const [sourcesOpen, setSourcesOpen] = useState(false);
  const [filterOpen, setFilterOpen] = useState(false);
  const [graphFilter, setGraphFilter] = useState<GraphFilterState>(EMPTY_FILTER);
  const pollRef = useRef<number | null>(null);

  useEffect(() => {
    listFeeds()
      .then((fs) => {
        setFeeds(fs);
        if (fs.length > 0) setSelectedFeedIds([fs[0].id]);
      })
      .catch((e) => setError(`Не удалось загрузить ленты: ${e.message}`));

    Promise.all([listConceptTypes(), listLinkTypes(), listProperties()])
      .then(([cts, ls, ps]) => {
        setConceptTypes(cts);
        setLinkTypes(ls);
        setProperties(ps);
      })
      .catch((e) => setError(`Не удалось загрузить онтологию: ${e.message}`));
  }, []);

  const loadGraph = useCallback(async (feedIds: number[]) => {
    if (feedIds.length === 0) {
      setGraph(null);
      return;
    }
    setGraphLoading(true);
    try {
      const g = await getMultiFeedGraph(feedIds);
      setGraph(g);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setGraphLoading(false);
    }
  }, []);

  useEffect(() => {
    setSelectedNode(null);
    setSelectedEdge(null);
    setChatHistory([]);
    setGraphFilter(EMPTY_FILTER);
    void loadGraph(selectedFeedIds);
  }, [selectedFeedIds, loadGraph]);

  const prevTrustGroupsRef = useRef<string[]>(EMPTY_FILTER.trustGroups);
  useEffect(() => {
    const prev = prevTrustGroupsRef.current;
    const next = graphFilter.trustGroups;
    const changed =
      prev.length !== next.length || prev.some((g, i) => g !== next[i]);
    if (changed) {
      setChatHistory([]);
      prevTrustGroupsRef.current = next;
    }
  }, [graphFilter.trustGroups]);

  const toggleFeed = (id: number) => {
    setSelectedFeedIds((prev) =>
      prev.includes(id) ? prev.filter((x) => x !== id) : [...prev, id],
    );
  };

  const filteredGraph = useMemo(() => {
    if (!graph) return null;
    const { sources, labels, nodeIds, trustGroups, dateFrom, dateTo, showCommunities } = graphFilter;
    if (
      sources === null && labels === null && nodeIds === null &&
      trustGroups.length === 0 && dateFrom === null && dateTo === null &&
      !showCommunities
    ) return graph;

    let nodes = graph.nodes;
    let edges = graph.edges;

    if (!showCommunities) {
      nodes = nodes.filter((n) => !n.is_community);
      edges = edges.filter((e) => !e.is_member_edge);
    }

    if (labels !== null) {
      nodes = nodes.filter((n) => labels.has(n.label ?? ''));
      const kept = new Set(nodes.map((n) => n.id));
      edges = edges.filter((e) => kept.has(e.source) && kept.has(e.target));
    }

    if (nodeIds !== null) {
      const neighbourIds = new Set<string>();
      for (const e of edges) {
        if (nodeIds.has(e.source)) neighbourIds.add(e.target);
        if (nodeIds.has(e.target)) neighbourIds.add(e.source);
      }
      const visible = new Set([...nodeIds, ...neighbourIds]);
      nodes = nodes.filter((n) => visible.has(n.id));
      edges = edges.filter((e) => nodeIds.has(e.source) || nodeIds.has(e.target));
    }

    if (sources !== null) {
      edges = edges.filter((e) => sources.has(e.source_id ?? ''));
    }

    if (trustGroups.length > 0 || dateFrom !== null || dateTo !== null) {
      const allowed = trustGroups.length > 0 ? new Set(trustGroups) : null;
      edges = edges.filter((e) => {
        if (allowed && !allowed.has(e.trust_group ?? 'main')) return false;
        if ((dateFrom !== null || dateTo !== null) && e.valid_at) {
          const d = e.valid_at.slice(0, 10);
          if (dateFrom !== null && d < dateFrom) return false;
          if (dateTo !== null && d > dateTo) return false;
        }
        return true;
      });
      const visibleNodes = new Set(edges.flatMap((e) => [e.source, e.target]));
      nodes = nodes.filter((n) => visibleNodes.has(n.id));
    }

    return { ...graph, nodes, edges };
  }, [graph, graphFilter]);

  useEffect(() => {
    return () => {
      if (pollRef.current !== null) window.clearInterval(pollRef.current);
    };
  }, []);

  const singleFeedId = selectedFeedIds.length === 1 ? selectedFeedIds[0] : null;

  const handleProcess = (selection: ProcessSelection) => {
    if (singleFeedId === null) return;
    setModalOpen(false);
    setError(null);
    void runProcess(singleFeedId, selection);
  };

  const handleAddDocs = async (docs: DocumentInput[]) => {
    if (singleFeedId === null) return;
    setAddDocsLoading(true);
    try {
      await addDocuments(singleFeedId, docs);
      setAddDocsOpen(false);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setAddDocsLoading(false);
    }
  };

  const handleAddAndProcess = async (docs: DocumentInput[]) => {
    if (singleFeedId === null) return;
    setAddDocsLoading(true);
    setError(null);
    try {
      const created = await addDocuments(singleFeedId, docs);
      setAddDocsOpen(false);
      const feed = feeds.find((f) => f.id === singleFeedId);
      if (!feed) return;
      void runProcess(singleFeedId, {
        onlyNew: false,
        conceptTypeIds: feed.selected_concept_type_ids,
        linkTypeIds: feed.selected_link_type_ids,
        propertyIds: feed.selected_property_ids,
        documentIds: created.map((d) => d.id),
      });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setAddDocsLoading(false);
    }
  };

  const runProcess = async (feedId: number, selection: ProcessSelection) => {
    try {
      const { job_id } = await startProcessing(feedId, {
        onlyNew: selection.onlyNew,
        documentIds: selection.documentIds,
        conceptTypeIds: selection.conceptTypeIds,
        linkTypeIds: selection.linkTypeIds,
        propertyIds: selection.propertyIds,
      });
      pollRef.current = window.setInterval(async () => {
        try {
          const record = await getJob(job_id);
          setJob(record);
          if (record.status === 'succeeded' || record.status === 'failed') {
            if (pollRef.current !== null) {
              window.clearInterval(pollRef.current);
              pollRef.current = null;
            }
            if (record.status === 'succeeded') {
              await loadGraph(selectedFeedIds);
            }
            if (record.status === 'failed' && record.errors.length) {
              setError(record.errors.join('\n'));
            }
          }
        } catch (e) {
          setError((e as Error).message);
        }
      }, 1500);
    } catch (e) {
      const msg = (e as Error).message;
      if (msg.includes('400')) {
        setError('Нет новых документов для обработки.');
      } else {
        setError(msg);
      }
    }
  };

  const handleSend = async (message: string) => {
    if (selectedFeedIds.length === 0) return;
    const userTurn: ChatTurn = { role: 'user', content: message };
    setChatHistory((h) => [...h, userTurn]);
    setChatBusy(true);
    try {
      if (message.startsWith('/')) {
        const resp = await runCommand(message, selectedFeedIds);
        setChatHistory((h) => [
          ...h,
          { role: 'assistant', content: resp.result },
        ]);
        const cmd = message.slice(1).split(/\s/)[0].toLowerCase();
        if (['alias', 'merge', 'unmerge', 'link'].includes(cmd) && selectedFeedIds.length > 0) {
          const g = await getMultiFeedGraph(selectedFeedIds);
          setGraph(g);
          setSelectedNode(null);
        }
      } else {
        const resp = await chatWithFeeds(selectedFeedIds, message, [...chatHistory, userTurn], graphFilter.trustGroups, graphFilter.dateFrom, graphFilter.dateTo);
        setChatHistory((h) => [
          ...h,
          { role: 'assistant', content: resp.answer, citations: resp.citations },
        ]);
      }
    } catch (e) {
      setChatHistory((h) => [
        ...h,
        { role: 'assistant', content: `Ошибка: ${(e as Error).message}` },
      ]);
    } finally {
      setChatBusy(false);
    }
  };

  const { highlightedNodeIds, highlightedEdgeIds } = useMemo(() => {
    const nodes = new Set<string>();
    const edges = new Set<string>();
    if (hoverCitations) {
      for (const c of hoverCitations) {
        if (c.kind === 'node') nodes.add(c.id);
        else {
          edges.add(c.id);
          nodes.add(c.source_id);
          nodes.add(c.target_id);
        }
      }
    }
    return { highlightedNodeIds: nodes, highlightedEdgeIds: edges };
  }, [hoverCitations]);

  const isProcessing =
    job?.status === 'pending' || job?.status === 'running';
  const jobStatus = job
    ? `${job.status}${
        job.summary && 'documents_processed' in job.summary
          ? ` · ${job.summary.documents_processed}/${job.document_ids.length} док.`
          : ''
      }`
    : null;

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-slate-950">
      <FeedSelector
        feeds={feeds}
        selectedFeedIds={selectedFeedIds}
        onToggle={toggleFeed}
        onSelectAll={() => setSelectedFeedIds(feeds.map((f) => f.id))}
        onDeselectAll={() => setSelectedFeedIds([])}
        onProcess={() => setModalOpen(true)}
        onAddDocuments={() => setAddDocsOpen(true)}
        onSources={() => setSourcesOpen(true)}
        isProcessing={isProcessing}
        jobStatus={jobStatus}
      />
      {sourcesOpen && <SourcesModal onClose={() => setSourcesOpen(false)} />}
      {addDocsOpen && singleFeedId !== null && (() => {
        const feed = feeds.find((f) => f.id === singleFeedId);
        if (!feed) return null;
        return (
          <AddDocumentsModal
            feed={feed}
            loading={addDocsLoading}
            onCancel={() => setAddDocsOpen(false)}
            onAdd={(docs) => void handleAddDocs(docs)}
            onAddAndProcess={(docs) => void handleAddAndProcess(docs)}
          />
        );
      })()}
      {modalOpen && singleFeedId !== null && (() => {
        const feed = feeds.find((f) => f.id === singleFeedId);
        if (!feed) return null;
        return (
          <ProcessModal
            key={feed.id}
            feed={feed}
            conceptTypes={conceptTypes}
            links={linkTypes}
            properties={properties}
            onCancel={() => setModalOpen(false)}
            onSubmit={handleProcess}
          />
        );
      })()}
      <main className="flex flex-1 flex-col">
        {error && (
          <div
            onClick={() => setError(null)}
            className="cursor-pointer border-b border-red-700 bg-red-900/40 px-4 py-2 text-xs text-red-200"
          >
            {error} · клик чтобы скрыть
          </div>
        )}
        <div className="flex flex-1 overflow-hidden">
          <div className="flex flex-1 flex-col min-w-0">
            <div className="flex items-center justify-between border-b border-slate-800 bg-slate-900 px-4 py-2 text-xs text-slate-400">
              <span>
                {graphLoading
                  ? 'Загрузка графа…'
                  : filteredGraph
                  ? `узлов: ${filteredGraph.nodes.length}${graph && filteredGraph.nodes.length !== graph.nodes.length ? `/${graph.nodes.length}` : ''} · связей: ${filteredGraph.edges.length}${graph && filteredGraph.edges.length !== graph.edges.length ? `/${graph.edges.length}` : ''}`
                  : 'Выберите ленты слева'}
              </span>
              {graph && (
                <button
                  onClick={() => setFilterOpen((v) => !v)}
                  className={`rounded px-2 py-0.5 transition ${
                    filterOpen
                      ? 'bg-slate-700 text-slate-200'
                      : 'hover:bg-slate-800 text-slate-400'
                  } ${isFilterActive(graphFilter) ? 'text-amber-400' : ''}`}
                >
                  Фильтры{isFilterActive(graphFilter) ? ' ●' : ''}
                </button>
              )}
            </div>
            <div className="relative flex flex-1 overflow-hidden">
              {filterOpen && (
                <div className="absolute top-0 left-0 right-0 z-20 shadow-xl">
                  <GraphFilter
                    graph={graph}
                    filter={graphFilter}
                    onFilterChange={setGraphFilter}
                  />
                </div>
              )}
              <div className="flex-1">
                <GraphView
                  graph={filteredGraph}
                  highlightedNodeIds={highlightedNodeIds}
                  highlightedEdgeIds={highlightedEdgeIds}
                  selectedNodeId={selectedNode?.id ?? null}
                  onSelectNode={(n) => { setSelectedNode(n); setSelectedEdge(null); }}
                  onSelectEdge={(e) => { setSelectedEdge(e); setSelectedNode(null); }}
                />
              </div>
              {selectedNode && <NodeInspector node={selectedNode} graph={filteredGraph} />}
              {selectedEdge && <EdgeInspector edge={selectedEdge} graph={filteredGraph} />}
            </div>
          </div>
          <Chat
            disabled={selectedFeedIds.length === 0}
            history={chatHistory}
            onSend={handleSend}
            onCitationHover={setHoverCitations}
            isAsking={chatBusy}
          />
        </div>
      </main>
    </div>
  );
}
