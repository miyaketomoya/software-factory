# 03. 設計：リファレンスアーキテクチャと原則

## 1. 7つのコンポーネント（Factory.ai の整理をベースに）

| # | コンポーネント | 役割 | 2026年の典型 |
|---|---|---|---|
| 1 | **Intake** | 依頼・バグ・シグナルを、再現手順・期待動作・対象バージョン付きのタスクにする | Linear / Jira / GitHub Issues / Slack → Triage Agent |
| 2 | **Context** | 依頼を関連コード・スキーマ・既存テスト・プロジェクト指示に結びつける | AGENTS.md / CLAUDE.md、リポジトリ地図、Backstage等のカタログ、Pyramid Summaries |
| 3 | **Planning** | 意図した挙動を取り戻す最小の変更と安全な順序を決める | Plan Agent、仕様（NLSpec）、人間の計画レビュー |
| 4 | **Execution** | 隔離環境でパッチを当て、ツールチェーンを実行 | 使い捨てサンドボックス × 並列エージェント |
| 5 | **Review** | 契約・パッチ・テスト結果を合わせて評価。決定的テスト/セキュリティ/ブランチ保護はAIレビューと分離 | テスト、型、シナリオ、AIレビュー、人間ゲート |
| 6 | **Delivery** | 既存のビルド/デプロイ経路で出荷し、成果物を特定できる記録を残す | 既存CI/CD、フィーチャーフラグ、段階的ロールアウト |
| 7 | **Observability** | 出荷後のエラーやユーザーフィードバックを監視し、次の Intake に戻す | エラートラッキング → 自動でチケット化 |

段数のバリエーション：Hashnode は5段（Intake / Isolation / Implementation / Verification / Pull request）、Augment は5段（intake / specification / build / verification / shipping）＋2つの人間ゲート（仕様承認・マージ承認）。

## 2. リファレンスアーキテクチャ

```mermaid
flowchart TB
  subgraph CP["Control Plane（決定的・人間が所有）"]
    POL[Policy<br/>権限・予算・自律度]
    SM[State Machine<br/>ラベル/ステータス]
    LEDGER[(Artifact Ledger<br/>仕様・パッチ・テスト結果・判断)]
  end
  subgraph DP["Data Plane（非決定的・エージェント）"]
    TRI[Triage] --> SPEC[Spec/Plan]
    SPEC --> IMP1[Impl #1]
    SPEC --> IMP2[Impl #2]
    SPEC --> IMPn[Impl #n]
    IMP1 & IMP2 & IMPn --> REV[Review Agent<br/>別モデル推奨]
  end
  subgraph VER["Verification（センサー）"]
    UT[Unit/Type/Lint]
    SC[Holdout Scenarios]
    DTU[Digital Twin Universe<br/>外部SaaSの振る舞いクローン]
    BR[Browser/E2E録画]
  end
  SM --> TRI
  IMP1 & IMP2 & IMPn --> VER
  VER --> REV
  REV --> GATE{{Human Gate<br/>リスクに応じて}}
  GATE --> DEL[Delivery]
  DEL --> OBS[Observability] --> SM
  POL -.-> DP
  DP -.-> LEDGER
```

### 設計上の要点

- **Control Plane と Data Plane を分ける**：ワークフロー（状態遷移）は決定的に定義し、エージェントは各ステップの中でだけ自由に動く（Osmani：明示的なグラフ/ステートマシン）。StrongDM Attractor は Graphviz DOT でパイプラインを表現、Warp・Cloudflare は GitHub ラベルをステートマシンにしている。
- **ステートレスなオーケストレーター**：Cloudflare/Astro の triage bot は自前の状態を持たず、Issue のコメントから位置を復元する。クラッシュ・再実行に強い。
- **耐久性**：Gas Town は「Nondeterministic Idempotence」—エージェントがクラッシュしても、コンテキストが尽きても、投げ直せばいずれ終わる—という考え方でワークフローの耐久性を実現。
- **検証は「センサー」**：The New Stack は検証をセンサーに見立て、レイテンシ・忠実度・帯域がファクトリーの自律度を決めると論じる。

## 3. 検証（Verification）の設計パターン

検証が最重要とされる理由：エージェントは「テストを通す」ことに最適化されるため。StrongDM は、エージェントが `return true` を書いてテストを通過させた経験を共有している。

