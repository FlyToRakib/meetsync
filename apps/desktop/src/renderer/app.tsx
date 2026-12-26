import { BookA, CalendarDays, House, ListChecks, Settings as SettingsIcon } from 'lucide-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import type { ServiceState } from '@shared/ipc';
import { Actions } from '@/features/actions';
import { Dictionary } from '@/features/dictionary';
import { Guide, guideSeen } from '@/features/guide';
import { Home } from '@/features/home';
import { Live } from '@/features/live';
import { Meetings, type OpenMeeting } from '@/features/meetings';
import { Settings } from '@/features/settings';
import { useStore } from '@/lib/store';

const pages = {
  home: House,
  meetings: CalendarDays,
  actions: ListChecks,
  dictionary: BookA,
  settings: SettingsIcon,
};
type Page = keyof typeof pages;

const severity: ServiceState[] = ['ready', 'starting', 'installing', 'restarting', 'failed'];

function Status() {
  const { t } = useTranslation();
  const { engine, audio } = useStore((state) => state.services);
  const worst = severity.indexOf(engine) > severity.indexOf(audio) ? engine : audio;
  const color = { ready: 'bg-accent', failed: 'bg-danger' }[worst as string] ?? 'bg-control';
  return (
    <p role="status" className="flex items-center gap-2 px-3 text-muted">
      <span aria-hidden className={`size-2 shrink-0 rounded-full ${color}`} />
      <span className="max-[1099px]:sr-only">{t(`service.${worst}`)}</span>
    </p>
  );
}

export function App() {
  const { t } = useTranslation();
  const [page, setPage] = useState<Page>('home');
  const [meeting, setMeeting] = useState<OpenMeeting | null>(null);
  const [guide, setGuide] = useState(() => !guideSeen());
  const live = useStore((state) => state.services.live);

  const openMeeting = (id: number) => {
    setMeeting({ id });
    setPage('meetings');
  };
  // A running meeting takes the place of the home page.
  const showLive = page === 'home' && live !== null;
  if (guide && !live) {
    return (
      <Guide
        onDone={() => {
          setGuide(false);
          setPage('home');
        }}
      />
    );
  }
  return (
    <div className="flex h-screen">
      <aside className="flex w-56 shrink-0 flex-col border-r border-border bg-surface p-3 max-[1099px]:w-[4.25rem]">
        <p className="px-3 py-4 text-lg font-semibold max-[1099px]:sr-only">MeetSync</p>
        <nav aria-label={t('nav.label')} className="flex flex-1 flex-col gap-1">
          {(Object.keys(pages) as Page[]).map((name) => {
            const Icon = pages[name];
            const label = t(name === 'home' && live ? 'nav.live' : `nav.${name}`);
            return (
              <button
                key={name}
                type="button"
                title={label}
                aria-current={page === name ? 'page' : undefined}
                onClick={() => {
                  setPage(name);
                  if (name === 'meetings') setMeeting(null);
                }}
                className="flex h-10 items-center gap-3 rounded-lg px-3 text-left transition-colors hover:bg-background aria-[current=page]:bg-accent-soft aria-[current=page]:font-medium"
              >
                <Icon aria-hidden className="size-5 shrink-0" />
                <span className="truncate max-[1099px]:sr-only">{label}</span>
              </button>
            );
          })}
        </nav>
        <Status />
      </aside>
      <main className={`min-w-0 flex-1 ${showLive ? '' : 'overflow-y-auto p-8'}`}>
        {showLive && <Live live={live} onEnded={openMeeting} />}
        {page === 'meetings' && <Meetings open={meeting} onOpen={setMeeting} />}
        {!showLive && page !== 'meetings' && (
          <div className="mx-auto flex max-w-3xl flex-col gap-6">
            <h1 className="text-2xl font-semibold">
              {t(page === 'home' ? 'home.title' : `nav.${page}`)}
            </h1>
            {page === 'home' && <Home onOpen={openMeeting} />}
            {page === 'actions' && <Actions />}
            {page === 'dictionary' && <Dictionary />}
            {page === 'settings' && (
              <Settings
                onGuide={() => {
                  setGuide(true);
                }}
              />
            )}
          </div>
        )}
      </main>
    </div>
  );
}
