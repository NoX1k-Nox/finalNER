import { useEffect, useRef, useState } from 'react';
import type { ChatTurn, Citation } from '../types';

interface Props {
  disabled: boolean;
  history: ChatTurn[];
  onSend: (message: string) => Promise<void>;
  onCitationHover: (citations: Citation[] | null) => void;
  isAsking: boolean;
}

const COMMANDS = [
  { cmd: '/help',        hint: 'список доступных команд',                   template: '/help' },
  { cmd: '/alias',       hint: '<алиас> = <каноническое имя>',              template: '/alias  = ' },
  { cmd: '/aliases',     hint: '<имя> — показать алиасы узла',              template: '/aliases ' },
  { cmd: '/unmerge',     hint: '<алиас> from <имя> — отделить алиас',       template: '/unmerge  from ' },
  { cmd: '/merge',       hint: '<имя1> | <имя2> — объединить два узла',     template: '/merge  | ' },
  { cmd: '/link',        hint: '<узел1> -> <связь> -> <узел2>',             template: '/link  ->  -> ' },
  { cmd: '/communities', hint: 'пересобрать кластеры',                      template: '/communities' },
] as const;

function CommandPalette({
  query,
  activeIdx,
  onSelect,
}: {
  query: string;
  activeIdx: number;
  onSelect: (template: string) => void;
}) {
  const lower = query.toLowerCase();
  const filtered = COMMANDS.filter((c) => c.cmd.startsWith(lower));
  if (filtered.length === 0) return null;

  return (
    <div className="absolute bottom-full left-0 right-0 mb-1 rounded border border-slate-700 bg-slate-900 shadow-xl z-20 overflow-hidden">
      {filtered.map((c, i) => (
        <button
          key={c.cmd}
          onMouseDown={(e) => {
            e.preventDefault();
            onSelect(c.template);
          }}
          className={`flex w-full items-baseline gap-2 px-3 py-1.5 text-left transition-colors ${
            i === activeIdx % filtered.length
              ? 'bg-slate-700'
              : 'hover:bg-slate-800'
          }`}
        >
          <span className="font-mono text-sm text-blue-400 shrink-0">{c.cmd}</span>
          <span className="text-xs text-slate-400 truncate">{c.hint}</span>
        </button>
      ))}
    </div>
  );
}

export function Chat({ disabled, history, onSend, onCitationHover, isAsking }: Props) {
  const [draft, setDraft] = useState('');
  const [paletteActive, setPaletteActive] = useState(false);
  const [paletteIdx, setPaletteIdx] = useState(0);
  const scrollRef = useRef<HTMLDivElement | null>(null);
  const textareaRef = useRef<HTMLTextAreaElement | null>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' });
  }, [history.length, isAsking]);

  useEffect(() => {
    if (draft.startsWith('/') && !draft.includes(' ')) {
      setPaletteActive(true);
      setPaletteIdx(0);
    } else {
      setPaletteActive(false);
    }
  }, [draft]);

  const visibleCommands = COMMANDS.filter((c) =>
    c.cmd.startsWith(draft.toLowerCase()),
  );

  const submit = async () => {
    const msg = draft.trim();
    if (!msg || disabled || isAsking) return;
    setDraft('');
    setPaletteActive(false);
    await onSend(msg);
  };

  const handleKeyDown = (e: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (paletteActive && visibleCommands.length > 0) {
      if (e.key === 'ArrowDown') {
        e.preventDefault();
        setPaletteIdx((i) => (i + 1) % visibleCommands.length);
        return;
      }
      if (e.key === 'ArrowUp') {
        e.preventDefault();
        setPaletteIdx((i) => (i - 1 + visibleCommands.length) % visibleCommands.length);
        return;
      }
      if (e.key === 'Tab' || (e.key === 'Enter' && paletteActive)) {
        e.preventDefault();
        const selected = visibleCommands[paletteIdx % visibleCommands.length];
        if (selected) {
          setDraft(selected.template);
          setPaletteActive(false);
          setTimeout(() => {
            const ta = textareaRef.current;
            if (!ta) return;
            const pos = selected.template.indexOf('  ');
            if (pos !== -1) {
              ta.setSelectionRange(pos, pos + 2);
            } else {
              ta.setSelectionRange(selected.template.length, selected.template.length);
            }
            ta.focus();
          }, 0);
        }
        return;
      }
      if (e.key === 'Escape') {
        setPaletteActive(false);
        return;
      }
    }
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault();
      void submit();
    }
  };

  return (
    <section className="flex h-full w-[28rem] flex-col border-l border-slate-800 bg-slate-900">
      <div className="border-b border-slate-800 px-4 py-3 space-y-2">
        <div className="text-sm font-semibold text-slate-100">Чат с графом</div>
        <div className="text-xs text-slate-400">
          {disabled
            ? 'Выберите ленты, чтобы задавать вопросы'
            : 'Ответы строятся по узлам и фактам выбранных лент'}
        </div>
      </div>
      <div ref={scrollRef} className="flex-1 space-y-3 overflow-auto px-4 py-3 text-sm">
        {history.length === 0 && (
          <div className="text-xs text-slate-500">
            Примеры вопросов: «Кто работает в ВТБ?», «Где штаб-квартира Газпрома?»
          </div>
        )}
        {history.map((turn, i) => (
          <ChatBubble key={i} turn={turn} onCitationHover={onCitationHover} />
        ))}
        {isAsking && (
          <div className="text-xs text-slate-500">Ассистент думает…</div>
        )}
      </div>
      <div className="border-t border-slate-800 p-3">
        <div className="relative flex gap-2">
          {paletteActive && (
            <CommandPalette
              query={draft}
              activeIdx={paletteIdx}
              onSelect={(template) => {
                setDraft(template);
                setPaletteActive(false);
                setTimeout(() => {
                  const ta = textareaRef.current;
                  if (!ta) return;
                  const pos = template.indexOf('  ');
                  if (pos !== -1) {
                    ta.setSelectionRange(pos, pos + 2);
                  } else {
                    ta.setSelectionRange(template.length, template.length);
                  }
                  ta.focus();
                }, 0);
              }}
            />
          )}
          <textarea
            ref={textareaRef}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={handleKeyDown}
            disabled={disabled || isAsking}
            placeholder="Задайте вопрос или введите /команду…"
            rows={2}
            className="flex-1 resize-none rounded border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-blue-500 focus:outline-none disabled:opacity-50"
          />
          <button
            onClick={submit}
            disabled={disabled || isAsking || !draft.trim()}
            className="rounded bg-blue-600 px-3 py-2 text-sm font-medium text-white shadow transition hover:bg-blue-500 disabled:cursor-not-allowed disabled:bg-slate-700 disabled:text-slate-500"
          >
            Отправить
          </button>
        </div>
      </div>
    </section>
  );
}

