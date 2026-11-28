/** Unmeasured is shown as hatched "no data", never as 0. */
export function NoData({ children = 'no data' }) {
  return <span className="hatch rounded px-1.5 py-0.5 text-xs text-ink-2">{children}</span>
}

/** A share value, or the hatched "no data" when it wasn't measured. */
export function ShareValue({ value, format }) {
  const text = format(value)
  return text == null ? <NoData /> : <>{text}</>
}
