import { useEffect, useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Button, Card, Select } from '@/components/ui';
import { useStore } from '@/lib/store';

function LevelBar() {
  const { t } = useTranslation();
  const level = useStore((state) => state.level);
  // Hearing is logarithmic: show -60 dB to 0 dB across the bar.
  const percent = level > 0 ? Math.max(0, Math.round((1 + Math.log10(level) / 3) * 100)) : 0;
  return (
    <div
      role="meter"
      aria-label={t('microphone.level')}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
      className="h-2 max-w-sm overflow-hidden rounded-full bg-border"
    >
      <div className="h-full bg-accent" style={{ width: `${percent}%` }} />
    </div>
  );
}

export function Microphone() {
  const { t } = useTranslation();
  const devices = useStore((state) => state.devices);
  const audio = useStore((state) => state.services.audio);
  const error = useStore((state) => state.audioError);
  const [device, setDevice] = useState('');
  const [testing, setTesting] = useState(false);
  const [denied, setDenied] = useState(false);

  // A failed microphone or a restarted helper ends the test.
  const active = testing && !error && audio === 'ready';

  useEffect(
    () => () => {
      void window.meetsync.stopMeter();
    },
    [],
  );

  const start = async (id: string) => {
    useStore.setState({ audioError: null, level: 0 });
    const access = await window.meetsync.startMeter(id || null);
    setDenied(access === 'denied');
    setTesting(access === 'granted');
  };

  const stop = () => {
    setTesting(false);
    void window.meetsync.stopMeter();
  };

  const problem = denied ? 'denied' : error === 'invalid_command' ? null : error;
  return (
    <Card title={t('microphone.title')}>
      <div className="flex flex-col gap-4">
        <Select
          label={t('microphone.choose')}
          value={device}
          onFocus={() => void window.meetsync.listDevices()}
          onChange={({ target }) => {
            setDevice(target.value);
            if (active) void start(target.value);
          }}
        >
          <option value="">{t('microphone.default')}</option>
          {devices
            .filter(({ direction }) => direction === 'input')
            .map(({ id, name }) => (
              <option key={id} value={id}>
                {name}
              </option>
            ))}
        </Select>
        {active && (
          <>
            <LevelBar />
            <p className="text-muted">{t('microphone.hint')}</p>
          </>
        )}
        {problem && (
          <p role="alert" className="text-danger">
            {t(`microphone.${problem}`)}
          </p>
        )}
        <div>
          <Button
            variant="secondary"
            disabled={audio !== 'ready'}
            onClick={() => {
              if (active) stop();
              else void start(device);
            }}
          >
            {t(active ? 'microphone.stop' : 'microphone.test')}
          </Button>
        </div>
      </div>
    </Card>
  );
}
