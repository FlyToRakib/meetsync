import { useTranslation } from 'react-i18next';
import { Button } from '@/components/ui';
import { clientName, heardSpeakers } from '@/lib/people';
import { useStore } from '@/lib/store';
import { ClientHears, setMode } from './live';

/** A small window that stays above the meeting app. */
export function Mini() {
  const { t } = useTranslation();
  const live = useStore((state) => state.services.live);
  const segments = useStore((state) => state.segments);
  const voices = useStore((state) => state.voices);
  if (!live) return null;
  const speakers = heardSpeakers(segments);
  return (
    <main className="flex h-screen flex-col gap-2 p-3">
      <h1 className="sr-only">{t('live.mini')}</h1>
      <ClientHears live={live} />
      <ul className="flex min-h-0 flex-1 flex-col justify-end gap-1 overflow-hidden text-base">
        {segments.slice(-2).map((segment) => {
          const mine = segment.channel === 'microphone';
          return (
            <li key={segment.id}>
              <span className="text-muted">
                {mine ? t('live.you') : clientName(segment.speaker, speakers, t)}:{' '}
              </span>
              {voices[segment.id]?.text ?? segment.other_text ?? segment.text}
            </li>
          );
        })}
      </ul>
      {live.speak && (
        <div className="flex gap-2">
          {(['real', 'muted'] as const).map((mode) => (
            <Button
              key={mode}
              variant={live.mode === mode ? 'primary' : 'secondary'}
              aria-pressed={live.mode === mode}
              onClick={() => {
                setMode(live, mode);
              }}
            >
              {t(mode === 'real' ? 'live.realVoice' : 'live.mute')}
            </Button>
          ))}
        </div>
      )}
    </main>
  );
}
