import { Line, LineChart, ResponsiveContainer, YAxis } from 'recharts'

function LastDot({ cx, cy, index, value, lastIndex }) {
  if (index !== lastIndex || value == null) return <g />
  return <circle cx={cx} cy={cy} r={4} fill="var(--ink)" stroke="var(--surface)" strokeWidth={2} />
}

/** De-emphasis gray line with the latest day as an ink dot. Unmeasured days are gaps, not zeros. */
export function Sparkline({ values }) {
  const data = values.map((v, i) => ({ i, v }))
  return (
    <div className="mt-3 h-8" aria-hidden="true">
      <ResponsiveContainer width="100%" height="100%">
        <LineChart data={data} margin={{ top: 4, right: 4, bottom: 4, left: 4 }}>
          <YAxis hide domain={['dataMin - 0.02', 'dataMax + 0.02']} />
          <Line dataKey="v" stroke="var(--series-2)" strokeWidth={1.5} isAnimationActive={false} connectNulls={false}
                dot={(p) => <LastDot key={p.index} {...p} lastIndex={data.length - 1} />} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  )
}
