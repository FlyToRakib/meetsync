import { useEffect, useId, useRef, type ComponentProps, type ReactNode } from 'react';
import { useTranslation } from 'react-i18next';

const base =
  'inline-flex min-h-10 items-center justify-center gap-2 rounded-lg px-4 font-medium transition-colors disabled:opacity-50';
const variants = {
  primary: 'bg-accent text-on-accent hover:brightness-90',
  secondary: 'border border-control bg-surface hover:bg-background',
  danger: 'border border-danger bg-surface text-danger hover:bg-background',
  quiet: 'px-2 text-accent hover:underline',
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

const field = 'h-10 w-full rounded-lg border border-control bg-surface px-3';

export function Select({
  label,
  children,
  ...props
}: Omit<ComponentProps<'select'>, 'className' | 'id'> & { label: string }) {
  const id = useId();
  return (
    <div className="flex max-w-sm flex-col gap-1.5">
      <label htmlFor={id} className="font-medium">
        {label}
      </label>
      <select id={id} className={field} {...props}>
        {children}
      </select>
    </div>
  );
}

export function Input({
  label,
  ...props
}: Omit<ComponentProps<'input'>, 'className' | 'id'> & { label: string }) {
  return <input aria-label={label} placeholder={label} className={field} {...props} />;
}

export function Checkbox({
  label,
  hint,
  ...props
}: Omit<ComponentProps<'input'>, 'className' | 'id' | 'type'> & { label: string; hint?: string }) {
  const id = useId();
  return (
    <div className="flex items-start gap-3">
      <input id={id} type="checkbox" className="mt-1 size-4 shrink-0 accent-accent" {...props} />
      <label htmlFor={id}>
        <span className="block">{label}</span>
        {hint && <span className="block text-muted">{hint}</span>}
      </label>
    </div>
  );
}

/** A message that says what happened. Problems are read aloud at once. */
export function Message({ problem = false, children }: { problem?: boolean; children: ReactNode }) {
  return (
    <div
      role={problem ? 'alert' : 'status'}
      className={`rounded-lg border px-4 py-3 ${problem ? 'border-danger' : 'border-border bg-accent-soft'}`}
    >
      {children}
    </div>
  );
}

export function Progress({ label, done, total }: { label: string; done: number; total: number }) {
  const percent = total > 0 ? Math.round((done / total) * 100) : 0;
  return (
    <div
      role="progressbar"
      aria-label={label}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-valuenow={percent}
      className="h-2 overflow-hidden rounded-full bg-border"
    >
      <div className="h-full bg-accent transition-[width]" style={{ width: `${percent}%` }} />
    </div>
  );
}

export function Empty({ children }: { children: ReactNode }) {
  return <p className="py-16 text-center text-muted">{children}</p>;
}

/** Ask before something that cannot be undone. */
export function Confirm({
  title,
  detail,
  action,
  onConfirm,
  onClose,
}: {
  title: string;
  detail: string;
  action: string;
  onConfirm: () => void;
  onClose: () => void;
}) {
  const { t } = useTranslation();
  const id = useId();
  const dialog = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  return (
    <dialog
      ref={dialog}
      aria-labelledby={id}
      onClose={onClose}
      className="m-auto w-full max-w-md rounded-xl border border-border bg-surface p-6 text-text backdrop:bg-black/50"
    >
      <h2 id={id} className="mb-2 text-base font-semibold">
        {title}
      </h2>
      <p className="mb-6 text-muted">{detail}</p>
      <div className="flex justify-end gap-3">
        <Button variant="secondary" onClick={onClose}>
          {t('common.cancel')}
        </Button>
        <Button
          variant="danger"
          onClick={() => {
            onConfirm();
            onClose();
          }}
        >
          {action}
        </Button>
      </div>
    </dialog>
  );
}
