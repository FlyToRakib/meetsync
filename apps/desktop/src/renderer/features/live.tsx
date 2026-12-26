import type { Segment, Person, VoiceState } from '@contracts';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { LiveSession, VoiceMode } from '@shared/ipc';
import { Button, Confirm, Message } from '@/components/ui';
import { clock } from '@/lib/format';
import { virtualMicrophones } from '@/lib/devices';
import { clientName, heardSpeakers } from '@/lib/people';
import { usePreferences } from '@/lib/preferences';
import { engine, useStore } from '@/lib/store';
import { LevelBar } from './microphone';

export function setMode(live: LiveSession, mode: VoiceMode): void {
  void window.meetsync.setMode(live.mode === mode ? 'ai' : mode);
}

export function ClientHears({ live }: { live: LiveSession }) {
  const { t } = useTranslation();
  const speaking = useStore((state) => state.speaking.client);
  const engineReady = useStore((state) => state.services.engine === 'ready');
  const mode = !engineReady && live.mode === 'ai' ? 'nothing' : live.mode;
  return (
    <p role="status" className="font-medium">
      <span className="text-muted">{t('live.clientHears')}</span> {t(`live.hears.${mode}`)}
      {speaking && live.mode === 'ai' && ` · ${t('live.speaking')}`}
    </p>
  );
}

function Timer({ since }: { since: string }) {
  const { t } = useTranslation();
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const timer = setInterval(() => {
      setNow(Date.now());
    }, 1000);
    return () => {
      clearInterval(timer);
    };
  }, []);
  return (
    <p className="flex items-center gap-2 font-medium">
      <span aria-hidden className="size-2 rounded-full bg-danger" />
      {t('live.live')} <span className="tabular-nums">{clock(now - Date.parse(since))}</span>
    </p>
  );
}

function Review({ voice }: { voice: VoiceState }) {
  const { t } = useTranslation();
  const [text, setText] = useState(voice.text ?? '');
  const decide = (value: string | null) => {
    void engine('POST', `/session/sentences/${voice.segment_id}`, { text: value });
  };
  return (
    <form
      className="mt-2 flex flex-col gap-2 rounded-lg border border-accent p-3"
      onSubmit={(event) => {
        event.preventDefault();
        decide(text);
      }}
    >
      <label className="font-medium" htmlFor={`review-${voice.segment_id}`}>
        {t(voice.check ? 'live.check' : 'live.readyToSend')}
      </label>
      <textarea
        id={`review-${voice.segment_id}`}
        value={text}
        rows={2}
        className="w-full rounded-lg border border-control bg-surface p-2 text-base"
        onChange={({ target }) => {
          setText(target.value);
        }}
        onKeyDown={(event) => {
          // While a Bangla keyboard is composing a letter, Enter belongs to the keyboard.
          if (event.key === 'Enter' && !event.shiftKey && !event.nativeEvent.isComposing) {
            event.preventDefault();
            decide(text);
          }
          if (event.key === 'Escape') decide(null);
        }}
      />
      <div className="flex gap-2">
        <Button type="submit" disabled={!text.trim()}>
          {t('live.send')}
        </Button>
        <Button
          variant="secondary"
          onClick={() => {
            decide(null);
          }}
        >
          {t('live.discard')}
        </Button>
      </div>
    </form>
  );
}

function Sentence({
  segment,
  voice,
  speakers,
}: {
  segment: Segment;
  voice: VoiceState | undefined;
  speakers: Person[];
}) {
  const { t } = useTranslation();
  const mine = segment.channel === 'microphone';
  const heard = mine ? (voice?.text ?? segment.other_text) : null;
  return (
    <li className="py-3">
      <p className="flex justify-between text-muted">
        <span className="font-medium">
          {mine ? t('live.you') : clientName(segment.speaker, speakers, t)}{' '}
          <span className="font-normal tabular-nums">{clock(segment.start_ms)}</span>
        </span>
        {voice && <span>{t(`live.state.${voice.state}`)}</span>}
      </p>
      {heard && voice?.state !== 'review' ? (
        <>
          <p className="text-base" lang="en">
            {heard}
          </p>
          <p className="text-muted" lang={segment.language}>
            {t('live.youSaid')} {segment.text}
          </p>
        </>
      ) : (
        <p className="text-base" lang={segment.language}>
          {segment.text}
        </p>
      )}
      {!mine && segment.other_text && (
        <p className="text-base font-medium" lang="bn">
          {segment.other_text}
        </p>
      )}
      {voice?.state === 'review' && <Review voice={voice} />}
    </li>
  );
}