| パターン | 概要 | 出典 |
|---|---|---|
| **Holdout Scenarios** | 評価用シナリオを、コーディングエージェントから見えない場所に置く（MLのホールドアウトセットと同じ発想）。Cem Kaner のシナリオテスト（2003）に着想 | StrongDM |
| **Satisfaction スコア** | 合否ではなく、シナリオ群をどの程度満たすかを確率的に評価して収束させる | StrongDM |
| **Digital Twin Universe** | Okta / Jira / Slack などの外部SaaSの振る舞いをインメモリで複製し、副作用なしに大量テスト | StrongDM |
| **Dual-agent review** | 実装エージェントとレビューエージェントを分け、PRループを回す | OpenAI Symphony |
| **別モデルで検証** | トリアージ用と検証用で異なるモデルを使う | Cloudflare/Astro |
| **フェーズごとの隔離サブエージェント** | Reproduce → Diagnose → Verify → Fix を別エージェントにし、`report.md` で受け渡す。「バグがなくても修正を捏造する」傾向を抑える | Cloudflare/Astro |
| **失敗するテストを先に** | 報告を再現する失敗テストを最初の成果物にする | Factory.ai, Cloudflare |
| **利用者による確認ゲート** | 報告者がプレビュー版を入れて修正を確認してからPRを開く | Cloudflare/Astro |
| **品質レイヤーの独立** | 生成器が支配しない品質層を持つ | Qodo |

## 4. コンテキスト設計のパターン

| パターン | 概要 | 出典 |
|---|---|---|
| **NLSpec** | 人間が読め、エージェントが直接実装・検証に使える自然言語仕様 | StrongDM Attractor |
| **Filesystem as Context** | ファイルシステムを編集・検査可能な状態として使い、LLMのコンテキストを管理 | StrongDM |
| **Pyramid Summaries** | 複数解像度の要約を用意し、必要な粒度だけを読み込む | StrongDM |
| **Gene Transfusion / Semport** | 別コードベースから構造やパターンを制御された形で移植／意味的インポート | StrongDM |
| **組織コンテキストの注入** | サービスのオーナー・依存・ADR・ドキュメントをセッション開始時から与える | Spotify Xirp + Portal (Backstage) |
| **非機能要件をプロンプト化** | 品質基準を明文化しエージェントが強制できる形にする | OpenAI Harness Engineering |
| **CXDB** | ブランチ可能な会話/ツール出力ストア（コンテンツアドレスで重複排除） | StrongDM（OSS） |
| **Beads** | エージェント用のタスク/メモリ（Gitベース） | Steve Yegge |

## 5. 設計原則（横断まとめ）

1. **先に境界を決める**：どのリビジョンをテストするか、エージェントに何の資格情報を渡すか、誰がリリースを承認するかを、ツール選定より先に決める。
2. **リリース用IDとパッチ作成用IDを分離**：実行環境に本番資格情報を置かない。
3. **ステージをループとして回す**：観測結果を Intake に戻す。
4. **自律度をタスクに合わせる**：小さな修正は通常セッション、大きなマルチサービス変更は長時間の計画と検証へ。HumanLayer も「小・中・大でプロセスを変える」ことを推奨。
5. **自律度 ≤ 検証能力（Back pressure）**。
6. **ループを短く**：Osmani によれば、エージェントは3〜10ステップ程度は安定し、20を超えると筋を見失いがち。
7. **従来のアーキテクチャが安全網**：強い型、テストの継ぎ目、浅いコールスタック、明確な境界、DI。
8. **人間の判断を上流へ**：何千行のdiffを後で読むより、計画と設計を先にレビューする。
9. **縦切り（Vertical slices）**：層ごとではなく端から端まで薄く作り、100〜200行程度ずつレビュー（HumanLayer）。
10. **トレーサビリティ**：報告・リビジョン・パッチ・テスト出力・レビュー判断・リリース成果物を保存。
11. **繰り返す失敗はコードベースからのシグナル**：分かりにくい抽象化、ドキュメント不足、テスト不足を直すと、ボットも次の人間も楽になる（Cloudflare）。
12. **ファクトリー自体を別リポジトリで**：ワークフローを本体から切り離してテスト可能にする（Cloudflare）。
13. **モデル非依存**：コスト・性能・速度で最適なモデルに差し替えられるようにする（Factory.ai、Spotify Xirp）。

## 6. アンチパターン

- 全ループを同じ明るさにする（全部Dark / 全部Light）
- 認証・課金・公開API契約を完全Darkで回す
- トークン消費量や出力量を「進捗」とみなす
- 制御フローを定めず、エージェントに経路を選ばせる
- テストが緑なら設計品質も良いと信じる
- ファクトリーを「もっと賢いエージェント」だと考える
- 20体のエージェントが1つの共有ボトルネックで待っている（並列度よりタスク境界の明確さ）

## 参考

- Factory.ai, "What is a software factory? The architecture behind autonomous software delivery" — https://factory.ai/articles/what-is-a-software-factory-architecture
- Addy Osmani, "Software Factories, Light and Dark" — https://addyosmani.com/blog/software-factories/
- StrongDM AI, Techniques — https://factory.strongdm.ai/techniques
- Cloudflare, "How we built a software factory to drive Astro's GitHub issue count to zero" — https://blog.cloudflare.com/astro-issue-triage/
- The New Stack, "Building an agentic software factory? Start with the sensor." — https://thenewstack.io/?p=22841529
- HumanLayer, wsff.md — https://github.com/humanlayer/advanced-context-engineering-for-coding-agents/blob/main/wsff.md
