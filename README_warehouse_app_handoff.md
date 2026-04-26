# warehouse-app / 倉庫搬送シミュレーションアプリ 引き継ぎ README

## 1. 目的

このアプリは、倉庫内の搬送ロボットの走行経路をWeb上で設計し、ノード、導線、距離、旋回、円弧導線を使って簡易シミュレーションするためのシステムです。

主な目的は次の通りです。

- 倉庫マップ上にノードを配置する
- ノード間に直線導線・円弧導線を作成する
- 実距離スケールを使って導線長を管理する
- ロボットの移動時間、旋回時間、合計時間を計算する
- タイムラインと距離×時間グラフで挙動を確認する
- 円弧導線では停止旋回ではなく、減速走行として扱う

---

## 2. 技術構成

### backend

- Python
- FastAPI
- SQLAlchemy
- PostgreSQL
- Alembic
- Uvicorn

### frontend

- React
- TypeScript
- Vite
- Recharts
- SVGベースのマップエディタ

---

## 3. 主要ファイル

```text
warehouse-app/
├─ backend/
│  ├─ app/
│  │  ├─ api/routers/
│  │  │  ├─ edges.py
│  │  │  ├─ maps.py
│  │  │  ├─ nodes.py
│  │  │  ├─ mvp_simulations.py
│  │  │  └─ ...
│  │  ├─ models/
│  │  │  ├─ map_edge.py
│  │  │  ├─ map_node.py
│  │  │  ├─ warehouse_map.py
│  │  │  └─ ...
│  │  ├─ schemas/
│  │  │  ├─ edge.py
│  │  │  ├─ map.py
│  │  │  └─ ...
│  │  ├─ services/
│  │  │  └─ edge_cleanup.py
│  │  └─ simulation_core/
│  │     ├─ engine.py
│  │     ├─ geometry.py
│  │     └─ intersection.py
│  ├─ alembic/
│  │  └─ versions/
│  │     └─ a3c9f8b0d4e2_add_arc_fields.py
│  └─ app/main.py
│
└─ frontend/
   └─ src/
      ├─ pages/
      │  ├─ MapEditorPage.tsx
      │  ├─ MvpSimulationPage.tsx
      │  └─ SimulationComparisonPage.tsx
      └─ components/
         └─ simulation/
            └─ DistanceTimeChart.tsx
```

---

## 4. 実装済み機能

### 4.1 マップエディタ

`frontend/src/pages/MapEditorPage.tsx` が中心です。

実装済み機能は以下です。

- ノード追加
- ノード削除
- 導線追加
- 導線削除
- ノードドラッグ移動
- ノード移動後の接続導線長再計算
- 背景画像表示
- ズーム
- パン
- Shift押下中の水平・垂直スナップ
- PowerPoint風ガイド表示
- 2点間距離によるスケール設定
- `warehouse_maps.scale_ratio` へのスケール保存
- 保存済みスケールの復元
- 距離確認モード
- 旋回角度確認・調整モード
- 導線上にノードを置いた場合の自動分割
- 円弧導線の描画
- 重複導線検出・削除UI

---

## 5. スケール管理仕様

### 5.1 scale_ratio の意味

`scale_ratio` は「1pxあたり何mか」を表します。

```text
scale_ratio = 0.05
```

の場合、

```text
100px = 5m
```

です。

### 5.2 保存先

```text
warehouse_maps.scale_ratio
```

### 5.3 推奨API

```http
PUT /api/projects/{project_id}/map/scale
Content-Type: application/json
```

```json
{
  "scale_ratio": 0.05
}
```

### 5.4 legacy形式

以下の形式も互換性維持のため残っています。

```json
{
  "point1": { "x": 0, "y": 0 },
  "point2": { "x": 100, "y": 0 },
  "real_distance_m": 5
}
```

ただし今後は `scale_ratio` を直接送る形式を使ってください。legacy形式を使うと、レスポンスヘッダ `X-WarehouseMap-Warning` が返る設計です。

---

## 6. 導線長 length_m の仕様

### 6.1 基本方針

シミュレーションでは、原則として `map_edges.length_m` を正しい距離として扱います。

### 6.2 新規導線作成時

frontend側で次を計算します。

```text
length_m = ノード間px距離 × scale_ratio
```

backend側 `edges.py` では、`payload.length_m` が正の値ならそれを優先します。

### 6.3 ノード移動時

ノードをドラッグ移動した場合、そのノードに接続している導線の `length_m` をfrontend側で再計算し、以下で保存します。

```http
PUT /api/projects/{project_id}/edges/{edge_id}
```

---

## 7. 導線上ノード配置による自動分割

