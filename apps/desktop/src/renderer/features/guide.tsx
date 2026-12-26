import { FileText, Languages, ShieldCheck } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Button, Message, Select } from '@/components/ui';
import { gigabytes } from '@/lib/format';
import { languages, setLanguage, type Language } from '@/lib/i18n';
import { useStore } from '@/lib/store';
import { FeatureDownload, useFeature } from './downloads';
import { Failure } from './home';
import { Microphone } from './microphone';

const STORAGE_KEY = 'guide';
const steps = ['welcome', 'download', 'microphone', 'ready'] as const;

export function guideSeen(): boolean {
  return localStorage.getItem(STORAGE_KEY) === 'done';
}

function Welcome() {
  const { t, i18n } = useTranslation();
  const points = [
    [FileText, t('guide.welcome.notes')],
    [Languages, t('guide.welcome.language')],
    [ShieldCheck, t('guide.welcome.private')],
  ] as const;
  return (
    <>
      <ul className="flex flex-col gap-4">
        {points.map(([Icon, text]) => (
          <li key={text} className="flex items-start gap-3">
            <Icon aria-hidden className="mt-0.5 size-5 shrink-0 text-accent" />
            {text}
          </li>
        ))}
      </ul>
      <Select
        label={t('settings.language')}
        value={i18n.language}
        onChange={({ target }) => {
          setLanguage(target.value as Language);
        }}
      >
        {Object.entries(languages).map(([code, name]) => (
          <option key={code} value={code} lang={code}>
            {name}
          </option>
        ))}
      </Select>
    </>
  );
}

function MainDownload() {
  const { t } = useTranslation();
  const engine = useStore((state) => state.services.engine);
  const notes = useFeature('notes');
  if (notes?.installed) return <Message>{t('guide.download.done')}</Message>;
  if (notes) return <FeatureDownload name="notes" title={t('guide.download.name')} />;
  // A failed or first-time setup explains itself above.
  return engine === 'starting' ? <Message>{t('guide.download.preparing')}</Message> : null;
}

/** What each live feature adds to the files of the main download. */
function Extras() {
  const { t } = useTranslation();
  const features = useStore((state) => state.status?.features) ?? [];
  const shared = features.find(({ feature }) => feature === 'notes')?.download_size ?? 0;
  const extras = features.filter(
    ({ feature, available, installed }) => feature !== 'notes' && available && !installed,
  );
  if (extras.length === 0) return null;
  return (
    <div className="flex flex-col gap-2">
      <h2 className="font-semibold">{t('guide.download.later')}</h2>
      <ul className="flex flex-col gap-1">
        {extras.map(({ feature, download_size }) => (
          <li key={feature}>
            {t(`feature.${feature}.title`)}{' '}
            <span className="text-muted">+{gigabytes(download_size - shared)} GB</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Ready() {
  const { t } = useTranslation();
  return (
    <>
      <ol className="flex list-decimal flex-col gap-3 pl-5">
        <li>{t('guide.ready.start')}</li>
        <li>{t('guide.ready.allow')}</li>
        <li>{t('guide.ready.end')}</li>
      </ol>
      <MainDownload />
    </>
  );
}

/** Takes a new user from the installed app to the first meeting. */
export function Guide({ onDone }: { onDone: () => void }) {
  const { t } = useTranslation();
  const [index, setIndex] = useState(0);
  const heading = useRef<HTMLHeadingElement>(null);
  const step = steps[index] ?? 'welcome';
  const last = index === steps.length - 1;

  // Screen readers continue from the title of the new step.
  useEffect(() => {
    heading.current?.focus();
  }, [index]);

  const finish = () => {
    localStorage.setItem(STORAGE_KEY, 'done');
    onDone();
  };

  return (
    <main className="flex h-screen flex-col items-center overflow-y-auto p-8">
      <div className="my-auto flex w-full max-w-xl flex-col gap-6 rounded-xl border border-border bg-surface p-8">
        <div className="flex items-center justify-between">
          <p className="text-muted">
            {t('guide.step', { number: index + 1, count: steps.length })}
          </p>
          {!last && (
            <Button variant="quiet" onClick={finish}>
              {t('guide.skip')}
            </Button>
          )}
        </div>
        <div className="flex flex-col gap-2">
          <h1 ref={heading} tabIndex={-1} className="text-2xl font-semibold outline-none!">
            {t(`guide.${step}.title`)}
          </h1>
          <p className="text-muted">{t(`guide.${step}.text`)}</p>
        </div>
        {step !== 'welcome' && <Failure />}
        {step === 'welcome' && <Welcome />}
        {step === 'download' && (
          <>
            <MainDownload />
            <Extras />
          </>
        )}
        {step === 'microphone' && <Microphone />}
        {step === 'ready' && <Ready />}
        <div className="flex justify-between border-t border-border pt-6">
          {index > 0 ? (
            <Button
              variant="secondary"
              onClick={() => {
                setIndex(index - 1);
              }}
            >
              {t('guide.back')}
            </Button>
          ) : (
            <span />
          )}
          <Button
            onClick={() => {
              if (last) finish();
              else setIndex(index + 1);
            }}
          >
            {t(last ? 'guide.finish' : 'guide.next')}
          </Button>
        </div>
      </div>
    </main>
  );
}
