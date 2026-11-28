export function Card({ title, subtitle, action, id, children, className = '' }) {
  return (
    <section id={id} className={`scroll-mt-4 rounded-xl border border-line bg-surface p-5 sm:p-7 ${className}`}>
      {(title || action) && (
        <header className="mb-3 flex flex-wrap items-baseline justify-between gap-x-4 gap-y-1">
          <div className="min-w-0">
            {title && <h2 className="text-base font-semibold">{title}</h2>}
            {subtitle && <p className="text-sm text-ink-2">{subtitle}</p>}
          </div>
          {action}
        </header>
      )}
      {children}
    </section>
  )
}
