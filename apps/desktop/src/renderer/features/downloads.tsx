import type { FeatureStatus } from '@contracts';
import { useTranslation } from 'react-i18next';
import { Button, Message, Progress } from '@/components/ui';
import { gigabytes } from '@/lib/format';
import { engine, useStore } from '@/lib/store';

export type FeatureName = FeatureStatus['feature'];

export function useFeature(name: FeatureName): FeatureStatus | undefined {
  return useStore((state) => state.status?.features.find(({ feature }) => feature === name));
}

/** Offers the files that a feature needs, and follows the download. */
export function FeatureDownload({ name, title }: { name: FeatureName; title?: string }) {
  const { t } = useTranslation();
  const feature = useFeature(name);
  const notes = useFeature('notes');
  const download = useStore((state) => state.download);
  if (!feature || feature.installed) return null;
  if (!feature.available) return <Message>{t('download.unavailable')}</Message>;

  const mine = download?.feature === name ? download : null;
  const busy = download?.state === 'running';
  // With its own title it stands alone, outside a titled card.
  const Heading = title ? 'h2' : 'h3';
  return (
    <Message problem={mine?.state === 'failed'}>
      <Heading className="font-semibold">{title ?? t(`feature.${name}.title`)}</Heading>
      {mine?.state === 'running' ? (
        <div className="mt-2 flex flex-col gap-2">
          <Progress label={t('download.progress')} done={mine.done} total={mine.total} />
          <p>
            {t('download.amount', { done: gigabytes(mine.done), total: gigabytes(mine.total) })}
          </p>
          <div>
            <Button variant="secondary" onClick={() => void engine('POST', '/install/cancel')}>
              {t('download.pause')}
            </Button>
          </div>
        </div>
      ) : (
        <div className="mt-1 flex flex-col gap-3">
          <p>
            {mine?.state === 'failed'
              ? t(`problem.${mine.code ?? 'download_failed'}`)
              : t('download.offer', { size: gigabytes(feature.download_size) })}
            {name !== 'notes' && notes && !notes.installed && (
              <> {t('download.shared', { size: gigabytes(notes.download_size) })}</>
            )}
          </p>
          <div>
            <Button
              disabled={busy}
              onClick={() => void engine('POST', `/features/${name}/install`)}
            >
              {t(mine ? 'download.continue' : 'download.start')}
            </Button>
          </div>
        </div>
      )}
    </Message>
  );
}
