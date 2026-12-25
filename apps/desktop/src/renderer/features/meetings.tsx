import type { Meeting, SearchResult } from '@contracts';
import { useDeferredValue, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Empty, Input } from '@/components/ui';
import { clock, dateTime, minutes } from '@/lib/format';
import { useEngine } from '@/lib/store';
import { MeetingPage } from './meeting';

export function MeetingRow({
  meeting,
  onOpen,
}: {
  meeting: Meeting;
  onOpen: (id: number) => void;
}) {
  const { t, i18n } = useTranslation();
  return (
    <li>
      <button
        type="button"
        className="w-full rounded-lg px-3 py-3 text-left hover:bg-background"
        onClick={() => {
          onOpen(meeting.id);
        }}
      >
        <span className="block font-medium">{meeting.title || t('meetings.untitled')}</span>
        <span className="text-muted">
          {dateTime(meeting.started_at, i18n.language)}
          {meeting.ended_at && ` · ${t('meetings.minutes', { count: minutes(meeting) })}`}
          {meeting.notes_state !== 'none' && ` · ${t(`notesState.${meeting.notes_state}`)}`}
        </span>
      </button>
    </li>
  );
}

function Results({ words, onOpen }: { words: string; onOpen: (id: number, line: number) => void }) {
  const { t, i18n } = useTranslation();
  const { value } = useEngine<SearchResult[]>(`/search?words=${encodeURIComponent(words)}`);
  if (!value) return null;
  if (value.length === 0) return <Empty>{t('meetings.nothingFound')}</Empty>;
  return (
    <ul className="flex flex-col">
      {value.map(({ meeting, segment }) => (
        <li key={segment.id}>
          <button
            type="button"
            className="w-full rounded-lg px-3 py-3 text-left hover:bg-surface"
            onClick={() => {
              onOpen(meeting.id, segment.id);
            }}
          >
            <span className="block" lang={segment.language}>
              {segment.text}
            </span>
            <span className="text-muted">
              {meeting.title || t('meetings.untitled')} ·{' '}
              {dateTime(meeting.started_at, i18n.language)} · {clock(segment.start_ms)}
            </span>
          </button>
        </li>
      ))}
    </ul>
  );
}

export interface OpenMeeting {
  id: number;
  line?: number;
}

export function Meetings({
  open,
  onOpen,
}: {
  open: OpenMeeting | null;
  onOpen: (meeting: OpenMeeting | null) => void;
}) {
  const { t } = useTranslation();
  const [words, setWords] = useState('');
  const searched = useDeferredValue(words.trim());
  const { value: meetings } = useEngine<Meeting[]>('/meetings');

  if (open) {
    return (
      <MeetingPage
        key={open.id}
        id={open.id}
        line={open.line}
        onClose={() => {
          onOpen(null);
        }}
      />
    );
  }
  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-4">
      <h1 className="text-2xl font-semibold">{t('nav.meetings')}</h1>
      {meetings?.length === 0 && <Empty>{t('empty.meetings')}</Empty>}
      {meetings && meetings.length > 0 && (
        <>
          <Input
            type="search"
            label={t('meetings.search')}
            value={words}
            onChange={({ target }) => {
              setWords(target.value);
            }}
          />
          {searched ? (
            <Results
              words={searched}
              onOpen={(id, line) => {
                onOpen({ id, line });
              }}
            />
          ) : (
            <ul className="flex flex-col divide-y divide-border rounded-xl border border-border bg-surface">
              {meetings.map((meeting) => (
                <MeetingRow
                  key={meeting.id}
                  meeting={meeting}
                  onOpen={(id) => {
                    onOpen({ id });
                  }}
                />
              ))}
            </ul>
          )}
        </>
      )}
    </div>
  );
}
