import { useId, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Button, Checkbox, Message, Select } from '@/components/ui';
import { chosenDevice, virtualMicrophones } from '@/lib/devices';
import { setPreference, usePreferences, type Preferences } from '@/lib/preferences';
import { useStore } from '@/lib/store';
import { FeatureDownload, useFeature } from './downloads';
import { DeviceSelect, Microphone } from './microphone';

const DRIVER = {
  mac: {
    name: 'BlackHole 2ch',
    microphone: 'BlackHole 2ch',
    url: 'https://existential.audio/blackhole/',
  },
  windows: { name: 'VB-CABLE', microphone: 'CABLE Output', url: 'https://vb-audio.com/Cable/' },
};

/** The client's own voice stays just loud enough to notice that they are speaking. */
const QUIET = 0.12;

/** The virtual microphone carries the corrected voice into the meeting app. */
function VirtualMicrophone({ chosen }: { chosen: string | null }) {
  const { t } = useTranslation();
  const devices = useStore((state) => state.devices);
  const options = virtualMicrophones(devices);
  const driver = DRIVER[window.meetsync.platform];
  if (options.length === 0) {
    return (
      <Message problem>
        <p>{t('virtual.missing', driver)}</p>
        <div className="mt-2 flex gap-3">
          <a
            className="py-2 font-medium text-accent underline"
            href={driver.url}
            target="_blank"
            rel="noreferrer"
          >
            {t('virtual.get', driver)}
          </a>
          <Button variant="secondary" onClick={() => void window.meetsync.listDevices()}>
            {t('virtual.check')}
          </Button>
        </div>
      </Message>
    );
  }
  const name = options.find(({ id }) => id === chosen)?.name ?? '';
  return (
    <div className="flex flex-col gap-2">
      <Select
        label={t('virtual.label')}
        value={chosen ?? ''}
        onChange={({ target }) => {
          setPreference({ clientOutput: target.value });
        }}
      >
        {options.map((device) => (
          <option key={device.id} value={device.id}>
            {device.name}
          </option>
        ))}
      </Select>
      <p className="text-muted">
        {t('virtual.howTo', { microphone: name.replace(/cable input/i, 'CABLE Output') })}
      </p>
    </div>
  );
}

function useClientOutput(): string | null {
  const devices = useStore((state) => state.devices);
  const saved = usePreferences((state) => state.clientOutput);
  const options = virtualMicrophones(devices);
  return (options.find(({ id }) => id === saved) ?? options[0])?.id ?? null;
}

