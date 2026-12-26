import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Button, Select } from '@/components/ui';
import { chosenDevice, realDevices } from '@/lib/devices';
import { setPreference, usePreferences } from '@/lib/preferences';
import { useStore } from '@/lib/store';

export function LevelBar({ source, label }: { source: 'microphone' | 'meeting'; label: string }) {
  const level = useStore((state) => state.levels[source]);
  // Hearing is logarithmic: show -60 dB to 0 dB across the bar.
  const percent = level > 0 ? Math.max(0, Math.round((1 + Math.log10(level) / 3) * 100)) : 0;
  return (
    <div
      role="meter"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
      className="h-2 w-full max-w-sm overflow-hidden rounded-full bg-border"
    >
      <div className="h-full bg-accent" style={{ width: `${percent}%` }} />
    </div>
  );
}

export function DeviceSelect({
  label,
  direction,
  value,
  onChange,
}: {
  label: string;
  direction: 'input' | 'output';
  value: string;
  onChange: (id: string) => void;
}) {
  const { t } = useTranslation();
  const devices = useStore((state) => state.devices);
  const options = realDevices(devices, direction);
  return (
    <Select
      label={label}
      // A device that is no longer connected falls back to the default.
      value={options.some(({ id }) => id === value) ? value : ''}
      onFocus={() => void window.meetsync.listDevices()}
      onChange={({ target }) => {
        onChange(target.value);
      }}
    >
      <option value="">{t('microphone.default')}</option>
      {options.map(({ id, name }) => (
        <option key={id} value={id}>
          {name}
        </option>
      ))}
    </Select>
  );
}

export function Microphone() {
  const { t } = useTranslation();
  const audio = useStore((state) => state.services.audio);
  const error = useStore((state) => state.audioError);
  const device = usePreferences((state) => state.microphone);
  const devices = useStore((state) => state.devices);
  const [testing, setTesting] = useState(false);
  const [denied, setDenied] = useState(false);

  // A failed microphone or a restarted helper ends the test.
  const active = testing && !error && audio === 'ready';

  useEffect(
    () => () => {
      void window.meetsync.stopTest();
    },
    [],
  );

  const start = async (id: string) => {
    useStore.setState({ audioError: null });
    const access = await window.meetsync.startTest(chosenDevice(devices, 'input', id));
    setDenied(access === 'denied');
    setTesting(access === 'granted');
  };

  const problem = denied ? 'microphone_denied' : error;
  return (
    <div className="flex flex-col gap-3">
      <DeviceSelect
        label={t('microphone.choose')}
        direction="input"
        value={device}
        onChange={(id) => {
          setPreference({ microphone: id });
          if (active) void start(id);
        }}
      />
      {active && (
        <>
          <LevelBar source="microphone" label={t('microphone.level')} />
          <p className="text-muted">{t('microphone.hint')}</p>
        </>
      )}
      {problem && (
        <p role="alert" className="text-danger">
          {t(`problem.${problem}`)}{' '}
          {denied && (
            <Button variant="quiet" onClick={() => void window.meetsync.openPrivacySettings()}>
              {t('microphone.openSettings')}
            </Button>
          )}
        </p>
      )}
      <div>
        <Button
          variant="secondary"
          disabled={audio !== 'ready'}
          onClick={() => {
            if (active) {
              setTesting(false);
              void window.meetsync.stopTest();
            } else void start(device);
          }}
        >
          {t(active ? 'microphone.stop' : 'microphone.test')}
        </Button>
      </div>
    </div>
  );
}