const TRUST_BADGE: Record<string, { label: string; cls: string }> = {
  main:               { label: '✓',  cls: 'bg-green-500/20 text-green-300' },
  awaiting_evidence:  { label: '?',  cls: 'bg-yellow-500/20 text-yellow-300' },
  quarantine:         { label: '!',  cls: 'bg-red-500/20 text-red-300' },
};

function CitationChip({
  idx,
  citation,
  showTrustBadge,
  onCitationHover,
}: {
  idx: number;
  citation: Citation | null;
  showTrustBadge: boolean;
  onCitationHover: (citations: Citation[] | null) => void;
}) {
  const trustGroup =
    citation?.kind === 'edge' ? (citation.trust_group ?? 'main') : null;
  const badge = showTrustBadge && trustGroup ? TRUST_BADGE[trustGroup] ?? TRUST_BADGE.main : null;

  return (
    <span className="inline-flex items-baseline gap-0.5">
      <span
        onMouseEnter={() => citation && onCitationHover([citation])}
        onMouseLeave={() => onCitationHover(null)}
        className="mx-0.5 cursor-help rounded bg-amber-400/20 px-1 text-xs font-medium text-amber-200 hover:bg-amber-400/40"
      >
        #{idx}
      </span>
      {badge && (
        <span className={`rounded px-1 text-xs font-medium ${badge.cls}`}>
          {badge.label}
        </span>
      )}
    </span>
  );
}

function ChatBubble({
  turn,
  onCitationHover,
}: {
  turn: ChatTurn;
  onCitationHover: (citations: Citation[] | null) => void;
}) {
  const isUser = turn.role === 'user';
  const citationByIdx = new Map((turn.citations ?? []).map((c) => [c.index, c]));

  const trustGroups = new Set(
    (turn.citations ?? [])
      .filter((c) => c.kind === 'edge')
      .map((c) => (c as { trust_group?: string | null }).trust_group ?? 'main'),
  );
  const showTrustBadges = trustGroups.size > 1;

  const cleanContent = turn.content.replace(
    /\[ПОДТВЕРЖДЕНО\]|\[ОЖИДАЕТ ПОДТВЕРЖДЕНИЯ\]|\[КАРАНТИН — СПОРНЫЙ ФАКТ\]/g,
    '',
  );
  const segments: (string | { idx: number })[] = [];
  let lastEnd = 0;
  for (const match of cleanContent.matchAll(/\[#(\d+)\]|(?<!\w)#(\d+)/g)) {
    const start = match.index ?? 0;
    if (start > lastEnd) segments.push(cleanContent.slice(lastEnd, start));
    segments.push({ idx: Number(match[1] ?? match[2]) });
    lastEnd = start + match[0].length;
  }
  if (lastEnd < cleanContent.length) segments.push(cleanContent.slice(lastEnd));

  return (
    <div className={isUser ? 'text-right' : 'text-left'}>
      <div
        className={`inline-block max-w-full rounded-lg px-3 py-2 ${
          isUser ? 'bg-blue-600 text-white' : 'bg-slate-800 text-slate-100'
        }`}
      >
        <div className="whitespace-pre-wrap break-words">
          {segments.map((s, i) =>
            typeof s === 'string' ? (
              <span key={i}>{s}</span>
            ) : (
              <CitationChip
                key={i}
                idx={s.idx}
                citation={citationByIdx.get(s.idx) ?? null}
                showTrustBadge={showTrustBadges}
                onCitationHover={onCitationHover}
              />
            ),
          )}
        </div>
        {turn.citations && turn.citations.length > 0 && (
          <div className="mt-2 space-y-0.5 border-t border-white/10 pt-2 text-xs">
            {turn.citations.slice(0, 8).map((c) => (
              <div
                key={c.index}
                onMouseEnter={() => onCitationHover([c])}
                onMouseLeave={() => onCitationHover(null)}
                className="cursor-help text-amber-200/80 hover:text-amber-100"
              >
                <span className="font-mono">#{c.index}</span>{' '}
                {c.kind === 'node' ? (
                  <>
                    <span className="text-slate-400">узел</span>{' '}
                    <span className="font-medium">{c.name}</span>
                    {c.label && <span className="text-slate-500"> ({c.label})</span>}
                  </>
                ) : (
                  <>
                    <span className="text-slate-400">{c.name}</span>:{' '}
                    <span className="text-slate-300">{c.fact}</span>
                  </>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