export function SessionSetup() {
  const { t } = useTranslation();
  const preferences = usePreferences();
  const { engine, audio } = useStore((state) => state.services);
  const clientOutput = useClientOutput();
  const notesReady = useFeature('notes')?.installed ?? false;
  const speakReady = useFeature('better_english')?.installed ?? false;
  const listenReady = useFeature('translation')?.installed ?? false;
  const download = useStore((state) => state.download);
  const devices = useStore((state) => state.devices);
  const reasonId = useId();
  const [starting, setStarting] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const { speak, listen, notes, review, voice, microphone, userOutput, silentOriginal } =
    preferences;

  const ready =
    engine === 'ready' &&
    audio === 'ready' &&
    notesReady &&
    (!speak || (speakReady && clientOutput !== null)) &&
    (listen === 'off' || listenReady);

  // The first thing that is missing, unless a message on the page already explains it.
  const missing =
    speak && !speakReady
      ? 'better_english'
      : listen !== 'off' && !listenReady
        ? 'translation'
        : notesReady
          ? null
          : 'notes';
  const failed = engine === 'failed' || audio === 'failed';
  const reason = () => {
    if (ready || failed) return null;
    if (engine !== 'ready' || audio !== 'ready') return t('setup.wait.starting');
    if (download?.state === 'running') return t('setup.wait.downloading');
    if (missing) return t('setup.wait.download', { feature: t(`feature.${missing}.title`) });
    return t('setup.wait.virtual');
  };
  const waitingFor = reason();

  const start = async () => {
    setStarting(true);
    setProblem(null);
    setProblem(
      await window.meetsync.startSession({
        notes: notes !== 'off',
        notes_language: notes === 'off' ? 'bn' : notes,
        speak,
        review,
        voice,
        listen,
        microphone: chosenDevice(devices, 'input', microphone),
        clientOutput,
        userOutput: chosenDevice(devices, 'output', userOutput),
        original: silentOriginal ? 0 : QUIET,
      }),
    );
    setStarting(false);
  };

  return (
    <div className="flex flex-col gap-5">
      {!speak && listen === 'off' && <FeatureDownload name="notes" />}
      <Select
        label={t('setup.speak')}
        value={speak ? 'english' : 'real'}
        onChange={({ target }) => {
          setPreference({ speak: target.value === 'english' });
        }}
      >
        <option value="real">{t('setup.realVoice')}</option>
        <option value="english">{t('setup.betterEnglish')}</option>
      </Select>
      {speak && (
        <div className="flex flex-col gap-4 border-l-2 border-accent pl-4">
          <p className="text-muted">{t('setup.betterEnglishHint')}</p>
          <FeatureDownload name="better_english" />
          <VirtualMicrophone chosen={clientOutput} />
          <Select
            label={t('setup.voice')}
            value={voice}
            onChange={({ target }) => {
              setPreference({ voice: target.value as Preferences['voice'] });
            }}
          >
            <option value="female">{t('setup.female')}</option>
            <option value="male">{t('setup.male')}</option>
          </Select>
          <Checkbox
            label={t('setup.review')}
            hint={t('setup.reviewHint')}
            checked={review}
            onChange={({ target }) => {
              setPreference({ review: target.checked });
            }}
          />
        </div>
      )}
      <Select
        label={t('setup.listen')}
        value={listen}
        onChange={({ target }) => {
          setPreference({ listen: target.value as Preferences['listen'] });
        }}
      >
        <option value="off">{t('setup.original')}</option>
        <option value="captions">{t('setup.captions')}</option>
        <option value="voice">{t('setup.banglaVoice')}</option>
      </Select>
      {listen !== 'off' && <FeatureDownload name="translation" />}
      {listen === 'voice' && (
        <div className="flex flex-col gap-2">
          <DeviceSelect
            label={t('setup.headphones')}
            direction="output"
            value={userOutput}
            onChange={(id) => {
              setPreference({ userOutput: id });
            }}
          />
          <p className="text-muted">{t('setup.headphonesHint')}</p>
          {window.meetsync.platform === 'mac' ? (
            <Checkbox
              label={t('setup.silentOriginal')}
              hint={t('setup.silentOriginalHint')}
              checked={silentOriginal}
              onChange={({ target }) => {
                setPreference({ silentOriginal: target.checked });
              }}
            />
          ) : (
            <p className="text-muted">{t('setup.bothVoices')}</p>
          )}
        </div>
      )}
      <Select
        label={t('setup.notes')}
        value={notes}
        onChange={({ target }) => {
          setPreference({ notes: target.value as Preferences['notes'] });
        }}
      >
        {(['bn', 'en', 'both', 'off'] as const).map((value) => (
          <option key={value} value={value}>
            {t(`notesLanguage.${value}`)}
          </option>
        ))}
      </Select>
      <Microphone />
      {problem && (
        <Message problem>{t(`problem.${problem}`, { defaultValue: t('problem.failed') })}</Message>
      )}
      <div className="flex flex-col items-start gap-3 border-t border-border pt-5">
        <p>{t('setup.consent')}</p>
        <Button
          disabled={!ready || starting}
          aria-describedby={waitingFor ? reasonId : undefined}
          onClick={() => void start()}
        >
          {t(starting ? 'setup.starting' : 'setup.start')}
        </Button>
        {waitingFor && (
          <p id={reasonId} className="text-muted">
            {waitingFor}
          </p>
        )}
      </div>
    </div>
  );
}
