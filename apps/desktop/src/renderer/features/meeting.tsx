import type { Meeting, MeetingDetail, NoteItem, Notes, Segment, Person } from '@contracts';
import { ArrowLeft } from 'lucide-react';
import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Button, Confirm, Input, Message, Progress, Select } from '@/components/ui';
import { clock, dateTime } from '@/lib/format';
import { clientName, ownerName } from '@/lib/people';
import { engine, refresh, useEngine, useStore } from '@/lib/store';
import { FeatureDownload } from './downloads';

type Language = 'bn' | 'en';
const KINDS = ['decision', 'action', 'next_step', 'question', 'risk', 'key_point'] as const;

function lineId(segment: number): string {
  return `line-${segment}`;
}

/** Move to the words that prove a note. */
function showLine(segment: number): void {
  const element = document.getElementById(lineId(segment));
  element?.scrollIntoView({ block: 'center' });
  element?.focus();
}

function NotesProgress({ meeting }: { meeting: Meeting }) {
  const { t } = useTranslation();
  const progress = useStore((state) => state.notes[meeting.id]);
  const label = t(`notesStep.${progress?.step ?? 'starting'}`);
  return (
    <div className="flex flex-col gap-2">
      <p role="status">{label}</p>
      <Progress label={label} done={progress?.done ?? 0} total={progress?.total ?? 1} />
      <p className="text-muted">{t('notes.transcriptReady')}</p>
    </div>
  );
}

function Item({ item, speakers }: { item: NoteItem; speakers: Person[] }) {
  const { t } = useTranslation();
  const extra = [item.owner && ownerName(item.owner, speakers, t), item.deadline]
    .filter(Boolean)
    .join(' · ');
  return (
    <li className="flex flex-col items-start">
      <span>{item.text}</span>
      <span className="flex flex-wrap items-center gap-x-3 text-muted">
        {extra}
        {item.check && <strong className="font-medium text-danger">{t('notes.check')}</strong>}
        {item.evidence[0] !== undefined && (
          <button
            type="button"
            className="text-accent hover:underline"
            onClick={() => {
              showLine(item.evidence[0] as number);
            }}
          >
            {t('notes.evidence')}
          </button>
        )}
      </span>
    </li>
  );
}

function NotesView({
  notes,
  language,
  speakers,
}: {
  notes: Notes;
  language: Language;
  speakers: Person[];
}) {
  const { t } = useTranslation();
  return (
    <div lang={language} className="flex flex-col gap-5">
      {notes.incomplete && <Message problem>{t('notes.incomplete')}</Message>}
      <section>
        <h2 className="mb-1 font-semibold">{t('notes.summary')}</h2>
        <p>{notes.summary}</p>
        {notes.check_summary && <p className="text-danger">{t('notes.check')}</p>}
      </section>
      {KINDS.map((kind) => {
        const items = notes.items.filter((item) => item.kind === kind);
        if (items.length === 0) return null;
        return (
          <section key={kind}>
            <h2 className="mb-1 font-semibold">{t(`noteKind.${kind}`)}</h2>
            <ul className="flex flex-col gap-3">
              {items.map((item, index) => (
                <Item key={index} item={item} speakers={speakers} />
              ))}
            </ul>
          </section>
        );
      })}
    </div>
  );
}

const area = 'w-full rounded-lg border border-control bg-surface p-2';

function NotesEditor({
  notes,
  onSave,
  onCancel,
}: {
  notes: Notes;
  onSave: (notes: Notes) => void;
  onCancel: () => void;
}) {
  const { t } = useTranslation();
  const [draft, setDraft] = useState(notes);
  return (
    <form
      className="flex flex-col gap-4"
      onSubmit={(event) => {
        event.preventDefault();
        // An emptied line is removed.
        onSave({ ...draft, items: draft.items.filter(({ text }) => text.trim()) });
      }}
    >
      <label className="flex flex-col gap-1.5 font-medium">
        {t('notes.summary')}
        <textarea
          className={`${area} font-normal`}
          rows={6}
          value={draft.summary}
          onChange={({ target }) => {
            setDraft({ ...draft, summary: target.value, check_summary: false });
          }}
        />
      </label>
      {draft.items.map((item, index) => (
        <label key={index} className="flex flex-col gap-1 text-muted">
          {t(`noteKind.${item.kind}`)}
          <textarea
            className={`${area} text-text`}
            rows={2}
            value={item.text}
            onChange={({ target }) => {
              const items = draft.items.with(index, { ...item, text: target.value, check: false });
              setDraft({ ...draft, items });
            }}
          />
        </label>
      ))}
      <div className="flex gap-3">
        <Button type="submit">{t('common.save')}</Button>
        <Button variant="secondary" onClick={onCancel}>
          {t('common.cancel')}
        </Button>
      </div>
    </form>
  );
}