### 7.1 仕様

既存導線上または導線近くにノードを追加すると、既存導線を2本に分割します。

```text
A ───────── B
```

導線上に C を追加すると、

```text
A ─── C ─── B
```

になります。

### 7.2 処理の流れ

frontend側 `MapEditorPage.tsx` で処理しています。

```text
1. クリック座標を取得
2. 既存導線との距離を判定
3. 導線に近ければ導線上へ投影
4. ノード作成
5. 旧導線をDELETE
6. 新導線2本をPOST
```

確認されるAPI例:

```text
POST   /api/projects/{project_id}/nodes
DELETE /api/projects/{project_id}/edges/{edge_id}
POST   /api/projects/{project_id}/edges
POST   /api/projects/{project_id}/edges
```

### 7.3 注意点

円弧導線を単純分割すると、`control_x` / `control_y` の扱いが不自然になる可能性があります。

今後の改善候補:

- 円弧導線は自動分割対象から除外する
- 円弧導線を分割した場合、一旦直線2本に変換する
- 円弧分割専用ロジックを作る

---

## 8. 円弧導線仕様

### 8.1 追加カラム

`map_edges` に以下のカラムを追加済みです。

```text
edge_type
control_x
control_y
curve_radius_m
curve_speed_factor
```

### 8.2 edge_type

```text
straight
arc
```

通常導線は `straight`、円弧導線は `arc` です。

### 8.3 円弧導線の例

```json
{
  "from_node_id": 41,
  "to_node_id": 43,
  "direction_type": "bidirectional",
  "length_m": 13.01,
  "width_m": 1.0,
  "max_speed": 1.0,
  "capacity": 1,
  "penalty_weight": 1.0,
  "enabled": true,
  "edge_type": "arc",
  "control_x": 650,
  "control_y": 430,
  "curve_radius_m": 8.0,
  "curve_speed_factor": 0.7
}
```

### 8.4 走行仕様

円弧導線では、ノード上で停止して旋回するのではなく、円弧導線上を減速走行します。

```text
通常導線:
node到着 → 停止 → 旋回 → 次導線へ進入

円弧導線:
nodeから円弧へ進入 → 円弧上を減速走行 → 次nodeへ到着
```

### 8.5 減速倍率

```text
effective_speed = move_speed_mps × edge.max_speed × curve_speed_factor
```

`edge_type !== "arc"` の場合、`curve_speed_factor` は使いません。

半径が小さいほど `curve_speed_factor` は小さくなり、最高速度が下がります。

例:

```text
radius < 2m   -> 0.35
radius < 5m   -> 0.50
radius < 10m  -> 0.70
radius < 20m  -> 0.85
それ以上      -> 1.00
```

---

## 9. 旋回判定仕様

### 9.1 通常導線

連続する2本の導線の向きが変わる場合、中心ノード上で旋回します。

```text
移動 → node到着 → turning → turn_end → 次導線へ移動
```

### 9.2 円弧導線が関係する場合

現在のMVP仕様では、前後どちらかの導線が円弧の場合、ノード上での停止旋回を省略します。

```text
直線 → 円弧
円弧 → 直線
円弧 → 円弧
```

タイムライン例:

```text
Node 43 に到着（通過: 円弧減速、減速倍率 0.70）
```

---

## 10. 距離確認モード

操作:

```text
1. 距離確認モードを選択
2. ノードを2つクリック
3. 直線距離と保存導線長を表示
```

表示:

```text
直線距離
保存導線長
```

保存導線長が「導線なし」の場合、2ノード間に登録済み導線がありません。

---

## 11. 旋回角度確認・調整モード

### 11.1 旋回角度の意味

中心ノードに接続された2本の導線のなす角度です。

```text
A ─ B
    │
    C
```

中心ノードを B とすると、BA方向とBC方向の角度を計算します。

### 11.2 操作

```text
1. 旋回角度調整モードを選択
2. 中心ノードをクリック
3. 接続導線が2本なら自動で角度表示
4. 接続導線が3本以上なら、対象導線を2本選択
5. 目標角度を入力
6. 目標角度を適用
```

### 11.3 調整方式

角度調整は導線そのものを直接変形するのではなく、調整側ノードを中心ノードの周囲で回転移動させます。

```text
中心ノード固定
固定側導線固定
調整側ノードを回転移動
```

### 11.4 注意点

調整側ノードに他の導線が接続されている場合、その導線の距離や角度も変わります。

今後、より安全にするなら、角度調整時に中間ノードを自動挿入する方式も検討してください。

---

## 12. MVPシミュレーション仕様

### 12.1 ルート指定

