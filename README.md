# Software Factory — 概念・実装・設計の最前線（2026年11月版）

> 「ソフトウェアファクトリー（AI Software Factory / Agentic Software Factory / Dark Factory）」というバズワードを、
> **歴史 → 概念 → 設計 → 実装 → 批判** の順に整理した日本語のキュレーションリポジトリです。
> 情報は 2026-11-26 時点の公開資料に基づきます。ベンダーの主張は「主張」として扱い、独立検証された数字とは区別しています。

---

## TL;DR

- **一言で言うと**：AIエージェントがチケット/仕様を受け取り、実装・テスト・レビュー・出荷までをパイプラインとして回し、人間は「意図・仕様・受け入れ基準・ゲート」を持つ、という**ソフトウェア開発の運用モデル**。
- **言葉自体は古い**：1968年のBemer（GE）、1969年の日立ソフトウェア工場、2004年のMicrosoft「Software Factories」、米国防総省のDevSecOps「ソフトウェアファクトリー」（Kessel Run, Platform One）と、何度も意味を変えて再登場している。
- **2026年のブームの起点**：
  - 2026-01: Dan Shapiro「The Five Levels: from Spicy Autocomplete to the Software Factory」→ 最上位を "Dark Factory" と呼ぶ流れに
  - 2026-01-01: Steve Yegge「Gas Town」OSS公開（多数エージェントのオーケストレーター）
  - 2026-02-06: StrongDM AI「Software Factories And The Agentic Moment」— *人間はコードを書かない・レビューしない*
  - 2026-02-11: OpenAI Ryan Lopopolo「Harness engineering」— 100万行・人手コード0%
  - 2026年中盤以降: Factory.ai「Factory 2.0」、Warp / Vercel / Mastra / Augment / Cloudflare(Astro) / Spotify(Xirp) などが続々と「自社のファクトリー」を公開、Gartner も Innovation Insight を出す
- **現在のコンセンサス**：*生成はもはやボトルネックではない。ボトルネックは「検証（verification）」と「レビュー」。* 設計の中心は「何をどこまで機械に検証させ、どこに人間のゲートを置くか」。
- **論点**：Light（人間がゲートに残る）か Dark（人間がコードを読まない）か。現実的には「ループごとに明るさを変える」が主流の推奨。

## スライド

要点だけ掴む用・咄嗟に見せる用の16枚のスライド（想定問答つき）：
https://claude.ai/artifact/DQMxkA3pZoA7kN91EMRcBV （※作成者のみ閲覧可。共有設定は作成者が変更）

## 目次

| ドキュメント | 内容 |
|---|---|
| [docs/01-history.md](docs/01-history.md) | 1968年から2026年までの「ソフトウェアファクトリー」の系譜 |
| [docs/02-concepts.md](docs/02-concepts.md) | 定義の比較、自律レベル（Shapiro 5段階 / Yegge 8段階）、Loop→Harness→Factory、Light vs Dark |
| [docs/03-architecture.md](docs/03-architecture.md) | リファレンスアーキテクチャ、7コンポーネント、設計原則、パターン/アンチパターン |
| [docs/04-implementations.md](docs/04-implementations.md) | 事例（StrongDM, OpenAI, Cloudflare/Astro, Warp, Spotify ほか）とOSS/製品カタログ |
| [docs/05-critiques.md](docs/05-critiques.md) | 批判・懐疑論・未解決問題（レビューのボトルネック、理解負債、コスト、セキュリティ） |
| [docs/glossary.md](docs/glossary.md) | 用語集（NLSpec, Digital Twin Universe, Harness Engineering, Holdout Scenario …） |
| [templates/factory-design-checklist.md](templates/factory-design-checklist.md) | 自社でファクトリーを設計するためのチェックリスト |
| [templates/label-state-machine.md](templates/label-state-machine.md) | GitHubラベルをステートマシンにする最小構成の設計例 |
| [docs/notes/gke-agent-substrate/actor-template-deployment.md](docs/notes/gke-agent-substrate/actor-template-deployment.md) | （別トピックのメモ）GKE Agent Substrate の ActorTemplate を、CIにクラスタ権限を渡さずGitOpsで反映する方法 |

## 全体像（1枚）

```mermaid
flowchart LR
    subgraph Human["人間（Outer Loop）"]
      I[意図・優先度] --> S[仕様 / 受け入れ基準 / シナリオ]
      G1{{仕様ゲート}}
      G2{{マージ/リリースゲート}}
    end
    S --> G1 --> Q[(Work Queue<br/>Linear/Jira/GitHub Issues)]
    Q --> T[Triage Agent]
    T --> P[Plan/Spec Agent]
    P --> B[Build Agents<br/>隔離Sandbox × N]
    B --> V[Verification<br/>テスト / 型 / シナリオ / Digital Twin / AIレビュー]
    V -- fail --> B
    V -- pass --> G2 --> D[Deploy]
    D --> O[Observability<br/>エラー・ユーザーフィードバック]
    O --> Q
```

## このリポジトリの方針

- 一次情報（当事者のブログ・仕様・リポジトリ）へのリンクを優先
- ベンダーの数字は「主張」と明記
- 引用は最小限、要約は自分の言葉で
- 2026-11-26 時点の情報。変化が速い分野なので PR / Issue で更新歓迎

## ライセンス

本文: CC BY 4.0 / リンク先コンテンツの権利は各著作者に帰属します。
