# 最小構成：GitHubラベルをステートマシンにする

Warp や Cloudflare/Astro が採用している「GitHubラベル＝状態」のパターンを、最小構成の設計例として示します。オーケストレーターは状態を持たず、Issue のラベルとコメントから毎回状態を復元します。

## 状態遷移

```mermaid
stateDiagram-v2
    [*] --> needs_triage: Issue作成
    needs_triage --> needs_info: 情報不足
    needs_info --> needs_triage: 報告者が追記
    needs_triage --> ready_for_spec: 再現できた
    needs_triage --> wontfix: 仕様どおり / 重複
    ready_for_spec --> spec_review: Spec Agent が計画を投稿
    spec_review --> ready_for_impl: 人間が承認（仕様ゲート）
    spec_review --> ready_for_spec: 差し戻し
    ready_for_impl --> in_progress: Impl Agent が着手
    in_progress --> verifying: PR作成
    verifying --> in_progress: テスト/シナリオ失敗（リトライ上限まで）
    verifying --> needs_human: リトライ上限 / 高リスク領域
    verifying --> ready_for_review: 全チェック合格
    ready_for_review --> merged: 人間 or 自動マージ（領域ポリシー次第）
    merged --> [*]
```

## ラベル定義

| ラベル | 担当 | トリガーされる処理 |
|---|---|---|
| `factory:needs-triage` | Triage Agent | 再現・分類・重複チェック |
| `factory:needs-info` | 人間（報告者） | — |
| `factory:ready-for-spec` | Spec Agent | 計画と受け入れ基準をコメント |
| `factory:spec-review` | 人間 | 承認で `ready-for-impl` に |
| `factory:ready-for-impl` | Impl Agent | サンドボックスで実装しPR作成 |
| `factory:verifying` | CI + Review Agent | テスト・シナリオ・AIレビュー |
| `factory:needs-human` | 人間 | エスカレーション |
| `factory:ready-for-review` | 人間 / 自動マージ | 領域ポリシーで判断 |
| `risk:high` | — | 付いていれば自動マージ禁止 |

## GitHub Actions の骨組み（擬似コード）

```yaml
on:
  issues: { types: [labeled] }
  pull_request: { types: [opened, synchronize] }

jobs:
  dispatch:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Resolve state from labels/comments   # 状態は外部に持たない
        run: ./factory/resolve-state.sh
      - name: Run agent for current state
        run: ./factory/run-agent.sh "$STATE"       # 状態ごとのプロンプト/スキル
        env:
          # 本番資格情報は渡さない。必要最小限のトークンのみ
          GITHUB_TOKEN: ${{ secrets.FACTORY_BOT_TOKEN }}
```

## 運用ルールの例

- 1 Issue あたりの最大リトライ：3回 → 超えたら `needs-human`
- 1 Issue あたりのトークン上限を設定し、超過時は停止して報告
- `risk:high`（auth / billing / public-api / migrations のパス変更で自動付与）は必ず人間がマージ
- ファクトリー自体のワークフローは別リポジトリで管理し、テスト可能にする