function NotesPanel({ detail }: { detail: MeetingDetail }) {
  const { t, i18n } = useTranslation();
  const { meeting } = detail;
  const available = (['bn', 'en'] as const).filter(
    (language) => (language === 'bn' ? detail.bangla_notes : detail.english_notes) !== null,
  );
  const [selected, setSelected] = useState<Language | null>(null);
  const [editing, setEditing] = useState(false);
  const [wanted, setWanted] = useState(meeting.notes_language);
  const preferred = available.find((language) => language === i18n.language) ?? available[0];
  const language = available.find((code) => code === selected) ?? preferred;
  const notes = language === 'bn' ? detail.bangla_notes : detail.english_notes;
  const busy = meeting.notes_state === 'waiting' || meeting.notes_state === 'working';

  return (
    <div className="flex flex-col gap-5">
      {busy && <NotesProgress meeting={meeting} />}
      {busy && <FeatureDownload name="notes" />}
      {meeting.notes_state === 'failed' && <Message problem>{t('notes.failed')}</Message>}
      {meeting.notes_state === 'too_short' && <Message>{t('notes.tooShort')}</Message>}
      {notes && language && (
        <>
          {available.length > 1 && (
            <div role="group" aria-label={t('notes.language')} className="flex gap-2">
              {available.map((code) => (
                <Button
                  key={code}
                  variant={code === language ? 'primary' : 'secondary'}
                  aria-pressed={code === language}
                  onClick={() => {
                    setSelected(code);
                    setEditing(false);
                  }}
                >
                  {t(`notesLanguage.${code}`)}
                </Button>
              ))}
            </div>
          )}
          {editing ? (
            <NotesEditor
              notes={notes}
              onCancel={() => {
                setEditing(false);
              }}
              onSave={(changed) => {
                void engine('PUT', `/meetings/${meeting.id}/notes/${language}`, changed).then(
                  () => {
                    setEditing(false);
                  },
                );
              }}
            />
          ) : (
            <NotesView notes={notes} language={language} speakers={detail.speakers} />
          )}
        </>
      )}
      {!busy && !editing && (
        <div className="flex flex-wrap items-end gap-3 border-t border-border pt-4">
          {notes && (
            <Button
              variant="secondary"
              onClick={() => {
                setEditing(true);
              }}
            >
              {t('notes.edit')}
            </Button>
          )}
          <Select
            label={t('notes.write')}
            value={wanted}
            onChange={({ target }) => {
              setWanted(target.value as typeof wanted);
            }}
          >
            {(['bn', 'en', 'both'] as const).map((value) => (
              <option key={value} value={value}>
                {t(`notesLanguage.${value}`)}
              </option>
            ))}
          </Select>
          <Button
            variant="secondary"
            onClick={() => {
              void engine('POST', `/meetings/${meeting.id}/notes`, { language: wanted });
            }}
          >
            {t(notes ? 'notes.again' : 'notes.create')}
          </Button>
        </div>
      )}
    </div>
  );
}

/** Names for the voices that were told apart. */
function People({ meeting, speakers }: { meeting: number; speakers: Person[] }) {
  const { t } = useTranslation();
  if (speakers.length === 0) return null;
  return (
    <div className="mb-6 flex flex-col gap-2 border-b border-border pb-5">
      <h2 className="font-semibold">{t('people.title')}</h2>
      <p className="text-muted">{t('people.hint')}</p>
      <div className="grid grid-cols-2 gap-3">
        {speakers.map(({ number, name }) => (
          <Input
            key={`${number} ${name}`}
            label={speakers.length > 1 ? t('live.clientNumber', { number }) : t('live.client')}
            defaultValue={name}
            maxLength={100}
            onBlur={({ target }) => {
              if (target.value.trim() !== name) {
                void engine('PUT', `/meetings/${meeting}/speakers`, {
                  number,
                  name: target.value,
                });
              }
            }}
          />
        ))}
      </div>
    </div>
  );
}

