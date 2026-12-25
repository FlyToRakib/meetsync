import { X } from 'lucide-react';
import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Button, Empty, Input } from '@/components/ui';
import { engine, refresh, useEngine } from '@/lib/store';

export function Dictionary() {
  const { t } = useTranslation();
  const { value: terms } = useEngine<string[]>('/dictionary');
  const [term, setTerm] = useState('');
  return (
    <div className="flex flex-col gap-6">
      <p className="text-muted">{t('dictionary.hint')}</p>
      <form
        className="flex gap-3"
        onSubmit={(event) => {
          event.preventDefault();
          void engine('POST', '/dictionary', { term }).then(() => {
            setTerm('');
            refresh();
          });
        }}
      >
        <Input
          label={t('dictionary.new')}
          value={term}
          maxLength={100}
          onChange={({ target }) => {
            setTerm(target.value);
          }}
        />
        <Button type="submit" disabled={!term.trim()}>
          {t('dictionary.add')}
        </Button>
      </form>
      {terms?.length === 0 && <Empty>{t('empty.dictionary')}</Empty>}
      <ul className="flex flex-wrap gap-2">
        {terms?.map((word) => (
          <li
            key={word}
            className="flex items-center gap-1 rounded-lg border border-border bg-surface pl-3"
          >
            {word}
            <button
              type="button"
              aria-label={t('dictionary.remove', { word })}
              className="flex size-9 items-center justify-center rounded-lg hover:bg-background"
              onClick={() => {
                void engine('POST', '/dictionary/delete', { term: word }).then(refresh);
              }}
            >
              <X aria-hidden className="size-4" />
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
