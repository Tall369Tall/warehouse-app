# MVP Core Redesign

このブランチ相当の改造では、WCS/RCSへ依存しない「本体」部分として `backend/app/simulation_core/` を追加しています。

## 追加した仕様

- 移動速度 `move_speed_mps`
- 旋回速度 `turn_speed_degps`
- ノード到着後、次の導線へ向きを変えるまで移動不可
- 旋回中は距離が増えず、タイムライン上では `turning` として記録
- 接続導線数が3本以上のノードは自動的に交差点扱い

## 追加した主なファイル

```text
backend/app/simulation_core/
├─ geometry.py
├─ intersection.py
└─ engine.py

backend/app/api/routers/mvp_simulations.py
backend/app/schemas/mvp_simulation.py
frontend/src/pages/MvpSimulationPage.tsx
```

## API

```http
POST /api/projects/{project_id}/mvp-simulation/run
```

リクエスト例:

```json
{
  "route_node_ids": [1, 2, 3],
  "move_speed_mps": 1.0,
  "turn_speed_degps": 45.0
}
```

## フロント画面

```text
/projects/{projectId}/mvp-simulation
```

プロジェクト詳細画面から「MVP単一ロボットへ進む」で遷移できます。