```json
{
  "robot_id": 1,
  "path_node_ids": [39, 40, 41, 43, 44, 42, 39]
}
```

### 12.2 重要注意: 直接導線がないノード間

現在のシミュレーションでは、指定された隣接ノード間に導線が存在しない場合、座標距離で補完してしまう可能性があります。

例:

```text
[39, 40, 41, 43, 44, 39]
```

このとき `44 → 39` に直接導線が無ければ、非常に長い直線距離として計算される可能性があります。

正しくは、導線が存在するノード列を指定します。

```text
[39, 40, 41, 43, 44, 42, 39]
```

今後の最優先改善として、導線が存在しない場合は補完せず、エラーにすることを推奨します。

---

## 13. 重複導線管理

### 13.1 重複検出API

```http
GET /api/projects/{project_id}/edges/duplicates
```

### 13.2 重複削除API

```http
DELETE /api/projects/{project_id}/edges/duplicates
```

### 13.3 自動削除設定

`backend/app/core/config.py` に以下があります。

```text
AUTO_CLEAN_DUPLICATES
DUPLICATE_CLEAN_INTERVAL_SECONDS
```

`.env` 例:

```env
AUTO_CLEAN_DUPLICATES=false
DUPLICATE_CLEAN_INTERVAL_SECONDS=3600
```

自動削除は実データを削除するため、本番ではまず dry-run モードを追加することを推奨します。

---

## 14. よくある問題

### 14.1 Failed to fetch

frontend と backend の接続エラーです。

確認:

```text
http://127.0.0.1:8000/api/projects
```

backend が起動しているか、CORS設定が正しいか確認してください。

### 14.2 comparison_presets does not exist

MVPでは comparison presets はコアではありません。

一時対応:

- frontendで呼び出しを止める
- backendでテーブル不存在時に空配列を返す
- 必要になった時点でDBテーブルを作成する

### 14.3 MapEdgeCreate object has no attribute length_m

`backend/app/schemas/edge.py` の `MapEdgeCreate` に `length_m` が無い場合に発生します。

現在は `MapEdgeBase` に以下を入れる方針です。

```python
length_m: float | None = Field(default=None, gt=0)
```

### 14.4 arc用カラムが存在しない

DBマイグレーション未適用です。

```powershell
cd backend
python -m alembic upgrade head
```

---

## 15. 起動手順

### backend

```powershell
cd C:\Users\81803\Documents\PDF\warehouse-app\backend
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

### frontend

```powershell
cd C:\Users\81803\Documents\PDF\warehouse-app\frontend
npm run dev
```

---

## 16. GitHubに反映する手順

### 16.1 状態確認

```powershell
cd C:\Users\81803\Documents\PDF\warehouse-app
git status
```

### 16.2 READMEを配置

このファイルを以下に保存します。

```text
C:\Users\81803\Documents\PDF\warehouse-app\README.md
```

### 16.3 変更をステージング

```powershell
git add .
```

### 16.4 コミット

```powershell
git commit -m "update map editor simulation features"
```

### 16.5 リモート確認

```powershell
git remote -v
```

リモートが無い場合:

```powershell
git remote add origin https://github.com/Tall369Tall/warehouse-app.git
```

既に別URLがある場合:

```powershell
git remote set-url origin https://github.com/Tall369Tall/warehouse-app.git
```

### 16.6 ブランチ名を main に統一

```powershell
git branch -M main
```

### 16.7 push

```powershell
git push -u origin main
```

2回目以降:

```powershell
git push
```

---

## 17. 次に実装すべき候補

優先度順です。

```text
1. シミュレーション実行前に、隣接ノード間の導線存在チェックを入れる
2. 導線が無い場合、座標距離補完ではなくエラーにする
3. 旋回角度をマップ上に円弧で可視化する
4. 固定側導線と調整側導線を色分けする
5. 円弧導線の制御点をドラッグ編集できるようにする
6. 円弧導線を分割する場合の専用処理を作る
7. 重複導線自動削除に dry-run モードを追加する
8. 背景画像の永続表示と画像取得URLを整理する
```

---

## 18. 次のAIエージェントへの注意

このプロジェクトでは、単純なノード座標距離ではなく、基本的に `map_edges.length_m` を正とします。

円弧導線は以下の特別扱いがあります。

```text
edge_type = "arc"
curve_speed_factor を使って移動速度を下げる
ノード上の停止旋回は省略する
```

また、ルート指定時に存在しない導線をまたぐと、異常に長い距離が出る可能性があります。

最優先の改善は、**ルートの隣接ノード間に導線が存在するか検証し、存在しなければエラーにすること**です。