function Transcript({ segments, speakers }: { segments: Segment[]; speakers: Person[] }) {
  const { t } = useTranslation();
  if (segments.length === 0) return <p className="text-muted">{t('meetings.noSpeech')}</p>;
  return (
    <ul className="flex flex-col gap-3">
      {segments.map((segment) => (
        <li
          key={segment.id}
          id={lineId(segment.id)}
          tabIndex={-1}
          className="rounded-lg px-2 py-1 focus:bg-accent-soft"
        >
          <p className="text-muted">
            <span className="font-medium">
              {segment.channel === 'microphone'
                ? t('live.you')
                : clientName(segment.speaker, speakers, t)}
            </span>{' '}
            <span className="tabular-nums">{clock(segment.start_ms)}</span>
          </p>
          <p lang={segment.language}>{segment.text}</p>
          {segment.other_text && (
            <p className="text-muted">
              {segment.channel === 'microphone' && `${t('live.clientHeard')} `}
              <span lang={segment.channel === 'microphone' ? 'en' : 'bn'}>
                {segment.other_text}
              </span>
            </p>
          )}
        </li>
      ))}
    </ul>
  );
}

export function MeetingPage({
  id,
  line,
  onClose,
}: {
  id: number;
  line: number | undefined;
  onClose: () => void;
}) {
  const { t, i18n } = useTranslation();
  const { value: detail, error } = useEngine<MeetingDetail>(`/meetings/${id}`);
  const [title, setTitle] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const loaded = detail !== null;

  useEffect(() => {
    if (loaded && line !== undefined) showLine(line);
  }, [loaded, line]);

  const save = async (meeting: Meeting) => {
    const language =
      i18n.language === 'bn' && detail?.bangla_notes ? 'bn' : detail?.english_notes ? 'en' : 'bn';
    const text = await engine<string>('GET', `/meetings/${id}/export?language=${language}`);
    await window.meetsync.save(`${meeting.title || t('meetings.untitled')}.md`, text);
  };

  return (
    <div className="flex h-full flex-col gap-4">
      <div>
        <Button variant="quiet" onClick={onClose}>
          <ArrowLeft aria-hidden className="size-4" />
          {t('nav.meetings')}
        </Button>
      </div>
      {error && <Message problem>{t('meetings.notFound')}</Message>}
      {detail && (
        <>
          <header className="flex flex-wrap items-center gap-3">
            <div className="min-w-64 flex-1">
              <h1 className="sr-only">{detail.meeting.title || t('meetings.untitled')}</h1>
              <input
                aria-label={t('meetings.title')}
                className="w-full rounded-lg bg-transparent text-2xl font-semibold"
                value={title ?? detail.meeting.title}
                placeholder={t('meetings.untitled')}
                maxLength={200}
                onChange={({ target }) => {
                  setTitle(target.value);
                }}
                onBlur={() => {
                  if (title !== null && title !== detail.meeting.title) {
                    void engine('PATCH', `/meetings/${id}`, { title });
                  }
                }}
              />
              <p className="text-muted">{dateTime(detail.meeting.started_at, i18n.language)}</p>
            </div>
            <Button variant="secondary" onClick={() => void save(detail.meeting)}>
              {t('meetings.export')}
            </Button>
            <Button
              variant="danger"
              onClick={() => {
                setDeleting(true);
              }}
            >
              {t('meetings.delete')}
            </Button>
          </header>
          <div className="grid min-h-0 flex-1 grid-cols-2 gap-6">
            <section
              aria-label={t('notes.title')}
              className="overflow-y-auto rounded-xl border border-border bg-surface p-6"
            >
              <NotesPanel detail={detail} />
            </section>
            <section
              aria-label={t('live.transcript')}
              className="overflow-y-auto rounded-xl border border-border bg-surface p-6"
            >
              <People meeting={id} speakers={detail.speakers} />
              <Transcript segments={detail.segments} speakers={detail.speakers} />
            </section>
          </div>
        </>
      )}
      {deleting && (
        <Confirm
          title={t('meetings.deleteTitle')}
          detail={t('meetings.deleteDetail')}
          action={t('meetings.delete')}
          onConfirm={() =>
            void engine('DELETE', `/meetings/${id}`).then(() => {
              refresh();
              onClose();
            })
          }
          onClose={() => {
            setDeleting(false);
          }}
        />
      )}
    </div>
  );
}
