import { useTranslation } from 'react-i18next';
import { Button, Card } from '@/components/ui';
import { useStore } from '@/lib/store';
import { Microphone } from './microphone';

function Failure() {
  const { t } = useTranslation();
  const { engine, audio } = useStore((state) => state.services);
  const failed = (['engine', 'audio'] as const).filter(
    (name) => ({ engine, audio })[name] === 'failed',
  );
  if (failed.length === 0) return null;
  return (
    <div role="alert" className="rounded-xl border border-danger bg-surface p-6">
      <h2 className="font-semibold">{t('failure.title')}</h2>
      {failed.map((name) => (
        <p key={name}>{t(`failure.${name}`)}</p>
      ))}
      <div className="mt-4">
        <Button onClick={() => void window.meetsync.retry()}>{t('failure.retry')}</Button>
      </div>
    </div>
  );
}

function Computer() {
  const { t } = useTranslation();
  const hardware = useStore((state) => state.hardware);
  if (!hardware) return <p className="text-muted">{t('home.checking')}</p>;

  const gpu = hardware.gpu_name ?? t('home.noGpu');
  const rows = [
    [t('home.chip'), hardware.chip],
    [t('home.memory'), t('home.gigabytes', { size: hardware.memory_gb })],
    [
      t('home.gpu'),
      hardware.gpu_memory_gb === null
        ? gpu
        : `${gpu}, ${t('home.gpuMemory', { size: hardware.gpu_memory_gb })}`,
    ],
  ];
  return (
    <>
      <p className="mb-4">{t(`home.profile.${hardware.profile}`)}</p>
      <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
        {rows.map(([label, value]) => (
          <div key={label} className="contents">
            <dt className="text-muted">{label}</dt>
            <dd>{value}</dd>
          </div>
        ))}
      </dl>
    </>
  );
}

export function Home() {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-6">
      <p className="text-muted">{t('home.intro')}</p>
      <Failure />
      <Card title={t('home.computer')}>
        <Computer />
      </Card>
      <Microphone />
    </div>
  );
}