function Transcript() {
  const { t } = useTranslation();
  const segments = useStore((state) => state.segments);
  const voices = useStore((state) => state.voices);
  const speakers = heardSpeakers(segments);
  const list = useRef<HTMLDivElement>(null);
  const [following, setFollowing] = useState(true);

  useEffect(() => {
    const element = list.current;
    if (element && following) element.scrollTop = element.scrollHeight;
  }, [segments, voices, following]);

  return (
    <div className="relative min-h-0 flex-1">
      <div
        ref={list}
        // eslint-disable-next-line jsx-a11y/no-noninteractive-tabindex -- keyboards need it to scroll
        tabIndex={0}
        role="log"
        aria-label={t('live.transcript')}
        className="h-full overflow-y-auto px-8"
        onScroll={({ currentTarget: { scrollTop, scrollHeight, clientHeight } }) => {
          setFollowing(scrollHeight - scrollTop - clientHeight < 40);
        }}
      >
        <ul className="mx-auto max-w-3xl divide-y divide-border">
          {segments.map((segment) => (
            <Sentence
              key={segment.id}
              segment={segment}
              voice={voices[segment.id]}
              speakers={speakers}
            />
          ))}
        </ul>
        {segments.length === 0 && (
          <p className="py-16 text-center text-muted">{t('live.waiting')}</p>
        )}
      </div>
      {!following && (
        <div className="absolute inset-x-0 bottom-4 flex justify-center">
          <Button
            onClick={() => {
              setFollowing(true);
            }}
          >
            {t('live.latest')}
          </Button>
        </div>
      )}
    </div>
  );
}

function Problems({ live }: { live: LiveSession }) {
  const { t } = useTranslation();
  const error = useStore((state) => state.audioError);
  const engineState = useStore((state) => state.services.engine);
  const behind = useStore((state) => state.behind);
  const wrong = useStore((state) => state.wrongMicrophone);
  const devices = virtualMicrophones(useStore((state) => state.devices));
  const output = usePreferences((state) => state.clientOutput);
  if (engineState !== 'ready') return <Message problem>{t('live.reconnecting')}</Message>;
  if (error) return <Message problem>{t(`problem.${error}`)}</Message>;
  if (wrong && live.speak && live.mode === 'ai') {
    return (
      <Message problem>
        {t('live.wrongMicrophone', {
          ...wrong,
          virtual: (devices.find(({ id }) => id === output) ?? devices[0])?.name ?? '',
        })}
      </Message>
    );
  }
  if (behind) return <Message>{t('live.behind')}</Message>;
  return null;
}

export function Live({ live, onEnded }: { live: LiveSession; onEnded: (id: number) => void }) {
  const { t } = useTranslation();
  const [ending, setEnding] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const end = async () => {
    setEnding(true);
    await window.meetsync.stopSession();
    onEnded(live.meetingId);
  };
  return (
    <div className="flex h-full flex-col">
      <h1 className="sr-only">{t('live.title')}</h1>
      <header className="flex flex-wrap items-center justify-between gap-x-8 gap-y-2 border-b border-border bg-surface px-8 py-4">
        <Timer since={live.startedAt} />
        <ClientHears live={live} />
        <div className="grid w-64 grid-cols-[auto_1fr] items-center gap-x-3 text-muted">
          <span aria-hidden>{t('live.you')}</span>
          <LevelBar source="microphone" label={t('microphone.level')} />
          <span aria-hidden>{t('live.client')}</span>
          <LevelBar source="meeting" label={t('live.meetingLevel')} />
        </div>
      </header>
      <div className="px-8 pt-3 empty:hidden">
        <Problems live={live} />
      </div>
      <Transcript />
      <footer className="flex flex-wrap gap-3 border-t border-border bg-surface px-8 py-4">
        {live.speak && (
          <>
            <Button
              variant={live.mode === 'real' ? 'primary' : 'secondary'}
              aria-pressed={live.mode === 'real'}
              onClick={() => {
                setMode(live, 'real');
              }}
            >
              {t('live.realVoice')}
            </Button>
            <Button
              variant={live.mode === 'muted' ? 'primary' : 'secondary'}
              aria-pressed={live.mode === 'muted'}
              onClick={() => {
                setMode(live, 'muted');
              }}
            >
              {t('live.mute')}
            </Button>
          </>
        )}
        <Button
          variant="secondary"
          aria-pressed={live.paused}
          onClick={() => void window.meetsync.pauseSession(!live.paused)}
        >
          {t(live.paused ? 'live.resume' : 'live.pause')}
        </Button>
        <Button variant="secondary" onClick={() => void window.meetsync.toggleMini()}>
          {t('live.mini')}
        </Button>
        <span className="flex-1" />
        <Button
          variant="danger"
          disabled={ending}
          onClick={() => {
            setConfirming(true);
          }}
        >
          {t(ending ? 'live.ending' : 'live.end')}
        </Button>
      </footer>
      {confirming && (
        <Confirm
          title={t('live.endTitle')}
          detail={t('live.endDetail')}
          action={t('live.end')}
          onConfirm={() => void end()}
          onClose={() => {
            setConfirming(false);
          }}
        />
      )}
    </div>
  );
}
