import { useState } from 'react';
import { useTranslation } from 'react-i18next';
import { Select } from '@/components/ui';
import { languages, setLanguage, type Language } from '@/lib/i18n';
import { getTheme, setTheme, themes, type Theme } from '@/lib/theme';

export function Settings() {
  const { t, i18n } = useTranslation();
  const [theme, setSelected] = useState(getTheme);
  return (
    <div className="flex flex-col gap-6">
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
    </div>
  );
}
