import { CartesianGrid, Line, LineChart, ReferenceLine, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';

type ChartPoint = { date: string; fullDate?: string; value: number | null; average?: number | null; recordCount?: number; rangeText?: string };

export default function TrendChart({ data, metricLabel, showWeightLines, targetWeight }: {
  data: ChartPoint[];
  metricLabel: string;
  showWeightLines: boolean;
  targetWeight: number | null;
}) {
  return <ResponsiveContainer width="100%" height={260}>
    <LineChart data={data}>
      <CartesianGrid stroke="#e7ecea" strokeDasharray="3 5" vertical={false} />
      <XAxis dataKey="date" />
      <YAxis domain={['dataMin - 1', 'dataMax + 1']} />
      <Tooltip content={({ active, payload, label }) => active && payload?.length ? <div className="trend-tooltip">
        <strong>{payload[0]?.payload?.fullDate || label}</strong>
        <span>{metricLabel}：{payload[0]?.payload?.value ?? '—'}</span>
        <span>当天记录：{payload[0]?.payload?.recordCount ?? 1} 条</span>
        <span>数值范围：{payload[0]?.payload?.rangeText || '—'}</span>
      </div> : null} />
      {showWeightLines && targetWeight !== null && <ReferenceLine y={targetWeight} stroke="#d97706" strokeDasharray="5 5" label="目标" />}
      <Line type="monotone" dataKey="value" name={metricLabel} stroke="#0f766e" strokeWidth={2} dot={{ r: 3 }} />
      {showWeightLines && <Line type="monotone" dataKey="average" name="7日均线" stroke="#f59e0b" strokeWidth={3} dot={false} connectNulls />}
    </LineChart>
  </ResponsiveContainer>;
}
