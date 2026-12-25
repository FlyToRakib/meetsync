import type { ActionItem } from '@contracts';
import { useTranslation } from 'react-i18next';
import { Checkbox, Empty } from '@/components/ui';
import { ownerName } from '@/lib/people';
import { engine, refresh, useEngine } from '@/lib/store';

export function Actions() {
  const { t, i18n } = useTranslation();
  const { value } = useEngine<ActionItem[]>('/actions');
  if (!value) return null;
  if (value.length === 0) return <Empty>{t('empty.actions')}</Empty>;
  return (
    <ul className="flex flex-col gap-4 rounded-xl border border-border bg-surface p-6">
      {value.map((item) => {
        const { bangla, english, owner, deadline } = item;
        const text = (i18n.language === 'bn' ? (bangla ?? english) : (english ?? bangla)) ?? '';
        const about = [
          owner &&
            ownerName(
              owner,
              [
                { number: 0, name: '' },
                { number: 1, name: '' },
              ],
              t,
            ),
          deadline,
          item.meeting_title || t('meetings.untitled'),
        ];
        return (
          <li key={item.id}>
            <Checkbox
              label={text}
              hint={about.filter(Boolean).join(' · ')}
              checked={item.done}
              onChange={({ target }) => {
                void engine('PATCH', `/actions/${item.id}`, { done: target.checked }).then(refresh);
              }}
            />
          </li>
        );
      })}
    </ul>
  );
}
