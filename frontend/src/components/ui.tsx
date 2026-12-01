import { useEffect, useId, useRef } from 'react';
import { X, Aperture } from 'lucide-react';
import type { ButtonHTMLAttributes, ReactNode } from 'react';

export function Button({
  className = '',
  variant = 'default',
  children,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: 'default' | 'primary' | 'quiet' | 'danger';
  children: ReactNode;
}) {
  return (
    <button type="button" className={`button button-${variant} ${className}`} {...props}>
      {children}
    </button>
  );
}

export function Brand() {
  return (
    <a href="/" className="brand" aria-label="MartinSnap Startseite">
      <span className="brand-mark">
        <Aperture size={22} strokeWidth={1.7} />
      </span>
      <span>
        Martin<span className="font-normal text-muted">Snap</span>
      </span>
    </a>
  );
}

export function Modal({
  open,
  onClose,
  title,
  children,
  wide = false,
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
  wide?: boolean;
}) {
  const ref = useRef<HTMLDialogElement>(null);
  const titleId = useId();
  useEffect(() => {
    const dialog = ref.current;
    if (open && !dialog?.open) dialog?.showModal();
    if (!open && dialog?.open) dialog.close();
  }, [open]);
  return (
    <dialog
      ref={ref}
      className={`modal ${wide ? 'modal-wide' : ''}`}
      aria-labelledby={titleId}
      onClose={onClose}
      onCancel={(event) => {
        // Keep React's shortcut guard in step with the native dialog state.
        event.preventDefault();
        onClose();
      }}
      onClick={(event) => {
        if (event.target !== event.currentTarget) return;
        const rect = event.currentTarget.getBoundingClientRect();
        if (
          event.clientX < rect.left ||
          event.clientX > rect.right ||
          event.clientY < rect.top ||
          event.clientY > rect.bottom
        )
          onClose();
      }}
    >
      <div className="flex items-center justify-between gap-6 border-b border-line px-6 py-5">
        <h2 id={titleId} className="text-lg font-medium tracking-tight">
          {title}
        </h2>
        <button type="button" className="icon-button" onClick={onClose} aria-label="Schließen">
          <X size={18} />
        </button>
      </div>
      <div className="p-6">{children}</div>
    </dialog>
  );
}

export function Field({
  label,
  htmlFor,
  children,
  hint,
}: {
  label: string;
  htmlFor: string;
  children: ReactNode;
  hint?: string;
}) {
  return (
    <div className="space-y-2.5">
      <label htmlFor={htmlFor} className="block text-sm text-soft">
        {label}
      </label>
      {children}
      {hint && <p className="text-sm leading-relaxed text-muted">{hint}</p>}
    </div>
  );
}
