import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts'
import { shortDay } from '../../lib/format'
import { ChartTooltip } from './ChartTooltip'

const AXIS_TICK = { fill: 'var(--ink-2)', fontSize: 14, fontWeight: 500 }

function EndLabel({ x, y, index, lastIndex, text }) {
  if (index !== lastIndex || y == null) return null
  return <text x={x + 8} y={y} dy={4} fontSize={14} fontWeight={600} fill="var(--ink-2)">{text}</text>
}

/** Line chart: 2px lines, hairline grid, crosshair tooltip, a "since" marker, gaps for unmeasured days. */
export function TrendLines({ rows, series, names, since }) {
  const lastIndex = rows.length - 1
  return (
    <div className="h-56 sm:h-64">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={rows} margin={{ top: 8, right: 84, bottom: 0, left: 0 }}>
          <CartesianGrid vertical={false} stroke="var(--line)" />
          <XAxis dataKey="day" tickFormatter={shortDay} stroke="var(--axis)" tick={AXIS_TICK} tickLine={false} minTickGap={24} />
          <YAxis tickFormatter={(v) => `${Math.round(v * 100)}%`} domain={[0, 'auto']} stroke="var(--axis)"
                 tick={AXIS_TICK} tickLine={false} axisLine={false} width={52} />
          {since && (
            <ReferenceLine x={since} stroke="var(--ink-2)" strokeWidth={1}
                           label={{ value: `since ${shortDay(since)}`, position: 'insideTopLeft', fill: 'var(--ink-2)', fontSize: 14, fontWeight: 500 }} />
          )}
          <Tooltip content={<ChartTooltip series={series} names={names} />} cursor={{ stroke: 'var(--axis)', strokeWidth: 1 }} />
          {series.map((s) => (
            <Line key={s.key} dataKey={s.key} stroke={s.color} strokeWidth={2} strokeLinecap="round" strokeLinejoin="round"
                  connectNulls={false} isAnimationActive={false} dot={false}
                  activeDot={{ r: 4, fill: s.color, stroke: 'var(--surface)', strokeWidth: 2 }}
                  label={(p) => <EndLabel key={`${s.key}-${p.index}`} {...p} lastIndex={lastIndex} text={names[s.key]} />} />
          ))}
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
