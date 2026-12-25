import type { Meeting } from '@contracts';
import { useTranslation } from 'react-i18next';
import { Button, Card, Message } from '@/components/ui';
import { useEngine, useStore } from '@/lib/store';
import { MeetingRow } from './meetings';
import { SessionSetup } from './setup';

export function Failure() {
  const { t } = useTranslation();
  const { engine, audio } = useStore((state) => state.services);
  const failed = (['engine', 'audio'] as const).filter(
    (name) => ({ engine, audio })[name] === 'failed',
  );
  if (engine === 'installing') return <Message>{t('failure.installing')}</Message>;
  if (failed.length === 0) return null;
  return (
    <Message problem>
      <h2 className="font-semibold">{t('failure.title')}</h2>
      {failed.map((name) => (
        <p key={name}>{t(`failure.${name}`)}</p>
      ))}
      <div className="mt-3">
        <Button onClick={() => void window.meetsync.retry()}>{t('failure.retry')}</Button>
      </div>
    </Message>
  );
}

function Update() {
  const { t } = useTranslation();
  const version = useStore((state) => state.services.update);
  if (!version) return null;
  return (
    <Message>
      {t('update.available', { version })}{' '}
      <a
        className="font-medium text-accent underline"
        href={`https://github.com/FlyToRakib/meetsync/releases/tag/v${version}`}
        target="_blank"
        rel="noreferrer"
      >
        {t('update.get')}
      </a>
    </Message>
  );
}

export function Home({ onOpen }: { onOpen: (id: number) => void }) {
  const { t } = useTranslation();
  const { value: meetings } = useEngine<Meeting[]>('/meetings');
  return (
    <div className="flex flex-col gap-6">
      <Failure />
      <Update />
      <Card title={t('setup.title')}>
        <SessionSetup />
      </Card>
      {meetings && meetings.length > 0 && (
        <Card title={t('home.recent')}>
          <ul className="-mx-3 flex flex-col">
            {meetings.slice(0, 3).map((meeting) => (
              <MeetingRow key={meeting.id} meeting={meeting} onOpen={onOpen} />
            ))}
          </ul>
        </Card>
      )}
    </div>
  );
}
