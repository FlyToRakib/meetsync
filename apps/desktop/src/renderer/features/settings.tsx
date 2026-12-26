import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Button, Card, Select } from '@/components/ui';
import { languages, setLanguage, type Language } from '@/lib/i18n';
import { useStore } from '@/lib/store';
import { getTheme, setTheme, themes, type Theme } from '@/lib/theme';
import { FeatureDownload } from './downloads';

function Computer() {
  const { t } = useTranslation();
  const hardware = useStore((state) => state.status?.hardware);
  if (!hardware) return <p className="text-muted">{t('computer.checking')}</p>;

  const gpu = hardware.gpu_name ?? t('computer.noGpu');
  const rows = [
    [t('computer.chip'), hardware.chip],
    [t('computer.memory'), t('computer.gigabytes', { size: hardware.memory_gb })],
    [
      t('computer.gpu'),
      hardware.gpu_memory_gb === null
        ? gpu
        : `${gpu}, ${t('computer.gpuMemory', { size: hardware.gpu_memory_gb })}`,
    ],
  ];
  return (
    <>
      <p className="mb-4">{t(`computer.profile.${hardware.profile}`)}</p>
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

function Features() {
  const { t } = useTranslation();
  const features = useStore((state) => state.status?.features);
  return (
    <ul className="flex flex-col gap-4">
      {features?.map(({ feature, installed }) => (
        <li key={feature}>
          {installed ? (
            <p>
              <span className="font-medium">{t(`feature.${feature}.title`)}</span>{' '}
              <span className="text-muted">· {t('download.ready')}</span>
            </p>
          ) : (
            <FeatureDownload name={feature} />
          )}
        </li>
      ))}
    </ul>
  );
}

const SHORTCUTS = { realVoice: 'V', mute: 'M', mini: 'O' } as const;

export function Settings({ onGuide }: { onGuide: () => void }) {
  const { t, i18n } = useTranslation();
  const [theme, setSelected] = useState(getTheme);
  const version = useStore((state) => state.status?.version);
  const keys = window.meetsync.platform === 'mac' ? '⌃⌥' : 'Ctrl+Alt+';
  return (
    <div className="flex flex-col gap-6">
      <Card title={t('settings.general')}>
        <div className="flex flex-col gap-5">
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
          <Select
            label={t('settings.theme')}
            value={theme}
            onChange={({ target }) => {
              setTheme(target.value as Theme);
              setSelected(target.value as Theme);
            }}
          >
            {themes.map((name) => (
              <option key={name} value={name}>
                {t(`settings.${name}`)}
              </option>
            ))}
          </Select>
          <div>
            <Button variant="secondary" onClick={onGuide}>
              {t('guide.show')}
            </Button>
          </div>
        </div>
      </Card>
      <Card title={t('settings.features')}>
        <Features />
      </Card>
      <Card title={t('settings.shortcuts')}>
        <p className="mb-3 text-muted">{t('settings.shortcutsHint')}</p>
        <dl className="grid grid-cols-[auto_1fr] gap-x-6 gap-y-2">
          {Object.entries(SHORTCUTS).map(([name, key]) => (
            <div key={name} className="contents">
              <dt>{t(`live.${name}`)}</dt>
              <dd className="text-muted">
                {keys}
                {key}
              </dd>
            </div>
          ))}
        </dl>
      </Card>
      <Card title={t('settings.privacy')}>
        <p>{t('settings.privacyText')}</p>
      </Card>
      <Card title={t('computer.title')}>
        <Computer />
      </Card>
      {version && <p className="text-muted">MeetSync {version}</p>}
    </div>
  );
}
