import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
  ReferenceLine,
  Legend,
} from "recharts";

export default function DistanceTimeChart({ timeline }: any) {
  const data = timeline.map((p: any) => ({
    time: Number(p.time_sec.toFixed(2)),
    distance: Number(p.distance_m.toFixed(2)),
    status: p.status,
  }));

  const turningPoints = data.filter((p: any) => p.status === "turning");

  return (
    <div style={{ marginTop: 20 }}>
      <h3>距離 × 時間グラフ</h3>

      <ResponsiveContainer width="100%" height={300}>
        <LineChart data={data}>
          <CartesianGrid strokeDasharray="3 3" />

          <XAxis dataKey="time" />
          <YAxis />

          <Tooltip />
          <Legend />

          {turningPoints.map((p: any, i: number) => (
            <ReferenceLine key={i} x={p.time} strokeDasharray="4 4" />
          ))}

          <Line type="linear" dataKey="distance" strokeWidth={3} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}