import { useId, type ComponentProps, type ReactNode } from 'react';

const base =
  'inline-flex h-10 items-center justify-center rounded-lg px-4 font-medium transition-colors disabled:opacity-50';
const variants = {
  primary: 'bg-accent text-on-accent hover:opacity-90',
  secondary: 'border border-control bg-surface hover:bg-background',
};

export function Button({
  variant = 'primary',
  ...props
}: Omit<ComponentProps<'button'>, 'className'> & { variant?: keyof typeof variants }) {
  return <button type="button" className={`${base} ${variants[variant]}`} {...props} />;
}

export function Card({ title, children }: { title: string; children: ReactNode }) {
  const id = useId();
  return (
    <section aria-labelledby={id} className="rounded-xl border border-border bg-surface p-6">
      <h2 id={id} className="mb-4 text-base font-semibold">
        {title}
      </h2>
      {children}
    </section>
  );
}

export function Select({
  label,
  children,
  ...props
}: Omit<ComponentProps<'select'>, 'className' | 'id'> & { label: string }) {
  const id = useId();
  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="font-medium">
        {label}
      </label>
      <select
        id={id}
        className="h-10 w-full max-w-sm rounded-lg border border-control bg-surface px-3"
        {...props}
      >
        {children}
      </select>
    </div>
  );
}
